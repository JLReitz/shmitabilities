"""Fact-driven semantic graph behavior at the document boundary."""

import sys
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from knowledge_cli.catalog import build_catalog
from knowledge_cli.connections import collect_connections
from knowledge_cli.document import load_document
from knowledge_cli.ontology import OntologyContextCache
from knowledge_cli.ontology_index import evaluate_ontology
from knowledge_cli.semantic_graph import build_semantic_graph
from ontology_fixture import write_role_ontology

EX = "https://example.org/"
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
ex:alpha a owl:Class ; rdfs:label "alpha" .
ex:beta a owl:Class ; rdfs:label "beta" .
ex:gamma a owl:Class ; rdfs:label "gamma" .
ex:observes a owl:ObjectProperty ;
    rdfs:domain ex:alpha ; rdfs:range ex:beta .
ex:follows a owl:ObjectProperty ;
    rdfs:domain ex:beta ; rdfs:range ex:gamma .
ex:viewedBy a owl:ObjectProperty ;
    rdfs:domain ex:beta ; rdfs:range ex:alpha .
ex:linkedThrough a owl:ObjectProperty ;
    rdfs:domain ex:alpha ; rdfs:range ex:gamma .
ex:linksTo a owl:ObjectProperty .
ex:AlphaNode a owl:NamedIndividual ; rdfs:label "alpha-node" .
ex:BetaNode a owl:NamedIndividual ; rdfs:label "beta-node" .
ex:AlphaNode ex:linksTo ex:BetaNode .
"""
)

INFERENCES = (
    PREFIXES
    + """\
ex:observes owl:inverseOf ex:viewedBy .
ex:linkedThrough owl:propertyChainAxiom (ex:observes ex:follows) .
"""
)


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


def _write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _write_ontology(root, shared=SHARED, inference=INFERENCES):
    _write(root / "index.md", "---\nknowledge_format_version: '1.0'\n---\n")
    _write(root / "shared.ttl", shared)
    _write(root / "inferences.ttl", inference)
    write_role_ontology(root)


@pytest.fixture
def knowledge_root(tmp_path):
    root = tmp_path / "knowledge"
    _write_ontology(root)
    _write(
        root / "alpha.md",
        _concept(["alpha", "test"], "See [beta](beta.md).\n"),
    )
    _write(
        root / "beta.md",
        _concept(["beta", "test"], "See [gamma](gamma.md).\n"),
    )
    _write(root / "gamma.md", _concept(["gamma", "test"], "See [ref](ref.md).\n"))
    _write(root / "alpha-node.md", _concept(["alpha-node", "test"]))
    _write(root / "beta-node.md", _concept(["beta-node", "test"]))
    _write(root / "loner.md", _concept(["beta", "test"]))
    _write(
        root / "ref.md",
        "---\n"
        "type: Reference\n"
        "title: Reference\n"
        "description: Test Reference.\n"
        "tags: [test, source]\n"
        "resource: https://example.org/source\n"
        "resource_type: Webpage\n"
        "timestamp: 2026-01-01T00:00:00Z\n"
        "---\n",
    )
    return root


def _graph(root):
    catalog = build_catalog(root)
    with OntologyContextCache(root) as contexts:
        evaluation = evaluate_ontology(
            root,
            catalog,
            None,
            contexts=contexts,
        )
    return (
        catalog,
        evaluation,
        build_semantic_graph(
            root,
            catalog,
            evaluation.snapshots,
        ),
    )


def _path(root, name):
    return (root / name).resolve()


def _edges(graph):
    return {
        (
            edge.source,
            edge.target,
            edge.predicate,
            edge.origin,
            edge.basis,
        )
        for edge in graph.edges
    }


def test_authored_inverse_and_chain_relationships(knowledge_root):
    _, _, graph = _graph(knowledge_root)
    alpha = _path(knowledge_root, "alpha.md")
    beta = _path(knowledge_root, "beta.md")
    gamma = _path(knowledge_root, "gamma.md")

    edges = _edges(graph)

    assert (alpha, beta, "links", "authored", "Markdown link") in edges
    assert (
        alpha,
        beta,
        EX + "observes",
        "authored",
        "ontology assertion",
    ) in edges
    assert (beta, alpha, EX + "viewedBy", "derived", "OWL 2 RL") in edges
    assert (
        alpha,
        gamma,
        EX + "linkedThrough",
        "derived",
        "OWL 2 RL",
    ) in edges


def test_explicit_named_individual_fact_connects_documents(knowledge_root):
    _, _, graph = _graph(knowledge_root)
    alpha_node = _path(knowledge_root, "alpha-node.md")
    beta_node = _path(knowledge_root, "beta-node.md")
    alpha = _path(knowledge_root, "alpha.md")
    beta = _path(knowledge_root, "beta.md")

    edges = _edges(graph)

    assert (
        alpha_node,
        beta_node,
        EX + "linksTo",
        "authored",
        "ontology assertion",
    ) in edges
    assert (alpha, beta, EX + "linksTo", "authored", "ontology assertion") not in edges


def test_structural_contents_link_creates_no_edge(tmp_path):
    root = tmp_path / "structural"
    _write_ontology(root)
    _write(root / "outside.md", _concept(["gamma", "test"]))
    _write(
        root / "folder" / "ontology.ttl",
        PREFIXES + 'ex:folder a owl:Class ; rdfs:label "folder" .\n',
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
        "See [outside](../outside.md).\n\n---\n\n"
        "# Contents\n\n- [Child](child.md)\n",
    )
    _write(root / "folder" / "child.md", _concept(["folder", "test"]))
    catalog, evaluation, graph = _graph(root)
    index = _path(root, "folder/index.md")

    assert any(record.kind == "structural-link" for record in evaluation.snapshots.values())
    targets = {edge.target for edge in graph.edges_from(index)}
    assert targets == {_path(root, "outside.md")}

    traversal = collect_connections(
        root,
        load_document(root / "folder/index.md"),
        semantic_graph=graph,
    )
    assert _path(root, "folder/child.md") not in {connection.target for connection in traversal.connections}
    assert catalog.documents["folder/index.md"].structural_targets


def test_duplicate_links_and_assertions_are_eliminated(knowledge_root):
    alpha = knowledge_root / "alpha.md"
    alpha.write_text(
        _concept(
            ["alpha", "test"],
            "See [beta](beta.md) and [beta again](beta.md).\n",
        ),
        encoding="utf-8",
    )
    _, _, graph = _graph(knowledge_root)
    alpha_path = _path(knowledge_root, "alpha.md")
    beta_path = _path(knowledge_root, "beta.md")

    link_edges = [
        edge
        for edge in graph.edges
        if edge.source == alpha_path and edge.target == beta_path and edge.predicate == "links"
    ]
    ontology_edges = [
        edge
        for edge in graph.edges
        if edge.source == alpha_path and edge.target == beta_path and edge.predicate == EX + "observes"
    ]
    assert len(link_edges) == 1
    assert len(ontology_edges) == 1
    assert len(graph.edges) == len(set(graph.edges))


def test_edge_and_traversal_order_is_deterministic(knowledge_root):
    catalog, evaluation, graph = _graph(knowledge_root)
    reversed_snapshots = dict(reversed(tuple(evaluation.snapshots.items())))
    rebuilt = build_semantic_graph(
        knowledge_root,
        catalog,
        reversed_snapshots,
    )
    document = load_document(knowledge_root / "alpha.md")

    first = collect_connections(
        knowledge_root,
        document,
        semantic_graph=graph,
    )
    second = collect_connections(
        knowledge_root,
        document,
        semantic_graph=rebuilt,
    )

    assert rebuilt.edges == graph.edges
    assert second.connections == first.connections
    assert first.connections[0].depth == 1
    assert first.reference_links[_path(knowledge_root, "gamma.md")] == (_path(knowledge_root, "ref.md"),)
    assert max(connection.depth for connection in first.connections) == 2


def test_graph_construction_discovers_no_concept_pairs(knowledge_root):
    catalog, evaluation, graph = _graph(knowledge_root)
    loner = _path(knowledge_root, "loner.md")
    assert all(edge.source != loner and edge.target != loner for edge in graph.edges)

    def unexpected_discovery(*args, **kwargs):
        del args, kwargs
        raise AssertionError("semantic graph used Concept-pair discovery")

    with patch(
        "knowledge_cli.ontology._build_snapshot_scoped",
        side_effect=unexpected_discovery,
    ):
        rebuilt = build_semantic_graph(
            knowledge_root,
            catalog,
            evaluation.snapshots,
        )
        traversal = collect_connections(
            knowledge_root,
            load_document(knowledge_root / "alpha.md"),
            semantic_graph=rebuilt,
        )

    assert rebuilt.edges == graph.edges
    assert traversal.concepts
