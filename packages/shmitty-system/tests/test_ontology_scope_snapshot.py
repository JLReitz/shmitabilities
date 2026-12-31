"""Focused mutation tests for persisted ontology scope snapshots.

Each mutation proves that one input change rebuilds exactly the affected
scope kinds. Unrelated prose, semantic-equivalent Turtle, and complete
compatibility reuse all scopes without constructing a live context.
"""

import sys
from pathlib import Path

import pytest
from knowledge_cli import index_validation
from knowledge_cli.catalog import build_catalog
from knowledge_cli.index_format import decode_index
from knowledge_cli.ontology import OntologyContextCache
from knowledge_cli.ontology_index import evaluate_ontology

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ontology_fixture import write_role_ontology

PREFIXES = """\
@prefix ex: <https://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
"""

SHARED = (
    PREFIXES
    + """\
ex:test a owl:Class ; rdfs:label "test" .
ex:A a owl:Class ; rdfs:label "a" .
ex:B a owl:Class ; rdfs:label "b" .
ex:C a owl:Class ; rdfs:label "c" .
ex:Individual a owl:NamedIndividual ; rdfs:label "individual" .
ex:related a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which related target?' ;
    rdfs:domain ex:test ; rdfs:range ex:test .
"""
)

INFERENCES = (
    PREFIXES
    + """\
ex:A rdfs:subClassOf ex:test .
ex:B rdfs:subClassOf ex:test .
ex:C rdfs:subClassOf ex:test .
ex:chained a owl:ObjectProperty .
ex:chained owl:propertyChainAxiom (ex:related ex:related) .
"""
)


@pytest.fixture
def knowledge_root(tmp_path):
    root = tmp_path / "knowledge"
    _write(root / "index.md", "---\nknowledge_format_version: '1.0'\n---\n")
    _write_ontology(root)
    _write(root / "a.md", _concept("A", ["a", "test"], "See [B](b.md).\n"))
    _write(root / "b.md", _concept("B", ["b", "test"], "See [C](c.md).\n"))
    _write(root / "c.md", _concept("C", ["c", "test"], "C body.\n"))
    return root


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


def _write_ontology(root, shared=SHARED, inference=INFERENCES):
    _write(root / "shared.ttl", shared)
    _write(root / "inferences.ttl", inference)
    write_role_ontology(root)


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


def _concept_key(path):
    return "concept:" + path


def _intrinsic_key(path):
    return "intrinsic-context:" + path


def _link_key(source, target):
    return f"authored-link:{source} -> {target}"


def _chain_key(source, target):
    return f"reachable-chain:{source} -> {target}"


def _structural_key(parent, child):
    return f"structural-link:{parent} -> {child}"


def _evaluate(root, previous=None):
    catalog = build_catalog(root)
    return evaluate_ontology(root, catalog, previous)


def _append_prose(root):
    path = root / "a.md"
    path.write_text(
        path.read_text(encoding="utf-8") + "\nUnrelated prose.\n",
        encoding="utf-8",
    )


def _rewrite_equivalent_turtle(root):
    import rdflib

    for name in ("shared.ttl", "inferences.ttl"):
        path = root / name
        graph = rdflib.Graph()
        graph.parse(path.as_posix(), format="turtle")
        path.write_text(
            "# Semantically equivalent Turtle.\n" + graph.serialize(format="turtle"),
            encoding="utf-8",
        )
    write_role_ontology(root)


def _change_tags(root):
    path = root / "a.md"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "tags: [a, test]",
            "tags: [a, test, b]",
        ),
        encoding="utf-8",
    )


def _change_links(root):
    path = root / "c.md"
    path.write_text(
        path.read_text(encoding="utf-8") + "\nSee [A](a.md).\n",
        encoding="utf-8",
    )


def _change_ontology_term(root):
    _write_ontology(
        root,
        shared=SHARED.replace(
            'ex:A a owl:Class ; rdfs:label "a" .',
            'ex:A a owl:Class ; rdfs:label "alpha" .',
        ),
    )


def _change_reasoning(root):
    _write_ontology(
        root,
        inference=INFERENCES + "ex:related a owl:SymmetricProperty .\n",
    )


def _change_intrinsic_assertions(root):
    path = root / "a.md"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "tags: [a, test]",
            "tags: [a, test, individual]",
        ),
        encoding="utf-8",
    )


def _change_upstream_scope(root):
    path = root / "b.md"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "tags: [b, test]",
            "tags: [test]",
        ),
        encoding="utf-8",
    )


@pytest.mark.parametrize(
    "mutation",
    (
        _append_prose,
        _rewrite_equivalent_turtle,
        _change_tags,
        _change_links,
        _change_ontology_term,
        _change_reasoning,
        _change_intrinsic_assertions,
        _change_upstream_scope,
    ),
    ids=(
        "unrelated-prose",
        "semantic-equivalent-turtle",
        "tags",
        "links",
        "ontology-term",
        "ontology-reasoning",
        "intrinsic-assertions",
        "upstream-scope",
    ),
)
def test_selective_evaluation_equals_cold_evaluation(knowledge_root, mutation):
    initial = _evaluate(knowledge_root)
    mutation(knowledge_root)

    selective = _evaluate(knowledge_root, initial.snapshots)
    cold = _evaluate(knowledge_root)

    assert selective.snapshot == cold.snapshot
    assert selective.snapshots == cold.snapshots


def test_unrelated_prose_reuses_every_scope(knowledge_root):
    initial = _evaluate(knowledge_root)
    _append_prose(knowledge_root)

    evaluation = _evaluate(knowledge_root, initial.snapshots)

    assert evaluation.rebuilt == ()
    assert evaluation.reused == tuple(sorted(initial.snapshots))
    assert evaluation.snapshots == initial.snapshots


def test_semantic_equivalent_turtle_reuses_every_scope(knowledge_root):
    initial = _evaluate(knowledge_root)
    _rewrite_equivalent_turtle(knowledge_root)

    evaluation = _evaluate(knowledge_root, initial.snapshots)

    assert evaluation.rebuilt == ()
    assert evaluation.reused == tuple(sorted(initial.snapshots))
    assert evaluation.snapshots == initial.snapshots


def test_tag_change_rebuilds_exactly_touching_scopes(knowledge_root):
    initial = _evaluate(knowledge_root)
    initial_terms = {
        term.term for term in initial.snapshots[_concept_key("a.md")].terms
    }
    assert "https://example.org/B" not in initial_terms
    _change_tags(knowledge_root)

    evaluation = _evaluate(knowledge_root, initial.snapshots)

    assert set(evaluation.rebuilt) == {
        _concept_key("a.md"),
        _intrinsic_key("a.md"),
        _link_key("a.md", "b.md"),
        _chain_key("a.md", "c.md"),
    }
    assert set(evaluation.reused) == {
        _concept_key("b.md"),
        _intrinsic_key("b.md"),
        _concept_key("c.md"),
        _intrinsic_key("c.md"),
        _link_key("b.md", "c.md"),
    }
    terms = {
        term.term for term in evaluation.snapshots[_concept_key("a.md")].terms
    }
    assert "https://example.org/B" in terms
    chain_facts = {
        (fact.subject, fact.predicate, fact.object)
        for fact in evaluation.snapshots[_chain_key("a.md", "c.md")].facts
    }
    assert (
        "https://example.org/B",
        "https://example.org/chained",
        "https://example.org/C",
    ) in chain_facts


def test_link_change_rebuilds_only_new_and_reachable_scopes(knowledge_root):
    initial = _evaluate(knowledge_root)
    _change_links(knowledge_root)

    evaluation = _evaluate(knowledge_root, initial.snapshots)

    assert set(evaluation.rebuilt) == {
        _link_key("c.md", "a.md"),
        _chain_key("a.md", "c.md"),
        _chain_key("b.md", "a.md"),
        _chain_key("c.md", "b.md"),
    }
    assert _concept_key("c.md") in evaluation.reused
    assert _intrinsic_key("c.md") in evaluation.reused
    assert _link_key("a.md", "b.md") in evaluation.reused
    assert _link_key("b.md", "c.md") in evaluation.reused


def test_changed_label_keeps_independent_terms_reusable(knowledge_root):
    initial = _evaluate(knowledge_root)
    _change_ontology_term(knowledge_root)

    evaluation = _evaluate(knowledge_root, initial.snapshots)

    assert evaluation.snapshot == _evaluate(knowledge_root).snapshot
    assert _concept_key("a.md") in evaluation.rebuilt
    assert {_concept_key("b.md"), _concept_key("c.md")} <= set(evaluation.reused)


def test_reasoning_change_rebuilds_reasoned_scopes_only(knowledge_root):
    initial = _evaluate(knowledge_root)
    initial_facts = {
        (fact.subject, fact.predicate, fact.object)
        for fact in initial.snapshot.facts
    }
    reverse_fact = (
        "https://example.org/B",
        "https://example.org/related",
        "https://example.org/A",
    )
    assert reverse_fact not in initial_facts
    _change_reasoning(knowledge_root)

    evaluation = _evaluate(knowledge_root, initial.snapshots)
    fresh = _evaluate(knowledge_root)

    concept_keys = {key for key, record in initial.snapshots.items() if record.kind == "concept"}
    assert set(evaluation.reused) == concept_keys
    assert set(evaluation.rebuilt) == set(initial.snapshots) - concept_keys
    assert evaluation.snapshot == fresh.snapshot
    assert reverse_fact in {
        (fact.subject, fact.predicate, fact.object)
        for fact in evaluation.snapshot.facts
    }


def test_intrinsic_assertion_change_rebuilds_intrinsic_and_dependents(
    knowledge_root,
):
    initial = _evaluate(knowledge_root)
    _change_intrinsic_assertions(knowledge_root)

    evaluation = _evaluate(knowledge_root, initial.snapshots)

    assert set(evaluation.rebuilt) == {
        _concept_key("a.md"),
        _intrinsic_key("a.md"),
        _link_key("a.md", "b.md"),
        _chain_key("a.md", "c.md"),
    }
    facts = evaluation.snapshots[_intrinsic_key("a.md")].facts
    assert any(
        fact.subject.endswith("Individual") and fact.predicate.endswith("#type") and fact.object.endswith("A")
        for fact in facts
    )


def test_upstream_scope_change_rebuilds_dependents(knowledge_root):
    initial = _evaluate(knowledge_root)
    _change_upstream_scope(knowledge_root)

    evaluation = _evaluate(knowledge_root, initial.snapshots)

    assert set(evaluation.rebuilt) == {
        _concept_key("b.md"),
        _intrinsic_key("b.md"),
        _link_key("a.md", "b.md"),
        _link_key("b.md", "c.md"),
        _chain_key("a.md", "c.md"),
    }
    assert set(evaluation.reused) == {
        _concept_key("a.md"),
        _intrinsic_key("a.md"),
        _concept_key("c.md"),
        _intrinsic_key("c.md"),
    }


def test_structure_change_rebuilds_structural_scopes(knowledge_root):
    _add_topic(knowledge_root)
    initial = _evaluate(knowledge_root)
    _write(
        knowledge_root / "folder" / "other.md",
        _concept("Other", ["other", "test", "folder"], "Other body.\n"),
    )
    index = knowledge_root / "folder" / "index.md"
    index.write_text(
        index.read_text(encoding="utf-8") + "\n- [Other](other.md)\n",
        encoding="utf-8",
    )

    evaluation = _evaluate(knowledge_root, initial.snapshots)
    cold = _evaluate(knowledge_root)

    assert evaluation.snapshot == cold.snapshot
    assert evaluation.snapshots == cold.snapshots
    assert set(evaluation.rebuilt) == {
        _concept_key("folder/other.md"),
        _intrinsic_key("folder/other.md"),
        _structural_key("folder/index.md", "folder/other.md"),
    }
    assert _concept_key("folder/index.md") in evaluation.reused
    assert _intrinsic_key("folder/index.md") in evaluation.reused
    assert _chain_key("a.md", "c.md") in evaluation.reused


def test_complete_reuse_bypasses_live_context(knowledge_root, monkeypatch):
    initial = _evaluate(knowledge_root)

    def unexpected_context(*args, **kwargs):
        del args, kwargs
        raise AssertionError("a reused scope constructed a live context")

    monkeypatch.setattr(OntologyContextCache, "context", unexpected_context)

    evaluation = _evaluate(knowledge_root, initial.snapshots)

    assert evaluation.rebuilt == ()
    assert evaluation.snapshot == initial.snapshot


@pytest.fixture
def validated_root(tmp_path):
    root = tmp_path / "validated"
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
    _write_ontology(root)
    _write(
        root / "topic" / "ontology.ttl",
        PREFIXES + 'ex:Topic a owl:Class ; rdfs:label "topic" .\n',
    )
    _write(
        root / "topic" / "index.md",
        "---\n"
        "type: Concept\n"
        "topic_tag: topic\n"
        "title: Topic\n"
        "description: Test topic.\n"
        "tags: [topic, test]\n"
        "history:\n"
        "  created: 2026-01-01T00:00:00Z\n"
        "  updates: []\n"
        "---\n"
        "Topic body.\n\n---\n\n# Contents\n\n"
        "- [A](a.md)\n- [B](b.md)\n- [C](c.md)\n",
    )
    _write(
        root / "topic" / "a.md",
        _concept("A", ["a", "test", "topic"], "See [B](b.md).\n"),
    )
    _write(
        root / "topic" / "b.md",
        _concept("B", ["b", "test", "topic"], "See [C](c.md).\n"),
    )
    _write(
        root / "topic" / "c.md",
        _concept("C", ["c", "test", "topic"], "C body.\n"),
    )
    return root


def _change_validated_tag(root):
    path = root / "topic" / "a.md"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "tags: [a, test, topic]",
            "tags: [a, test, topic, b]",
        ),
        encoding="utf-8",
    )


def test_stale_previous_scope_is_not_published(validated_root):
    assert index_validation.validate_and_publish(validated_root).published
    stale = decode_index((validated_root / "index.json").read_bytes())
    stale_record = stale.ontology_snapshots[_concept_key("topic/a.md")]
    assert "https://example.org/B" not in {
        term.term for term in stale_record.terms
    }
    _change_validated_tag(validated_root)

    assert index_validation.validate_and_publish(validated_root).published
    published = decode_index((validated_root / "index.json").read_bytes())
    current = published.ontology_snapshots[_concept_key("topic/a.md")]

    assert current.dependencies != stale_record.dependencies
    assert current.terms != stale_record.terms
    assert "https://example.org/B" in {
        term.term for term in current.terms
    }
    catalog = build_catalog(validated_root, published)
    cold = evaluate_ontology(validated_root, catalog)
    warm = evaluate_ontology(validated_root, catalog, stale.ontology_snapshots)
    assert current == cold.snapshots[_concept_key("topic/a.md")]
    assert warm.snapshot == cold.snapshot
    assert warm.snapshots == cold.snapshots
    assert current == warm.snapshots[_concept_key("topic/a.md")]
    assert {
        _concept_key("topic/b.md"),
        _intrinsic_key("topic/b.md"),
        _link_key("topic/b.md", "topic/c.md"),
        _structural_key("topic/index.md", "topic/b.md"),
    } <= set(warm.reused)


def test_independent_link_keeps_existing_pair_reusable(knowledge_root):
    initial = _evaluate(knowledge_root)
    pair = _link_key("a.md", "b.md")
    assert pair in initial.snapshots
    with (knowledge_root / "a.md").open("a", encoding="utf-8") as stream:
        stream.write("\n[C](c.md)\n")

    changed = _evaluate(knowledge_root, initial.snapshots)
    fresh = _evaluate(knowledge_root)

    assert changed.snapshot == fresh.snapshot
    assert _link_key("a.md", "c.md") in changed.rebuilt
    assert pair in changed.reused


def test_chain_reused_until_branch_reaches_target(knowledge_root):
    root = knowledge_root
    _write_ontology(root, SHARED + 'ex:D a owl:Class ; rdfs:label "d" .\n',
                    INFERENCES + "ex:D rdfs:subClassOf ex:test .\n")
    _write(root / "d.md", _concept("D", ["d", "test"]))
    first = evaluate_ontology(root, build_catalog(root))
    key = _chain_key("a.md", "c.md")
    assert any(f.predicate.endswith("/chained") and f.subject.endswith("/A")
               and f.object.endswith("/C") for f in first.snapshots[key].facts)

    _write(root / "b.md", _concept("B", ["b", "test"], "[C](c.md) [D](d.md)"))
    branch = evaluate_ontology(root, build_catalog(root), first.snapshots)

    assert key in branch.reused
    assert branch.snapshot == evaluate_ontology(root, build_catalog(root)).snapshot

    _write(root / "d.md", _concept("D", ["d", "test"], "[C](c.md)"))
    joined = evaluate_ontology(root, build_catalog(root), branch.snapshots)

    assert key in joined.rebuilt
    assert joined.snapshot == evaluate_ontology(root, build_catalog(root)).snapshot
