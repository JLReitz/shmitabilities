"""Complete validation transaction behavior."""


import json
from dataclasses import replace

import pytest
from report_fixture import knowledge_root as report_root
from knowledge_cli import index_validation
from knowledge_cli.catalog import build_catalog
from knowledge_cli.document import DocumentCache, load_document
from knowledge_cli.errors import KnowledgeError
from knowledge_cli.index_access import require_fresh_index
from knowledge_cli.index_format import decode_index, encode_index
from knowledge_cli.ontology import build_snapshot
from knowledge_cli.ontology_index import evaluate_ontology


@pytest.fixture
def knowledge_root(tmp_path):
    root = tmp_path / "knowledge"
    _write(
        root / "index.md",
        """---
knowledge_format_version: "1.0"
investment:
  consistency:
    model: gamma-poisson
    time_unit: day
    alpha: 1.0
    beta: 365.0
    horizon: 30.0
---
""",
    )
    _write(
        root / "ontology.ttl",
        """@prefix ex: <https://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:test a owl:Class ; rdfs:label "test" .
""",
    )
    _write(
        root / "topic" / "ontology.ttl",
        """@prefix ex: <https://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:topic a owl:Class ; rdfs:label "topic" .
""",
    )
    _write(
        root / "topic" / "index.md",
        """---
type: Concept
topic_tag: topic
title: Topic
description: Test topic.
tags: [topic, test]
history:
  created: 2026-01-01T00:00:00Z
  updates: []
---
Topic body.

---

# Contents

- [Concept](concept.md)
""",
    )
    _write(
        root / "topic" / "concept.md",
        """---
type: Concept
title: Concept
description: Test Concept.
tags: [topic, test]
history:
  created: 2026-01-01T00:00:00Z
  updates: []
---
Concept body.
""",
    )
    return root


def _write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_interrupted_evaluation_retains_published_index(
    knowledge_root,
    monkeypatch,
):
    assert index_validation.validate_and_publish(knowledge_root).published
    index = knowledge_root / "index.json"
    published = index.read_bytes()

    def interrupt(*args, **kwargs):
        del args, kwargs
        raise KeyboardInterrupt()

    monkeypatch.setattr(index_validation, "evaluate_confidence", interrupt)

    with pytest.raises(KeyboardInterrupt):
        index_validation.validate_and_publish(knowledge_root)

    assert index.read_bytes() == published


def test_invalid_findings_retain_published_index(knowledge_root):
    assert index_validation.validate_and_publish(knowledge_root).published
    index = knowledge_root / "index.json"
    published = index.read_bytes()
    concept = knowledge_root / "topic" / "concept.md"
    concept.write_text(
        concept.read_text(encoding="utf-8").replace("tags: [topic, test]", "tags: [topic]"),
        encoding="utf-8",
    )

    outcome = index_validation.validate_and_publish(knowledge_root)

    assert not outcome.valid
    assert not outcome.published
    assert index.read_bytes() == published


def test_repeated_cold_evaluation_produces_equal_complete_records(
    knowledge_root,
):
    first = index_validation.evaluate_tree(knowledge_root)
    second = index_validation.evaluate_tree(knowledge_root)

    assert first.candidate is not None
    assert second.candidate is not None
    assert first.candidate == second.candidate
    assert encode_index(first.candidate) == encode_index(second.candidate)
    assert first.findings == second.findings
    assert first.snapshot == second.snapshot
    assert first.semantic_graph == second.semantic_graph
    consumable = {
        path for path, record in first.catalog.documents.items() if record.document_type in {"Concept", "Reference"}
    }
    assert set(first.candidate.documents) == consumable
    for path, record in first.candidate.documents.items():
        assert record.path == path
        assert record.document_type in {"Concept", "Reference"}
        assert record.title
        assert all(link.file in consumable for link in record.outbound)
        assert all(link.file in consumable for link in record.inbound)
        assert record.connection >= 0.0
        assert record.confidence >= 0.0


def test_indexed_evaluation_equals_cold_candidate(knowledge_root):
    assert index_validation.validate_and_publish(knowledge_root).published
    previous = decode_index((knowledge_root / "index.json").read_bytes())

    cold = index_validation.evaluate_tree(knowledge_root)
    indexed = index_validation.evaluate_tree(knowledge_root, previous)

    assert cold.candidate is not None
    assert indexed.candidate == cold.candidate
    assert indexed.ontology.reused
    assert indexed.ontology.rebuilt == ()
    assert indexed.ontology.snapshot == cold.ontology.snapshot
    assert indexed.findings == cold.findings
    assert indexed.semantic_graph == cold.semantic_graph


def test_evaluation_produces_a_complete_index_candidate(knowledge_root):
    evaluation = index_validation.evaluate_tree(knowledge_root)

    assert evaluation.valid
    assert evaluation.candidate is not None
    candidate = evaluation.candidate
    assert set(candidate.sources) == set(evaluation.catalog.sources)
    assert set(candidate.parsed_documents) == set(evaluation.catalog.documents)
    assert candidate.ontology_snapshots == evaluation.ontology.snapshots
    assert candidate.tag_to_files
    for path, record in candidate.documents.items():
        if record.document_type == "Concept":
            assert record.confidence == evaluation.confidence.score(knowledge_root / path)


def test_invalid_evaluation_produces_no_candidate(knowledge_root):
    concept = knowledge_root / "topic" / "concept.md"
    concept.write_text(
        concept.read_text(encoding="utf-8").replace("tags: [topic, test]", "tags: [topic]"),
        encoding="utf-8",
    )

    evaluation = index_validation.evaluate_tree(knowledge_root)

    assert not evaluation.valid
    assert evaluation.candidate is None
    assert any(finding.field == "tags" and finding.severity == "error" for _, finding in evaluation.findings)


def test_build_snapshot_equals_cold_ontology_evaluation(knowledge_root):
    catalog = build_catalog(knowledge_root)
    cold = evaluate_ontology(knowledge_root, catalog)
    wrapped = build_snapshot(knowledge_root)

    assert wrapped == cold.snapshot
    assert wrapped == index_validation.evaluate_tree(knowledge_root).snapshot
    assert build_snapshot(knowledge_root, {}) == cold.snapshot


def test_each_published_document_has_retrievable_findings(knowledge_root):
    from knowledge_cli.operations import verification_report

    index = knowledge_root / "index.md"
    _write(
        index,
        index.read_text(encoding="utf-8").replace(
            "investment:",
            "ontology:\n  term_tags: warn\ninvestment:",
        ),
    )
    warned = "topic/concept.md"
    concept = knowledge_root / warned
    _write(
        concept,
        concept.read_text(encoding="utf-8").replace(
            "tags: [topic, test]",
            "tags: [topic, test, Unmatched]",
        ),
    )
    evaluation = index_validation.evaluate_tree(knowledge_root)
    assert evaluation.valid and evaluation.candidate.documents
    assert warned in evaluation.candidate.documents
    assert len(evaluation.candidate.documents) > 1
    assert index_validation.validate_and_publish(knowledge_root).published
    assert index_validation.validate_and_publish(knowledge_root).published

    for path in evaluation.candidate.documents:
        text, valid = verification_report(knowledge_root, path, "2030-01-01T00:00:00Z")
        lines = text.splitlines()
        warnings = [line for line in lines if line.startswith("warning\t")]

        assert valid
        assert f"document\t{knowledge_root / path}" in lines
        assert "result\tvalid" in lines
        if path == warned:
            assert len(warnings) == 1
            assert warnings[0].split("\t", 1)[1]
        else:
            assert warnings == []


def _cache_with_missing_title(root, relative):
    target = (root / relative).resolve()

    def load(path):
        document = load_document(path)
        if path.resolve() == target:
            metadata = dict(document.metadata)
            metadata.pop("title", None)
            document = replace(document, metadata=metadata)
        return document

    return DocumentCache(loader=load)


def test_stale_evaluator_index_requires_validate_rebuild(knowledge_root):
    assert index_validation.validate_and_publish(knowledge_root).published
    index = knowledge_root / "index.json"
    value = json.loads(index.read_bytes())
    value["formats"]["evaluator"] = "knowledge-evaluator/1"
    index.write_bytes(json.dumps(value).encode())

    with pytest.raises(KnowledgeError, match="run knowledge-cli validate"):
        require_fresh_index(knowledge_root)

    assert index_validation.validate_and_publish(knowledge_root).published
    require_fresh_index(knowledge_root)


def test_unchanged_metadata_avoids_repeated_validation(knowledge_root):
    first = index_validation.evaluate_tree(knowledge_root)
    fresh = index_validation.evaluate_tree(knowledge_root)
    assert first.valid and first.candidate
    assert first.findings == fresh.findings
    assert first.candidate == fresh.candidate

    repeated = index_validation.evaluate_tree(
        knowledge_root,
        first.candidate,
        _cache_with_missing_title(knowledge_root, "topic/index.md"),
    )

    assert repeated.findings == first.findings
    assert repeated.candidate == first.candidate


def test_unrelated_content_reuses_unaffected_validation_results(knowledge_root):
    initial = index_validation.evaluate_tree(knowledge_root)
    assert initial.valid and initial.candidate
    concept = knowledge_root / "topic" / "concept.md"
    _write(concept, concept.read_text(encoding="utf-8") + "\nUnrelated prose.\n")

    fresh = index_validation.evaluate_tree(knowledge_root)
    reused = index_validation.evaluate_tree(
        knowledge_root,
        initial.candidate,
        _cache_with_missing_title(knowledge_root, "topic/index.md"),
    )

    assert reused.findings == fresh.findings
    assert reused.candidate == fresh.candidate


def test_reference_verification_reused_after_concept_confidence_changes(report_root):
    first = index_validation.evaluate_tree(report_root)
    assert first.valid and first.candidate
    path = "topic/target.md"
    concept = report_root / path
    _write(concept, concept.read_text().replace("[topic, test]", "[topic, test, Extra]"))
    fresh = index_validation.evaluate_tree(report_root)
    assert fresh.valid and fresh.candidate
    assert first.candidate.documents[path].confidence != fresh.candidate.documents[path].confidence

    reused = index_validation.evaluate_tree(
        report_root,
        first.candidate,
        _cache_with_missing_title(report_root, "sources/example.com/page.md"),
    )

    assert reused.findings == fresh.findings
    assert reused.candidate == fresh.candidate
