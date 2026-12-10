"""Persistent knowledge index representation behavior."""

import json
from dataclasses import replace

import pytest
from knowledge_cli.index_format import (
    INDEX_FORMAT,
    DependencyKey,
    DocumentRecord,
    ExtractedLink,
    FormatIdentifiers,
    IndexFormatError,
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


@pytest.fixture
def index_value():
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
            "knowledge-markdown/1",
            "knowledge-evaluator/1",
            "sha256:policy",
        ),
        sources={
            "topic/item.md": SourceFingerprint(
                "topic/item.md",
                "sha256:source",
                123,
                456,
                "sha256:inventory",
                {
                    "history": "sha256:history",
                    "links": "sha256:links",
                    "metadata": "sha256:metadata",
                    "structure": "sha256:structure",
                    "tags": "sha256:tags",
                },
            )
        },
        parsed_documents={
            "topic/item.md": ParsedDocumentRecord(
                path="topic/item.md",
                content_hash="sha256:source",
                metadata={
                    "type": "Concept",
                    "history": {"updates": []},
                },
                links=(ExtractedLink("/sources/example/page.md", "authored"),),
                document_type="Concept",
                subtype="Decision",
                title="Item",
                tags=("item", "topic"),
                structural_targets=("topic/child.md",),
                contents="# Contents\n",
            )
        },
        documents={
            "topic/item.md": DocumentRecord(
                "topic/item.md",
                "Concept",
                "Decision",
                "Item",
                (inbound,),
                (outbound,),
                0.75,
                1.0,
            )
        },
        tag_to_files={"topic": ("topic/item.md",)},
        validation_units={
            "metadata:topic/item.md": ValidationUnit(
                "metadata:topic/item.md",
                (dependency,),
                (StoredFinding("title", "title is present", "info"),),
            )
        },
        ontology_snapshots={
            "concept:topic/item.md": OntologyScopeSnapshot(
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
                        "",
                    ),
                ),
                requirements=(
                    OntologyRequirementRecord(
                        "topic/item.md",
                        "https://example.org/Item",
                        "https://example.org/cites",
                        "https://example.org/Reference",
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
            )
        },
    )


def test_index_round_trip_is_deterministic(index_value):
    first = encode_index(index_value)
    decoded = decode_index(first)

    second = encode_index(decoded)

    assert decoded == index_value
    assert second == first
    assert first.endswith(b"\n")


@pytest.mark.parametrize(
    "mutation, expected",
    (
        (lambda value: b"{", "malformed JSON"),
        (
            lambda value: json.dumps({**value, "unexpected": True}).encode(),
            "unknown unexpected",
        ),
        (
            lambda value: json.dumps({**value, "sources": {"topic/item.md": {"path": 1}}}).encode(),
            "invalid fields",
        ),
    ),
)
def test_malformed_index_is_rejected(index_value, mutation, expected):
    value = json.loads(encode_index(index_value))

    with pytest.raises(IndexFormatError, match=expected):
        decode_index(mutation(value))


def test_unsupported_format_identifier_is_rejected(index_value):
    unsupported = replace(
        index_value,
        formats=replace(index_value.formats, index="shmitty-knowledge-index/2"),
    )

    with pytest.raises(IndexFormatError, match="unsupported format identifier"):
        decode_index(encode_index(unsupported))


def test_excluded_runtime_and_source_fields_are_rejected(index_value):
    value = json.loads(encode_index(index_value))
    value["documents"]["topic/item.md"]["investment"] = 0.5
    value["parsed_documents"]["topic/item.md"]["body"] = "source body"
    value["parsed_documents"]["topic/item.md"]["has_index_separator"] = True

    with pytest.raises(IndexFormatError, match="unknown"):
        decode_index(json.dumps(value).encode())


def test_non_json_metadata_is_rejected(index_value):
    invalid = replace(
        index_value,
        parsed_documents={
            "topic/item.md": replace(
                index_value.parsed_documents["topic/item.md"],
                metadata={"invalid": object()},
            )
        },
    )

    with pytest.raises(IndexFormatError, match="not JSON compatible"):
        encode_index(invalid)


def test_scope_kind_must_match_key_prefix(index_value):
    value = json.loads(encode_index(index_value))
    value["ontology_snapshots"]["concept:topic/item.md"]["kind"] = "reachable-chain"

    with pytest.raises(IndexFormatError, match="scope key must start with"):
        decode_index(json.dumps(value).encode())


def test_unsupported_scope_kind_is_rejected(index_value):
    value = json.loads(encode_index(index_value))
    value["ontology_snapshots"]["concept:topic/item.md"]["kind"] = "unknown"

    with pytest.raises(IndexFormatError, match="unsupported ontology scope kind"):
        decode_index(json.dumps(value).encode())
