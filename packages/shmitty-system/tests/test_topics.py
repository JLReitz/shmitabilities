"""Topic hierarchy, named subjects and portable annotation vocabulary."""

from types import SimpleNamespace

import pytest
from rdflib import RDF, RDFS, Namespace

from knowledge_cli.catalog import build_catalog
from knowledge_cli.document import load_document
from knowledge_cli.errors import KnowledgeError
from knowledge_cli.ontology import build_snapshot
from knowledge_cli.operations import _connection_counts
from knowledge_cli.index_validation import validate_and_publish
from knowledge_cli.ontology_index import evaluate_ontology
from knowledge_cli.ontology_modules import load_views, validate_topics
from knowledge_cli.semantic_graph import build_semantic_graph
from knowledge_cli.validation import tag_findings
from ontology_fixture import PREFIXES, prepare

EX = Namespace("https://example.org/")


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def document(root, path, term, body="Body.", topic=None):
    tags = list(path.relative_to(root).parent.parts) + [term]
    selector = f"topic_tag: {topic}\n" if topic else ""
    if topic:
        body += "\n\n---\n\n# Contents\n"
    write(path, f"---\ntype: Concept\n{selector}tags: [{', '.join(tags)}]\n---\n{body}\n")


def topic(root, path, kind):
    document(root, path / "index.md", "Description", topic=path.name)
    write(path / "ontology.ttl", PREFIXES + f"ex:{path.name} a owl:{kind} .\n")


@pytest.fixture
def tree(tmp_path):
    write(tmp_path / "index.md", "---\nknowledge_format_version: '1.0'\n---\n")
    prepare(tmp_path, """
ex:Description a owl:Class . ex:Health a owl:Class . ex:Growth a owl:Class .
ex:Tree a owl:Class . ex:Device a owl:Class .
ex:measuredBy a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which measuredBy target?' ; rdfs:domain ex:Tree ; rdfs:range ex:Device .
""")
    topic(tmp_path, tmp_path / "Tree", "Class")
    topic(tmp_path, tmp_path / "Tree/Aster", "Class")
    return tmp_path


@pytest.fixture
def specimen(tree):
    folder = tree / "Tree/Aster/Specimen17"
    topic(tree, folder, "NamedIndividual")
    document(tree, folder / "health.md", "Health")
    document(tree, folder / "growth.md", "Growth")
    return folder


def test_unannotated_logical_axiom_enters_both_views(tmp_path):
    write(tmp_path / "ontology.ttl", PREFIXES + "ex:A rdfs:subClassOf ex:B .")

    views = load_views(tmp_path, [tmp_path / "item.md"])

    assert all((EX.A, RDFS.subClassOf, EX.B) in graph for graph in views)


def test_generated_class_relationship_is_shared(tree):
    index = tree / "Tree/Aster/index.md"

    validate_topics(tree)
    views = load_views(tree, [index])

    assert all((EX.Aster, RDFS.subClassOf, EX.Tree) in graph for graph in views)


def test_specimen_inherits_type_without_aspect_types(tree, specimen):
    validate_topics(tree)

    snapshot = build_snapshot(tree)
    views = load_views(tree, [specimen / "health.md"])

    assert all((EX.Specimen17, RDF.type, EX.Aster) in graph for graph in views)
    assert not any(
        fact.subject == str(EX.Specimen17) and fact.predicate == str(RDF.type)
        and fact.object in {str(EX.Health), str(EX.Growth)}
        for fact in snapshot.facts
    )
    for path in specimen.glob("*.md"):
        assert not tag_findings(tree, load_document(path), snapshot)


@pytest.mark.parametrize("kind", ["Class", "NamedIndividual"])
def test_specimen_terminates_topic_hierarchy(tree, specimen, kind):
    validate_topics(tree)
    topic(tree, specimen / "Child", kind)

    with pytest.raises(KnowledgeError):
        validate_topics(tree)


def test_individual_requirement_follows_evidence_between_files(tree, specimen):
    module = tree / "Tree/Aster"
    prepare(module, "ex:Aster a owl:Class .", """
ex:Aster rdfs:subClassOf [ a owl:Restriction ; owl:onProperty ex:measuredBy ;
    owl:someValuesFrom ex:Device ] .
""")
    document(tree, tree / "device.md", "Device")
    index = specimen / "index.md"
    health = specimen / "health.md"
    growth = specimen / "growth.md"
    class_index = module / "index.md"
    device = tree / "device.md"
    individual = {path.resolve() for path in (index, health, growth)}
    history = None
    for location in ("health.md", "growth.md", None):
        for name, term in [("health.md", "Health"), ("growth.md", "Growth")]:
            document(tree, specimen / name, term, "[D](/device.md)" if name == location else "Body.")

        result = evaluate_ontology(tree, build_catalog(tree), history)
        snapshot = result.snapshot

        assert snapshot == build_snapshot(tree)
        published = SimpleNamespace(ontology_snapshots=result.snapshots)
        assert _connection_counts(published, index.relative_to(tree).as_posix()) == snapshot.connection_counts(index)
        obligations = [req for req in snapshot.requirements
                       if req.concept.resolve() in individual]
        assert len(obligations) == 1
        obligation = obligations[0]
        assert obligation.concept.resolve() == index.resolve()
        assert obligation.property == str(EX.measuredBy)
        if location:
            assert tuple(path.resolve() for path in obligation.links) == (device.resolve(),)
            assert snapshot.connection_counts(index)[:2] == (1, 0)
        else:
            assert not obligation.links
            assert snapshot.connection_counts(index)[:2] == (0, 1)
        assert snapshot.connection_counts(health)[:2] == (0, 0)
        assert snapshot.connection_counts(growth)[:2] == (0, 0)

        class_obligations = [req for req in snapshot.requirements
                             if req.concept.resolve() == class_index.resolve()]
        assert len(class_obligations) == 1
        assert not class_obligations[0].links
        assert snapshot.connection_counts(class_index)[:2] == (0, 1)

        facts = [fact for fact in snapshot.facts if fact.subject == str(EX.Specimen17)
                 and fact.predicate == str(EX.measuredBy) and fact.link]
        if location:
            assert len(facts) == 1
            assert location in facts[0].link and "/device.md" in facts[0].link
        else:
            assert not facts
        history = result.snapshots


def test_intrinsic_relationship_resolves_to_indexes(tree, specimen):
    other = specimen.parent / "Specimen42"
    topic(tree, other, "NamedIndividual")
    prepare(specimen.parent, """
ex:Aster a owl:Class . ex:near a owl:ObjectProperty .
ex:Specimen17 a owl:NamedIndividual . ex:Specimen42 a owl:NamedIndividual .
ex:Specimen17 ex:near ex:Specimen42 .
""")
    catalog = build_catalog(tree)
    evaluation = evaluate_ontology(tree, catalog)

    graph = build_semantic_graph(tree, catalog, evaluation.snapshots)

    edges = [(e.source, e.target) for e in graph.edges if e.predicate == str(EX.near)]
    assert edges == [(specimen / "index.md", other / "index.md")]


@pytest.mark.parametrize("policy", ["required", "warn", None])
@pytest.mark.parametrize("invalid", ['ex:Thing a owl:Class ; sk:plainTag "Tag" .',
                                     'ex:Vocabulary a owl:Ontology ; sk:plainTag ex:Thing .'])
def test_annotation_misuse_is_independent_of_tag_policy(tmp_path, policy, invalid):
    setting = f"ontology:\n  term_tags: {policy}\n" if policy else ""
    write(tmp_path / "index.md", f"---\nknowledge_format_version: '1.0'\n{setting}---\n")
    write(tmp_path / "ontology.ttl", PREFIXES + "sk:plainTag a owl:AnnotationProperty .\n" + invalid)

    with pytest.raises(KnowledgeError):
        load_views(tmp_path, [tmp_path / "item.md"])
    result = validate_and_publish(tmp_path)

    assert not result.valid
    assert not result.published


def test_reference_tag_does_not_compete_with_subject_concept(tmp_path):
    write(tmp_path / "index.md", "---\nknowledge_format_version: '1.0'\n---\n")
    write(tmp_path / "ontology.ttl", PREFIXES + "ex:Specimen17 a owl:NamedIndividual .")
    path = tmp_path / "subject.md"
    document(tmp_path, path, "Specimen17")
    reference = tmp_path / "sources/site/specimen.md"
    write(reference, "---\ntype: Reference\ntags: [sources, site, Specimen17]\n---\nText")

    assert not tag_findings(tmp_path, load_document(path))
    assert not tag_findings(tmp_path, load_document(reference))

    document(tmp_path, tmp_path / "competitor.md", "Specimen17")
    assert any(f.severity == "error" for f in tag_findings(tmp_path, load_document(path)))


def test_selector_change_alone_replaces_generated_relationship(tree):
    parent = tree / "Tree"
    topic(tree, tree / "Independent", "Class")
    prepare(tree, """
ex:Description a owl:Class . ex:Health a owl:Class . ex:Growth a owl:Class .
ex:Tree a owl:Class . ex:Device a owl:Class .
ex:measuredBy a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which measuredBy target?' ; rdfs:domain ex:Tree ; rdfs:range ex:Device .
ex:Plant a owl:Class .
ex:planted a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which planted target?' ; rdfs:domain ex:Plant ; rdfs:range ex:Device .
""")
    index = parent / "index.md"
    index.write_text(index.read_text().replace("[Tree, Description]", "[Tree, Plant, Description]"))
    with (parent / "ontology.ttl").open("a") as module:
        module.write("ex:Plant a owl:Class .\n")
    document(tree, tree / "device.md", "Device")
    write(parent / "Aster/sample.md",
          "---\ntype: Concept\ntags: [Tree, Aster]\n---\n[Device](/device.md)\n")
    child = parent / "Aster/index.md"
    first = evaluate_ontology(tree, build_catalog(tree))
    assert (EX.Aster, RDFS.subClassOf, EX.Tree) in load_views(tree, [child])[0]
    assert not any(fact.subject == str(EX.Aster) and fact.predicate == str(EX.planted)
                   and fact.object == str(EX.Device) for fact in first.snapshot.facts)
    index.write_text(index.read_text().replace("topic_tag: Tree", "topic_tag: Plant"))

    changed = evaluate_ontology(tree, build_catalog(tree), first.snapshots)
    fresh = evaluate_ontology(tree, build_catalog(tree))
    shared = load_views(tree, [child])[0]

    assert (EX.Aster, RDFS.subClassOf, EX.Plant) in shared
    assert (EX.Aster, RDFS.subClassOf, EX.Tree) not in shared
    planted = [fact for fact in changed.snapshot.facts if fact.subject == str(EX.Aster)
               and fact.predicate == str(EX.planted)
               and fact.object == str(EX.Device) and fact.link]
    assert len(planted) == 1
    assert "sample.md" in planted[0].link and "/device.md" in planted[0].link
    assert changed.snapshot == fresh.snapshot
    independent = {key for key, record in first.snapshots.items()
                   if record.endpoints == ("Independent/index.md",)}
    assert independent and independent <= set(changed.reused)


def test_chain_survives_splitting_one_individual_across_documents(tree, specimen):
    prepare(tree, """
ex:Description a owl:Class . ex:Health a owl:Class . ex:Growth a owl:Class .
ex:Tree a owl:Class . ex:Device a owl:Class . ex:Observer a owl:Class .
ex:observes a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which observes target?' ; rdfs:domain ex:Observer ; rdfs:range ex:Tree .
ex:measuredBy a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which measuredBy target?' ; rdfs:domain ex:Tree ; rdfs:range ex:Device .
ex:uses a owl:ObjectProperty .
""", inference="ex:uses owl:propertyChainAxiom (ex:observes ex:measuredBy) .")
    document(tree, tree / "observer.md", "Observer", "[Tree](/Tree/Aster/Specimen17/health.md)")
    document(tree, tree / "device.md", "Device")
    link = "[Device](/device.md)"
    document(tree, specimen / "health.md", "Health", link)
    before = evaluate_ontology(tree, build_catalog(tree))
    expected = (str(EX.Observer), str(EX.uses), str(EX.Device))
    assert expected in {(f.subject, f.predicate, f.object) for f in before.snapshot.facts if f.derived}

    document(tree, specimen / "health.md", "Health")
    document(tree, specimen / "growth.md", "Growth", link)
    after = evaluate_ontology(tree, build_catalog(tree), before.snapshots)

    assert after.snapshot == build_snapshot(tree)
    assert expected in {(f.subject, f.predicate, f.object) for f in after.snapshot.facts if f.derived}


def test_incoming_link_loses_qualification_when_index_type_removed(tree, specimen):
    prepare(tree, (tree / "shared.ttl").read_text() + """
ex:Special a owl:Class .
ex:tracks a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which tracks target?' ; rdfs:domain ex:Device ; rdfs:range ex:Special .
""")
    index = specimen / "index.md"
    original = index.read_text()
    write(index, original.replace("Description]", "Description, Special]"))
    document(tree, tree / "device.md", "Device", "[Health](Tree/Aster/Specimen17/health.md)")
    before = evaluate_ontology(tree, build_catalog(tree))
    assert any(f.predicate == str(EX.tracks) and f.object == str(EX.Specimen17)
               for f in before.snapshot.facts)

    write(index, original)
    after = evaluate_ontology(tree, build_catalog(tree), before.snapshots)

    assert after.snapshot == build_snapshot(tree)
    assert not any(f.predicate == str(EX.tracks) for f in after.snapshot.facts)


def test_supporting_requirement_stays_local_alongside_individual_obligation(tree, specimen):
    prepare(tree, (tree / "shared.ttl").read_text() + """
ex:healthCheck a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which healthCheck target?' ; rdfs:domain ex:Health ; rdfs:range ex:Device .
""", """
ex:Health rdfs:subClassOf [ a owl:Restriction ; owl:onProperty ex:healthCheck ;
    owl:someValuesFrom ex:Device ] .
ex:Tree rdfs:subClassOf [ a owl:Restriction ; owl:onProperty ex:measuredBy ;
    owl:someValuesFrom ex:Device ] .
""")

    snapshot = build_snapshot(tree)

    assert sorted((r.concept.name, r.property) for r in snapshot.requirements
                  if r.concept.parent == specimen) == [
        ("health.md", str(EX.healthCheck)),
        ("index.md", str(EX.measuredBy)),
    ]
    assert snapshot.connection_counts(specimen / "health.md")[:2] == (0, 1)
    assert snapshot.connection_counts(specimen / "index.md")[:2] == (0, 1)


def test_supporting_link_qualifies_when_index_gains_type(tree, specimen):
    prepare(tree, (tree / "shared.ttl").read_text() + """
ex:Special a owl:Class .
ex:specialUses a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which specialUses target?' ; rdfs:domain ex:Special ; rdfs:range ex:Device .
""")
    topic(tree, tree / "Devices", "Class")
    document(tree, tree / "Devices/device.md", "Device")
    document(tree, specimen / "health.md", "Health", "[Device](/Devices/device.md)")
    index = specimen / "index.md"
    before = evaluate_ontology(tree, build_catalog(tree))
    assert not any(f.predicate == str(EX.specialUses) for f in before.snapshot.facts)

    write(index, index.read_text().replace("Description]", "Description, Special]"))
    after = evaluate_ontology(tree, build_catalog(tree), before.snapshots)

    assert after.snapshot == build_snapshot(tree)
    assert any(
        f.subject == str(EX.Specimen17) and f.predicate == str(EX.specialUses)
        and f.object == str(EX.Device) and f.links
        for f in after.snapshot.facts
    )
