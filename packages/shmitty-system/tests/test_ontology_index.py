"""Persistent ontology scope discovery, evaluation, and reuse."""

import json
import sys
from collections import Counter
from pathlib import Path

import pytest
from knowledge_cli.catalog import build_catalog
from knowledge_cli.document import DocumentCache, load_document
from knowledge_cli.index_format import (
    INDEX_FORMAT,
    FormatIdentifiers,
    KnowledgeIndex,
    decode_index,
    encode_index,
)
from knowledge_cli.ontology import OntologyContextCache
from knowledge_cli.ontology_index import evaluate_ontology

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ontology_fixture import write_role_ontology

PREFIXES = """\
@prefix ex: <https://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
"""


@pytest.fixture
def knowledge_root(tmp_path):
    root = tmp_path / "knowledge"
    _write(root / "index.md", "---\nknowledge_format_version: '1.0'\n---\n")
    _write_ontology(root)
    for name in ("a", "b", "c"):
        body = ""
        if name == "a":
            body = "See [B](b.md).\n"
        elif name == "b":
            body = "See [C](c.md).\n"
        _write(root / f"{name}.md", _concept(name.upper(), [name, "test"], body))
    return root


SHARED = (
    PREFIXES
    + """\
ex:test a owl:Class ; rdfs:label "test" .
ex:A a owl:Class ; rdfs:label "a" .
ex:B a owl:Class ; rdfs:label "b" .
ex:C a owl:Class ; rdfs:label "c" .
ex:related a owl:ObjectProperty ;
    rdfs:domain ex:test ; rdfs:range ex:test .
"""
)


def _write_ontology(root, inference=""):
    _write(root / "shared.ttl", SHARED)
    _write(root / "inferences.ttl", PREFIXES + inference)
    write_role_ontology(root)


def _concept(title, tags, body=""):
    return (
        "---\n"
        "type: Concept\n"
        f"title: {title}\n"
        "description: Test Concept.\n"
        f"tags: [{', '.join(tags)}]\n"
        "history:\n"
        "  created: 2026-01-01T00:00:00Z\n"
        "  updates: []\n"
        "---\n" + body
    )


def _write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _index(catalog, snapshots):
    return KnowledgeIndex(
        formats=FormatIdentifiers(
            INDEX_FORMAT,
            "knowledge-markdown/1",
            "knowledge-evaluator/1",
            "sha256:policy",
        ),
        sources=catalog.sources,
        parsed_documents=catalog.documents,
        documents={},
        tag_to_files={},
        validation_units={},
        ontology_snapshots=snapshots,
    )


def _add_topic(root):
    _write(
        root / "folder" / "ontology.ttl",
        PREFIXES + 'ex:Folder a owl:Class ; rdfs:label "folder" .\n',
    )
    _write(
        root / "folder" / "index.md",
        "---\n"
        "type: Concept\n"
        "topic_tag: folder\n"
        "title: Folder\n"
        "description: Test topic.\n"
        "tags: [folder, test]\n"
        "history:\n"
        "  created: 2026-01-01T00:00:00Z\n"
        "  updates: []\n"
        "---\n"
        "Folder body.\n\n---\n\n# Contents\n\n- [Item](item.md)\n",
    )
    _write(
        root / "folder" / "item.md",
        _concept("Item", ["item", "test", "folder"], "Item body.\n"),
    )


def test_evaluate_discovers_kind_prefixed_scopes(knowledge_root):
    _add_topic(knowledge_root)
    catalog = build_catalog(knowledge_root)

    evaluation = evaluate_ontology(knowledge_root, catalog)

    kinds = {record.kind for record in evaluation.snapshots.values()}
    assert kinds == {
        "concept",
        "authored-link",
        "structural-link",
        "intrinsic-context",
        "reachable-chain",
    }
    for key, record in evaluation.snapshots.items():
        assert record.key == key
        assert key.startswith(record.kind + ":")
    assert "authored-link:a.md -> b.md" in evaluation.snapshots
    assert "structural-link:folder/index.md -> folder/item.md" in (evaluation.snapshots)
    assert "reachable-chain:a.md -> c.md" in evaluation.snapshots
    assert evaluation.rebuilt == tuple(sorted(evaluation.snapshots))
    assert evaluation.reused == ()


def test_term_records_follow_sorted_concept_order(knowledge_root):
    catalog = build_catalog(knowledge_root)

    evaluation = evaluate_ontology(knowledge_root, catalog)

    record = evaluation.snapshots["authored-link:a.md -> b.md"]
    assert tuple(item.concept for item in record.terms) == tuple(sorted(item.concept for item in record.terms))


def test_unchanged_scopes_reuse_after_index_round_trip(knowledge_root):
    catalog = build_catalog(knowledge_root)
    first = evaluate_ontology(knowledge_root, catalog)
    persisted = decode_index(encode_index(_index(catalog, first.snapshots)))
    current = build_catalog(knowledge_root, persisted)

    second = evaluate_ontology(
        knowledge_root,
        current,
        persisted.ontology_snapshots,
    )

    assert second.rebuilt == ()
    assert second.reused == tuple(sorted(first.snapshots))
    assert second.snapshots == persisted.ontology_snapshots
    assert second.snapshot == first.snapshot


def test_rebuilt_scopes_load_only_endpoint_documents(knowledge_root):
    catalog = build_catalog(knowledge_root)
    requested = []

    def loader(path):
        requested.append(path.resolve())
        return load_document(path)

    evaluation = evaluate_ontology(
        knowledge_root,
        catalog,
        document_cache=DocumentCache(loader=loader),
    )

    assert evaluation.rebuilt
    assert set(requested) <= {(knowledge_root / name).resolve() for name in ("index.md", "a.md", "b.md", "c.md")}


def test_comment_only_module_change_reuses_all_scopes(knowledge_root):
    catalog = build_catalog(knowledge_root)
    first = evaluate_ontology(knowledge_root, catalog)
    previous = _index(catalog, first.snapshots)
    ontology = knowledge_root / "ontology.ttl"
    ontology.write_text(
        ontology.read_text(encoding="utf-8") + "\n# Comment-only change.\n",
        encoding="utf-8",
    )
    changed = build_catalog(knowledge_root, previous)

    second = evaluate_ontology(
        knowledge_root,
        changed,
        first.snapshots,
    )

    assert second.rebuilt == ()
    assert second.reused == tuple(sorted(first.snapshots))
    assert second.snapshots == first.snapshots


def test_reasoning_change_keeps_term_scopes_and_rebuilds_reasoned_scopes(
    knowledge_root,
):
    catalog = build_catalog(knowledge_root)
    first = evaluate_ontology(knowledge_root, catalog)
    previous = _index(catalog, first.snapshots)
    _write_ontology(
        knowledge_root,
        "ex:B rdfs:subClassOf ex:A .\n",
    )
    changed = build_catalog(knowledge_root, previous)

    second = evaluate_ontology(
        knowledge_root,
        changed,
        first.snapshots,
    )

    assert {key for key in second.reused if second.snapshots[key].kind == "concept"} == {
        key for key in first.snapshots if first.snapshots[key].kind == "concept"
    }
    assert not [key for key in second.reused if second.snapshots[key].kind != "concept"]


def test_reused_scopes_bypass_live_context(knowledge_root, monkeypatch):
    catalog = build_catalog(knowledge_root)
    first = evaluate_ontology(knowledge_root, catalog)

    def unexpected_context(*args, **kwargs):
        del args, kwargs
        raise AssertionError("reused scope constructed a live context")

    monkeypatch.setattr(
        OntologyContextCache,
        "context",
        unexpected_context,
    )

    second = evaluate_ontology(
        knowledge_root,
        catalog,
        first.snapshots,
    )

    assert second.rebuilt == ()
    assert second.snapshot == first.snapshot


def _timing_counts(path):
    return Counter(json.loads(line)["measurement"] for line in path.read_text(encoding="utf-8").splitlines())


def test_timing_counts_distinguish_cold_and_reused_scopes(
    knowledge_root,
    tmp_path,
    monkeypatch,
):
    first_log = tmp_path / "cold.jsonl"
    monkeypatch.setenv("SHMIT_KNOWLEDGE_TIMING_LOG", str(first_log))
    catalog = build_catalog(knowledge_root)
    first = evaluate_ontology(knowledge_root, catalog)

    cold = _timing_counts(first_log)
    assert cold["ontology_scope_rebuilt"] == len(first.snapshots)
    assert cold["ontology_scope_reused"] == 0
    assert cold["ontology_scope_rebuild_reason"] == len(first.snapshots)

    second_log = tmp_path / "warm.jsonl"
    monkeypatch.setenv("SHMIT_KNOWLEDGE_TIMING_LOG", str(second_log))
    second = evaluate_ontology(
        knowledge_root,
        catalog,
        first.snapshots,
    )

    warm = _timing_counts(second_log)
    assert second.rebuilt == ()
    assert warm["ontology_scope_rebuilt"] == 0
    assert warm["ontology_scope_reused"] == len(first.snapshots)
    assert warm["ontology_scope_rebuild_reason"] == 0


def test_timing_counts_record_changed_scope_dependencies(
    knowledge_root,
    tmp_path,
    monkeypatch,
):
    catalog = build_catalog(knowledge_root)
    first = evaluate_ontology(knowledge_root, catalog)
    concept = knowledge_root / "a.md"
    concept.write_text(
        concept.read_text(encoding="utf-8").replace(
            "tags: [a, test]",
            "tags: [a, test, b]",
        ),
        encoding="utf-8",
    )
    changed = build_catalog(knowledge_root)
    log = tmp_path / "selective.jsonl"
    monkeypatch.setenv("SHMIT_KNOWLEDGE_TIMING_LOG", str(log))

    second = evaluate_ontology(knowledge_root, changed, first.snapshots)

    records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    reasons = [
        record["scope"].partition(" || ")[2]
        for record in records
        if record["measurement"] == "ontology_scope_rebuild_reason"
    ]
    dependencies = [
        record["scope"].partition(" || ")[2]
        for record in records
        if record["measurement"] == "ontology_dependency_changed"
    ]
    assert second.rebuilt
    assert "dependencies-changed" in reasons
    assert dependencies
