"""Focused tests for effective ontology modules and axiom roles."""

from pathlib import Path
from tempfile import TemporaryDirectory
import os
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))

from knowledge_cli.ontology import build_snapshot
from knowledge_cli.ontology_modules import (
    load_views,
    module_paths,
)
from ontology_fixture import PREFIXES, axiom


class OntologyModuleTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        (self.root / "ontology.ttl").write_text(PREFIXES, encoding="utf-8")

    def test_module_paths_include_root_and_topic_ancestors_only(self):
        topic = self.root / "alpha"
        nested = topic / "beta"
        sibling = self.root / "gamma"
        nested.mkdir(parents=True)
        sibling.mkdir()
        for directory in (topic, nested, sibling):
            (directory / "ontology.ttl").write_text(PREFIXES, encoding="utf-8")

        actual = list(module_paths(self.root, nested / "concept.md"))

        self.assertEqual(
            actual,
            [
                self.root / "ontology.ttl",
                topic / "ontology.ttl",
                nested / "ontology.ttl",
            ],
        )

    def test_roles_partition_independent_el_and_rl_views(self):
        (self.root / "ontology.ttl").write_text(
            PREFIXES
            + axiom("ex:A", "rdf:type", "owl:Class", "Shared")
            + axiom("ex:A", "rdfs:subClassOf", "ex:B", "Requirement")
            + axiom("ex:B", "rdfs:subClassOf", "ex:C", "Inference"),
            encoding="utf-8",
        )

        shared, el, rl = load_views(self.root, [self.root / "index.md"])

        from rdflib import OWL, RDF, RDFS, URIRef

        a = URIRef("https://example.org/A")
        b = URIRef("https://example.org/B")
        c = URIRef("https://example.org/C")
        self.assertIn((a, RDF.type, OWL.Class), shared)
        self.assertIn((a, RDFS.subClassOf, b), el)
        self.assertNotIn((a, RDFS.subClassOf, b), rl)
        self.assertIn((b, RDFS.subClassOf, c), rl)
        self.assertNotIn((b, RDFS.subClassOf, c), el)

    def test_repeated_shared_axiom_is_accepted(self):
        topic = self.root / "alpha"
        topic.mkdir()
        declaration = axiom("ex:A", "rdf:type", "owl:Class", "Shared")
        (self.root / "ontology.ttl").write_text(
            PREFIXES + declaration, encoding="utf-8"
        )
        (topic / "ontology.ttl").write_text(PREFIXES + declaration, encoding="utf-8")

        shared, _, _ = load_views(self.root, [topic / "index.md"])

        from rdflib import OWL, RDF, URIRef

        self.assertIn((URIRef("https://example.org/A"), RDF.type, OWL.Class), shared)

    def test_unannotated_entity_declarations_are_shared(self):
        (self.root / "ontology.ttl").write_text(
            PREFIXES + "ex:A a owl:Class .\nex:p a owl:ObjectProperty .\n",
            encoding="utf-8",
        )

        shared, el, rl = load_views(self.root, [self.root / "index.md"])

        from rdflib import OWL, RDF, URIRef

        declaration = (URIRef("https://example.org/A"), RDF.type, OWL.Class)
        self.assertIn(declaration, shared)
        self.assertIn(declaration, el)
        self.assertIn(declaration, rl)

    def test_role_conflicts_include_default_shared_occurrences(self):
        """Default Shared competes with explicit roles, blank-node structure included."""
        topic = self.root / "alpha"
        topic.mkdir()
        plain = PREFIXES + "ex:A rdfs:subClassOf ex:B .\n"
        restriction_plain = PREFIXES + """ex:p a owl:ObjectProperty .
_:r a owl:Restriction ; owl:onProperty ex:p ; owl:someValuesFrom ex:B .
ex:A rdfs:subClassOf _:r .
"""
        restriction_annotated = PREFIXES + """_:s a owl:Restriction ; owl:onProperty ex:p ; owl:someValuesFrom ex:B .
ex:A rdfs:subClassOf _:s .
[] a owl:Axiom ; owl:annotatedSource ex:A ; owl:annotatedProperty rdfs:subClassOf ;
    owl:annotatedTarget _:s ; sk:role "{role}" .
"""
        endpoint = self.root / "alpha" / "index.md"
        cases = (
            (
                "explicit-requirement-before-default",
                PREFIXES + axiom("ex:A", "rdfs:subClassOf", "ex:B", "Requirement"),
                plain,
                "conflict",
            ),
            (
                "default-before-explicit-inference",
                plain,
                PREFIXES + axiom("ex:A", "rdfs:subClassOf", "ex:B", "Inference"),
                "conflict",
            ),
            (
                # Repeated syntax for one triple is one RDF axiom; its
                # explicit role applies within the same module.
                "same-module-explicit-role-applies",
                PREFIXES + axiom("ex:A", "rdfs:subClassOf", "ex:B", "Requirement") + plain,
                PREFIXES,
                "requirement",
            ),
            (
                "structural-blank-node-default-versus-inference",
                restriction_plain,
                restriction_annotated.format(role="Inference"),
                "conflict",
            ),
            (
                "explicit-shared-with-default",
                PREFIXES + axiom("ex:A", "rdfs:subClassOf", "ex:B", "Shared"),
                plain,
                "shared",
            ),
            ("default-in-both-modules", plain, plain, "shared"),
            (
                "structural-blank-node-default-versus-shared",
                restriction_plain,
                restriction_annotated.format(role="Shared"),
                "restriction-shared",
            ),
        )
        from rdflib import BNode, OWL, RDFS, URIRef

        axiom_triple = (
            URIRef("https://example.org/A"),
            RDFS.subClassOf,
            URIRef("https://example.org/B"),
        )

        def has_restriction_axiom(view):
            """Check the restriction axiom structurally, without blank-node identity."""
            for target in view.objects(URIRef("https://example.org/A"), RDFS.subClassOf):
                if not isinstance(target, BNode):
                    continue
                properties = {str(value) for value in view.objects(target, OWL.onProperty)}
                fillers = {str(value) for value in view.objects(target, OWL.someValuesFrom)}
                if properties == {"https://example.org/p"} and fillers == {
                    "https://example.org/B"
                }:
                    return True
            return False

        from knowledge_cli.errors import KnowledgeError

        for name, root_text, topic_text, outcome in cases:
            with self.subTest(case=name):
                (self.root / "ontology.ttl").write_text(root_text, encoding="utf-8")
                (topic / "ontology.ttl").write_text(topic_text, encoding="utf-8")
                if outcome == "conflict":
                    with self.assertRaises(KnowledgeError):
                        load_views(self.root, [endpoint])
                    continue
                shared, el, rl = load_views(self.root, [endpoint])
                views = {"shared": shared, "el": el, "rl": rl}
                if outcome == "restriction-shared":
                    for view_name, view in views.items():
                        self.assertTrue(
                            has_restriction_axiom(view), f"{name}: missing in {view_name}"
                        )
                    continue
                expected = views if outcome == "shared" else {"el": el}
                for view_name, view in views.items():
                    present = axiom_triple in view
                    self.assertEqual(
                        present,
                        view_name in expected,
                        f"{name}: {view_name} membership {present}",
                    )

    def test_topic_selector_uses_every_label_in_chain_order(self):
        """A term with several labels matches any of them regardless of iteration order."""
        from rdflib import OWL, RDF, URIRef

        from knowledge_cli.ontology_modules import validate_topics

        topic = self.root / "rover"
        topic.mkdir()
        (topic / "ontology.ttl").write_text(
            PREFIXES + "ex:X a owl:Class .\n", encoding="utf-8"
        )
        endpoint = topic / "index.md"
        orders = (
            'ex:X a owl:Class ; rdfs:label "Alpha" ; rdfs:label "Rover" .\n',
            'ex:X a owl:Class ; rdfs:label "Rover" ; rdfs:label "Alpha" .\n',
        )
        for labels, selector in ((labels, selector) for labels in orders for selector in ("Alpha", "Rover")):
            with self.subTest(labels=labels, selector=selector):
                (topic / "index.md").write_text(
                    f"---\ntype: Concept\ntags: [{selector}, Description]\ntopic_tag: {selector}\n---\nTopic.\n",
                    encoding="utf-8",
                )
                (self.root / "ontology.ttl").write_text(
                    PREFIXES + labels, encoding="utf-8"
                )
                validate_topics(self.root)
                shared, _, _ = load_views(self.root, [endpoint])
                self.assertIn(
                    (URIRef("https://example.org/X"), RDF.type, OWL.Class),
                    shared,
                )

    def test_topic_selector_rejects_term_with_both_kinds(self):
        from knowledge_cli.errors import KnowledgeError
        from knowledge_cli.ontology_modules import validate_topics


        topic = self.root / "mixed"
        topic.mkdir()
        (topic / "index.md").write_text(
            "---\ntype: Concept\ntags: [X]\ntopic_tag: X\n---\nTopic.\n",
            encoding="utf-8",
        )
        (topic / "ontology.ttl").write_text(
            PREFIXES + "ex:X a owl:Class .\n", encoding="utf-8"
        )
        (self.root / "ontology.ttl").write_text(
            PREFIXES + "ex:X a owl:NamedIndividual .\n", encoding="utf-8"
        )

        with self.assertRaises(KnowledgeError):
            validate_topics(self.root)
        with self.assertRaises(KnowledgeError):
            load_views(self.root, [topic / "index.md"])

    def test_union_view_does_not_widen_topic_resolution(self):
        """Each topic resolves in its own chain; sibling modules add no match."""
        from knowledge_cli.errors import KnowledgeError
        from knowledge_cli.ontology_modules import validate_topics

        tree = self.root / "Tree"
        aster = tree / "Aster"
        berry = tree / "Berry"
        for directory, name, selector, extra in (
            (tree, "Tree", "Tree", ""),
            (aster, "Aster", "Leaf", "ex:Leaf a owl:Class .\n"),
            (berry, "Berry", "Berry", "@prefix ex2: <https://example.org/alt/> .\nex2:Leaf a owl:Class .\nex:Berry a owl:Class .\n"),
        ):
            directory.mkdir(parents=True, exist_ok=True)
            (directory / "index.md").write_text(
                f"---\ntype: Concept\ntags: [{', '.join(dict.fromkeys((name, selector)))}]\ntopic_tag: {selector}\n---\n{name} topic.\n",
                encoding="utf-8",
            )
            (directory / "ontology.ttl").write_text(
                PREFIXES + f"ex:{name} a owl:Class .\n" + extra, encoding="utf-8"
            )
        (self.root / "ontology.ttl").write_text(
            PREFIXES + "ex:Description a owl:Class .\n", encoding="utf-8"
        )

        # Aster selects tag Leaf; the sibling's ex2:Leaf shares its local
        # name and would create an ambiguity under incorrect union matching.
        from rdflib import RDFS, URIRef

        validate_topics(self.root)
        shared, _, _ = load_views(
            self.root, [aster / "index.md", berry / "index.md"]
        )

        self.assertIn(
            (URIRef("https://example.org/Leaf"), RDFS.subClassOf, URIRef("https://example.org/Tree")),
            shared,
        )

        # A sibling declaration cannot create a match a topic lacks locally.
        (aster / "index.md").write_text(
            "---\ntype: Concept\ntags: [Ghost]\ntopic_tag: Ghost\n---\nTopic.\n",
            encoding="utf-8",
        )
        with self.assertRaises(KnowledgeError):
            load_views(self.root, [aster / "index.md", berry / "index.md"])

    def test_sibling_module_does_not_match_unrelated_concept(self):
        if not os.environ.get("SHMIT_OWL_JAR"):
            self.skipTest("packaged HermiT JAR is not configured")
        left = self.root / "left"
        right = self.root / "right"
        left.mkdir()
        right.mkdir()
        for directory, name in ((left, "Left"), (right, "Right")):
            (directory / "index.md").write_text(
                f"---\ntype: Concept\ntags: [{name}]\n"
                f"topic_tag: {name}\n---\n{name} topic.\n",
                encoding="utf-8",
            )
            (directory / "ontology.ttl").write_text(
                PREFIXES + axiom(f"ex:{name}", "rdf:type", "owl:Class", "Shared"),
                encoding="utf-8",
            )
        (left / "concept.md").write_text(
            "---\ntype: Concept\ntags: [Right]\n---\n"
            "[Related topic](../right/index.md)\n",
            encoding="utf-8",
        )

        snapshot = build_snapshot(self.root)

        self.assertFalse(
            any(item.concept == left / "concept.md" for item in snapshot.terms)
        )

    def test_intermediate_links_do_not_import_sibling_inference_axioms(self):
        if not os.environ.get("SHMIT_OWL_JAR"):
            self.skipTest("packaged HermiT JAR is not configured")
        (self.root / "ontology.ttl").write_text(
            PREFIXES
            + """ex:A a owl:Class . ex:B a owl:Class . ex:C a owl:Class .
ex:p a owl:ObjectProperty . ex:q a owl:ObjectProperty .
ex:r a owl:ObjectProperty .
"""
            + "ex:p sk:outbound 'Which p target?' .\n"
            + axiom("ex:p", "rdfs:domain", "ex:A", "Shared")
            + axiom("ex:p", "rdfs:range", "ex:B", "Shared")
            + "ex:q sk:outbound 'Which q target?' .\n"
            + axiom("ex:q", "rdfs:domain", "ex:B", "Shared")
            + axiom("ex:q", "rdfs:range", "ex:C", "Shared")
            + "ex:r sk:outbound 'Which r target?' .\n"
            + axiom("ex:r", "rdfs:domain", "ex:A", "Shared")
            + axiom("ex:r", "rdfs:range", "ex:C", "Shared"),
            encoding="utf-8",
        )
        for name, body in (("a", "[B](b.md)"), ("b", "[C](c.md)"), ("c", "C")):
            (self.root / f"{name}.md").write_text(
                f"---\ntype: Concept\ntags: [{name.upper()}]\n---\n{body}\n",
                encoding="utf-8",
            )
        sibling = self.root / "sibling"
        sibling.mkdir()
        (sibling / "index.md").write_text(
            "---\ntype: Concept\ntags: [Sibling]\ntopic_tag: Sibling\n---\nSibling.\n",
            encoding="utf-8",
        )
        (sibling / "ontology.ttl").write_text(
            PREFIXES
            + "ex:Sibling a owl:Class .\n"
            + "ex:r owl:propertyChainAxiom _:chain .\n"
            + "_:chain rdf:first ex:p ; rdf:rest _:tail .\n"
            + "_:tail rdf:first ex:q ; rdf:rest rdf:nil .\n"
            + "[] a owl:Axiom ; owl:annotatedSource ex:r ; "
            + "owl:annotatedProperty owl:propertyChainAxiom ; "
            + 'owl:annotatedTarget _:chain ; sk:role "Inference" .\n',
            encoding="utf-8",
        )

        snapshot = build_snapshot(self.root)

        self.assertFalse(any(
            fact.subject.endswith("/A") and fact.predicate.endswith("/r")
            and fact.object.endswith("/C") for fact in snapshot.facts
        ))

    def test_chain_does_not_use_unrelated_authored_fact(self):
        if not os.environ.get("SHMIT_OWL_JAR"):
            self.skipTest("packaged HermiT JAR is not configured")
        (self.root / "ontology.ttl").write_text(
            PREFIXES
            + "ex:A a owl:Class . ex:B a owl:Class . ex:C a owl:Class .\n"
            + "ex:p a owl:ObjectProperty . ex:q a owl:ObjectProperty . "
            + "ex:r a owl:ObjectProperty .\n"
            + "ex:p sk:outbound 'Which p target?' .\n"
            + axiom("ex:p", "rdfs:domain", "ex:A", "Shared")
            + axiom("ex:p", "rdfs:range", "ex:B", "Shared")
            + "ex:r owl:propertyChainAxiom _:chain .\n"
            + "_:chain rdf:first ex:p ; rdf:rest _:tail .\n"
            + "_:tail rdf:first ex:q ; rdf:rest rdf:nil .\n"
            + "[] a owl:Axiom ; owl:annotatedSource ex:r ; "
            + "owl:annotatedProperty owl:propertyChainAxiom ; "
            + 'owl:annotatedTarget _:chain ; sk:role "Inference" .\n',
            encoding="utf-8",
        )
        for name, tag, body in (
            ("a", "A", "[B](b.md)"), ("b", "B", "[C](c.md)"),
            ("c", "C", "C"),
        ):
            (self.root / f"{name}.md").write_text(
                f"---\ntype: Concept\ntags: [{tag}]\n---\n{body}\n",
                encoding="utf-8",
            )
        sibling = self.root / "sibling"
        sibling.mkdir()
        (sibling / "index.md").write_text(
            "---\ntype: Concept\ntags: [Sibling]\ntopic_tag: Sibling\n---\nSibling.\n",
            encoding="utf-8",
        )
        (sibling / "ontology.ttl").write_text(
            PREFIXES + "ex:Sibling a owl:Class .\n"
            + "ex:q sk:outbound 'Which q target?' .\n"
            + axiom("ex:q", "rdfs:domain", "ex:B", "Shared")
            + axiom("ex:q", "rdfs:range", "ex:C", "Shared"),
            encoding="utf-8",
        )
        (sibling / "b.md").write_text(
            "---\ntype: Concept\ntags: [B]\n---\n[C](c.md)\n",
            encoding="utf-8",
        )
        (sibling / "c.md").write_text(
            "---\ntype: Concept\ntags: [C]\n---\nC\n",
            encoding="utf-8",
        )

        snapshot = build_snapshot(self.root)

        self.assertFalse(any(
            fact.subject.endswith("/A") and fact.predicate.endswith("/r")
            and fact.object.endswith("/C") for fact in snapshot.facts
        ))


if __name__ == "__main__":
    unittest.main()
