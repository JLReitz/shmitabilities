"""Public behavior for the validated knowledge index."""

import json
import sys
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

import pytest

SCRIPT_DIR = Path(__file__).resolve().parents[1] / "bin"
sys.path.insert(0, str(SCRIPT_DIR))

from knowledge_cli.commands import main


@pytest.fixture
def knowledge_root(tmp_path):
    root = tmp_path / "knowledge"
    _write(
        root / "index.md",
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
# Test knowledge

- [Sources](sources/)
- [Tools](tools/)
- [Topic](topic/)
""",
    )
    _write(
        root / "ontology.ttl",
        """@prefix ex: <https://example.org/knowledge/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:test a owl:Class ; rdfs:label "test" .
""",
    )
    _write(
        root / "sources" / "index.md",
        """# Sources

- [Example](example.com/)
- [Other](other.example/)
""",
    )
    _write(root / "tools" / "index.md", "# Tools\n")
    _write(root / "topic" / "log.md", "# Topic log\n")
    _write_source(root, "example.com", "https://example.com/", "Example")
    _write_source(
        root,
        "other.example",
        "https://other.example/",
        "Other",
    )
    _write(
        root / "topic" / "ontology.ttl",
        """@prefix ex: <https://example.org/knowledge/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:topic a owl:Class ; rdfs:label "topic" .
""",
    )
    _write(
        root / "topic" / "index.md",
        """---
type: Concept
topic_tag: topic
title: Topic
description: Test topic.
tags: [topic, test]
history:
  created: 2026-01-01T00:00:00Z
  updates: []
---
Test topic abstract.

---

# Contents

- [Target](target.md)
""",
    )
    _write(
        root / "topic" / "target.md",
        """---
type: Concept
title: Target
description: Indexed target.
tags: [topic, test]
history:
  created: 2026-01-01T00:00:00Z
  updates: []
---
See the [example source](/sources/example.com/page.md).
""",
    )
    return root


def _write(path, contents):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(contents, encoding="utf-8")


def _write_source(root, domain, resource, title):
    _write(
        root / "sources" / domain / "index.md",
        f"""---
type: Reference
title: {title} source
description: {title} source index.
tags: [sources, {domain}, test]
resource: {resource}
resource_type: Website
timestamp: 2026-01-01T00:00:00Z
---
{title} source abstract.

---

# Contents

- [Page](page.md)
""",
    )
    _write(
        root / "sources" / domain / "page.md",
        f"""---
type: Reference
title: {title} page
description: {title} source page.
tags: [sources, {domain}, test]
resource: {resource}page
resource_type: Webpage
timestamp: 2026-01-01T00:00:00Z
---
{title} source body.
""",
    )


def _run(arguments):
    output = StringIO()
    errors = StringIO()
    with redirect_stdout(output), redirect_stderr(errors):
        status = main(arguments)
    return status, output.getvalue(), errors.getvalue()


def test_knowledge_root_defaults_to_home(monkeypatch, tmp_path):
    home = tmp_path / "home"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("SHMIT_KNOWLEDGE_ROOT", raising=False)

    status, _, errors = _run(["validate"])

    assert status == 1
    assert str(home / ".agents" / "knowledge") in errors
    assert "SHMIT_KNOWLEDGE_ROOT" not in errors


@pytest.mark.parametrize("root_source", ["explicit", "environment"])
def test_validate_publishes_index_for_selected_root(knowledge_root, monkeypatch, root_source):
    monkeypatch.delenv("SHMIT_KNOWLEDGE_ROOT", raising=False)
    arguments = ["validate"]
    if root_source == "explicit":
        arguments.extend(("--root", str(knowledge_root)))
    else:
        monkeypatch.setenv("SHMIT_KNOWLEDGE_ROOT", str(knowledge_root))

    status, output, errors = _run(arguments)

    assert status == 0, errors
    assert "published" in output
    assert (knowledge_root / "index.json").is_file()


def test_validate_does_not_parse_support_documents(
    knowledge_root,
    monkeypatch,
    tmp_path,
):
    timing_log = tmp_path / "timing.jsonl"
    monkeypatch.setenv("SHMIT_KNOWLEDGE_TIMING_LOG", str(timing_log))

    status, _, errors = _run(["validate", "--root", str(knowledge_root)])

    parsed_paths = {
        record["scope"]
        for line in timing_log.read_text(encoding="utf-8").splitlines()
        if (record := json.loads(line))["measurement"] == "markdown_parsing"
    }
    assert status == 0, errors
    assert str(knowledge_root / "sources" / "index.md") not in parsed_paths
    assert str(knowledge_root / "tools" / "index.md") not in parsed_paths
    assert str(knowledge_root / "topic" / "log.md") not in parsed_paths


def test_invalid_validation_retains_published_index(knowledge_root):
    status, _, errors = _run(["validate", "--root", str(knowledge_root)])
    assert status == 0, errors
    index = knowledge_root / "index.json"
    published = index.read_bytes()
    target = knowledge_root / "topic" / "target.md"
    target.write_text("invalid document\n", encoding="utf-8")

    status, output, errors = _run(["validate", "--root", str(knowledge_root)])

    assert status == 1
    assert errors == ""
    assert "invalid" in output.lower()
    assert index.read_bytes() == published


INDEXED_COMMANDS = (
    ("read", "topic/target.md"),
    ("search", "--tag", "test"),
    ("connections", "topic/target.md"),
    ("confidence", "topic/target.md"),
    (
        "investment",
        "topic/target.md",
        "--as-of",
        "2026-01-02T00:00:00Z",
    ),
    (
        "verify",
        "topic/target.md",
        "--as-of",
        "2026-01-02T00:00:00Z",
    ),
    ("ontology", "terms"),
)


@pytest.mark.parametrize("arguments", INDEXED_COMMANDS)
def test_indexed_operation_rejects_unrelated_stale_fingerprint(knowledge_root, arguments):
    status, _, errors = _run(["validate", "--root", str(knowledge_root)])
    assert status == 0, errors
    unrelated = knowledge_root / "sources" / "other.example" / "page.md"
    unrelated.write_text(
        unrelated.read_text(encoding="utf-8") + "\nChanged.\n",
        encoding="utf-8",
    )

    status, output, errors = _run([*arguments, "--root", str(knowledge_root)])

    assert status == 1
    assert output == ""
    assert "stale" in errors.lower()
    assert "sources/other.example/page.md" in errors


def test_validate_refreshes_stale_index(knowledge_root):
    status, _, errors = _run(["validate", "--root", str(knowledge_root)])
    assert status == 0, errors
    page = knowledge_root / "sources" / "other.example" / "page.md"
    page.write_text(
        page.read_text(encoding="utf-8") + "\nChanged.\n",
        encoding="utf-8",
    )
    stale_status, _, _ = _run(["search", "--tag", "test", "--root", str(knowledge_root)])

    validation_status, _, validation_errors = _run(["validate", "--root", str(knowledge_root)])
    search_status, output, search_errors = _run(["search", "--tag", "test", "--root", str(knowledge_root)])

    assert stale_status == 1
    assert validation_status == 0, validation_errors
    assert search_status == 0, search_errors
    assert "topic/target.md" in output


def test_validation_shares_one_confidence_result(knowledge_root, monkeypatch):
    from knowledge_cli import index_validation, validation

    index_path = knowledge_root / "index.md"
    index_path.write_text(
        index_path.read_text(encoding="utf-8").replace(
            'knowledge_format_version: "1.0"',
            'knowledge_format_version: "1.0"\nconfidence:\n  required: true',
        ),
        encoding="utf-8",
    )
    topic_index = knowledge_root / "topic" / "index.md"
    topic_index.write_text(
        topic_index.read_text(encoding="utf-8").replace(
            "Test topic abstract.",
            "See [page](/sources/example.com/page.md).\n\nTest topic abstract.",
        ),
        encoding="utf-8",
    )
    calls = []
    observed = []
    original_evaluate = index_validation.evaluate_confidence
    original_verify = index_validation.verify

    def counting_evaluate(*args, **kwargs):
        calls.append(1)
        return original_evaluate(*args, **kwargs)

    def capturing_verify(*args, **kwargs):
        observed.append(kwargs.get("confidence"))
        return original_verify(*args, **kwargs)

    def unexpected_document_confidence(*args, **kwargs):
        del args, kwargs
        raise AssertionError("validation recomputed document confidence")

    monkeypatch.setattr(index_validation, "evaluate_confidence", counting_evaluate)
    monkeypatch.setattr(index_validation, "verify", capturing_verify)
    monkeypatch.setattr(
        validation,
        "evaluate_document_confidence",
        unexpected_document_confidence,
    )

    status, _, errors = _run(["validate", "--root", str(knowledge_root)])

    assert status == 0, errors
    assert len(calls) == 1
    assert observed
    assert len({id(result) for result in observed}) == 1
    assert observed[0] is not None


def test_unchanged_validation_reuses_published_confidence(knowledge_root, monkeypatch):
    from knowledge_cli import confidence

    status, _, errors = _run(["validate", "--root", str(knowledge_root)])
    assert status == 0, errors

    def unexpected_coverage(*args, **kwargs):
        del args, kwargs
        raise AssertionError("reused confidence recomputed coverage")

    monkeypatch.setattr(confidence, "citation_coverage", unexpected_coverage)

    status, output, errors = _run(["validate", "--root", str(knowledge_root)])

    assert status == 0, errors
    assert "published" in output
