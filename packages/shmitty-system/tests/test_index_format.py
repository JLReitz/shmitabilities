"""Persistent knowledge index representation behavior."""


import json

import pytest
from knowledge_cli.index_format import (
    INDEX_FORMAT,
    IndexFormatError,
    DependencyKey,
    DocumentRecord,
    ExtractedLink,
    FormatIdentifiers,
    KnowledgeIndex,
    OntologyFactRecord,
    OntologyRequirementRecord,
    OntologyScopeSnapshot,
    OntologyTerm,
    ParsedDocumentRecord,
    QualifyingLinkRecord,
    SemanticLink,
    SourceFingerprint,
    StoredFinding,
    ValidationUnit,
    decode_index,
    encode_index,
)


def _ordered(items, reverse):
    return dict(reversed(items) if reverse else items)


def _build_index(reverse=False):
    dependency = DependencyKey("source", "topic/item.md", "sha256:source")
    outbound = SemanticLink(
        "sources/example/page.md",
        "authored",
        "https://example.org/cites",
        "Markdown link",
    )
    inbound = SemanticLink(
        "topic/index.md",
        "derived",
        "https://example.org/contains",
        "OWL 2 RL",
    )
    return KnowledgeIndex(
        formats=FormatIdentifiers(
            INDEX_FORMAT,
            "knowledge-markdown/2",
            "knowledge-evaluator/2",
            "sha256:policy",
        ),
        sources=_ordered(
            [
                (
                    "topic/item.md",
                    SourceFingerprint(
                        "topic/item.md",
                        "sha256:source",
                        123,
                        456,
                        "sha256:inventory",
                        _ordered(
                            [
                                ("history", "sha256:history"),
                                ("links", "sha256:links"),
                                ("metadata", "sha256:metadata"),
                                ("structure", "sha256:structure"),
                                ("tags", "sha256:tags"),
                            ],
                            reverse,
                        ),
                    ),
                )
            ],
            reverse,
        ),
        parsed_documents=_ordered(
            [
                (
                    "topic/item.md",
                    ParsedDocumentRecord(
                        path="topic/item.md",
                        content_hash="sha256:source",
                        metadata=_ordered(
                            [
                                ("type", "Concept"),
                                (
                                    "history",
                                    _ordered(
                                        [
                                            ("updates", []),
                                            ("labels", ["initial"]),
                                        ],
                                        reverse,
                                    ),
                                ),
                            ],
                            reverse,
                        ),
                        links=(ExtractedLink("/sources/example/page.md", "authored"),),
                        document_type="Concept",
                        subtype="Decision",
                        title="Item",
                        tags=("item", "topic"),
                        structural_targets=("topic/child.md",),
                        contents="# Contents\n",
                    ),
                )
            ],
            reverse,
        ),
        documents=_ordered(
            [
                (
                    "topic/item.md",
                    DocumentRecord(
                        "topic/item.md",
                        "Concept",
                        "Decision",
                        "Item",
                        (inbound,),
                        (outbound,),
                        0.75,
                        1.0,
                    ),
                )
            ],
            reverse,
        ),
        tag_to_files=_ordered([("topic", ("topic/item.md",))], reverse),
        validation_units=_ordered(
            [
                (
                    "metadata:topic/item.md",
                    ValidationUnit(
                        "metadata:topic/item.md",
                        (dependency,),
                        (StoredFinding("title", "title is present", "info"),),
                    ),
                )
            ],
            reverse,
        ),
        ontology_snapshots=_ordered(
            [
                (
                    "concept:topic/item.md",
                    OntologyScopeSnapshot(
                        key="concept:topic/item.md",
                        kind="concept",
                        endpoints=("topic/item.md",),
                        structural_source="topic/index.md",
                        terms=(
                            OntologyTerm(
                                "topic/item.md",
                                "item",
                                "https://example.org/Item",
                                "class",
                                "rdfs:label",
                            ),
                        ),
                        facts=(
                            OntologyFactRecord(
                                "https://example.org/Item",
                                "http://www.w3.org/2000/01/rdf-schema#subClassOf",
                                "https://example.org/Topic",
                                True,
                                (),
                            ),
                        ),
                        requirements=(
                            OntologyRequirementRecord(
                                "topic/item.md",
                                "https://example.org/Item",
                                "https://example.org/cites",
                                "https://example.org/Reference",
                                "outbound", "Which reference?",
                                ("sources/example/page.md",),
                            ),
                        ),
                        qualifying_links=(
                            QualifyingLinkRecord(
                                "topic/item.md",
                                (("topic/item.md", "sources/example/page.md"),),
                            ),
                        ),
                        dependencies=(dependency,),
                    ),
                )
            ],
            reverse,
        ),
    )


@pytest.fixture
def index_value():
    return _build_index()


def test_equivalent_indexes_encode_to_identical_bytes():
    forward = _build_index(reverse=False)
    reverse = _build_index(reverse=True)

    assert reverse == forward
    assert encode_index(reverse) == encode_index(forward)


def test_index_round_trip_is_deterministic(index_value):
    first = encode_index(index_value)
    decoded = decode_index(first)

    second = encode_index(decoded)

    assert decoded == index_value
    assert second == first


@pytest.mark.parametrize("nested", [True, False])
def test_decodes_extension_fields(index_value, nested):
    value = json.loads(encode_index(index_value))
    record = value["documents"]["topic/item.md"] if nested else value
    record["future"] = {"new": [1]}

    decoded = decode_index(json.dumps(value).encode())

    assert decoded.documents["topic/item.md"].title == index_value.documents["topic/item.md"].title


def test_rejects_legacy_joined_fact_links(index_value):
    value = json.loads(encode_index(index_value))
    record = value["ontology_snapshots"]["concept:topic/item.md"]["facts"][0]
    record["link"] = "/topic/item.md"
    del record["links"]

    with pytest.raises(IndexFormatError, match="validate"):
        decode_index(json.dumps(value).encode())


@pytest.mark.parametrize("problem", ["missing", "invalid", "unsupported"])
def test_rejects_invalid_known_fields(index_value, problem):
    value = json.loads(encode_index(index_value))
    if problem == "missing":
        del value["documents"]
    elif problem == "invalid":
        value["documents"] = []
    else:
        value["formats"]["index"] = "unsupported"

    with pytest.raises(IndexFormatError):
        decode_index(json.dumps(value).encode())
