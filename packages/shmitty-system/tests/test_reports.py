"""Exercise knowledge reports through both packaged entry points."""

import json
import os
import re
from collections import Counter
import textwrap

import pytest

from knowledge_cli.index_validation import validate_and_publish
from report_fixture import (
    DOCUMENT,
    REPORTS,
    TOOL_NAMES,
    WHEN,
    McpClient,
    arguments,
    call_tool,
    check_report,
    cli,
    client,
    initialize,
    knowledge_root,
    mcp,
    published,
)


def _rows(text):
    return [line.split("\t") for line in text.splitlines()]


def _tsv(rows):
    return "\n".join("\t".join(row) for row in rows) + "\n"


def _populate_ontology(root):
    (root / "ontology.ttl").write_text(
        textwrap.dedent(
            """\
            @prefix ex: <https://example.org/knowledge/> .
            @prefix owl: <http://www.w3.org/2002/07/owl#> .
            @prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
            @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
            @prefix sk: <urn:shmitty:knowledge:> .
            ex:test a owl:Class ; rdfs:label "test" .
            ex:Alpha a owl:Class ; rdfs:label "Alpha" .
            ex:Beta a owl:Class ; rdfs:label "Beta" .
            ex:Gamma a owl:Class ; rdfs:label "Gamma" .
            ex:uses a owl:ObjectProperty ; sk:outbound "Which uses target?" .
            ex:usedBy a owl:ObjectProperty .
            ex:monitors a owl:ObjectProperty ; sk:outbound "Which monitors target?" .
            ex:uses rdfs:domain ex:Alpha .
            [] a owl:Axiom ; owl:annotatedSource ex:uses ;
                owl:annotatedProperty rdfs:domain ; owl:annotatedTarget ex:Alpha ;
                sk:role "Shared" .
            ex:uses rdfs:range ex:Beta .
            [] a owl:Axiom ; owl:annotatedSource ex:uses ;
                owl:annotatedProperty rdfs:range ; owl:annotatedTarget ex:Beta ;
                sk:role "Shared" .
            ex:monitors rdfs:domain ex:Alpha .
            [] a owl:Axiom ; owl:annotatedSource ex:monitors ;
                owl:annotatedProperty rdfs:domain ; owl:annotatedTarget ex:Alpha ;
                sk:role "Shared" .
            ex:monitors rdfs:range ex:Gamma .
            [] a owl:Axiom ; owl:annotatedSource ex:monitors ;
                owl:annotatedProperty rdfs:range ; owl:annotatedTarget ex:Gamma ;
                sk:role "Shared" .
            ex:uses owl:inverseOf ex:usedBy .
            [] a owl:Axiom ; owl:annotatedSource ex:uses ;
                owl:annotatedProperty owl:inverseOf ; owl:annotatedTarget ex:usedBy ;
                sk:role "Inference" .
            """
        ),
        encoding="utf-8",
    )
    index = root / "topic/index.md"
    index.write_text(
        index.read_text(encoding="utf-8").replace(
            "- [Target](target.md)",
            "- [Rover](rover.md)\n- [Sensor](sensor.md)\n- [Target](target.md)",
        ),
        encoding="utf-8",
    )
    (root / "topic/rover.md").write_text(
        """---
type: Concept
title: Rover
description: Test Rover.
tags: [topic, test, Alpha]
history:
  created: 2026-01-01T00:00:00Z
  updates: []
---
See [sensor](/topic/sensor.md) and [page](/sources/example.com/page.md).
""",
        encoding="utf-8",
    )
    (root / "topic/sensor.md").write_text(
        """---
type: Concept
title: Sensor
description: Test Sensor.
tags: [topic, test, Beta]
history:
  created: 2026-01-01T00:00:00Z
  updates: []
---
Sensor concept.
""",
        encoding="utf-8",
    )
    root_index = root / "index.md"
    root_index.write_text(
        root_index.read_text(encoding="utf-8").replace(
            "    horizon: 30.0",
            "    horizon: 30.0\n  connection:\n    target: 3",
        ),
        encoding="utf-8",
    )
    return root


def test_cases_cover_cli_and_mcp(cli):
    names = {report.split()[0] for report in REPORTS}
    assert {"knowledge_" + name for name in names} == TOOL_NAMES

    help_result = cli("--help")

    assert help_result.returncode == 0
    commands = help_result.stdout.split("{", 1)[1].split("}", 1)[0]
    assert set(commands.split(",")) == names | {"mcp"}


@pytest.mark.parametrize("report", REPORTS)
def test_equivalent_complete_reports(cli, mcp, published, report):
    args, name, params = arguments(report, published, WHEN)

    result = cli(*args)
    text = mcp(name, params)

    assert result.returncode == 0, result.stderr
    check_report(report, result.stdout)
    assert text == result.stdout


def test_validate_report_states_publication_alone(cli, mcp, published):
    args, name, params = arguments("validate", published, WHEN)

    result = cli(*args)
    report = mcp(name, params)

    assert result.returncode == 0
    assert result.stderr == ""
    assert result.stdout == report
    assert report == _tsv([
        ["document", "field", "severity", "message"],
        ["result", "published", "", ""],
    ])


def test_search_report_lists_expected_document_rows(cli, mcp, published):
    args, name, params = arguments("search", published, WHEN)

    result = cli(*args)
    report = mcp(name, params)
    expected = _tsv([
        ["document", "type", "subtype", "tags", "title"],
        ["sources/example.com/index.md", "Reference", "",
         "sources, example.com, test", "Example source"],
        ["sources/example.com/page.md", "Reference", "",
         "sources, example.com, test", "Example page"],
        ["topic/index.md", "Concept", "", "topic, test", "Topic"],
        ["topic/target.md", "Concept", "", "topic, test", "Target"],
    ])

    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    assert result.stdout == report == expected


def test_connections_report_omits_depth_and_lists_authored_edge(cli, mcp, published):
    args, name, params = arguments("connections", published, WHEN)

    result = cli(*args)
    report = mcp(name, params)
    expected = _tsv([
        ["source", "target", "origin", "predicate", "basis", "type", "shared_tags"],
        ["/topic/target.md", "/sources/example.com/page.md", "authored", "links",
         "Markdown link", "Reference", "test"],
    ])

    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    assert result.stdout == report == expected


def test_confidence_report_lists_direct_concepts_with_scores(cli, mcp, published):
    args, name, params = arguments("confidence", published, WHEN)

    result = cli(*args)
    report = mcp(name, params)
    rows = _rows(report)

    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    assert result.stdout == report
    assert rows[0] == ["concept", "confidence"]
    assert len(rows) == 2
    assert rows[1][0] == "/topic/target.md"
    assert float(rows[1][1]) == pytest.approx(1.0)


def test_investment_report_uses_policy_and_fixed_time(cli, mcp, published):
    args, name, params = arguments("investment", published, WHEN)

    result = cli(*args)
    report = mcp(name, params)
    rows = _rows(report)
    expected_consistency = (365.0 + 31.0) / (365.0 + 31.0 + 30.0)

    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    assert result.stdout == report
    assert [row[0] for row in rows] == [
        "field", "concept", "evaluated", "confidence", "consistency", "applicable", "fulfilled", "open", "qualifying_links", "investment",
    ]
    assert all(len(row) == 2 for row in rows)
    assert rows[1] == ["concept", str(published / DOCUMENT)]
    assert rows[2] == ["evaluated", "2026-02-01T00:00:00+00:00"]
    assert float(rows[3][1]) == pytest.approx(1.0)
    assert float(rows[4][1]) == pytest.approx(expected_consistency)
    assert float(rows[-1][1]) == pytest.approx(expected_consistency)


def test_verify_report_uses_fixed_time_and_expected_status(cli, mcp, published):
    args, name, params = arguments("verify", published, WHEN)

    result = cli(*args)
    report = mcp(name, params)

    assert result.returncode == 0
    assert result.stderr == ""
    assert result.stdout == report
    assert report == _tsv([
        ["field", "value"],
        ["document", str(published / DOCUMENT)],
        ["evaluated", "2026-02-01T00:00:00+00:00"],
        ["result", "valid"],
    ])


def test_read_report_contains_complete_bodies_and_explicit_contents(cli, mcp, knowledge_root):
    target = knowledge_root / DOCUMENT
    target.write_text(
        target.read_text(encoding="utf-8") + "\nSecond target paragraph.\n",
        encoding="utf-8",
    )
    page = knowledge_root / "sources/example.com/page.md"
    page.write_text(
        page.read_text(encoding="utf-8") + "\nSecond page paragraph.\n",
        encoding="utf-8",
    )
    outcome = validate_and_publish(knowledge_root)
    assert outcome.published, outcome.report
    cases = {
        DOCUMENT: (
            "# /topic/index.md\n**Tags:** topic, test\nTest topic abstract.\n\n"
            "# /topic/target.md\n**Tags:** topic, test\n"
            "See the [source](/sources/example.com/page.md).\n\n"
            "Second target paragraph.\n"
        ),
        "sources/example.com/page.md": (
            "# /sources/example.com/index.md\n**Tags:** sources, example.com, test\n"
            "https://example.com/\nExample source abstract.\n\n"
            "# /sources/example.com/page.md\n**Tags:** sources, example.com, test\n"
            "https://example.com/page\nComplete report sentinel.\n\n"
            "Second page paragraph.\n"
        ),
        "topic/index.md": (
            "# /topic/index.md\n**Tags:** topic, test\nTest topic abstract.\n"
            "---\n\n# Contents\n\n- [Target](target.md)\n"
        ),
    }
    for path, expected in cases.items():
        result = cli("read", "--root", str(knowledge_root), path)
        report = mcp("knowledge_read", {"root": str(knowledge_root), "documents": [path]})

        assert result.returncode == 0, result.stderr
        assert result.stderr == ""
        assert result.stdout == report == expected


def test_read_reports_sanctioned_execution_blocks(cli, mcp, knowledge_root):
    index = knowledge_root / "sources/example.com/index.md"
    index.write_text(
        index.read_text(encoding="utf-8").replace(
            "- [Page](page.md)",
            "- [Command](command.md)\n- [Computation](computation.md)\n- [Page](page.md)",
        ),
        encoding="utf-8",
    )
    (knowledge_root / "sources/example.com/command.md").write_text(
        """---
type: Reference
reference_type: Command
title: Sanctioned command
description: Runs command.
tags: [sources, example.com, test]
resource: https://example.com/page
resource_type: Webpage
timestamp: 2026-01-01T00:00:00Z
runtime: bash
command: run-query
receipt: [result]
attester:
  command: check-query
---
Run the command.
""",
        encoding="utf-8",
    )
    (knowledge_root / "sources/example.com/computation.md").write_text(
        """---
type: Reference
reference_type: Computation
title: Sanctioned computation
description: Runs computation.
tags: [sources, example.com, test]
resource: https://example.com/page
resource_type: Webpage
timestamp: 2026-01-01T00:00:00Z
commands:
  - runtime: bash
    command: first
  - runtime: bash
    command: second
receipt: [result]
attester:
  command: check-computation
---
Run the computation.
""",
        encoding="utf-8",
    )
    outcome = validate_and_publish(knowledge_root)
    assert outcome.published, outcome.report
    cases = {
        "sources/example.com/command.md": (
            "# /sources/example.com/index.md\n**Tags:** sources, example.com, test\n"
            "https://example.com/\nExample source abstract.\n\n"
            "# /sources/example.com/command.md\n**Tags:** sources, example.com, test\n"
            "https://example.com/page\n**Execution:**\n```yaml\n"
            "runtime: bash\ncommand: run-query\nargs: []\n"
            "receipt:\n- result\nattester:\n  command: check-query\n```\n"
            "Run the command.\n"
        ),
        "sources/example.com/computation.md": (
            "# /sources/example.com/index.md\n**Tags:** sources, example.com, test\n"
            "https://example.com/\nExample source abstract.\n\n"
            "# /sources/example.com/computation.md\n**Tags:** sources, example.com, test\n"
            "https://example.com/page\n**Execution:**\n```yaml\n"
            "commands:\n- runtime: bash\n  command: first\n"
            "- runtime: bash\n  command: second\n"
            "receipt:\n- result\nattester:\n  command: check-computation\n```\n"
            "Run the computation.\n"
        ),
    }
    for path, expected in cases.items():
        result = cli("read", "--root", str(knowledge_root), path)
        report = mcp("knowledge_read", {"root": str(knowledge_root), "documents": [path]})

        assert result.returncode == 0, result.stderr
        assert result.stderr == ""
        assert result.stdout == report == expected
        assert result.stdout.count("reference_type") == 0


def test_populated_ontology_reports_independent_rows(cli, mcp, knowledge_root):
    _populate_ontology(knowledge_root)
    outcome = validate_and_publish(knowledge_root)
    assert outcome.valid, outcome.report
    cases = {
        "ontology terms": (
            ["concept", "tag", "term", "kind", "match"],
            [
                ["/topic/index.md", "test", "https://example.org/knowledge/test",
                 "class", "rdfs:label"],
                ["/topic/index.md", "topic", "https://example.org/knowledge/topic",
                 "class", "rdfs:label"],
                ["/topic/rover.md", "Alpha", "https://example.org/knowledge/Alpha",
                 "class", "rdfs:label"],
                ["/topic/rover.md", "test", "https://example.org/knowledge/test",
                 "class", "rdfs:label"],
                ["/topic/rover.md", "topic", "https://example.org/knowledge/topic",
                 "class", "rdfs:label"],
                ["/topic/sensor.md", "Beta", "https://example.org/knowledge/Beta",
                 "class", "rdfs:label"],
                ["/topic/sensor.md", "test", "https://example.org/knowledge/test",
                 "class", "rdfs:label"],
                ["/topic/sensor.md", "topic", "https://example.org/knowledge/topic",
                 "class", "rdfs:label"],
                ["/topic/target.md", "test", "https://example.org/knowledge/test",
                 "class", "rdfs:label"],
                ["/topic/target.md", "topic", "https://example.org/knowledge/topic",
                 "class", "rdfs:label"],
            ],
        ),
        "ontology requirements": (
            ["concept", "class", "property", "filler", "direction", "link", "question"],
            [
                ["/topic/rover.md", "https://example.org/knowledge/Alpha",
                 "https://example.org/knowledge/monitors",
                 "https://example.org/knowledge/Gamma", "outbound", "", "Which monitors target?"],
                ["/topic/rover.md", "https://example.org/knowledge/Alpha",
                 "https://example.org/knowledge/uses",
                 "https://example.org/knowledge/Beta", "outbound", "/topic/sensor.md", "Which uses target?"],
            ],
        ),
    }
    for report_name, (header, expected_rows) in cases.items():
        args, name, params = arguments(report_name, knowledge_root, WHEN)
        result = cli(*args)
        report = mcp(name, params)
        rows = _rows(report)

        assert result.returncode == 0, result.stderr
        assert result.stderr == ""
        assert result.stdout == report
        assert rows and rows[0] == header
        assert all(len(row) == len(header) for row in rows)
        assert Counter(tuple(row) for row in rows[1:]) == Counter(
            tuple(row) for row in expected_rows
        )

    args, name, params = arguments("ontology facts", knowledge_root, WHEN)
    result = cli(*args)
    report = mcp(name, params)
    rows = _rows(report)
    header = ["subject", "predicate", "object", "source", "link"]
    uses_prefix = (
        "https://example.org/knowledge/Alpha",
        "https://example.org/knowledge/uses",
        "https://example.org/knowledge/Beta",
        "asserted",
    )
    expected_other_facts = [
        ["https://example.org/knowledge/Alpha",
         "http://www.w3.org/1999/02/22-rdf-syntax-ns#type",
         "https://example.org/knowledge/Alpha", "inferred", ""],
        ["https://example.org/knowledge/Alpha",
         "http://www.w3.org/2002/07/owl#sameAs",
         "https://example.org/knowledge/Alpha", "inferred", ""],
        ["https://example.org/knowledge/Beta",
         "http://www.w3.org/1999/02/22-rdf-syntax-ns#type",
         "https://example.org/knowledge/Beta", "inferred", ""],
        ["https://example.org/knowledge/Beta",
         "http://www.w3.org/2002/07/owl#sameAs",
         "https://example.org/knowledge/Beta", "inferred", ""],
        ["https://example.org/knowledge/Beta",
         "https://example.org/knowledge/usedBy",
         "https://example.org/knowledge/Alpha", "inferred", ""],
        ["https://example.org/knowledge/test",
         "http://www.w3.org/2002/07/owl#sameAs",
         "https://example.org/knowledge/test", "inferred", ""],
        ["https://example.org/knowledge/topic",
         "http://www.w3.org/2002/07/owl#sameAs",
         "https://example.org/knowledge/topic", "inferred", ""],
    ]
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    assert result.stdout == report
    assert rows and rows[0] == header
    assert all(len(row) == len(header) for row in rows)
    body = [tuple(row) for row in rows[1:]]
    uses_rows = [row for row in body if row[:4] == uses_prefix]
    assert len(uses_rows) == 1
    assert re.fullmatch(
        r"/topic/rover\.md(?:\s*,\s*|\s*->\s*|\s*;\s*|\s+)"
        r"/topic/sensor\.md",
        uses_rows[0][4],
    )
    other_rows = [row for row in body if row[:4] != uses_prefix]
    assert Counter(other_rows) == Counter(
        tuple(row) for row in expected_other_facts
    )


def test_open_requirement_alone_keeps_verification_valid(cli, mcp, knowledge_root):
    _populate_ontology(knowledge_root)
    outcome = validate_and_publish(knowledge_root)
    assert outcome.valid, outcome.report
    path = "topic/rover.md"
    args = ["verify", "--root", str(knowledge_root), path, "--as-of", WHEN]
    params = {"root": str(knowledge_root), "document": path, "as_of": WHEN}

    result = cli(*args)
    report = mcp("knowledge_verify", params)

    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    assert result.stdout == report
    assert report == _tsv([
        ["field", "value"],
        ["document", str(knowledge_root / path)],
        ["evaluated", "2026-02-01T00:00:00+00:00"],
        ["result", "valid"],
    ])


def test_investment_reports_open_requirements_and_connection_counts(cli, mcp, knowledge_root):
    _populate_ontology(knowledge_root)
    outcome = validate_and_publish(knowledge_root)
    assert outcome.valid, outcome.report
    path = "topic/rover.md"
    args = ["investment", "--root", str(knowledge_root), path, "--as-of", WHEN]
    params = {"root": str(knowledge_root), "document": path, "as_of": WHEN}

    result = cli(*args)
    report = mcp("knowledge_investment", params)
    rows = _rows(report)
    expected_consistency = (365.0 + 31.0) / (365.0 + 31.0 + 30.0)

    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    assert result.stdout == report
    assert [row[0] for row in rows] == [
        "field", "concept", "evaluated", "confidence", "consistency",
        "applicable", "fulfilled", "open", "qualifying_links", "target", "connection",
        "investment",
    ]
    assert all(len(row) == 2 for row in rows)
    assert rows[1] == ["concept", str(knowledge_root / path)]
    assert rows[2] == ["evaluated", "2026-02-01T00:00:00+00:00"]
    assert float(rows[3][1]) == pytest.approx(0.5)
    assert float(rows[4][1]) == pytest.approx(expected_consistency)
    assert rows[5] == ["applicable", "2"]
    assert rows[6] == ["fulfilled", "1"]
    assert rows[7] == ["open", "1"]
    assert rows[8] == ["qualifying_links", "1"]
    assert rows[9] == ["target", "3"]
    assert float(rows[10][1]) == pytest.approx((1 / 3))
    assert float(rows[11][1]) == pytest.approx(
        0.5 * expected_consistency * (1 / 3), abs=1e-6
    )


@pytest.mark.parametrize("report", REPORTS)
def test_missing_root_returns_diagnosis_only(cli, mcp, tmp_path, report):
    args, name, params = arguments(report, tmp_path / "absent", WHEN)

    result = cli(*args)
    mcp(name, params, failed=True)

    assert result.returncode == 1
    assert result.stderr.strip()
    assert not result.stdout


def test_published_index_bytes_match_across_cold_and_repeated_runs(cli, mcp, knowledge_root):
    args, name, params = arguments("validate", knowledge_root, WHEN)
    index = knowledge_root / "index.json"
    assert not index.exists()
    assert cli(*args).returncode == 0
    expected = index.read_bytes()
    assert cli(*args).returncode == 0
    assert index.read_bytes() == expected
    index.unlink()

    for _ in range(2):
        mcp(name, params)
        assert index.read_bytes() == expected


def test_invalid_verification_is_a_complete_report(cli, mcp, published):
    args, name, params = arguments("verify", published, "2025-01-02T00:00:00Z")

    result = cli(*args)
    report = mcp(name, params)
    rows = _rows(report)

    assert result.returncode == 1
    assert result.stderr == ""
    assert result.stdout == report
    assert rows[:4] == [
        ["field", "value"],
        ["document", str(published / DOCUMENT)],
        ["evaluated", "2025-01-02T00:00:00+00:00"],
        ["result", "invalid"],
    ]
    assert len(rows) == 5
    assert rows[4][0] == "history"
    assert rows[4][1].strip()


def test_invalid_tree_is_a_complete_report(cli, mcp, published):
    index = published / "index.json"
    before = index.read_bytes()
    target = published / DOCUMENT
    target.write_text(target.read_text().replace("[topic, test]", "[topic]"))
    args, name, params = arguments("validate", published, WHEN)

    result = cli(*args)
    report = mcp(name, params)
    rows = _rows(report)

    assert result.returncode == 1
    assert result.stderr == ""
    assert result.stdout == report
    assert rows[0] == ["document", "field", "severity", "message"]
    assert [row for row in rows if row[0] == "result"] == [["result", "invalid", "", ""]]
    findings = rows[1:-1]
    assert len(findings) == 2
    assert all(len(row) == 4 for row in findings)
    assert [row[0] for row in findings] == ["topic/target.md", "topic/target.md"]
    assert [row[1] for row in findings] == ["tags", "tags"]
    assert [row[2] for row in findings] == ["error", "error"]
    assert all(row[3].strip() for row in findings)
    assert index.read_bytes() == before


@pytest.mark.parametrize("report", ["investment", "verify"])
@pytest.mark.parametrize("value", ["not-a-date", "2026-02-01T00:00:00"])
def test_invalid_evaluation_time_is_an_operational_failure(
    cli, mcp, published, report, value
):
    index = published / "index.json"
    before = index.read_bytes()
    args, name, params = arguments(report, published, value)

    result = cli(*args)
    text = mcp(name, params, failed=True)

    assert result.returncode == 1
    assert result.stderr.strip()
    assert result.stdout == ""
    assert text.strip()
    assert index.read_bytes() == before


def test_cli_usage_error_has_no_report(cli):
    result = cli("verify")

    assert result.returncode == 2
    assert result.stdout == ""
    assert re.search(r"(?im)^usage: +knowledge-cli verify\b", result.stderr)
    assert re.search(r"(?i)\berror:.*\bdocuments\b", result.stderr)


def test_batch_preserves_order_and_withholds_incomplete_results(cli, published):
    source = "sources/example.com/page.md"
    args = ["verify", "--root", str(published), source, DOCUMENT, "--as-of", "2025-01-02T00:00:00Z"]

    batch = cli(*args)
    incomplete = cli(*args[:5], "missing.md", *args[5:])

    assert batch.returncode == 1
    assert batch.stderr == ""
    rows = _rows(batch.stdout)
    assert rows[:4] == [
        ["field", "value"],
        ["document", str(published / source)],
        ["evaluated", "2025-01-02T00:00:00+00:00"],
        ["result", "valid"],
    ]
    assert rows[4:8] == [
        ["field", "value"],
        ["document", str(published / DOCUMENT)],
        ["evaluated", "2025-01-02T00:00:00+00:00"],
        ["result", "invalid"],
    ]
    assert len(rows) == 9
    assert rows[8][0] == "history"
    assert rows[8][1].strip()
    assert incomplete.returncode == 1
    assert not incomplete.stdout and incomplete.stderr


def test_timing_log_appends_without_changing_reports(cli, knowledge_root, tmp_path):
    log = tmp_path / "events.jsonl"
    env = os.environ.copy()
    env.pop("SHMIT_KNOWLEDGE_TIMING_LOG", None)
    args = ("validate", "--root", str(knowledge_root))
    baseline = cli(*args, env=env)
    assert baseline.returncode == 0
    env["SHMIT_KNOWLEDGE_TIMING_LOG"] = str(log)

    enabled = cli(*args, env=env)
    before = log.read_bytes()
    repeated = cli(*args, env=env)
    after = log.read_bytes()

    assert baseline.stdout == enabled.stdout == repeated.stdout
    assert after.startswith(before) and len(after) > len(before) > 0
    for line in after.splitlines():
        event = json.loads(line)
        assert isinstance(event["measurement"], str)
        assert isinstance(event.get("scope", ""), str)
        assert event["unit"] in {"seconds", "count"}
        assert type(event["value"]) in (int, float)
        if event["unit"] == "count":
            assert event["value"] == 1
        else:
            assert event["value"] >= 0


def test_empty_search_keeps_headings(cli, mcp, published):
    args, name, params = arguments("search", published, WHEN)

    result = cli(*args, "--tag", "unmatched")
    report = mcp(name, dict(params, tags=["unmatched"]))

    assert result.returncode == 0
    assert result.stdout == report
    assert report.splitlines() == ["document\ttype\tsubtype\ttags\ttitle"]


def test_warning_alone_leaves_verification_valid(cli, mcp, knowledge_root):
    index = knowledge_root / "index.md"
    index.write_text(index.read_text().replace("investment:", "ontology:\n  term_tags: warn\ninvestment:"))
    target = knowledge_root / DOCUMENT
    target.write_text(target.read_text().replace("[topic, test]", "[topic, test, Unmatched]"))
    validation = cli("validate", "--root", str(knowledge_root))
    assert validation.returncode == 0
    assert validation.stderr == ""
    validation_rows = _rows(validation.stdout)
    assert [row for row in validation_rows if row[0] == "result"] == [
        ["result", "published", "", ""],
    ]
    assert len(validation_rows) == 3
    assert validation_rows[1][0] == "topic/target.md"
    assert validation_rows[1][1] == "tags"
    assert validation_rows[1][2] == "warning"
    assert validation_rows[1][3].strip()
    args, name, params = arguments("verify", knowledge_root, WHEN)

    result = cli(*args)
    report = mcp(name, params)
    rows = _rows(report)

    assert result.returncode == 0
    assert result.stdout == report
    assert rows[:4] == [
        ["field", "value"],
        ["document", str(knowledge_root / DOCUMENT)],
        ["evaluated", "2026-02-01T00:00:00+00:00"],
        ["result", "valid"],
    ]
    assert len(rows) == 5
    assert rows[4][0] == "warning"
    assert rows[4][1].strip()


def test_logging_stops_immediately_when_disabled(tmp_path, monkeypatch):
    from knowledge_cli.measurements import count as record_count, measure

    log = tmp_path / "selected.jsonl"
    monkeypatch.setenv("SHMIT_KNOWLEDGE_TIMING_LOG", str(log))
    record_count("sample")
    before = log.read_bytes()
    assert before.endswith(b"\n")
    assert json.loads(before)["value"] == 1

    monkeypatch.delenv("SHMIT_KNOWLEDGE_TIMING_LOG")
    with measure("duration"):
        record_count("sample")

    assert log.read_bytes() == before


def test_failing_dependency_during_evaluation_is_an_operational_failure(cli, published):
    index = published / "index.json"
    assert index.is_file()
    before = index.read_bytes()
    ontology = published / "ontology.ttl"
    ontology.write_text(
        ontology.read_text(encoding="utf-8") + "\nex:extra a owl:Class .\n",
        encoding="utf-8",
    )
    java_option = {"JAVA_TOOL_OPTIONS": "-XX:DefinitelyNotAValidOption"}

    result = cli("validate", "--root", str(published), env={**os.environ, **java_option})

    assert result.returncode == 1
    assert result.stdout == ""
    assert "knowledge-cli:" in result.stderr
    assert index.read_bytes() == before
    server = McpClient(environment=java_option)
    try:
        initialize(server)
        response = call_tool(
            server, 7, "knowledge_validate", {"root": str(published)}
        )
    finally:
        server.close()

    assert "error" not in response
    assert response["result"].get("isError") is True
    assert response["result"]["content"][0]["text"].strip()
    assert index.read_bytes() == before
