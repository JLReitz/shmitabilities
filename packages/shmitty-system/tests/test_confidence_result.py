"""Shared confidence result and selective invalidation fixtures."""

import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))

import knowledge_cli.confidence as confidence_module
from knowledge_cli.catalog import PARSER_FORMAT, build_catalog
from knowledge_cli.confidence import evaluate_confidence
from knowledge_cli.document import DocumentCache
from knowledge_cli.index_format import (
    INDEX_FORMAT,
    DocumentRecord,
    FormatIdentifiers,
    KnowledgeIndex,
    SemanticLink,
)
from knowledge_cli.index_validation import EVALUATOR_FORMAT
from knowledge_cli.semantic_graph import build_semantic_graph

CONSUMABLE_TYPES = frozenset({"Concept", "Reference"})


@pytest.fixture
def knowledge_root(tmp_path):
    root = tmp_path / "knowledge"
    _write(root / "index.md", "---\nknowledge_format_version: '1.0'\n---\n")
    _write(root / "sources" / "source.md", _reference(["sources", "test", "shared"]))
    _write(root / "sources" / "other.md", _reference(["sources", "test", "extra"]))
    _write(
        root / "topic" / "index.md",
        _concept(["topic", "test"], "See [A](a.md).\n"),
    )
    _write(
        root / "topic" / "a.md",
        _concept(
            ["topic", "test", "alpha", "shared"],
            "See [B](b.md) and [source](/sources/source.md).\n",
        ),
    )
    _write(root / "topic" / "b.md", _concept(["topic", "test", "beta"], "See [C](c.md).\n"))
    _write(
        root / "topic" / "c.md",
        _concept(["topic", "test", "gamma", "shared"], "See [source](/sources/source.md).\n"),
    )
    _write(
        root / "aside" / "d.md",
        _concept(["aside", "test", "delta", "extra"], "See [other](/sources/other.md).\n"),
    )
    return root


def _concept(tags, body=""):
    return (
        "---\n"
        "type: Concept\n"
        "title: Test Concept\n"
        "description: Test Concept.\n"
        f"tags: [{', '.join(tags)}]\n"
        "history:\n"
        "  created: 2026-01-01T00:00:00Z\n"
        "  updates: []\n"
        "---\n" + body
    )


def _reference(tags):
    return (
        "---\n"
        "type: Reference\n"
        "title: Test Reference\n"
        "description: Test Reference.\n"
        f"tags: [{', '.join(tags)}]\n"
        "resource: https://example.com/source\n"
        "resource_type: Webpage\n"
        "timestamp: 2026-01-01T00:00:00Z\n"
        "---\n"
        "Reference body.\n"
    )


def _write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _evaluate(root, previous=None):
    catalog = build_catalog(root)
    graph = build_semantic_graph(root, catalog, None)
    return evaluate_confidence(root, catalog, graph, previous)


def _previous_index(root, catalog, graph):
    result = evaluate_confidence(root, catalog, graph)
    documents = {}
    for relative, record in catalog.documents.items():
        if record.document_type not in CONSUMABLE_TYPES:
            continue
        outbound = tuple(
            sorted(
                {
                    SemanticLink(
                        edge.target.relative_to(root).as_posix(),
                        edge.origin,
                        edge.predicate,
                        edge.basis,
                    )
                    for edge in graph.edges_from(root / relative)
                },
                key=lambda link: (
                    link.file,
                    link.origin,
                    link.predicate,
                    link.basis,
                ),
            )
        )
        documents[relative] = DocumentRecord(
            path=relative,
            document_type=record.document_type,
            subtype=record.subtype,
            title=record.title,
            inbound=(),
            outbound=outbound,
            connection=1.0,
            confidence=(result.scores[(root / relative).resolve()] if record.document_type == "Concept" else 0.0),
        )
    return KnowledgeIndex(
        formats=FormatIdentifiers(
            INDEX_FORMAT,
            PARSER_FORMAT,
            EVALUATOR_FORMAT,
            "",
        ),
        sources=catalog.sources,
        parsed_documents=catalog.documents,
        documents=documents,
        tag_to_files={},
        validation_units={},
        ontology_snapshots={},
    )


def _previous(root):
    catalog = build_catalog(root)
    return _previous_index(root, catalog, build_semantic_graph(root, catalog, None))


def _append(root, relative, text):
    path = root / relative
    path.write_text(path.read_text(encoding="utf-8") + text, encoding="utf-8")


def _replace_text(root, relative, old, new):
    path = root / relative
    path.write_text(
        path.read_text(encoding="utf-8").replace(old, new),
        encoding="utf-8",
    )


def _change_a_tag(root):
    _replace_text(
        root,
        "topic/a.md",
        "tags: [topic, test, alpha, shared]",
        "tags: [topic, test, alpha, shared, changed]",
    )


def _change_c_tag(root):
    _replace_text(
        root,
        "topic/c.md",
        "tags: [topic, test, gamma, shared]",
        "tags: [topic, test, gamma, shared, changed]",
    )


def _add_unshared_reference_tag(root):
    _replace_text(
        root,
        "sources/source.md",
        "tags: [sources, test, shared]",
        "tags: [sources, test, shared, unrelated]",
    )


def _change_shared_reference_tag(root):
    _replace_text(
        root,
        "sources/source.md",
        "tags: [sources, test, shared]",
        "tags: [sources, shared]",
    )


def _add_edge(root):
    _append(root, "aside/d.md", "See [C](/topic/c.md).\n")


def _break_a_terms(root):
    _replace_text(
        root,
        "topic/a.md",
        "tags: [topic, test, alpha, shared]",
        "tags: [topic]",
    )


MUTATIONS = (
    _change_a_tag,
    _change_c_tag,
    _add_unshared_reference_tag,
    _change_shared_reference_tag,
    _add_edge,
    _break_a_terms,
)


@pytest.mark.parametrize("mutation", MUTATIONS)
def test_selective_result_equals_cold_result(knowledge_root, mutation):
    previous = _previous(knowledge_root)
    mutation(knowledge_root)

    selective = _evaluate(knowledge_root, previous)
    cold = _evaluate(knowledge_root)

    assert selective.scores == cold.scores
    assert selective.errors == cold.errors


def test_unchanged_tree_reuses_every_completed_score(knowledge_root):
    previous = _previous(knowledge_root)

    result = _evaluate(knowledge_root, previous)

    assert result.rebuilt == ()
    assert len(result.reused) == len(result.scores)
    assert result.scores == {
        key: previous.documents[key.relative_to(knowledge_root).as_posix()].confidence for key in result.scores
    }


def test_unrelated_prose_reuses_every_completed_score(knowledge_root):
    previous = _previous(knowledge_root)
    _append(knowledge_root, "topic/a.md", "\nUnrelated prose.\n")

    result = _evaluate(knowledge_root, previous)

    assert result.rebuilt == ()
    assert len(result.reused) == len(result.scores)


def test_changed_concept_tag_rebuilds_touching_concepts(knowledge_root):
    previous = _previous(knowledge_root)
    _change_a_tag(knowledge_root)

    result = _evaluate(knowledge_root, previous)

    assert result.rebuilt == (
        (knowledge_root / "topic/a.md").resolve(),
        (knowledge_root / "topic/index.md").resolve(),
    )
    assert set(result.reused) == {
        (knowledge_root / "topic/b.md").resolve(),
        (knowledge_root / "topic/c.md").resolve(),
        (knowledge_root / "aside/d.md").resolve(),
    }


def test_changed_leaf_tag_rebuilds_inbound_concepts(knowledge_root):
    previous = _previous(knowledge_root)
    _change_c_tag(knowledge_root)

    result = _evaluate(knowledge_root, previous)

    assert set(result.rebuilt) == {
        (knowledge_root / "topic/a.md").resolve(),
        (knowledge_root / "topic/b.md").resolve(),
        (knowledge_root / "topic/c.md").resolve(),
        (knowledge_root / "topic/index.md").resolve(),
    }
    assert result.reused == ((knowledge_root / "aside/d.md").resolve(),)


def test_unshared_reference_tag_rebuilds_no_concept(knowledge_root):
    previous = _previous(knowledge_root)
    _add_unshared_reference_tag(knowledge_root)

    result = _evaluate(knowledge_root, previous)

    assert result.rebuilt == ()


def test_changed_reference_coverage_rebuilds_citing_concepts(knowledge_root):
    previous = _previous(knowledge_root)
    _change_shared_reference_tag(knowledge_root)

    result = _evaluate(knowledge_root, previous)

    assert set(result.rebuilt) == {
        (knowledge_root / "topic/a.md").resolve(),
        (knowledge_root / "topic/b.md").resolve(),
        (knowledge_root / "topic/c.md").resolve(),
        (knowledge_root / "topic/index.md").resolve(),
    }
    assert result.reused == ((knowledge_root / "aside/d.md").resolve(),)


def test_added_edge_rebuilds_its_source(knowledge_root):
    previous = _previous(knowledge_root)
    _add_edge(knowledge_root)

    result = _evaluate(knowledge_root, previous)

    assert result.rebuilt == ((knowledge_root / "aside/d.md").resolve(),)


def test_reused_scores_are_not_recomputed(knowledge_root):
    previous = _previous(knowledge_root)
    sentinel = replace(
        previous,
        documents={path: replace(record, confidence=0.125) for path, record in previous.documents.items()},
    )

    result = _evaluate(knowledge_root, sentinel)

    assert result.rebuilt == ()
    assert set(result.scores.values()) == {0.125}


def test_one_evaluation_per_concept(knowledge_root, monkeypatch):
    calls = []
    original = confidence_module.citation_coverage

    def counting(path, terms, reference_tags):
        calls.append(Path(path).resolve())
        return original(path, terms, reference_tags)

    monkeypatch.setattr(confidence_module, "citation_coverage", counting)

    result = _evaluate(knowledge_root)

    assert sorted(calls) == sorted(result.rebuilt)
    assert len(calls) == len(set(calls))


def test_confidence_never_requests_a_parsed_document(knowledge_root, monkeypatch):
    cache = DocumentCache()
    catalog = build_catalog(knowledge_root, document_cache=cache)
    graph = build_semantic_graph(knowledge_root, catalog, None)

    def unexpected(path):
        raise AssertionError(f"confidence parsed a document: {path}")

    monkeypatch.setattr(cache, "document", unexpected)

    result = evaluate_confidence(knowledge_root, catalog, graph)

    concepts = sum(record.document_type == "Concept" for record in catalog.documents.values())
    assert result.errors == {}
    assert len(result.scores) == concepts


def test_failed_concept_and_dependent_remain_errors(knowledge_root):
    previous = _previous(knowledge_root)
    _break_a_terms(knowledge_root)

    selective = _evaluate(knowledge_root, previous)
    cold = _evaluate(knowledge_root)

    assert selective.errors == cold.errors
    assert (knowledge_root / "topic/a.md").resolve() in selective.errors
    assert (knowledge_root / "topic/index.md").resolve() in selective.errors
    assert (knowledge_root / "topic/a.md").resolve() not in selective.scores
    assert "at least one term tag is required" in selective.errors[(knowledge_root / "topic/a.md").resolve()]


@pytest.fixture
def cycle_root(tmp_path):
    root = tmp_path / "cycle"
    _write(root / "index.md", "---\nknowledge_format_version: '1.0'\n---\n")
    _write(root / "sources" / "source.md", _reference(["sources", "test"]))
    _write(root / "topic" / "index.md", _concept(["topic", "test"]))
    _write(
        root / "topic" / "a.md",
        _concept(
            ["topic", "test", "alpha"],
            "See [B](b.md) and [source](/sources/source.md).\n",
        ),
    )
    _write(
        root / "topic" / "b.md",
        _concept(
            ["topic", "test", "beta"],
            "See [A](a.md) and [source](/sources/source.md).\n",
        ),
    )
    return root


def test_cycle_change_rebuilds_every_cycle_member(cycle_root):
    previous = _previous(cycle_root)
    _replace_text(
        cycle_root,
        "topic/a.md",
        "tags: [topic, test, alpha]",
        "tags: [topic, test, alpha, changed]",
    )

    selective = _evaluate(cycle_root, previous)
    cold = _evaluate(cycle_root)

    assert selective.scores == cold.scores
    assert set(selective.rebuilt) == {
        (cycle_root / "topic/a.md").resolve(),
        (cycle_root / "topic/b.md").resolve(),
    }
    assert selective.reused == ((cycle_root / "topic/index.md").resolve(),)


def test_cycle_scoring_evaluates_each_concept_once(cycle_root, monkeypatch):
    calls = []
    original = confidence_module.citation_coverage

    def counting(path, terms, reference_tags):
        calls.append(Path(path).resolve())
        return original(path, terms, reference_tags)

    monkeypatch.setattr(confidence_module, "citation_coverage", counting)

    result = _evaluate(cycle_root)

    assert sorted(calls) == sorted(result.rebuilt)
    assert len(calls) == len(set(calls)) == 3
