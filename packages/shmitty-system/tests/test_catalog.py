"""Parsed knowledge catalog and dependency behavior."""


import pytest
from knowledge_cli import catalog
from knowledge_cli.catalog import (
    build_catalog,
    dependency,
    dependency_fingerprints,
    invalidation_closure,
    unit_dependency,
)
from knowledge_cli.index_format import (
    INDEX_FORMAT,
    FormatIdentifiers,
    KnowledgeIndex,
    StoredFinding,
    ValidationUnit,
)


@pytest.fixture
def knowledge_root(tmp_path):
    root = tmp_path / "knowledge"
    _write(
        root / "index.md",
        """---
knowledge_format_version: "1.0"
---
# Knowledge
""",
    )
    _write(
        root / "topic" / "index.md",
        """---
type: Concept
title: Topic
description: Topic description.
tags: [topic, test]
history:
  created: 2026-01-01T00:00:00Z
  updates: []
---
Topic abstract.

---

# Contents

- [Item](item.md)
""",
    )
    _write(
        root / "topic" / "item.md",
        """---
type: Concept
title: Item
description: Item description.
tags: [topic, test]
history:
  created: 2026-01-01T00:00:00Z
  updates: []
---
Item body links to [Topic](index.md).
""",
    )
    _write(root / "ontology.ttl", "@prefix ex: <https://example.org/> .\n")
    _write(root / "sources" / "index.md", "# Sources\n")
    _write(root / "tools" / "index.md", "# Tools\n")
    _write(root / "topic" / "log.md", "# Log\n")
    return root


def _write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _index(catalog_value, parser=catalog.PARSER_FORMAT, units=None):
    return KnowledgeIndex(
        formats=FormatIdentifiers(
            INDEX_FORMAT,
            parser,
            "knowledge-evaluator/2",
            "sha256:policy",
        ),
        sources=catalog_value.sources,
        parsed_documents=catalog_value.documents,
        documents={},
        tag_to_files={},
        validation_units=units or {},
        ontology_snapshots={},
    )


def test_catalog_records_are_deterministic(knowledge_root):
    first = build_catalog(knowledge_root)
    second = build_catalog(knowledge_root)

    assert first == second


def test_catalog_source_hash_tracks_unrelated_prose(knowledge_root):
    first = build_catalog(knowledge_root)
    previous = _index(first)
    before = first.sources["topic/item.md"]
    item = first.documents["topic/item.md"]
    topic = first.documents["topic/index.md"]
    assert item.links
    assert topic.structural_targets

    path = knowledge_root / "topic" / "item.md"
    path.write_text(
        path.read_text(encoding="utf-8") + "\nUnrelated prose.\n",
        encoding="utf-8",
    )

    second = build_catalog(knowledge_root, previous)
    fresh = build_catalog(knowledge_root)
    after = second.sources["topic/item.md"]

    assert second == fresh
    assert after.content_hash != before.content_hash
    assert after.components == before.components
    assert second.documents["topic/item.md"].links == item.links
    assert second.documents["topic/item.md"].structural_targets == item.structural_targets
    assert second.documents["topic/index.md"].structural_targets == topic.structural_targets


def test_catalog_fingerprints_support_documents_without_parsing_them(
    knowledge_root,
):
    result = build_catalog(knowledge_root)

    assert {
        "index.md",
        "sources/index.md",
        "tools/index.md",
        "topic/log.md",
    }.issubset(result.sources)
    assert set(result.documents) == {"topic/index.md", "topic/item.md"}


def test_catalog_reuses_byte_identical_record_after_move(knowledge_root, monkeypatch):
    first = build_catalog(knowledge_root)
    previous = _index(first)
    source = knowledge_root / "topic" / "item.md"
    destination = knowledge_root / "topic" / "moved.md"
    source.rename(destination)

    def unexpected_parse(path):
        raise AssertionError(f"unexpected parse: {path}")

    monkeypatch.setattr(catalog, "load_document", unexpected_parse)

    second = build_catalog(knowledge_root, previous)

    moved = second.documents["topic/moved.md"]
    original = first.documents["topic/item.md"]
    assert moved.path == "topic/moved.md"
    assert moved.content_hash == original.content_hash
    assert moved.metadata == original.metadata


def test_component_fingerprints_change_only_for_changed_inputs(knowledge_root):
    first = build_catalog(knowledge_root)
    previous = _index(first)
    before = first.sources["topic/index.md"].components
    topic = first.documents["topic/index.md"]
    assert topic.links
    assert topic.structural_targets
    path = knowledge_root / "topic" / "index.md"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "tags: [topic, test]",
            "tags: [topic, changed]",
        ),
        encoding="utf-8",
    )

    second = build_catalog(knowledge_root, previous)
    fresh = build_catalog(knowledge_root)

    after = second.sources["topic/index.md"].components
    document = second.documents["topic/index.md"]
    assert second == fresh
    assert document.tags != topic.tags
    assert after["tags"] != before["tags"]
    assert after["metadata"] == before["metadata"]
    assert after["links"] == before["links"]
    assert after["structure"] == before["structure"]
    assert after["history"] == before["history"]
    assert after["path"] == before["path"]
    assert document.links == topic.links
    assert document.structural_targets == topic.structural_targets
    assert second.documents["topic/item.md"] == first.documents["topic/item.md"]


def test_invalidation_selects_changed_dependency_and_transitive_dependents(
    knowledge_root,
):
    first = build_catalog(knowledge_root)
    fingerprints = dependency_fingerprints(first.sources)
    metadata = ValidationUnit(
        "metadata:topic/item.md",
        (
            dependency(
                "component",
                "topic/item.md:metadata",
                fingerprints,
            ),
        ),
        (),
    )
    semantic = ValidationUnit(
        "semantic:topic/item.md",
        (unit_dependency(metadata),),
        (StoredFinding("body", "stored result", "warning"),),
    )
    units = {metadata.key: metadata, semantic.key: semantic}
    changed = dict(fingerprints)
    changed[("component", "topic/item.md:metadata")] = "sha256:changed"

    closure = invalidation_closure(units, changed)

    assert closure.affected == (
        "metadata:topic/item.md",
        "semantic:topic/item.md",
    )
    assert closure.paths["metadata:topic/item.md"] == (
        "component:topic/item.md:metadata",
        "metadata:topic/item.md",
    )
    assert closure.paths["semantic:topic/item.md"][-2:] == (
        "metadata:topic/item.md",
        "semantic:topic/item.md",
    )


@pytest.mark.parametrize("mutation", ("add", "remove", "move"))
def test_directory_mutation_invalidates_inventory_dependency(knowledge_root, mutation):
    first = build_catalog(knowledge_root)
    fingerprints = dependency_fingerprints(first.sources)
    unit = ValidationUnit(
        "structure:topic",
        (dependency("directory-inventory", "topic", fingerprints),),
        (),
    )
    item = knowledge_root / "topic" / "item.md"
    if mutation == "add":
        _write(knowledge_root / "topic" / "added.md", item.read_text())
    elif mutation == "remove":
        item.unlink()
    else:
        item.rename(knowledge_root / "topic" / "moved.md")

    current = dependency_fingerprints(build_catalog(knowledge_root).sources)
    closure = invalidation_closure({unit.key: unit}, current)

    assert closure.affected == ("structure:topic",)
    assert closure.paths["structure:topic"][0] == ("directory-inventory:topic")
