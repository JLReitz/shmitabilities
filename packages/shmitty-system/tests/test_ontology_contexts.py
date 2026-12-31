"""Effective ontology contexts and staged OWL RL closure equivalence."""

import os
import sys
from pathlib import Path
from shutil import copyfile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from knowledge_cli import ontology_helper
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


def test_context_cache_disposes_requirement_and_qualification_sessions_once(
    closure_case,
    monkeypatch,
):
    if not os.environ.get("SHMIT_OWL_JAR"):
        pytest.skip("packaged HermiT JAR is not configured")
    root = closure_case(
        "ex:A a owl:Class . ex:B a owl:Class .\n"
        "ex:p a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which p target?' ; rdfs:domain ex:A ; rdfs:range ex:B .\n",
        requirement=(
            "ex:A rdfs:subClassOf [ a owl:Restriction ; owl:onProperty ex:p ; "
            "owl:someValuesFrom ex:B ] .\n"
        ),
    )
    constructed = []
    disposed = []
    original_init = ontology_helper.EntailmentSession.__init__
    original_close = ontology_helper.EntailmentSession.close

    def counted_init(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        constructed.append(self)

    def counted_close(self):
        disposed.append(id(self))
        original_close(self)

    monkeypatch.setattr(ontology_helper.EntailmentSession, "__init__", counted_init)
    monkeypatch.setattr(ontology_helper.EntailmentSession, "close", counted_close)
    with OntologyContextCache(root) as cache:
        context = cache.local_context(root / "one.md")
        context.qualification_session()

    assert constructed
    assert sorted(disposed) == sorted(id(session) for session in constructed)


def test_qualification_reuses_requirement_session_for_equivalent_views(
    closure_case,
):
    if not os.environ.get("SHMIT_OWL_JAR"):
        pytest.skip("packaged HermiT JAR is not configured")
    root = closure_case("ex:A a owl:Class .\n")
    with OntologyContextCache(root) as cache:
        context = cache.local_context(root / "one.md")
        assert context.qualification_session() is context.session
    assert cache.closed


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
