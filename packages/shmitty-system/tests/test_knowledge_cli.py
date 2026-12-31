import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parents[1] / "bin"
sys.path.insert(0, str(SCRIPT_DIR))

from knowledge_cli.catalog import build_catalog
from knowledge_cli.commands import main, parser
from knowledge_cli.confidence import (
    citation_coverage,
    combine_confidence,
    evaluate_confidence,
    evaluate_document_confidence,
    render_confidence,
)
from knowledge_cli.connections import (
    build_tree_semantic_graph,
    collect_connections,
)
from knowledge_cli.document import load_document
from knowledge_cli.errors import KnowledgeError
from knowledge_cli.investment import connection_score, evaluate
from knowledge_cli.paths import markdown_targets
from knowledge_cli.reading import expand_read, render_read
from knowledge_cli.validation import verify
from report_fixture import McpClient, call_tool, initialize


class KnowledgeCliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "ontology.ttl").write_text(
            "@prefix ex: <https://example.org/knowledge/> .\n"
            "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
            "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
            'ex:test a owl:Class ; rdfs:label "test" .\n',
            encoding="utf-8",
        )
        self.write(
            "index.md",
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
# Test tree
""",
        )
        self.write(
            "sources/example.com/index.md",
            """---
type: Reference
title: Example domain
description: Complete example.com source.
tags: [sources, example.com, test]
resource: https://example.com/
resource_type: Website
timestamp: 2024-01-01T00:00:00Z
---
Example domain abstract.

---

# Contents

- [Source](source.md)
""",
        )
        self.write(
            "sources/example.com/source.md",
            """---
type: Reference
title: Source
description: Persistent source.
tags: [sources, example.com, test]
resource: https://example.com/source
resource_type: Webpage
timestamp: 2024-01-01T00:00:00Z
---
Source abstract.
""",
        )
        self.write(
            "bundle-a/index.md",
            """---
type: Concept
title: Bundle A
description: Test topic index.
tags: [bundle-a, test]
history:
  created: 2024-01-01T00:00:00Z
  updates: []
---
""",
        )
        self.write(
            "bundle-a/other.md",
            """---
type: Concept
title: Other
description: Another concept.
tags: [bundle-a, test]
history:
  created: 2024-01-01T00:00:00Z
  updates: []
---
""",
        )

    def test_declaration_preserves_wording_and_topic_context(self):
        for folder in ("user", "user/declarations"):
            self.write(folder + "/index.md", f"""---
type: Concept
title: User statements
description: User statements.
tags: [{folder.replace('/', ', ')}, test]
history:
  created: 2024-01-01T00:00:00Z
  updates: []
---
User statements.
""")
        path = self.write("user/declarations/channel.md", """---
type: Reference
reference_type: Declaration
id: channel
attribution: User
title: Stable
description: Channel selection.
tags: [user, declarations, test]
timestamp: 2024-01-01T00:00:00Z
---
Use stable.
""")

        findings = self.verify_path(path)
        documents = expand_read(self.root, [path])

        self.assertEqual([], [item for item in findings if item.severity == "error"])
        self.assertEqual([self.root / "user/index.md", path.parent / "index.md", path],
                         [item.path for item in documents])
        output = render_read(self.root, documents)
        self.assertIn("channel · User", output)
        self.assertIn("Use stable.", output)

        original = path.read_text()
        for before, after, field in (
            ("id: channel", "", "id"),
            ("attribution: User", "", "attribution"),
            ("Use stable.", "", "body"),
            ("id: channel", "id: channel\nresource: https://example.org", "resource"),
            ("reference_type: Declaration", "", "type"),
            ("Use stable.", "[Other](/bundle-a/other.md)", "body"),
        ):
            with self.subTest(field=field):
                path.write_text(original.replace(before, after))

                self.assertIn(field, [item.field for item in self.verify_path(path)])
        path.write_text(original)
        self.publish_index()
        previous = (self.root / "index.json").read_bytes()
        other = self.root / "bundle-a/other.md"
        other.write_text(other.read_text().replace("title: Other", "title: Other\nid: channel"))

        output = StringIO()
        with redirect_stdout(output):
            status = main(["validate", "--root", str(self.root)])

        self.assertNotEqual(0, status)
        self.assertIn("Declaration ID already used", output.getvalue())
        self.assertEqual(previous, (self.root / "index.json").read_bytes())

        misplaced = self.write("sources/example.com/channel.md", original)

        self.assertIn("body", [item.field for item in self.verify_path(misplaced)])
        self.assertIn("id", [item.field for item in self.verify_path(path)])

    def tearDown(self):
        self.temp.cleanup()

    def write(self, relative, content):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        if relative.endswith("/index.md") and "type: Concept" in content:
            topic = path.parent.name
            content = content.replace("type: Concept\n", f"type: Concept\ntopic_tag: {topic}\n", 1)
            iri = f"https://example.org/knowledge/{topic}"
            module = (
                "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
                "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
                f'<{iri}> a owl:Class ; rdfs:label "{topic}" .\n'
            )
            if path.parent.parent != self.root:
                parent = path.parent.parent.name
                module += (
                    "@prefix sk: <urn:shmitty:knowledge:> .\n"
                    f"<{iri}> rdfs:subClassOf "
                    f"<https://example.org/knowledge/{parent}> .\n"
                    "[] a owl:Axiom ; "
                    f"owl:annotatedSource <{iri}> ; "
                    "owl:annotatedProperty rdfs:subClassOf ; "
                    f"owl:annotatedTarget <https://example.org/knowledge/{parent}> ; "
                    'sk:role "Shared" .\n'
                )
            (path.parent / "ontology.ttl").write_text(module, encoding="utf-8")
        if path.name == "index.md" and "type: " in content and "\n---\n" not in content.split("---", 2)[-1]:
            content = content.rstrip("\n") + "\n\n---\n\n"
        path.write_text(content, encoding="utf-8")
        return path

    def verify_path(self, path):
        return verify(
            self.root,
            load_document(path),
            datetime(2024, 1, 11, tzinfo=timezone.utc),
        )

    def publish_index(self):
        for index_path in sorted(self.root.rglob("index.md")):
            document = load_document(index_path)
            if document.metadata.get("type") not in {"Concept", "Reference"}:
                continue
            targets = []
            for child in sorted(index_path.parent.iterdir()):
                if child.name in {"index.md", "log.md", "ontology.ttl"}:
                    continue
                target = child / "index.md" if child.is_dir() else child
                if target.suffix != ".md" or not target.is_file():
                    continue
                try:
                    child_document = load_document(target)
                except KnowledgeError:
                    continue
                if child_document.metadata.get("type") in {"Concept", "Reference"}:
                    targets.append(target.relative_to(index_path.parent).as_posix())
            text = index_path.read_text(encoding="utf-8")
            head = text.split("\n\n---\n\n", 1)[0]
            contents = "\n".join(f"- [{Path(target).stem}]({target})" for target in targets)
            index_path.write_text(
                head.rstrip() + "\n\n---\n\n# Contents\n\n" + contents + ("\n" if contents else ""),
                encoding="utf-8",
            )
        output = StringIO()
        with redirect_stdout(output):
            status = main(["validate", "--root", str(self.root)])
        self.assertEqual(status, 0, output.getvalue())

    def test_root_defaults_to_environment_variable(self):
        import os

        self.concept()
        self.publish_index()
        previous = os.environ.get("SHMIT_KNOWLEDGE_ROOT")
        os.environ["SHMIT_KNOWLEDGE_ROOT"] = str(self.root)
        try:
            self.assertEqual(main(["confidence", "bundle-a/target.md"]), 0)
        finally:
            if previous is None:
                os.environ.pop("SHMIT_KNOWLEDGE_ROOT", None)
            else:
                os.environ["SHMIT_KNOWLEDGE_ROOT"] = previous

    def test_explicit_root_overrides_environment_variable(self):
        import os

        self.concept()
        self.publish_index()
        previous = os.environ.get("SHMIT_KNOWLEDGE_ROOT")
        os.environ["SHMIT_KNOWLEDGE_ROOT"] = str(self.root / "missing")
        try:
            status = main(
                [
                    "confidence",
                    "bundle-a/target.md",
                    "--root",
                    str(self.root),
                ]
            )
            self.assertEqual(status, 0)
        finally:
            if previous is None:
                os.environ.pop("SHMIT_KNOWLEDGE_ROOT", None)
            else:
                os.environ["SHMIT_KNOWLEDGE_ROOT"] = previous


    def concept(self, body=None, tags="bundle-a, test"):
        if body is None:
            body = "See [source](/sources/example.com/source.md) and [other](/bundle-a/other.md)."
        return self.write(
            "bundle-a/target.md",
            f"""---
type: Concept
title: Target
description: Target concept.
tags: [{tags}]
history:
  created: 2024-01-01T00:00:00Z
  updates:
    - 2024-01-02T00:00:00Z
---
{body}
""",
        )

    def test_evaluates_investment(self):
        document = load_document(self.concept())
        as_of = datetime(2024, 1, 11, tzinfo=timezone.utc)
        score = evaluate(self.root, document, as_of)
        expected_consistency = (375.0 / 405.0) ** 2
        self.assertEqual(score.confidence, 1.0)
        self.assertAlmostEqual(score.consistency, expected_consistency)
        self.assertAlmostEqual(score.total, expected_consistency)

    def test_connection_score_counts_fully_answered_properties(self):
        self.assertEqual(connection_score(0, 0, 3, 3), 0.0)
        self.assertEqual(connection_score(4, 0, 3, 3), 1.0)
        self.assertAlmostEqual(connection_score(4, 1, 3, 3), 0.8)
        self.assertAlmostEqual(connection_score(1, 2, 1, 3), 1 / 3)
        self.assertEqual(connection_score(0, 0, 0, 3), 0.0)

    def test_citation_coverage_is_union_of_shared_original_term_tags(self):
        self.concept(tags="bundle-a, test, uncovered")
        self.assertEqual(
            citation_coverage(
                self.root / "bundle-a/target.md",
                ["test", "uncovered"],
                [["sources", "example.com", "test"]],
            ),
            0.5,
        )

    def test_confidence_divides_only_when_both_inputs_are_nonzero(self):
        self.assertEqual(combine_confidence(1.0, 0.0), 1.0)
        self.assertEqual(combine_confidence(0.0, 0.5), 0.5)
        self.assertEqual(combine_confidence(1.0, 0.5), 0.75)
        self.assertEqual(combine_confidence(0.0, 0.0), 0.0)

    def test_confidence_recursively_uses_linked_concepts(self):
        self.write(
            "bundle-a/other.md",
            """---
type: Concept
title: Other
description: Another concept.
tags: [bundle-a, test]
history:
  created: 2024-01-01T00:00:00Z
  updates: []
---
See [source](/sources/example.com/source.md).
""",
        )
        document = load_document(self.concept())
        self.assertEqual(evaluate_document_confidence(self.root, document), 1.0)

    def test_recursive_confidence_stops_at_active_concept_cycle(self):
        other = self.write(
            "bundle-a/other.md",
            """---
type: Concept
title: Other
description: Another concept.
tags: [bundle-a, test]
history:
  created: 2024-01-01T00:00:00Z
  updates: []
---
See [target](/bundle-a/target.md) and
[source](/sources/example.com/source.md).
""",
        )
        document = load_document(self.concept())
        self.assertTrue(other.exists())
        self.assertAlmostEqual(evaluate_document_confidence(self.root, document), 1.0)

    def test_confidence_report_defaults_to_direct_concepts_and_all_recurses(
        self,
    ):
        self.write(
            "bundle-a/leaf.md",
            """---
type: Concept
title: Leaf
description: Leaf concept.
tags: [bundle-a, test]
history:
  created: 2024-01-01T00:00:00Z
  updates: []
---
""",
        )
        self.write(
            "bundle-a/other.md",
            """---
type: Concept
title: Other
description: Another concept.
tags: [bundle-a, test]
history:
  created: 2024-01-01T00:00:00Z
  updates: []
---
See [leaf](/bundle-a/leaf.md).
""",
        )
        document = load_document(self.concept())
        evaluation = evaluate_confidence(
            self.root,
            build_catalog(self.root),
            build_tree_semantic_graph(self.root),
        )
        direct = render_confidence(self.root, document, evaluation, False)
        recursive = render_confidence(self.root, document, evaluation, True)
        self.assertIn("/bundle-a/target.md", direct)
        self.assertIn("/bundle-a/other.md", direct)
        self.assertNotIn("/bundle-a/leaf.md", direct)
        self.assertIn("/bundle-a/leaf.md", recursive)

    def test_concept_index_structure_is_not_in_connections_report(self):
        target = self.concept()
        topic_index = load_document(self.root / "bundle-a/index.md")
        graph = collect_connections(self.root, topic_index)
        paths = {connection.target for connection in graph.connections}
        self.assertNotIn(target.resolve(), paths)
        self.assertNotIn((self.root / "bundle-a/other.md").resolve(), paths)

    def test_read_directory_targets_concept_index(self):
        documents = expand_read(self.root, [Path("bundle-a")])
        self.assertEqual(documents[0].path, self.root / "bundle-a/index.md")

    def test_valid_concept_has_no_findings(self):
        document = load_document(self.concept())
        as_of = datetime(2024, 1, 11, tzinfo=timezone.utc)
        self.assertEqual(verify(self.root, document, as_of), [])

    def test_verify_reports_missing_required_concept_metadata(self):
        path = self.concept()
        path.write_text(
            path.read_text(encoding="utf-8").replace("title: Target\ndescription: Target concept.\n", ""),
            encoding="utf-8",
        )
        findings = self.verify_path(path)
        self.assertEqual(
            {finding.field for finding in findings},
            {"title", "description"},
        )

    def test_verify_reports_missing_required_reference_metadata(self):
        path = self.root / "sources/example.com/source.md"
        text = path.read_text(encoding="utf-8")
        for line in (
            "resource: https://example.com/source\n",
            "resource_type: Webpage\n",
            "timestamp: 2024-01-01T00:00:00Z\n",
        ):
            text = text.replace(line, "")
        path.write_text(text, encoding="utf-8")
        findings = self.verify_path(path)
        self.assertEqual(
            {finding.field for finding in findings},
            {"resource", "resource_type", "timestamp"},
        )

    def test_verify_requires_http_or_https_resource_url(self):
        path = self.root / "sources/example.com/source.md"
        original = path.read_text(encoding="utf-8")
        invalid_resources = (
            "file:///mnt/f/source.md",
            "mailto:source@example.com",
            "relative/source.md",
            "https://",
            "https://[broken",
            "https://example.com:bad/source",
            "https://exa mple.com/source",
        )
        for resource in invalid_resources:
            with self.subTest(resource=resource):
                path.write_text(
                    original.replace("https://example.com/source", resource),
                    encoding="utf-8",
                )
                self.assertTrue(any(finding.field == "resource" for finding in self.verify_path(path)))
        path.write_text(
            original.replace("https://example.com/source", "http://example.com/source"),
            encoding="utf-8",
        )
        self.assertFalse(any(finding.field == "resource" for finding in self.verify_path(path)))

    def test_markdown_targets_only_extracts_internal_markdown(self):
        targets = list(
            markdown_targets(
                """[Full][source] [Collapsed][] [Shortcut]
<https://example.org/source> <agent@example.org>

[source]: /sources/example.com/source.md
[collapsed]: </bundle-a/other.md> "Title"
[shortcut]: /bundle-a/index.md
"""
            )
        )
        self.assertEqual(
            targets,
            [
                "/sources/example.com/source.md",
                "/bundle-a/other.md",
                "/bundle-a/index.md",
            ],
        )

    def test_markdown_targets_ignores_fences_and_images(self):
        targets = list(
            markdown_targets(
                """[Visible][source]

````markdown
[Inline](https://example.org/inline)
[Reference][hidden]
<https://example.org/autolink>
[hidden]: https://example.org/hidden
```
[Still fenced](https://example.org/still-fenced)
````

~~~
[Other](https://example.org/other)
~~~

![Inline image](<https://example.org/image.png>)
![Reference image][source]
![Shortcut image]

[source]: /sources/example.com/source.md
[Shortcut image]: https://example.org/shortcut.png
"""
            )
        )
        self.assertEqual(
            targets,
            ["/sources/example.com/source.md"],
        )

    def test_markdown_targets_excludes_nested_external_url(self):
        targets = list(markdown_targets("[Source](<https://example.org/source>)"))
        self.assertEqual(targets, [])

    def test_verify_ignores_link_like_text_in_fenced_code(self):
        path = self.concept(
            body="""See [source](/sources/example.com/source.md).

```markdown
[External](https://example.org)
<https://example.org/other>
```
"""
        )
        self.assertEqual(self.verify_path(path), [])

    def test_verify_accepts_repeated_reference_style_link(self):
        path = self.concept(
            body="""See [first claim][source] and [second claim][source].

[source]: /sources/example.com/source.md
"""
        )
        self.assertEqual(self.verify_path(path), [])

    def test_zero_confidence_is_allowed_when_confidence_is_not_required(self):
        document = load_document(self.concept(body="Unsupported claim."))
        self.assertEqual(
            self.verify_path(document.path),
            [],
        )

    def test_root_option_accepts_tree_root(self):
        args = parser().parse_args(["verify", "bundle-a/target.md", "--root", str(self.root)])
        self.assertEqual(args.root, self.root)

    def test_confidence_accepts_all_flag(self):
        args = parser().parse_args(
            [
                "confidence",
                "bundle-a/target.md",
                "--root",
                str(self.root),
                "--all",
            ]
        )
        self.assertTrue(args.all)

    def test_read_accepts_multiple_documents(self):
        args = parser().parse_args(
            [
                "read",
                "bundle-a/target.md",
                "bundle-a/other.md",
                "--root",
                str(self.root),
            ]
        )
        self.assertEqual(
            args.documents,
            [Path("bundle-a/target.md"), Path("bundle-a/other.md")],
        )

    def test_concept_may_link_across_bundles(self):
        self.write(
            "bundle-b/index.md",
            """---
type: Concept
title: Bundle B
description: Cross-bundle topic index.
tags: [bundle-b, test]
history:
  created: 2024-01-01T00:00:00Z
  updates: []
---
""",
        )
        self.write(
            "bundle-b/concept.md",
            """---
type: Concept
title: Cross-bundle concept
description: Concept in another bundle.
tags: [bundle-b, test]
history:
  created: 2024-01-01T00:00:00Z
  updates: []
---
""",
        )
        document = load_document(
            self.concept(body="See [cross-bundle topic](/bundle-b/index.md) and [source](/sources/example.com/source.md).")
        )
        as_of = datetime(2024, 1, 11, tzinfo=timezone.utc)
        self.assertEqual(verify(self.root, document, as_of), [])
        graph = collect_connections(self.root, document)
        self.assertIn(
            (self.root / "bundle-b/index.md").resolve(),
            graph.concept_links[document.path.resolve()],
        )

    def test_reference_may_link_within_sources_directory(self):
        reference = self.write(
            "sources/example.com/related.md",
            """---
type: Reference
title: Related reference
description: Reference with an internal link.
tags: [sources, example.com, test]
resource: https://example.com/related
resource_type: Webpage
timestamp: 2024-01-01T00:00:00Z
---
See [source](/sources/example.com/source.md).
""",
        )
        findings = self.verify_path(reference)
        self.assertEqual(findings, [])

    def test_reference_index_contents_accept_reference_style_link(self):
        index = self.root / "sources/example.com/index.md"
        index.write_text(
            index.read_text(encoding="utf-8").replace(
                "- [Source](source.md)",
                "- [Source][source]\n\n[source]: source.md",
            ),
            encoding="utf-8",
        )
        self.assertEqual(self.verify_path(index), [])

    def test_reference_index_abstract_allows_any_external_directory_link(self):
        index = self.root / "sources/example.com/index.md"
        index.write_text(
            index.read_text(encoding="utf-8").replace(
                "Example domain abstract.",
                "See [concept](/bundle-a/other.md).",
            ),
            encoding="utf-8",
        )
        self.assertEqual(self.verify_path(index), [])

    def test_reference_index_rejects_abstract_definition_in_contents(self):
        index = self.root / "sources/example.com/index.md"
        index.write_text(
            index.read_text(encoding="utf-8").replace(
                "Example domain abstract.",
                "See [concept][other].",
            )
            + "\n[other]: /bundle-a/other.md\n",
            encoding="utf-8",
        )
        self.assertTrue(self.verify_path(index))

    def test_reference_index_abstract_allows_same_bundle_sibling_link(self):
        self.write(
            "sources/other.example/index.md",
            """---
type: Reference
title: Other domain
description: Complete other.example source.
tags: [sources, other.example, test]
resource: https://other.example/
resource_type: Website
timestamp: 2024-01-01T00:00:00Z
---
Other domain abstract.
""",
        )
        sibling = self.write(
            "sources/other.example/source.md",
            """---
type: Reference
title: Other source
description: Persistent other source.
tags: [sources, other.example, test]
resource: https://other.example/source
resource_type: Webpage
timestamp: 2024-01-01T00:00:00Z
---
Other source abstract.
""",
        )
        index = self.root / "sources/example.com/index.md"
        index.write_text(
            index.read_text(encoding="utf-8").replace(
                "Example domain abstract.",
                "See [other source](/sources/other.example/source.md).",
            ),
            encoding="utf-8",
        )
        self.assertTrue(sibling.exists())
        self.assertEqual(self.verify_path(index), [])

    def test_command_requires_execution_fields(self):
        command = self.write(
            "sources/example.com/command.md",
            """---
type: Reference
reference_type: Command
title: Command
description: Sanctioned command.
tags: [sources, example.com, test]
resource: https://example.com/command
resource_type: Webpage
timestamp: 2024-01-01T00:00:00Z
---
Command reference.
""",
        )
        fields = {finding.field for finding in self.verify_path(command)}
        self.assertTrue({"runtime", "command", "receipt", "attester.command"} <= fields)

    def test_computation_requires_commands_and_attestation_fields(self):
        computation = self.write(
            "sources/example.com/computation.md",
            """---
type: Reference
reference_type: Computation
title: Computation
description: Sanctioned computation.
tags: [sources, example.com, test]
resource: https://example.com/computation
resource_type: Webpage
timestamp: 2024-01-01T00:00:00Z
commands:
  - runtime: ""
attester: {}
---
Computation reference.
""",
        )
        fields = {finding.field for finding in self.verify_path(computation)}
        self.assertTrue(
            {
                "commands",
                "commands[0].runtime",
                "commands[0].command",
                "receipt",
                "attester.command",
            }
            <= fields
        )

    def test_valid_command_and_computation_subtypes(self):
        command = self.write(
            "sources/example.com/command.md",
            """---
type: Reference
reference_type: Command
title: Command
description: Sanctioned command.
tags: [sources, example.com, test]
resource: https://example.com/source
resource_type: Webpage
timestamp: 2024-01-01T00:00:00Z
runtime: bash
command: run-query
receipt: [result]
attester:
  command: check-query
---
Command reference.
""",
        )
        computation = self.write(
            "sources/example.com/computation.md",
            """---
type: Reference
reference_type: Computation
title: Computation
description: Sanctioned computation.
tags: [sources, example.com, test]
resource: https://example.com/source
resource_type: Webpage
timestamp: 2024-01-01T00:00:00Z
commands:
  - runtime: bash
    command: run-query
  - runtime: bash
    command: summarize-query
receipt: [result]
attester:
  command: check-query
---
Computation reference.
""",
        )
        self.assertEqual(self.verify_path(command), [])
        self.assertEqual(self.verify_path(computation), [])

    def test_package_contents_allow_sources_and_computations(self):
        package = self.write(
            "tools/widget/index.md",
            """---
type: Reference
reference_type: Tool
title: Widget package
description: Installed Widget package.
tags: [tools, widget, test]
resource: https://example.com/source
resource_type: Webpage
timestamp: 2024-01-01T00:00:00Z
---
Widget package abstract.

---

# Contents

- [Compute Widget state](state.md)
""",
        )
        computation = self.write(
            "tools/widget/state.md",
            """---
type: Reference
reference_type: Computation
title: Compute Widget state
description: Computes Widget state.
tags: [tools, widget, test]
resource: https://example.com/source
resource_type: Webpage
timestamp: 2024-01-01T00:00:00Z
commands:
  - runtime: bash
    command: widget-state
  - runtime: bash
    command: summarize-widget-state
receipt: [result]
attester:
  command: check-widget-state
---
Computation reference.
""",
        )
        self.assertEqual(self.verify_path(package), [])
        self.assertEqual(self.verify_path(computation), [])


class TypedIndexTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "ontology.ttl").write_text("", encoding="utf-8")
        self.index = self.root / "topic/index.md"
        self.index.parent.mkdir()
        self.index.write_text(
            "---\ntype: Concept\ntitle: Topic\n"
            "description: Groups test concepts.\ntags: [topic, test]\n"
            "history:\n  created: 2024-01-01T00:00:00Z\n"
            "  updates: []\n---\nTopic body.\n\n---\n\n"
            "# Contents\n\n- [Child](child.md)\n",
            encoding="utf-8",
        )
        (self.index.parent / "child.md").write_text(
            "---\ntype: Concept\ntitle: Child\n"
            "description: Child concept.\ntags: [topic, test]\n"
            "history:\n  created: 2024-01-01T00:00:00Z\n"
            "  updates: []\n---\n",
            encoding="utf-8",
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_read_appends_contents_only_for_explicit_index(self):
        explicit = render_read(
            self.root,
            expand_read(self.root, [Path("topic")]),
        )
        child = render_read(self.root, expand_read(self.root, [Path("topic/child.md")]))
        self.assertIn("# Contents", explicit)
        self.assertNotIn("# Contents", child)
        self.assertIn("Topic body.", child)

    def test_read_accepts_navigation_index_without_frontmatter(self):
        navigation = self.root / "navigation/index.md"
        navigation.parent.mkdir()
        navigation.write_text(
            "# Navigation\n\n- [Topic](../topic/)\n",
            encoding="utf-8",
        )
        output = render_read(
            self.root,
            expand_read(self.root, [Path("navigation")]),
        )
        self.assertIn("# /navigation/index.md", output)
        self.assertIn("# Navigation", output)

    def test_read_accepts_typed_index_without_abstract(self):
        index = self.root / "empty/index.md"
        index.parent.mkdir()
        index.write_text(
            "---\ntype: Concept\ntitle: Empty\n"
            "description: Empty topic.\ntags: [empty, test]\n"
            "history:\n  created: 2024-01-01T00:00:00Z\n"
            "  updates: []\n---\n\n---\n\n# Contents\n",
            encoding="utf-8",
        )
        output = render_read(
            self.root,
            expand_read(self.root, [Path("empty")]),
        )
        self.assertIn("# /empty/index.md", output)
        self.assertIn("# Contents", output)

class NestedAncestorReadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.write(
            "index.md",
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
# Test tree
""",
        )
        self.write(
            "ontology.ttl",
            """@prefix ex: <https://example.org/knowledge/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:test a owl:Class ; rdfs:label "test" .
""",
        )
        self.write("sources/index.md", "# Sources\n")
        self.write("tools/index.md", "# Tools\n")

        self.write_concept(
            "topic/index.md",
            "Topic",
            "Topic abstract.",
            [("Nested", "nested/index.md")],
        )
        self.write_concept(
            "topic/nested/index.md",
            "Nested",
            "Nested abstract.",
            [("Deep", "deep/index.md")],
        )
        self.write_concept(
            "topic/nested/deep/index.md",
            "Deep",
            "Deep abstract.",
            [("Leaf", "leaf.md"), ("Other", "other.md")],
        )
        self.write_concept("topic/nested/deep/leaf.md", "Leaf", "Leaf body.")
        self.write_concept("topic/nested/deep/other.md", "Other", "Other leaf body.")

        self.write_reference(
            "sources/example.com/index.md",
            "Example domain",
            "Example domain abstract.",
            "https://example.com/",
            "Website",
            [("Nested", "nested/index.md")],
        )
        self.write_reference(
            "sources/example.com/nested/index.md",
            "Nested source",
            "Nested source abstract.",
            "https://example.com/nested",
            "Website",
            [("Deep", "deep/index.md")],
        )
        self.write_reference(
            "sources/example.com/nested/deep/index.md",
            "Deep source",
            "Deep source abstract.",
            "https://example.com/nested/deep",
            "Website",
            [("Page", "page.md"), ("Other", "other.md")],
        )
        self.write_reference(
            "sources/example.com/nested/deep/page.md",
            "Page",
            "Nested page body.",
            "https://example.com/nested/deep/page",
        )
        self.write_reference(
            "sources/example.com/nested/deep/other.md",
            "Other page",
            "Other nested page body.",
            "https://example.com/nested/deep/other",
        )

        self.write_reference(
            "tools/widget/index.md",
            "Widget",
            "Widget abstract.",
            "https://example.com/widget",
            "Website",
            [("Nested", "nested/index.md")],
        )
        self.write_reference(
            "tools/widget/nested/index.md",
            "Nested tool",
            "Nested tool abstract.",
            "https://example.com/widget/nested",
            "Website",
            [("Command", "command.md")],
        )
        self.write_reference(
            "tools/widget/nested/command.md",
            "Command",
            "Nested command body.",
            "https://example.com/widget/nested/command",
        )

        output = StringIO()
        with redirect_stdout(output):
            status = main(["validate", "--root", str(self.root)])
        self.assertEqual(status, 0, output.getvalue())

    def write(self, relative, content):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def write_concept(self, relative, title, body, children=()):
        path = Path(relative)
        parts = path.parent.parts
        tags = [*parts, "test"]
        lines = ["---", "type: Concept"]
        if path.name == "index.md":
            lines.append(f"topic_tag: {parts[-1]}")
        lines.extend(
            [
                f"title: {title}",
                f"description: {title} description.",
                f"tags: [{', '.join(tags)}]",
                "history:",
                "  created: 2024-01-01T00:00:00Z",
                "  updates: []",
                "---",
                body,
            ]
        )
        if children:
            lines.extend(["", "---", "", "# Contents", ""])
            lines.extend(
                f"- [{child_title}]({child_target})"
                for child_title, child_target in children
            )
        self.write(relative, "\n".join(lines) + "\n")
        if path.name == "index.md":
            topic = parts[-1]
            iri = f"https://example.org/knowledge/{topic}"
            module = (
                "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
                "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
                "@prefix sk: <urn:shmitty:knowledge:> .\n"
                f'<{iri}> a owl:Class ; rdfs:label "{topic}" .\n'
            )
            if len(parts) > 1:
                parent = parts[-2]
                module += (
                    f"<{iri}> rdfs:subClassOf "
                    f"<https://example.org/knowledge/{parent}> .\n"
                    "[] a owl:Axiom ; "
                    f"owl:annotatedSource <{iri}> ; "
                    "owl:annotatedProperty rdfs:subClassOf ; "
                    f"owl:annotatedTarget <https://example.org/knowledge/{parent}> ; "
                    'sk:role "Shared" .\n'
                )
            self.write(str(path.parent / "ontology.ttl"), module)

    def write_reference(
        self,
        relative,
        title,
        body,
        resource,
        resource_type="Webpage",
        children=(),
    ):
        path = Path(relative)
        tags = [*path.parent.parts, "test"]
        lines = [
            "---",
            "type: Reference",
            f"title: {title}",
            f"description: {title} description.",
            f"tags: [{', '.join(tags)}]",
            f"resource: {resource}",
            f"resource_type: {resource_type}",
            "timestamp: 2024-01-01T00:00:00Z",
            "---",
            body,
        ]
        if children:
            lines.extend(["", "---", "", "# Contents", ""])
            lines.extend(
                f"- [{child_title}]({child_target})"
                for child_title, child_target in children
            )
        self.write(relative, "\n".join(lines) + "\n")

    def cli_read(self, documents):
        output = StringIO()
        with redirect_stdout(output):
            status = main(["read", *documents, "--root", str(self.root)])
        self.assertEqual(status, 0)
        return output.getvalue()

    def mcp_read(self, client, request_id, documents):
        response = call_tool(
            client,
            request_id,
            "knowledge_read",
            {"root": str(self.root), "documents": documents},
        )
        self.assertNotIn("error", response)
        result = response["result"]
        self.assertFalse(result.get("isError", False), result)
        return "".join(block["text"] for block in result["content"])

    def assert_report(self, text, expected_paths, content_paths=()):
        sections = []
        current_path = None
        current_body = []
        for line in text.splitlines():
            if line.startswith("# /"):
                if current_path is not None:
                    sections.append((current_path, "\n".join(current_body)))
                current_path = line[2:]
                current_body = []
            else:
                current_body.append(line)
        if current_path is not None:
            sections.append((current_path, "\n".join(current_body)))
        self.assertEqual([path for path, _ in sections], expected_paths)
        for path, body in sections:
            if path in content_paths:
                self.assertIn("# Contents", body)
            else:
                self.assertNotIn("# Contents", body)

    def test_nested_concept_ancestor_batches_on_cli_and_mcp(self):
        single = ["topic/nested/deep/leaf.md"]
        batch = ["topic/nested/deep/leaf.md", "topic/nested/deep/other.md"]
        ancestor_after_descendant = [
            "topic/nested/deep/leaf.md",
            "topic/nested/deep/other.md",
            "topic/nested/index.md",
        ]
        cases = [
            (
                single,
                [
                    "/topic/index.md",
                    "/topic/nested/index.md",
                    "/topic/nested/deep/index.md",
                    "/topic/nested/deep/leaf.md",
                ],
                set(),
            ),
            (
                batch,
                [
                    "/topic/index.md",
                    "/topic/nested/index.md",
                    "/topic/nested/deep/index.md",
                    "/topic/nested/deep/leaf.md",
                    "/topic/nested/deep/other.md",
                ],
                set(),
            ),
            (
                ancestor_after_descendant,
                [
                    "/topic/index.md",
                    "/topic/nested/index.md",
                    "/topic/nested/deep/index.md",
                    "/topic/nested/deep/leaf.md",
                    "/topic/nested/deep/other.md",
                ],
                {"/topic/nested/index.md"},
            ),
        ]
        client = McpClient()
        try:
            initialize(client)
            request_id = 2
            for documents, expected_paths, content_paths in cases:
                with self.subTest(documents=documents):
                    cli = self.cli_read(documents)
                    mcp = self.mcp_read(client, request_id, documents)
                    request_id += 1
                    self.assert_report(cli, expected_paths, content_paths)
                    self.assert_report(mcp, expected_paths, content_paths)
                    self.assertEqual(cli, mcp)
        finally:
            client.close()

    def test_nested_reference_ancestor_batches_on_cli_and_mcp(self):
        source_ancestors = [
            "/sources/example.com/index.md",
            "/sources/example.com/nested/index.md",
            "/sources/example.com/nested/deep/index.md",
        ]
        tool_ancestors = [
            "/tools/widget/index.md",
            "/tools/widget/nested/index.md",
        ]
        cases = [
            (
                ["sources/example.com/nested/deep/page.md"],
                [*source_ancestors, "/sources/example.com/nested/deep/page.md"],
                set(),
            ),
            (
                [
                    "sources/example.com/nested/deep/page.md",
                    "sources/example.com/nested/deep/other.md",
                ],
                [
                    *source_ancestors,
                    "/sources/example.com/nested/deep/page.md",
                    "/sources/example.com/nested/deep/other.md",
                ],
                set(),
            ),
            (
                [
                    "sources/example.com/nested/deep/page.md",
                    "sources/example.com/nested/deep/other.md",
                    "sources/example.com/nested/index.md",
                ],
                [
                    *source_ancestors,
                    "/sources/example.com/nested/deep/page.md",
                    "/sources/example.com/nested/deep/other.md",
                ],
                {"/sources/example.com/nested/index.md"},
            ),
            (
                [
                    "tools/widget/nested/command.md",
                    "tools/widget/index.md",
                ],
                [*tool_ancestors, "/tools/widget/nested/command.md"],
                {"/tools/widget/index.md"},
            ),
        ]
        client = McpClient()
        try:
            initialize(client)
            request_id = 2
            for documents, expected_paths, content_paths in cases:
                with self.subTest(documents=documents):
                    cli = self.cli_read(documents)
                    mcp = self.mcp_read(client, request_id, documents)
                    request_id += 1
                    self.assert_report(cli, expected_paths, content_paths)
                    self.assert_report(mcp, expected_paths, content_paths)
                    self.assertEqual(cli, mcp)
        finally:
            client.close()


if __name__ == "__main__":
    unittest.main()
