"""Focused ontology behavior at the authored tag and link boundary."""

from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest
from shutil import copyfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from knowledge_cli.ontology import build_snapshot
from ontology_fixture import axiom, concept, write_role_ontology


VOCABULARY = """\
@prefix ex: <https://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:Rover a owl:Class ; rdfs:label "Rover" .
ex:Sensor a owl:Class .
ex:uses a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which uses target?' ; rdfs:domain ex:Rover ;
    rdfs:range ex:Sensor .
ex:specialUses a owl:ObjectProperty ; rdfs:subPropertyOf ex:uses .
"""
REQUIREMENTS = """\
@prefix ex: <https://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:Rover rdfs:subClassOf [ a owl:Restriction ; owl:onProperty ex:uses ;
    owl:someValuesFrom ex:Sensor ] .
"""


class OntologyTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.root = Path(self.directory.name)
        (self.root / "shared.ttl").write_text(VOCABULARY)
        (self.root / "requirements.ttl").write_text(REQUIREMENTS)
        (self.root / "inferences.ttl").write_text("")

    def sync_ontology(self):
        write_role_ontology(self.root)

    def tearDown(self):
        self.directory.cleanup()

    def test_anonymous_restriction_creates_no_extra_question(self):
        with (self.root / "shared.ttl").open("a") as output:
            output.write("ex:sees a owl:ObjectProperty .\n")
        (self.root / "requirements.ttl").write_text('''\
@prefix ex: <https://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
[ owl:intersectionOf (ex:Rover ex:Sensor) ]
    rdfs:subClassOf [ a owl:Restriction ; owl:onProperty ex:sees ;
    owl:someValuesFrom ex:Sensor ] .
''')
        concept(self.root / "both.md", ["Rover", "Sensor"],
                "[sensor](sensor.md)\n")
        concept(self.root / "sensor.md", ["Sensor"])
        self.sync_ontology()
        snapshot = build_snapshot(self.root)
        self.assertEqual(snapshot.connection_counts(self.root / "both.md"),
                         (1, 0, 1))

        concept(self.root / "both.md", ["Rover"], "[sensor](sensor.md)\n")
        partial = build_snapshot(self.root)

        self.assertEqual(partial.connection_counts(self.root / "both.md")[:2], (1, 0))

    def test_nested_el_filler_qualifies_target_class(self):
        (self.root / "shared.ttl").write_text('''\
@prefix ex: <https://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
ex:A a owl:Class . ex:B a owl:Class . ex:C a owl:Class .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:p a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which p target?' ; rdfs:domain ex:A ; rdfs:range ex:B .
ex:q a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which q target?' ; rdfs:domain ex:B ; rdfs:range ex:C .
''')
        (self.root / "requirements.ttl").write_text('''\
@prefix ex: <https://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:A rdfs:subClassOf [ a owl:Restriction ; owl:onProperty ex:p ;
    owl:someValuesFrom [ a owl:Restriction ; owl:onProperty ex:q ;
        owl:someValuesFrom ex:C ] ] .
ex:B rdfs:subClassOf [ a owl:Restriction ; owl:onProperty ex:q ;
    owl:someValuesFrom ex:C ] .
''')
        concept(self.root / "a.md", ["A"], "[B](b.md)\n")
        concept(self.root / "b.md", ["B"])
        self.sync_ontology()
        snapshot = build_snapshot(self.root)
        self.assertEqual(snapshot.connection_counts(self.root / "a.md"),
                         (1, 0, 1))
        self.assertEqual(snapshot.connection_counts(self.root / "b.md")[:2], (0, 1))

    def test_el_has_value_uses_individual_tag_at_target(self):
        (self.root / "shared.ttl").write_text('''\
@prefix ex: <https://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
ex:A a owl:Class . ex:Target a owl:NamedIndividual .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:Device a owl:Class . ex:Target a ex:Device .
ex:Other a owl:NamedIndividual, ex:Device .
ex:p a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which p target?' ; rdfs:domain ex:A ; rdfs:range ex:Device .
''')
        (self.root / "requirements.ttl").write_text('''\
@prefix ex: <https://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:A rdfs:subClassOf [ a owl:Restriction ; owl:onProperty ex:p ;
    owl:hasValue ex:Target ] .
''')
        concept(self.root / "a.md", ["A"], "[target](target.md)\n")
        concept(self.root / "target.md", ["Target"])
        self.sync_ontology()
        snapshot = build_snapshot(self.root)
        self.assertEqual(snapshot.connection_counts(self.root / "a.md"),
                         (1, 0, 1))

        concept(self.root / "target.md", ["Other"])
        different = build_snapshot(self.root)

        self.assertEqual(different.connection_counts(self.root / "a.md")[:2], (1, 0))

    def test_directional_requirement_and_incident_link(self):
        rover = self.root / "rover.md"
        sensor = self.root / "sensor.md"
        concept(rover, ["Rover"], "[sensor](sensor.md)\n")
        concept(sensor, ["Sensor"])
        self.sync_ontology()
        snapshot = build_snapshot(self.root)
        self.assertEqual(snapshot.connection_counts(rover), (1, 0, 1))
        self.assertFalse(any(
            fact.link and fact.predicate.endswith("specialUses")
            for fact in snapshot.facts
        ))
        self.assertEqual(snapshot.connection_counts(sensor), (0, 0, 0))
        self.assertEqual(len([f for f in snapshot.facts if f.link
                              and f.predicate.endswith("uses")]), 1)
        concept(rover, ["Rover"])
        concept(sensor, ["Sensor"], "[rover](rover.md)\n")
        self.sync_ontology()
        snapshot = build_snapshot(self.root)
        self.assertEqual(snapshot.connection_counts(rover),
                         (0, 1, 0))

    def test_label_precedes_local_name_and_subproperty_fulfills(self):
        with (self.root / "shared.ttl").open("a") as output:
            output.write('ex:Other a owl:Class ; rdfs:label "Sensor" .\n')
            output.write('ex:Sensor rdfs:label "Detector" .\n')
        rover = self.root / "rover.md"
        target = self.root / "target.md"
        concept(rover, ["Rover"], "[target](target.md)\n")
        concept(target, ["Sensor"])
        self.sync_ontology()
        snapshot = build_snapshot(self.root)
        matches = [term for term in snapshot.terms if term.concept == target]
        self.assertEqual(matches[0].term, "https://example.org/Other")
        self.assertEqual(matches[0].match, "rdfs:label")
        self.assertEqual(snapshot.connection_counts(rover), (0, 1, 0))
        concept(target, ["Detector"])
        self.sync_ontology()
        snapshot = build_snapshot(self.root)
        self.assertEqual(snapshot.connection_counts(rover), (1, 0, 1))

    def test_topic_contents_link_fulfills_without_authored_assertion(self):
        folder = self.root / "Rover"
        folder.mkdir()
        concept(folder / "index.md", ["Rover"],
                "Topic.\n\n---\n\n# Contents\n\n"
                "- [sensor](sensor.md)\n")
        concept(folder / "sensor.md", ["Sensor"])
        self.sync_ontology()
        with (folder / "index.md").open("r+") as topic:
            content = topic.read().replace("tags: [Rover]", "tags: [Rover]\ntopic_tag: Rover")
            topic.seek(0)
            topic.write(content)
            topic.truncate()
        (folder / "ontology.ttl").write_text("@prefix ex: <https://example.org/> .\n@prefix owl: <http://www.w3.org/2002/07/owl#> .\nex:Rover a owl:Class .\n")
        snapshot = build_snapshot(self.root)
        self.assertEqual(snapshot.connection_counts(folder / "index.md"),
                         (1, 0, 1))
        self.assertFalse(any(
            fact.subject == "https://example.org/Rover"
            and fact.predicate == "https://example.org/uses"
            and fact.object == "https://example.org/Sensor"
            and not fact.derived
            for fact in snapshot.facts
        ))

    def test_structural_child_fulfills_requirement_without_authored_fact(self):
        with (self.root / "shared.ttl").open("a") as output:
            output.write("ex:Leaf a owl:Class .\nex:p a owl:ObjectProperty ; rdfs:domain ex:Rover ; rdfs:range ex:Leaf ; <urn:shmitty:knowledge:outbound> 'Which leaf?' ; <urn:shmitty:knowledge:inbound> 'Which rover?' .\n")
        (self.root / "requirements.ttl").write_text('''\
@prefix ex: <https://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:Rover rdfs:subClassOf [ a owl:Restriction ;
    owl:onProperty ex:p ; owl:someValuesFrom ex:Leaf ] .
''')
        folder = self.root / "Rover"
        folder.mkdir()
        concept(folder / "index.md", ["Rover"],
                "Topic.\n\n---\n\n# Contents\n\n- [leaf](leaf.md)\n")
        concept(folder / "leaf.md", ["Leaf"])
        self.sync_ontology()
        with (folder / "index.md").open("r+") as topic:
            content = topic.read().replace("tags: [Rover]", "tags: [Rover]\ntopic_tag: Rover")
            topic.seek(0)
            topic.write(content)
            topic.truncate()
        (folder / "ontology.ttl").write_text("@prefix ex: <https://example.org/> .\n@prefix owl: <http://www.w3.org/2002/07/owl#> .\nex:Rover a owl:Class .\n")
        snapshot = build_snapshot(self.root)
        self.assertEqual(snapshot.connection_counts(folder / "index.md"),
                         (1, 1, 1))
        self.assertEqual(snapshot.connection_counts(folder / "leaf.md")[:2], (0, 1))
        self.assertFalse(any(
            fact.predicate == "https://example.org/p" for fact in snapshot.facts
        ))

    def test_topic_abstract_and_contents_both_supply_links(self):
        folder = self.root / "Rover"
        folder.mkdir()
        concept(folder / "index.md", ["Rover"],
                "See [outside](../outside.md).\n\n---\n\n"
                "# Contents\n\n- [inside](sensor.md)\n")
        concept(self.root / "outside.md", ["Sensor"])
        concept(folder / "sensor.md", ["Sensor"])
        self.sync_ontology()
        with (folder / "index.md").open("r+") as topic:
            content = topic.read().replace("tags: [Rover]", "tags: [Rover]\ntopic_tag: Rover")
            topic.seek(0)
            topic.write(content)
            topic.truncate()
        (folder / "ontology.ttl").write_text("@prefix ex: <https://example.org/> .\n@prefix owl: <http://www.w3.org/2002/07/owl#> .\nex:Rover a owl:Class .\n")
        snapshot = build_snapshot(self.root)
        self.assertEqual(snapshot.connection_counts(folder / "index.md"),
                         (1, 0, 2))
        self.assertEqual(len(next(
            item.links for item in snapshot.requirements
            if item.concept == (folder / "index.md").resolve()
        )), 2)

    def test_individual_cotags_assert_membership_and_link(self):
        with (self.root / "shared.ttl").open("a") as output:
            output.write('ex:Aster a owl:NamedIndividual .\n')
            output.write('ex:Camera a owl:NamedIndividual ; a ex:Sensor .\n')
        rover = self.root / "rover.md"
        sensor = self.root / "sensor.md"
        concept(rover, ["Aster", "Rover"], "[Camera](sensor.md)\n")
        concept(sensor, ["Camera"])
        self.sync_ontology()
        snapshot = build_snapshot(self.root)
        self.assertEqual(snapshot.connection_counts(rover), (1, 0, 1))
        self.assertTrue(any(
            fact.subject.endswith("Aster")
            and fact.predicate.endswith("uses")
            and fact.object.endswith("Camera")
            for fact in snapshot.facts
        ))

    def test_rl_inferred_individual_membership_selects_requirement(self):
        with (self.root / "shared.ttl").open("a") as output:
            output.write('ex:Aster a owl:NamedIndividual .\n')
            output.write('ex:Vehicle a owl:Class .\n')
        (self.root / "inferences.ttl").write_text('''\
@prefix ex: <https://example.org/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:Aster a ex:Vehicle .
ex:Vehicle rdfs:subClassOf ex:Rover .
''')
        concept(self.root / "aster.md", ["Aster"],
                "[sensor](sensor.md)\n")
        concept(self.root / "sensor.md", ["Sensor"])
        self.sync_ontology()
        snapshot = build_snapshot(self.root)
        self.assertEqual(snapshot.connection_counts(self.root / "aster.md"),
                         (1, 0, 1))

    def test_independent_requirements_share_one_link(self):
        with (self.root / "shared.ttl").open("a") as output:
            output.write("ex:Camera a owl:Class ; rdfs:subClassOf ex:Sensor .\n")
            output.write("ex:observes a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which observes target?' ; rdfs:domain ex:Rover ; rdfs:range ex:Camera .\n")
        with (self.root / "requirements.ttl").open("a") as output:
            output.write('''\
ex:Rover rdfs:subClassOf [ a owl:Restriction ;
    owl:onProperty ex:observes ; owl:someValuesFrom ex:Sensor ] .
''')
        concept(self.root / "rover.md", ["Rover"],
                "[sensor](sensor.md)\n")
        concept(self.root / "sensor.md", ["Camera", "Sensor"])
        self.sync_ontology()
        snapshot = build_snapshot(self.root)
        self.assertEqual(snapshot.connection_counts(self.root / "rover.md"),
                         (2, 0, 1))

    def test_inverse_fact_does_not_fulfill_reverse_requirement(self):
        with (self.root / "shared.ttl").open("a") as output:
            output.write('ex:usedBy a owl:ObjectProperty .\n')
        (self.root / "inferences.ttl").write_text('''\
@prefix ex: <https://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
ex:uses owl:inverseOf ex:usedBy .
''')
        concept(self.root / "rover.md", ["Rover"])
        concept(self.root / "sensor.md", ["Sensor"],
                "[rover](rover.md)\n")
        self.sync_ontology()
        snapshot = build_snapshot(self.root)
        self.assertEqual(snapshot.connection_counts(self.root / "rover.md"),
                         (0, 1, 0))

    def test_stronger_restriction_preserves_property_question(self):
        with (self.root / "requirements.ttl").open("a") as output:
            output.write('''\
ex:Rover rdfs:subClassOf [ a owl:Restriction ;
    owl:onProperty ex:specialUses ; owl:someValuesFrom ex:Sensor ] .
''')
        rover = self.root / "rover.md"
        concept(rover, ["Rover"])
        self.sync_ontology()
        snapshot = build_snapshot(self.root)
        self.assertEqual(snapshot.connection_counts(rover), (0, 1, 0))
        self.assertTrue(snapshot.requirements[0].property.endswith(
            "uses"))

    def test_property_domain_does_not_remove_other_link_requirement(self):
        with (self.root / "shared.ttl").open("a") as output:
            output.write('''\
ex:Terrain a owl:Class .
ex:explores a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which explores target?' ; rdfs:domain ex:Rover ;
    rdfs:range ex:Terrain .
''')
        with (self.root / "requirements.ttl").open("a") as output:
            output.write('''\
ex:Rover rdfs:subClassOf [ a owl:Restriction ;
    owl:onProperty ex:explores ; owl:someValuesFrom ex:Terrain ] .
''')
        rover = self.root / "rover.md"
        concept(rover, ["Rover"], "[sensor](sensor.md)\n")
        concept(self.root / "sensor.md", ["Sensor"])
        concept(self.root / "terrain.md", ["Terrain"])
        self.sync_ontology()
        snapshot = build_snapshot(self.root)
        self.assertEqual(snapshot.connection_counts(rover), (1, 1, 1))
        self.assertEqual({item.property.rsplit("/", 1)[-1]
                          for item in snapshot.requirements},
                         {"uses", "explores"})
        concept(rover, ["Rover"],
                "[sensor](sensor.md)\n[terrain](terrain.md)\n")
        self.sync_ontology()
        self.assertEqual(build_snapshot(self.root).connection_counts(rover),
                         (2, 0, 2))

    def test_broader_restriction_preserves_property_range(self):
        with (self.root / "shared.ttl").open("a") as output:
            output.write('''\
ex:Device a owl:Class .
ex:Sensor rdfs:subClassOf ex:Device .
''')
        with (self.root / "requirements.ttl").open("a") as output:
            output.write('''\
ex:Rover rdfs:subClassOf [ a owl:Restriction ;
    owl:onProperty ex:uses ; owl:someValuesFrom ex:Device ] .
''')
        rover = self.root / "rover.md"
        concept(rover, ["Rover"])
        self.sync_ontology()
        snapshot = build_snapshot(self.root)
        self.assertEqual(snapshot.connection_counts(rover), (0, 1, 0))
        self.assertEqual(snapshot.requirements[0].target_class,
                         "https://example.org/Sensor")

    def test_el_only_subproperty_does_not_remove_rl_link_obligation(self):
        vocabulary = (self.root / "shared.ttl").read_text()
        vocabulary = vocabulary.replace(
            "ex:specialUses a owl:ObjectProperty ; "
            "rdfs:subPropertyOf ex:uses .",
            "ex:specialUses a owl:ObjectProperty .",
        )
        (self.root / "shared.ttl").write_text(vocabulary)
        with (self.root / "requirements.ttl").open("a") as output:
            output.write('''\
ex:specialUses rdfs:subPropertyOf ex:uses .
ex:Rover rdfs:subClassOf [ a owl:Restriction ;
    owl:onProperty ex:specialUses ; owl:someValuesFrom ex:Sensor ] .
''')
        rover = self.root / "rover.md"
        concept(rover, ["Rover"])
        self.sync_ontology()
        snapshot = build_snapshot(self.root)
        self.assertEqual(snapshot.connection_counts(rover), (0, 1, 0))

    def test_rl_only_subproperty_preserves_parent_question(self):
        vocabulary = (self.root / "shared.ttl").read_text()
        vocabulary = vocabulary.replace(
            "ex:specialUses a owl:ObjectProperty ; "
            "rdfs:subPropertyOf ex:uses .",
            "ex:specialUses a owl:ObjectProperty .",
        )
        (self.root / "shared.ttl").write_text(vocabulary)
        (self.root / "inferences.ttl").write_text('''\
@prefix ex: <https://example.org/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:specialUses rdfs:subPropertyOf ex:uses .
''')
        with (self.root / "requirements.ttl").open("a") as output:
            output.write('''\
ex:Rover rdfs:subClassOf [ a owl:Restriction ;
    owl:onProperty ex:specialUses ; owl:someValuesFrom ex:Sensor ] .
''')
        rover = self.root / "rover.md"
        concept(rover, ["Rover"])
        self.sync_ontology()
        snapshot = build_snapshot(self.root)
        self.assertEqual(snapshot.connection_counts(rover), (0, 1, 0))
        self.assertTrue(snapshot.requirements[0].property.endswith(
            "uses"))

    def test_restrictions_do_not_override_explicit_signature(self):
        (self.root / "shared.ttl").write_text('''\
@prefix ex: <https://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:Entity a owl:Class .
ex:A a owl:Class ; rdfs:subClassOf ex:Entity .
ex:B a owl:Class ; rdfs:subClassOf ex:Entity .
ex:C a owl:Class ; rdfs:subClassOf ex:Entity .
ex:D a owl:Class ; rdfs:subClassOf ex:Entity .
ex:uses a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which uses target?' ; rdfs:domain ex:Entity ; rdfs:range ex:Entity .
''')
        (self.root / "requirements.ttl").write_text('''\
@prefix ex: <https://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:A rdfs:subClassOf [ a owl:Restriction ; owl:onProperty ex:uses ;
    owl:someValuesFrom ex:B ] .
ex:C rdfs:subClassOf [ a owl:Restriction ; owl:onProperty ex:uses ;
    owl:someValuesFrom ex:D ] .
''')
        concept(self.root / "a.md", ["A"], "[D](d.md)\n")
        concept(self.root / "c.md", ["C"])
        concept(self.root / "d.md", ["D"])
        self.sync_ontology()
        snapshot = build_snapshot(self.root)
        self.assertEqual(snapshot.connection_counts(self.root / "a.md"),
                         (1, 0, 1))
        self.assertEqual(snapshot.connection_counts(self.root / "c.md"),
                         (0, 1, 0))
        self.assertTrue(any(
            fact.subject == "https://example.org/A"
            and fact.predicate == "https://example.org/uses"
            and fact.object == "https://example.org/D"
            and fact.link
            and not fact.derived
            for fact in snapshot.facts
        ))

    def test_rl_only_subproperty_fulfills_authored_direction(self):
        (self.root / "shared.ttl").write_text('''\
@prefix ex: <https://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:Rover a owl:Class . ex:Sensor a owl:Class .
ex:uses a owl:ObjectProperty .
ex:specialUses a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which specialUses target?' ; rdfs:domain ex:Rover ;
    rdfs:range ex:Sensor .
''')
        rover = self.root / "rover.md"
        concept(rover, ["Rover"], "[sensor](sensor.md)\n")
        concept(self.root / "sensor.md", ["Sensor"])
        self.sync_ontology()
        without_axiom = build_snapshot(self.root)
        self.assertEqual(without_axiom.connection_counts(rover), (1, 0, 1))
        self.assertTrue(any(
            fact.predicate == "https://example.org/specialUses"
            and fact.link and not fact.derived
            for fact in without_axiom.facts
        ))
        self.assertFalse(any(
            fact.predicate == "https://example.org/uses"
            for fact in without_axiom.facts
        ))
        (self.root / "inferences.ttl").write_text('''\
@prefix ex: <https://example.org/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:specialUses rdfs:subPropertyOf ex:uses .
''')
        self.sync_ontology()
        with_axiom = build_snapshot(self.root)
        self.assertEqual(with_axiom.connection_counts(rover), (1, 0, 1))
        self.assertTrue(any(
            fact.subject == "https://example.org/Rover"
            and fact.predicate == "https://example.org/uses"
            and fact.object == "https://example.org/Sensor"
            and fact.derived and not fact.link
            for fact in with_axiom.facts
        ))
        self.assertTrue(any(
            fact.predicate == "https://example.org/specialUses"
            and fact.link and not fact.derived
            for fact in with_axiom.facts
        ))
        self.assertFalse(any(
            fact.predicate == "https://example.org/uses"
            and not fact.derived
            for fact in with_axiom.facts
        ))

    def test_el_conjunction_classifies_link_endpoint(self):
        (self.root / "shared.ttl").write_text('''\
@prefix ex: <https://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:A a owl:Class ; owl:equivalentClass [ owl:intersectionOf (ex:B ex:C) ] .
ex:B a owl:Class . ex:C a owl:Class .
ex:D a owl:Class ; rdfs:subClassOf ex:B, ex:C .
ex:Sensor a owl:Class .
ex:uses a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which uses target?' ; rdfs:domain ex:A ; rdfs:range ex:Sensor .
''')
        (self.root / "requirements.ttl").write_text('''\
@prefix ex: <https://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:A rdfs:subClassOf [ a owl:Restriction ; owl:onProperty ex:uses ;
    owl:someValuesFrom ex:Sensor ] .
''')
        concept(self.root / "d.md", ["D"], "[sensor](sensor.md)\n")
        concept(self.root / "sensor.md", ["Sensor"])
        self.sync_ontology()
        snapshot = build_snapshot(self.root)
        self.assertEqual(snapshot.connection_counts(self.root / "d.md"),
                         (1, 0, 1))

    def test_rl_property_chain_is_reported_without_fulfilling_link(self):
        (self.root / "shared.ttl").write_text('''\
@prefix ex: <https://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:A a owl:Class . ex:B a owl:Class . ex:C a owl:Class .
ex:p a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which p target?' ; rdfs:domain ex:A ; rdfs:range ex:B .
ex:q a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which q target?' ; rdfs:domain ex:B ; rdfs:range ex:C .
ex:r a owl:ObjectProperty ; <urn:shmitty:knowledge:outbound> 'Which r target?' ; rdfs:domain ex:A ; rdfs:range ex:C .
''')
        (self.root / "requirements.ttl").write_text('''\
@prefix ex: <https://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:A rdfs:subClassOf [ a owl:Restriction ; owl:onProperty ex:r ;
    owl:someValuesFrom ex:C ] .
''')
        (self.root / "inferences.ttl").write_text('''\
@prefix ex: <https://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
ex:r owl:propertyChainAxiom (ex:p ex:q) .
''')
        concept(self.root / "a.md", ["A"], "[B](b.md)\n")
        concept(self.root / "b.md", ["B"], "[C](c.md)\n")
        concept(self.root / "c.md", ["C"])
        self.sync_ontology()
        snapshot = build_snapshot(self.root)
        self.assertEqual(snapshot.connection_counts(self.root / "a.md"),
                         (1, 1, 1))
        self.assertTrue(any(
            fact.subject.endswith("A") and fact.predicate.endswith("r")
            and fact.object.endswith("C") and fact.derived
            for fact in snapshot.facts
        ))

    def test_intersection_of_restrictions_adds_no_questions(self):
        with (self.root / "shared.ttl").open("a") as stream:
            stream.write("ex:observes a owl:ObjectProperty .\n")
        (self.root / "requirements.ttl").write_text('''\
@prefix ex: <https://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:Rover rdfs:subClassOf [ a owl:Class ; owl:intersectionOf (
    [ a owl:Restriction ; owl:onProperty ex:uses ;
      owl:someValuesFrom ex:Sensor ]
    [ a owl:Restriction ; owl:onProperty ex:observes ;
      owl:someValuesFrom ex:Sensor ]
) ] .
''')
        concept(self.root / "rover.md", ["Rover"])
        self.sync_ontology()
        snapshot = build_snapshot(self.root)
        self.assertEqual(snapshot.connection_counts(self.root / "rover.md"),
                         (0, 1, 0))
        self.assertEqual({item.property for item in snapshot.requirements},
                         {"https://example.org/uses"})


class PublishedSosaTests(unittest.TestCase):
    def test_real_sosa_rl_and_companion_el_requirement(self):
        fixture = Path(__file__).parent / "fixtures" / "sosa"
        with TemporaryDirectory() as directory:
            root = Path(directory)
            copyfile(fixture / "ontology.ttl", root / "ontology.ttl")
            concept(root / "sensor.md", ["Sensor"],
                    "[observation](observation.md)\n")
            concept(root / "observation.md", ["Observation"])
            baseline = build_snapshot(root)
            self.assertFalse(any(f.link and f.predicate.endswith("madeObservation") for f in baseline.facts))

    def test_sosa_with_explicit_domain_and_range(self):
        fixture = Path(__file__).parent / "fixtures" / "sosa"
        with TemporaryDirectory() as directory:
            root = Path(directory)
            copyfile(fixture / "ontology.ttl", root / "ontology.ttl")
            concept(root / "sensor.md", ["Sensor"], "[observation](observation.md)\n")
            concept(root / "observation.md", ["Observation"])

            with (root / "ontology.ttl").open("a") as stream:
                stream.write("\n" + axiom("sosa:madeObservation", "rdfs:domain", "sosa:Sensor", "Shared"))
                stream.write(axiom("sosa:madeObservation", "rdfs:range", "sosa:Observation", "Shared"))
                stream.write("sosa:madeObservation <urn:shmitty:knowledge:outbound> 'Which observation?' .\n")
            snapshot = build_snapshot(root)
            self.assertEqual(snapshot.connection_counts(root / "sensor.md"),
                             (1, 0, 1))
            self.assertTrue(any(
                fact.predicate.endswith("madeBySensor") and fact.derived
                for fact in snapshot.facts
            ))


if __name__ == "__main__":
    unittest.main()
