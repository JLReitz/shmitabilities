"""Effective ontology contexts and staged OWL RL closure equivalence."""

import os
import sys
from pathlib import Path
from shutil import copyfile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from knowledge_cli import ontology_helper
from knowledge_cli.errors import KnowledgeError
from knowledge_cli.ontology import (
    EffectiveOntologyContext,
    OntologyContextCache,
)
from ontology_fixture import write_role_ontology

PREFIXES = """\
@prefix ex: <https://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
"""


@pytest.fixture
def closure_case(tmp_path):
    def build(shared, inference="", requirement=""):
        root = tmp_path / "knowledge"
        root.mkdir(exist_ok=True)
        (root / "shared.ttl").write_text(PREFIXES + shared, encoding="utf-8")
        (root / "inferences.ttl").write_text(PREFIXES + inference, encoding="utf-8")
        (root / "requirements.ttl").write_text(PREFIXES + requirement, encoding="utf-8")
        write_role_ontology(root)
        return root

    return build


def _context(root):
    cache = OntologyContextCache(root)
    paths = cache.local_paths(root / "concept.md")
    shared, el_graph, rl_graph = cache.views(paths)
    return cache, EffectiveOntologyContext(
        root,
        paths,
        shared,
        el_graph,
        rl_graph,
        cache.term_index(paths),
        None,
    )


def _triple(rdf, subject, predicate, object_):
    return (rdf.URIRef(subject), rdf.URIRef(predicate), rdf.URIRef(object_))


def _cold_closure(context, intrinsic, authored):
    import owlrl
    import rdflib as rdf

    graph = rdf.Graph()
    graph += context.rl_graph
    for triple in tuple(intrinsic) + tuple(authored):
        graph.add(triple)
    while True:
        before = len(graph)
        owlrl.DeductiveClosure(owlrl.OWLRL_Semantics).expand(graph)
        if len(graph) == before:
            return set(graph)


CASES = (
    pytest.param(
        "ex:A a owl:Class . ex:B a owl:Class .\nex:i a owl:NamedIndividual .\n",
        "ex:A rdfs:subClassOf ex:B .\n",
        (("https://example.org/i", "http://www.w3.org/1999/02/22-rdf-syntax-ns#type", "https://example.org/A"),),
        (),
        ("https://example.org/i", "http://www.w3.org/1999/02/22-rdf-syntax-ns#type", "https://example.org/B"),
        id="membership",
    ),
    pytest.param(
        "ex:p a owl:ObjectProperty . ex:q a owl:ObjectProperty .\n"
        "ex:i a owl:NamedIndividual . ex:j a owl:NamedIndividual .\n",
        "ex:p rdfs:subPropertyOf ex:q .\n",
        (),
        (("https://example.org/i", "https://example.org/p", "https://example.org/j"),),
        ("https://example.org/i", "https://example.org/q", "https://example.org/j"),
        id="subproperties",
    ),
    pytest.param(
        "ex:p a owl:ObjectProperty . ex:q a owl:ObjectProperty .\n"
        "ex:i a owl:NamedIndividual . ex:j a owl:NamedIndividual .\n",
        "ex:p owl:inverseOf ex:q .\n",
        (),
        (("https://example.org/i", "https://example.org/p", "https://example.org/j"),),
        ("https://example.org/j", "https://example.org/q", "https://example.org/i"),
        id="inverse-properties",
    ),
    pytest.param(
        "ex:A a owl:Class . ex:B a owl:Class .\nex:i a owl:NamedIndividual .\n",
        "ex:A owl:equivalentClass ex:B .\n",
        (("https://example.org/i", "http://www.w3.org/1999/02/22-rdf-syntax-ns#type", "https://example.org/A"),),
        (),
        ("https://example.org/i", "http://www.w3.org/1999/02/22-rdf-syntax-ns#type", "https://example.org/B"),
        id="equivalent-classes",
    ),
    pytest.param(
        "ex:A a owl:Class . ex:B a owl:Class . ex:C a owl:Class .\nex:i a owl:NamedIndividual .\n",
        "ex:A owl:equivalentClass [ owl:intersectionOf (ex:B ex:C) ] .\n",
        (
            ("https://example.org/i", "http://www.w3.org/1999/02/22-rdf-syntax-ns#type", "https://example.org/B"),
            ("https://example.org/i", "http://www.w3.org/1999/02/22-rdf-syntax-ns#type", "https://example.org/C"),
        ),
        (),
        ("https://example.org/i", "http://www.w3.org/1999/02/22-rdf-syntax-ns#type", "https://example.org/A"),
        id="intersections",
    ),
    pytest.param(
        "ex:p a owl:ObjectProperty . ex:q a owl:ObjectProperty .\n"
        "ex:r a owl:ObjectProperty .\n"
        "ex:i a owl:NamedIndividual . ex:j a owl:NamedIndividual .\n"
        "ex:k a owl:NamedIndividual .\n",
        "ex:r owl:propertyChainAxiom (ex:p ex:q) .\n",
        (),
        (
            ("https://example.org/i", "https://example.org/p", "https://example.org/j"),
            ("https://example.org/j", "https://example.org/q", "https://example.org/k"),
        ),
        ("https://example.org/i", "https://example.org/r", "https://example.org/k"),
        id="property-chains",
    ),
    pytest.param(
        "ex:A a owl:Class . ex:B a owl:Class .\nex:i a owl:NamedIndividual .\n",
        "ex:A rdfs:subClassOf ex:B .\n",
        (("https://example.org/i", "http://www.w3.org/1999/02/22-rdf-syntax-ns#type", "https://example.org/A"),),
        (),
        ("https://example.org/i", "http://www.w3.org/1999/02/22-rdf-syntax-ns#type", "https://example.org/B"),
        id="structural-links",
    ),
)


@pytest.mark.parametrize(
    "shared,inference,intrinsic,authored,expected",
    CASES,
)
def test_staged_closure_matches_cold_closure(
    closure_case,
    shared,
    inference,
    intrinsic,
    authored,
    expected,
):
    import rdflib as rdf

    root = closure_case(shared, inference)
    _, context = _context(root)
    intrinsic_triples = tuple(_triple(rdf, *item) for item in intrinsic)
    authored_triples = tuple(_triple(rdf, *item) for item in authored)

    staged = context.closure(intrinsic_triples, authored_triples)
    cold = _cold_closure(context, intrinsic_triples, authored_triples)

    assert set(staged.graph) == cold
    assert _triple(rdf, *expected) in set(staged.graph)


def test_staged_closure_matches_cold_closure_for_sosa(tmp_path):
    import rdflib as rdf

    root = tmp_path / "sosa"
    root.mkdir()
    copyfile(
        Path(__file__).parent / "fixtures" / "sosa" / "ontology.ttl",
        root / "ontology.ttl",
    )
    cache, context = _context(root)
    try:
        sensor = _triple(
            rdf,
            "https://example.org/sensor",
            "http://www.w3.org/1999/02/22-rdf-syntax-ns#type",
            "http://www.w3.org/ns/sosa/Sensor",
        )
        authored = (
            _triple(
                rdf,
                "https://example.org/sensor",
                "http://www.w3.org/ns/sosa/madeObservation",
                "https://example.org/observation",
            ),
        )

        staged = context.closure((sensor,), authored)
        cold = _cold_closure(context, (sensor,), authored)

        assert set(staged.graph) == cold
        assert _triple(
            rdf,
            "https://example.org/observation",
            "http://www.w3.org/ns/sosa/madeBySensor",
            "https://example.org/sensor",
        ) in set(staged.graph)
    finally:
        cache.close()


def test_local_chain_resolves_endpoint_tags_without_siblings(
    closure_case,
    tmp_path,
):
    if not os.environ.get("SHMIT_OWL_JAR"):
        pytest.skip("packaged HermiT JAR is not configured")
    root = closure_case("ex:Left a owl:Class .\n")
    right = root / "right"
    right.mkdir()
    (right / "ontology.ttl").write_text(
        PREFIXES + "ex:Right a owl:Class .\n",
        encoding="utf-8",
    )
    (root / "left.md").write_text(
        "---\ntype: Concept\ntags: [Left, Right]\n---\n[right](right/index.md)\n",
        encoding="utf-8",
    )
    (right / "index.md").write_text(
        "---\ntype: Concept\ntags: [Right]\ntopic_tag: Right\n---\nRight topic.\n",
        encoding="utf-8",
    )
    from knowledge_cli.ontology import _build_snapshot_scoped

    with OntologyContextCache(root) as cache:
        snapshot = _build_snapshot_scoped(
            root,
            (root / "left.md", right / "index.md"),
            document_cache=None,
            contexts=cache,
        )

    left_terms = {item.tag for item in snapshot.terms if item.concept == (root / "left.md").resolve()}
    assert left_terms == {"Left"}


def test_context_cache_prepares_one_module_set_once(
    closure_case,
    monkeypatch,
):
    root = closure_case("ex:A a owl:Class .\n")
    (root / "one.md").write_text("Concept.\n", encoding="utf-8")
    from knowledge_cli import ontology_modules

    calls = []
    original = ontology_modules.load_module_views

    def counted(root_path, paths):
        calls.append(tuple(paths))
        return original(root_path, paths)

    monkeypatch.setattr(ontology_modules, "load_module_views", counted)
    with OntologyContextCache(root) as cache:
        cache.local_context(root / "one.md")
        cache.local_context(root / "two.md")

    assert calls == [cache.local_paths(root / "one.md")]


def test_context_cache_disposes_each_session_once(
    closure_case,
    monkeypatch,
):
    if not os.environ.get("SHMIT_OWL_JAR"):
        pytest.skip("packaged HermiT JAR is not configured")
    root = closure_case("ex:A a owl:Class .\n")
    disposed = []
    original = ontology_helper.EntailmentSession.close

    def counted(self):
        disposed.append(id(self))
        original(self)

    monkeypatch.setattr(ontology_helper.EntailmentSession, "close", counted)
    with OntologyContextCache(root) as cache:
        first = cache.local_context(root / "one.md")
        second = cache.local_context(root / "two.md")
        assert first is second

    assert disposed == [id(first.session)]


def test_context_cache_caches_preparation_error(
    closure_case,
):
    if not os.environ.get("SHMIT_OWL_JAR"):
        pytest.skip("packaged HermiT JAR is not configured")
    root = closure_case("ex:A a owl:Class .\n")
    broken = root / "broken"
    broken.mkdir()
    (broken / "ontology.ttl").write_text(
        PREFIXES + "ex:B rdfs:subClassOf ex:C .\n",
        encoding="utf-8",
    )
    with OntologyContextCache(root) as cache:
        valid = cache.local_context(root / "one.md")
        messages = []
        for _ in range(2):
            with pytest.raises(KnowledgeError) as raised:
                cache.local_context(broken / "two.md")
            messages.append(str(raised.value))
        assert messages[0] == messages[1]
        assert "unannotated logical" in messages[0]

    assert valid.session._closed


def test_context_cache_disposes_session_on_interruption(
    closure_case,
    monkeypatch,
):
    if not os.environ.get("SHMIT_OWL_JAR"):
        pytest.skip("packaged HermiT JAR is not configured")
    root = closure_case("ex:A a owl:Class .\n")
    disposed = []
    original = ontology_helper.EntailmentSession.close

    def counted(self):
        disposed.append(id(self))
        original(self)

    monkeypatch.setattr(ontology_helper.EntailmentSession, "close", counted)
    cache = OntologyContextCache(root)
    context = cache.local_context(root / "one.md")

    with pytest.raises(KeyboardInterrupt):
        with cache:
            raise KeyboardInterrupt

    assert cache.closed
    assert disposed == [id(context.session)]
