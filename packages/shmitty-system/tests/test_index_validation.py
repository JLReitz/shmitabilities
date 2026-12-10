"""Complete validation transaction behavior."""

from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

import pytest
from knowledge_cli import document, index_validation
from knowledge_cli.catalog import build_catalog
from knowledge_cli.commands import main
from knowledge_cli.errors import KnowledgeError
from knowledge_cli.index_format import decode_index, encode_index
from knowledge_cli.mcp import Server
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


def test_cli_and_mcp_publish_identical_index_bytes(knowledge_root):
    output = StringIO()
    errors = StringIO()
    with redirect_stdout(output), redirect_stderr(errors):
        status = main(["validate", "--root", str(knowledge_root)])
    assert status == 0, errors.getvalue()
    cli_bytes = (knowledge_root / "index.json").read_bytes()
    (knowledge_root / "index.json").unlink()

    report = Server._execute("knowledge_validate", {"root": str(knowledge_root)})
    mcp_bytes = (knowledge_root / "index.json").read_bytes()

    assert "published" in output.getvalue()
    assert "published" in report
    assert mcp_bytes == cli_bytes


def test_validate_parses_each_consumed_document_once(
    knowledge_root,
    monkeypatch,
):
    parsed = []
    original = document.load_document

    def record_parse(path):
        parsed.append(path.resolve())
        return original(path)

    monkeypatch.setattr(document, "load_document", record_parse)

    outcome = index_validation.validate_and_publish(knowledge_root)

    assert outcome.published
    assert set(parsed) == {
        knowledge_root / "index.md",
        knowledge_root / "topic" / "index.md",
        knowledge_root / "topic" / "concept.md",
    }
    assert set(Counter(parsed).values()) == {1}


def test_final_fingerprint_mismatch_retains_published_index(
    knowledge_root,
    monkeypatch,
):
    first = index_validation.validate_and_publish(knowledge_root)
    assert first.published
    index = knowledge_root / "index.json"
    published = index.read_bytes()
    original = index_validation.build_catalog
    calls = 0

    def change_before_final_check(
        root,
        previous=None,
        parser_format="knowledge-markdown/1",
        **kwargs,
    ):
        nonlocal calls
        calls += 1
        if calls == 2:
            concept = knowledge_root / "topic" / "concept.md"
            concept.write_text(
                concept.read_text(encoding="utf-8") + "\nChanged.\n",
                encoding="utf-8",
            )
        return original(root, previous, parser_format, **kwargs)

    monkeypatch.setattr(index_validation, "build_catalog", change_before_final_check)

    with pytest.raises(KnowledgeError, match="final fingerprint check"):
        index_validation.validate_and_publish(knowledge_root)

    assert index.read_bytes() == published
    assert not tuple(knowledge_root.glob(".index.json.*.tmp"))


def test_atomic_replace_failure_retains_published_index(
    knowledge_root,
    monkeypatch,
):
    first = index_validation.validate_and_publish(knowledge_root)
    assert first.published
    index = knowledge_root / "index.json"
    published = index.read_bytes()

    def fail_replace(source, destination):
        del source, destination
        raise OSError("simulated replacement failure")

    monkeypatch.setattr(index_validation.os, "replace", fail_replace)

    with pytest.raises(KnowledgeError, match="simulated replacement failure"):
        index_validation.validate_and_publish(knowledge_root)

    assert index.read_bytes() == published
    assert not tuple(knowledge_root.glob(".index.json.*.tmp"))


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


def test_interrupted_publication_retains_published_index(
    knowledge_root,
    monkeypatch,
):
    assert index_validation.validate_and_publish(knowledge_root).published
    index = knowledge_root / "index.json"
    published = index.read_bytes()

    def interrupt(source, destination):
        del source, destination
        raise KeyboardInterrupt()

    monkeypatch.setattr(index_validation.os, "replace", interrupt)

    with pytest.raises(KeyboardInterrupt):
        index_validation.validate_and_publish(knowledge_root)

    assert index.read_bytes() == published
    assert not tuple(knowledge_root.glob(".index.json.*.tmp"))


def test_failed_evaluation_retains_published_index(
    knowledge_root,
    monkeypatch,
):
    assert index_validation.validate_and_publish(knowledge_root).published
    index = knowledge_root / "index.json"
    published = index.read_bytes()

    def fail(*args, **kwargs):
        del args, kwargs
        raise KnowledgeError("simulated evaluation failure")

    monkeypatch.setattr(index_validation, "evaluate_tree", fail)

    outcome = index_validation.validate_and_publish(knowledge_root)

    assert not outcome.valid
    assert not outcome.published
    assert "simulated evaluation failure" in outcome.report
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
    assert set(candidate.validation_units) == set(candidate.documents)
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


def test_publication_writes_the_evaluated_candidate(
    knowledge_root,
    monkeypatch,
):
    evaluated = []
    original = index_validation.evaluate_tree

    def capture(*args, **kwargs):
        result = original(*args, **kwargs)
        evaluated.append(result)
        return result

    monkeypatch.setattr(index_validation, "evaluate_tree", capture)

    outcome = index_validation.validate_and_publish(knowledge_root)

    assert outcome.published
    assert len(evaluated) == 1
    assert evaluated[0].candidate is not None
    assert encode_index(evaluated[0].candidate) == (knowledge_root / "index.json").read_bytes()
    assert not tuple(knowledge_root.glob(".index.json.*.tmp"))


def test_publication_replaces_once_beside_index(
    knowledge_root,
    monkeypatch,
):
    replacements = []
    original = index_validation.os.replace

    def record(source, destination):
        replacements.append((Path(source), Path(destination)))
        original(source, destination)

    monkeypatch.setattr(index_validation.os, "replace", record)

    outcome = index_validation.validate_and_publish(knowledge_root)

    assert outcome.published
    assert len(replacements) == 1
    source, destination = replacements[0]
    assert source.parent == knowledge_root.resolve()
    assert destination == knowledge_root.resolve() / "index.json"
    assert not source.exists()


def _cli_validate(root):
    output = StringIO()
    errors = StringIO()
    with redirect_stdout(output), redirect_stderr(errors):
        status = main(["validate", "--root", str(root)])
    assert status == 0, errors.getvalue()
    assert "published" in output.getvalue()
    return (root / "index.json").read_bytes()


def _mcp_validate(root):
    report = Server._execute("knowledge_validate", {"root": str(root)})
    assert "published" in report
    return (root / "index.json").read_bytes()


@pytest.mark.parametrize(
    "validate",
    [_cli_validate, _mcp_validate],
    ids=["cli", "mcp"],
)
def test_cold_and_indexed_validation_publish_equal_bytes(
    knowledge_root,
    validate,
    monkeypatch,
):
    evaluations = []
    original = index_validation.evaluate_tree

    def capture(*args, **kwargs):
        result = original(*args, **kwargs)
        evaluations.append(result)
        return result

    monkeypatch.setattr(index_validation, "evaluate_tree", capture)

    cold = validate(knowledge_root)
    indexed = validate(knowledge_root)

    assert indexed == cold
    assert encode_index(decode_index(cold)) == cold
    assert len(evaluations) == 2
    assert evaluations[0].ontology.rebuilt
    assert evaluations[1].ontology.rebuilt == ()
    assert evaluations[1].ontology.reused


def test_build_snapshot_equals_cold_ontology_evaluation(knowledge_root):
    catalog = build_catalog(knowledge_root)
    cold = evaluate_ontology(knowledge_root, catalog)
    wrapped = build_snapshot(knowledge_root)

    assert wrapped == cold.snapshot
    assert wrapped == index_validation.evaluate_tree(knowledge_root).snapshot
    assert build_snapshot(knowledge_root, {}) == cold.snapshot
