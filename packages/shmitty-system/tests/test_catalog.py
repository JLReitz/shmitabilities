"""Parsed knowledge catalog and dependency behavior."""

import json
from collections import Counter
from pathlib import Path

import pytest
from knowledge_cli import catalog
from knowledge_cli.catalog import (
    build_catalog,
    dependency,
    dependency_fingerprints,
    invalidation_closure,
    unit_dependency,
)
from knowledge_cli.document import DocumentCache, load_document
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
Item body.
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
            "knowledge-evaluator/1",
            "sha256:policy",
        ),
        sources=catalog_value.sources,
        parsed_documents=catalog_value.documents,
        documents={},
        tag_to_files={},
        validation_units=units or {},
        ontology_snapshots={},
    )


def test_catalog_reuses_unchanged_records_and_parses_changed_source_once(
    knowledge_root,
    monkeypatch,
):
    first = build_catalog(knowledge_root)
    previous = _index(first)
    changed = knowledge_root / "topic" / "item.md"
    changed.write_text(
        changed.read_text(encoding="utf-8") + "\nChanged.\n",
        encoding="utf-8",
    )
    parsed = []
    original = catalog.load_document

    def record_parse(path):
        parsed.append(path.relative_to(knowledge_root).as_posix())
        return original(path)

    monkeypatch.setattr(catalog, "load_document", record_parse)

    second = build_catalog(knowledge_root, previous)

    assert parsed == ["topic/item.md"]
    assert second.documents["topic/index.md"] is first.documents["topic/index.md"]
    assert second.documents["topic/item.md"].content_hash != (first.documents["topic/item.md"].content_hash)


def test_document_cache_parses_each_resolved_path_once(knowledge_root):
    parsed = []

    def loader(path):
        parsed.append(path)
        return load_document(path)

    cache = DocumentCache(loader=loader)
    path = knowledge_root / "topic" / "item.md"

    first = cache.document(path)
    second = cache.document(knowledge_root / "topic" / ".." / "topic" / "item.md")

    assert first is second
    assert parsed == [path.resolve()]


def test_catalog_records_are_deterministic(knowledge_root):
    first = build_catalog(knowledge_root)
    second = build_catalog(knowledge_root)

    assert first == second


def test_catalog_source_hash_tracks_unrelated_prose(knowledge_root):
    first = build_catalog(knowledge_root)
    path = knowledge_root / "topic" / "item.md"
    path.write_text(
        path.read_text(encoding="utf-8") + "\nUnrelated prose.\n",
        encoding="utf-8",
    )

    second = build_catalog(knowledge_root)
    before = first.sources["topic/item.md"]
    after = second.sources["topic/item.md"]

    assert after.content_hash != before.content_hash
    assert after.components == before.components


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
    path = knowledge_root / "topic" / "item.md"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "tags: [topic, test]",
            "tags: [topic, changed]",
        ),
        encoding="utf-8",
    )

    second = build_catalog(knowledge_root, previous)

    before = first.sources["topic/item.md"].components
    after = second.sources["topic/item.md"].components
    assert after["tags"] != before["tags"]
    assert after["metadata"] == before["metadata"]
    assert after["links"] == before["links"]
    assert after["structure"] == before["structure"]
    assert after["history"] == before["history"]
    assert after["path"] == before["path"]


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


def test_parser_format_change_disables_record_reuse(knowledge_root, monkeypatch):
    first = build_catalog(knowledge_root)
    previous = _index(first, parser="knowledge-markdown/0")
    parsed = []
    original = catalog.load_document

    def record_parse(path: Path):
        parsed.append(path)
        return original(path)

    monkeypatch.setattr(catalog, "load_document", record_parse)

    build_catalog(knowledge_root, previous)

    assert len(parsed) == 2


def test_document_cache_records_hits_and_misses(
    knowledge_root,
    tmp_path,
    monkeypatch,
):
    log = tmp_path / "timing.jsonl"
    monkeypatch.setenv("SHMIT_KNOWLEDGE_TIMING_LOG", str(log))
    cache = DocumentCache()
    path = knowledge_root / "topic" / "item.md"

    first = cache.document(path)
    second = cache.document(path)

    counts = Counter(json.loads(line)["measurement"] for line in log.read_text(encoding="utf-8").splitlines())
    assert first is second
    assert counts["document_cache_miss"] == 1
    assert counts["document_cache_hit"] == 1
    assert counts["markdown_parsing"] == 1
