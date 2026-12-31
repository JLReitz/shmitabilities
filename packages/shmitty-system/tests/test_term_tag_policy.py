"""Term-tag classification and verification policy tests."""

from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))

from knowledge_cli.document import load_document
from knowledge_cli.ontology import tag_classification


PREFIXES = """@prefix ex: <https://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix sk: <urn:shmitty:knowledge:> .
"""


class TermTagPolicyTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        (self.root / "ontology.ttl").write_text(
            PREFIXES + 'ex:Tree a owl:Class .\n'
            'ex:Aster a owl:NamedIndividual .\n'
            'ex:vocabulary a owl:Ontology ; sk:plainTag "Plain" .\n',
            encoding="utf-8",
        )
        self.index = self.root / "index.md"

    def document(self, policy=None):
        ontology = "" if policy is None else f"ontology:\n  term_tags: {policy}\n"
        self.index.write_text(
            f"---\ntype: Concept\ntags: [Tree, Plain, Missing]\n{ontology}---\nTree.\n",
            encoding="utf-8",
        )
        return load_document(self.index)

    def test_plain_tag_follows_ontology_match(self):
        document = self.document()

        self.assertEqual(
            tag_classification(self.root, document),
            (("Tree",), ("Plain",), ("Missing",)),
        )


if __name__ == "__main__":
    unittest.main()
