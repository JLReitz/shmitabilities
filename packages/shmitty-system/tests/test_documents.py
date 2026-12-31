"""Document authoring boundaries from shmitty-knowledge."""

import json

import pytest

from knowledge_cli.document import load_document
from knowledge_cli.index_validation import validate_and_publish
from knowledge_cli.paths import markdown_targets
from knowledge_cli.reading import expand_read
from knowledge_cli.validation import link_findings
from report_fixture import knowledge_root


@pytest.mark.parametrize("destination", [
    "[site](https://example.org/doc.md)", "<agent@example.org>",
    "<https://example.org>", "[folder](topic/)", "[asset](plot.png)",
    "[part](target.md#part)", "![image](plot.png)", "[text](notes.txt)",
])
def test_excludes_non_document_targets(destination):
    body = f"[ok](local.md) {destination}"

    assert list(markdown_targets(body)) == ["local.md"]


@pytest.mark.parametrize("link", [
    "[site](https://example.org/doc.md)", "<agent@example.org>",
    "<https://example.org>", "![image](https://example.org/image.png)",
    "[folder](/sources/example.com/)", "[bad](notes.txt)",
    "[part](target.md#part)",
    "[empty]()", "![empty]()",
])
def test_forbidden_destinations_produce_findings(knowledge_root, link):
    (knowledge_root / "topic/notes.txt").write_text("notes", encoding="utf-8")
    doc = load_document(knowledge_root / "topic/target.md")
    assert not link_findings(knowledge_root, doc, references_only=False)

    findings = link_findings(knowledge_root, doc, references_only=False, link_text=link)

    assert findings


@pytest.mark.parametrize("image", [
    "![Plot](plot.png)", "![Plot][plot]\n\n[plot]: plot.png",
])
def test_local_image_is_not_a_document_link(knowledge_root, image):
    path = knowledge_root / "topic/target.md"
    (path.parent / "plot.png").write_bytes(b"image")
    with path.open("a", encoding="utf-8") as stream:
        stream.write(image + "\n")

    outcome = validate_and_publish(knowledge_root)

    assert outcome.published, outcome.report
    assert "plot.png" not in list(markdown_targets(load_document(path).body))


@pytest.mark.parametrize("target", ["index.md", "target.md"])
@pytest.mark.parametrize("source", ["detail.md", "index.md"])
def test_ancestor_concepts_are_forbidden(knowledge_root, source, target):
    nested = knowledge_root / "topic/nested"
    nested.mkdir()
    path = nested / source
    path.write_text("---\ntype: Concept\ntags: [topic, nested, test]\n---\nBody.\n")
    doc = load_document(path)
    outside = "[peer](/topic/peer/item.md)"
    peer = nested.parent / "peer/item.md"
    peer.parent.mkdir()
    peer.write_text("---\ntype: Concept\ntags: [topic, peer, test]\n---\nPeer.\n")
    options = {"references_only": False, "forbidden_directory": nested if source == "index.md" else None}
    assert not link_findings(knowledge_root, doc, link_text=outside, **options)

    findings = link_findings(knowledge_root, doc, link_text=f"[ancestor](../{target})", **options)

    assert findings


def test_root_level_concept_link_is_allowed(knowledge_root):
    root_concept = knowledge_root / "device.md"
    root_concept.write_text(
        "---\ntype: Concept\ntags: [topic, test]\n---\nRoot-level device.\n",
        encoding="utf-8",
    )
    nested = knowledge_root / "topic/nested"
    nested.mkdir()
    path = nested / "detail.md"
    path.write_text("---\ntype: Concept\ntags: [topic, nested, test]\n---\nBody.\n")
    doc = load_document(path)

    findings = link_findings(
        knowledge_root,
        doc,
        references_only=False,
        link_text="[device](/device.md)",
    )

    assert not findings


@pytest.mark.parametrize("value", ['"true"', "1", "null", "yes-please"])
def test_policy_rejects_non_booleans(knowledge_root, value):
    path = knowledge_root / "index.md"
    path.write_text(path.read_text().replace("investment:", f"confidence:\n  required: {value}\ninvestment:"))

    result = validate_and_publish(knowledge_root)

    assert not result.valid
    assert not result.published


@pytest.mark.parametrize(("value", "valid"), [
    ("true", False),
    ("false", True),
    (None, True),
])
def test_confidence_policy_controls_zero_confidence(knowledge_root, value, valid):
    unsupported = knowledge_root / "topic/unsupported.md"
    unsupported.write_text(
        """---
type: Concept
title: Unsupported
description: Concept without supporting evidence.
tags: [topic, test]
history:
  created: 2026-01-01T00:00:00Z
  updates: []
---
No supporting link.
""",
        encoding="utf-8",
    )
    topic_index = knowledge_root / "topic/index.md"
    topic_index.write_text(
        topic_index.read_text(encoding="utf-8").replace(
            "- [Target](target.md)",
            "- [Target](target.md)\n- [Unsupported](unsupported.md)",
        ),
        encoding="utf-8",
    )
    if value is not None:
        root_index = knowledge_root / "index.md"
        root_index.write_text(
            root_index.read_text(encoding="utf-8").replace(
                "investment:",
                f"confidence:\n  required: {value}\ninvestment:",
            ),
            encoding="utf-8",
        )

    result = validate_and_publish(knowledge_root)

    assert result.valid is valid
    assert result.published is valid
    if value == "true":
        assert any(
            len(row) == 4
            and row[:3] == ["topic/unsupported.md", "confidence", "error"]
            and row[3].strip()
            for row in (
                line.split("\t") for line in result.report.splitlines()
            )
        )


def test_true_confidence_policy_accepts_positive_concepts(knowledge_root):
    topic_index = knowledge_root / "topic/index.md"
    topic_index.write_text(
        topic_index.read_text(encoding="utf-8").replace(
            "Test topic abstract.",
            "Test topic abstract with [support](/sources/example.com/page.md).",
        ),
        encoding="utf-8",
    )
    root_index = knowledge_root / "index.md"
    root_index.write_text(
        root_index.read_text(encoding="utf-8").replace(
            "investment:",
            "confidence:\n  required: true\ninvestment:",
        ),
        encoding="utf-8",
    )

    result = validate_and_publish(knowledge_root)

    assert result.valid, result.report
    assert result.published


@pytest.mark.parametrize("duplicate", [
    "title: Initial\ntitle: Target",
    "history:\n  created: 2026-01-01T00:00:00Z\n  created: 2026-01-02T00:00:00Z\n  updates: []",
], ids=["top-level", "nested"])
def test_duplicate_keys_preserve_last_publication(knowledge_root, duplicate):
    assert validate_and_publish(knowledge_root).published
    index = knowledge_root / "index.json"
    before = index.read_bytes()
    path = knowledge_root / "topic/target.md"
    text = path.read_text(encoding="utf-8")
    if duplicate.startswith("title:"):
        text = text.replace("title: Target", duplicate)
    else:
        text = text.replace(
            "history:\n  created: 2026-01-01T00:00:00Z\n  updates: []",
            duplicate,
        )
    path.write_text(text, encoding="utf-8")

    result = validate_and_publish(knowledge_root)

    assert not result.valid
    assert not result.published
    assert index.read_bytes() == before


def test_distinct_mappings_may_reuse_keys(knowledge_root):
    path = knowledge_root / "topic/target.md"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "title: Target",
            "title: Target\nextensions:\n  first:\n    title: One\n  second:\n    title: Two",
        ),
        encoding="utf-8",
    )

    result = validate_and_publish(knowledge_root)

    assert result.valid, result.report
    assert result.published


def test_abstract_uses_definition_in_its_own_section(knowledge_root):
    index = knowledge_root / "sources/example.com/index.md"
    index.write_text(
        index.read_text(encoding="utf-8").replace(
            "Example source abstract.",
            "See [target][target].\n\n[target]: /topic/target.md",
        ),
        encoding="utf-8",
    )

    result = validate_and_publish(knowledge_root)

    assert result.valid, result.report
    assert result.published


def test_abstract_local_link_to_external_reference_is_published(knowledge_root):
    external = knowledge_root / "tools/other"
    external.mkdir()
    (external / "index.md").write_text(
        """---
type: Reference
title: Other tool
description: Other tool reference.
tags: [tools, other, test]
resource: https://example.org/other
resource_type: Website
timestamp: 2026-01-01T00:00:00Z
---
Other abstract.

---

# Contents

- [Page](page.md)
""",
        encoding="utf-8",
    )
    target = external / "page.md"
    target.write_text(
        """---
type: Reference
title: Other page
description: External Reference page.
tags: [tools, other, test]
resource: https://example.org/other/page
resource_type: Webpage
timestamp: 2026-01-01T00:00:00Z
---
Other page body.
""",
        encoding="utf-8",
    )
    index = knowledge_root / "sources/example.com/index.md"
    index.write_text(
        index.read_text(encoding="utf-8").replace(
            "Example source abstract.",
            "See [external][reference].\n\n[reference]: /tools/other/page.md",
        ),
        encoding="utf-8",
    )

    result = validate_and_publish(knowledge_root)

    assert result.valid, result.report
    assert result.published
    published = json.loads((knowledge_root / "index.json").read_text(encoding="utf-8"))
    assert {
        "file": "tools/other/page.md",
        "origin": "authored",
        "predicate": "links",
        "basis": "Markdown link",
    } in published["documents"]["sources/example.com/index.md"]["outbound"]


@pytest.mark.parametrize("link", ["[target][target]", "![target][target]"])
def test_abstract_definition_below_separator_is_rejected(knowledge_root, link):
    index = knowledge_root / "sources/example.com/index.md"
    index.write_text(
        index.read_text(encoding="utf-8")
        .replace("Example source abstract.", f"See {link}.")
        .replace(
            "- [Page](page.md)",
            "- [Page](page.md)\n\n[target]: /topic/target.md",
        ),
        encoding="utf-8",
    )

    result = validate_and_publish(knowledge_root)

    assert not result.valid
    assert not result.published


@pytest.mark.parametrize(("folder", "kind"), [
    ("plants", "Concept"), ("sources/site", "Reference"), ("tools/widget", "Reference")
])
def test_ancestors_precede_shared_descendants_once(tmp_path, folder, kind):
    outer = tmp_path / folder
    inner = outer / "nested"
    inner.mkdir(parents=True)
    paths = [outer / "index.md", inner / "index.md", inner / "a.md", inner / "b.md"]
    for path in paths:
        body = "Abstract.\n\n---\n\nContents" if path.name == "index.md" else "Body."
        path.write_text(f"---\ntype: {kind}\n---\n{body}\n")

    result = expand_read(tmp_path, [paths[2], paths[3], paths[1]])

    assert [doc.path for doc in result] == paths
    assert not result[0].contents
    assert result[1].contents.strip() == "Contents"
