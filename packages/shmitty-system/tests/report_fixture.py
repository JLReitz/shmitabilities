"""Shared packaged command, MCP transport and validated tree fixtures."""

import json
import math
import os
import re
import select
import subprocess
import sys
from datetime import datetime, timedelta
from itertools import count
from pathlib import Path

import pytest
import yaml

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = PACKAGE_ROOT / "bin" / "knowledge-cli"
PROTOCOL_VERSION = "2025-11-25"
TOOL_NAMES = {
    "knowledge_validate",
    "knowledge_read",
    "knowledge_search",
    "knowledge_connections",
    "knowledge_confidence",
    "knowledge_investment",
    "knowledge_verify",
    "knowledge_ontology",
}


DOCUMENT = "topic/target.md"
WHEN = "2026-02-01T00:00:00Z"
REPORTS = {
    "validate": "document field severity message",
    "read": None,
    "search": "document type subtype tags title",
    "connections": "source target origin predicate basis type shared_tags",
    "confidence": "concept confidence",
    "investment": "field value",
    "verify": "field value",
    "ontology terms": "concept tag term kind match",
    "ontology facts": "subject predicate object source link",
    "ontology requirements": "concept class property filler direction link question",
}


def arguments(report, root, when):
    parts = report.split()
    params = {"root": str(root)}
    cli = [*parts, "--root", str(root)]
    if report == "read":
        params["documents"] = [DOCUMENT]
        cli.append(DOCUMENT)
    elif report in ("connections", "confidence", "investment", "verify"):
        params["document"] = DOCUMENT
        cli.append(DOCUMENT)
    elif parts[0] == "ontology":
        params["report"] = parts[1]
    if report in ("investment", "verify"):
        params["as_of"] = when
        cli.extend(["--as-of", when])
    return cli, "knowledge_" + parts[0], params


class McpClient:
    """Exchange newline-delimited JSON-RPC messages with the packaged server."""

    def __init__(self, environment=None, command=None, cwd=None):
        process_environment = os.environ.copy()
        process_environment.update(environment or {})
        self.process = subprocess.Popen(
            command or [sys.executable, str(LAUNCHER), "mcp"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            env=process_environment,
            cwd=cwd,
        )

    def send(self, message):
        assert self.process.stdin is not None
        assert self.process.poll() is None

        self.process.stdin.write(json.dumps(message, separators=(",", ":")) + "\n")
        self.process.stdin.flush()

    def receive(self, timeout=3.0):
        assert self.process.stdout is not None

        ready, _, _ = select.select([self.process.stdout], [], [], timeout)
        assert ready, self._diagnostics()
        line = self.process.stdout.readline()
        assert line, self._diagnostics()

        return json.loads(line)

    def close(self):
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=2.0)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=2.0)

    def _diagnostics(self):
        if self.process.poll() is None or self.process.stderr is None:
            return "MCP server did not return a protocol message"

        return self.process.stderr.read()


@pytest.fixture
def client():
    result = McpClient()
    try:
        initialize(result)

        yield result
    finally:
        result.close()


def packaged_server(name, environment=None):
    """Start one server through the packaged client registration."""
    manifest = json.loads((PACKAGE_ROOT / ".mcp.json").read_text(encoding="utf-8"))
    registration = manifest["mcpServers"][name]
    return McpClient(
        environment=environment,
        command=[registration["command"], *registration["args"]],
        cwd=PACKAGE_ROOT,
    )


@pytest.fixture
def knowledge_root(tmp_path):
    root = tmp_path / "knowledge"
    source = root / "sources" / "example.com"
    source.mkdir(parents=True)
    (root / "index.md").write_text(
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
        encoding="utf-8",
    )
    (root / "ontology.ttl").write_text(
        """@prefix ex: <https://example.org/knowledge/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:test a owl:Class ; rdfs:label "test" .
""",
        encoding="utf-8",
    )
    (root / "sources" / "index.md").write_text(
        "---\n---\n# Sources\n\n- [Example](example.com/)\n",
        encoding="utf-8",
    )
    tools = root / "tools"
    tools.mkdir()
    (tools / "index.md").write_text(
        "---\n---\n# Tools\n",
        encoding="utf-8",
    )
    topic = root / "topic"
    topic.mkdir()
    (topic / "ontology.ttl").write_text(
        """@prefix ex: <https://example.org/knowledge/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:topic a owl:Class ; rdfs:label "topic" .
""",
        encoding="utf-8",
    )
    (topic / "index.md").write_text(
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
        encoding="utf-8",
    )
    (topic / "target.md").write_text(
        """---
type: Concept
title: Target
description: Test target.
tags: [topic, test]
history:
  created: 2026-01-01T00:00:00Z
  updates: []
---
See the [source](/sources/example.com/page.md).
""",
        encoding="utf-8",
    )
    (source / "index.md").write_text(
        """---
type: Reference
title: Example source
description: Example source index.
tags: [sources, example.com, test]
resource: https://example.com/
resource_type: Website
timestamp: 2026-01-01T00:00:00Z
---
Example source abstract.

---

# Contents

- [Page](page.md)
""",
        encoding="utf-8",
    )
    (source / "page.md").write_text(
        """---
type: Reference
title: Example page
description: Complete example page.
tags: [sources, example.com, test]
resource: https://example.com/page
resource_type: Webpage
timestamp: 2026-01-01T00:00:00Z
---
Complete report sentinel.
""",
        encoding="utf-8",
    )
    return root


def call_tool(client, request_id, name, arguments):
    client.send(
        {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        }
    )

    return client.receive()


def initialize(client, version=PROTOCOL_VERSION):
    client.send(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": version,
                "capabilities": {},
                "clientInfo": {"name": "pytest", "version": "1"},
            },
        }
    )
    response = client.receive()
    assert response["id"] == 1
    assert response["result"]["protocolVersion"] == PROTOCOL_VERSION
    client.send({"jsonrpc": "2.0", "method": "notifications/initialized"})


@pytest.fixture
def cli():
    def invoke(*args, env=None):
        return subprocess.run(
            [sys.executable, str(LAUNCHER), *args],
            text=True, capture_output=True, timeout=45, env=env,
        )

    return invoke


@pytest.fixture
def mcp(client):
    ids = count(100)

    def invoke(name, params, failed=False):
        request_id = next(ids)
        response = call_tool(client, request_id, name, params)
        assert response["jsonrpc"] == "2.0"
        assert response["id"] == request_id
        assert "error" not in response
        result = response["result"]
        assert result.get("isError", False) is failed
        blocks = result["content"]
        assert isinstance(blocks, list) and blocks
        assert all(block["type"] == "text" for block in blocks)
        text = "".join(block["text"] for block in blocks)
        assert text.strip()
        return text

    return invoke


@pytest.fixture
def published(knowledge_root):
    from knowledge_cli.index_validation import validate_and_publish

    assert validate_and_publish(knowledge_root).published
    return knowledge_root


def _nonempty(cell):
    assert isinstance(cell, str) and cell and cell == cell.strip()
    return cell


def _cells_are_flat(text):
    assert isinstance(text, str) and text
    assert text.endswith("\n") and not text.endswith("\n\n")
    assert "\r" not in text
    for character in text:
        assert character == "\n" or character == "\t" or ord(character) >= 32


def _parse_tsv(report, text):
    columns = tuple(REPORTS[report].split())
    _cells_are_flat(text)
    lines = text[:-1].split("\n")
    assert lines[0] == "\t".join(columns)
    rows = [line.split("\t") for line in lines]
    assert all(len(row) == len(columns) for row in rows)
    return rows[1:]


def _is_absolute_path(cell):
    if not isinstance(cell, str) or not cell or cell != cell.strip():
        return False
    if not cell.startswith("/") or not cell.endswith(".md"):
        return False
    if "\\" in cell:
        return False
    parts = cell[1:].split("/")
    return bool(parts) and all(part not in ("", ".", "..") for part in parts)


def _absolute_path(cell):
    _nonempty(cell)
    assert _is_absolute_path(cell), cell
    return cell


def _is_iri(cell):
    return (
        isinstance(cell, str)
        and bool(cell)
        and cell == cell.strip()
        and bool(re.fullmatch(r"[A-Za-z][A-Za-z0-9+.-]*:\S+", cell))
    )


def _iri(cell):
    _nonempty(cell)
    assert _is_iri(cell), cell
    return cell


def _valid_class_expression(value):
    if _is_iri(value):
        return True
    if value.startswith("one(") and value.endswith(")"):
        inner = value[4:-1]
        return _is_iri(inner)
    if value.startswith("some(") and value.endswith(")"):
        inner = value[5:-1]
        separator = inner.find(", ")
        return (
            separator > 0
            and _is_iri(inner[:separator])
            and _valid_class_expression(inner[separator + 2:])
        )
    for index in range(len(value)):
        if value.startswith(" and ", index):
            if _valid_class_expression(value[:index]) and _valid_class_expression(
                value[index + 5:]
            ):
                return True
    return False


def _relative_path(cell):
    _nonempty(cell)
    assert not cell.startswith("/") and cell.endswith(".md")
    assert "\\" not in cell
    parts = cell.split("/")
    assert parts and all(part not in ("", ".", "..") for part in parts)
    return cell


def _tag_list(cell):
    tags = cell.split(", ") if cell else []
    assert tags
    assert all(tag and tag == tag.strip() and "," not in tag for tag in tags)
    assert len(tags) == len(set(tags))
    return tuple(tags)


def _timestamp(cell):
    _nonempty(cell)
    try:
        parsed = datetime.fromisoformat(cell.replace("Z", "+00:00"))
    except ValueError:
        assert False, f"invalid ISO 8601 timestamp: {cell}"
    assert parsed.tzinfo is not None
    assert parsed.utcoffset() == timedelta(0)
    return parsed


def _score(cell):
    _nonempty(cell)
    assert re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)", cell), cell
    value = float(cell)
    assert math.isfinite(value) and 0.0 <= value <= 1.0, cell
    return value


def _count(cell):
    _nonempty(cell)
    assert re.fullmatch(r"(?:0|[1-9]\d*)", cell), cell
    return int(cell)


def _positive_count(cell):
    value = _count(cell)
    assert value > 0
    return value


def _execution_mapping(value):
    assert isinstance(value, dict)
    assert "reference_type" not in value
    if "commands" in value:
        assert set(value) == {"commands", "receipt", "attester"}
        commands = value["commands"]
        assert isinstance(commands, list) and len(commands) >= 2
        for entry in commands:
            assert isinstance(entry, dict)
            assert {"runtime", "command"} <= set(entry)
            _nonempty(entry["runtime"])
            _nonempty(entry["command"])
            if "args" in entry:
                assert isinstance(entry["args"], list)
    else:
        assert set(value) == {"runtime", "command", "args", "receipt", "attester"}
        _nonempty(value["runtime"])
        _nonempty(value["command"])
        assert isinstance(value["args"], list)
    assert isinstance(value["receipt"], list)
    attester = value["attester"]
    assert isinstance(attester, dict)
    assert "command" in attester
    _nonempty(attester["command"])
    if "args" in attester:
        assert isinstance(attester["args"], list)


SUPPORT_NAVIGATION_PATHS = frozenset(
    {"/index.md", "/sources/index.md", "/tools/index.md"}
)


def _read_sections(text, navigation_paths=None):
    navigation = (
        SUPPORT_NAVIGATION_PATHS
        if navigation_paths is None
        else frozenset(navigation_paths)
    )
    _cells_are_flat(text)
    lines = text[:-1].split("\n")
    starts = []
    fence = None
    for index, line in enumerate(lines):
        stripped = line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            marker = stripped[0]
            if fence is None:
                fence = marker
            elif fence == marker:
                fence = None
            continue
        if fence is None and line.startswith("# /"):
            starts.append(index)
    assert starts and starts[0] == 0
    assert fence is None
    sections = []
    for position, start in enumerate(starts):
        path = _absolute_path(lines[start][2:])
        if position + 1 < len(starts):
            next_start = starts[position + 1]
            assert next_start > start + 1
            assert lines[next_start - 1] == ""
            content = lines[start + 1:next_start - 1]
        else:
            content = lines[start + 1:]
        tags = None
        if content and content[0].startswith("**Tags:**"):
            assert content[0].startswith("**Tags:** ")
            tags = _tag_list(content[0][len("**Tags:** "):])
            content = content[1:]
        if tags is None:
            if navigation_paths is None:
                assert path.endswith("/index.md")
            else:
                assert path in navigation
        execution_positions = [
            index for index, line in enumerate(content) if line == "**Execution:**"
        ]
        assert len(execution_positions) <= 1
        if execution_positions:
            index = execution_positions[0]
            assert index > 0
            assert content[index - 1].startswith(("http://", "https://"))
            assert index + 1 < len(content) and content[index + 1] == "```yaml"
            try:
                closing = content.index("```", index + 2)
            except ValueError:
                assert False, "unterminated Execution YAML block"
            parsed = yaml.safe_load("\n".join(content[index + 2:closing]))
            _execution_mapping(parsed)
        sections.append((path, tags, content))
    assert len({path for path, _, _ in sections}) == len(sections)
    return sections


def _check_read(text, expected_paths=None, navigation_paths=None):
    sections = _read_sections(text, navigation_paths)
    by_path = {path: (tags, content) for path, tags, content in sections}
    required = (
        ("/topic/index.md", "/topic/target.md")
        if expected_paths is None
        else tuple(expected_paths)
    )
    assert required
    paths = [path for path, _, _ in sections]
    positions = []
    for path in required:
        assert path in by_path, f"missing read section: {path}"
        positions.append(paths.index(path))
    assert positions == sorted(positions)
    for expected in required:
        tags, content = by_path[expected]
        if expected.endswith("/index.md"):
            if "---" in content:
                separator = content.index("---")
                if separator > 0:
                    assert content[separator - 1] != ""
                if separator < len(content) - 1:
                    assert content[separator + 1] == ""
                    assert separator + 2 < len(content)
                    assert any(line.strip() for line in content[separator + 2:])
            else:
                assert not content or any(line.strip() for line in content)
        else:
            assert tags is not None
            assert any(line.strip() for line in content)


def _check_validate(text, outcome):
    rows = _parse_tsv("validate", text)
    assert rows
    findings, final = rows[:-1], rows[-1]
    assert final[0] == "result" and final[2:] == ["", ""]
    assert final[1] in {"published", "invalid"}
    if outcome is not None:
        assert final[1] == outcome
    errors = 0
    for document, field, severity, message in findings:
        _relative_path(document)
        _nonempty(field)
        _nonempty(message)
        assert severity in {"error", "warning"}
        if severity == "error":
            errors += 1
    assert (final[1] == "invalid") == (errors > 0)


def _parse_verify_tables(text):
    _cells_are_flat(text)
    lines = text[:-1].split("\n")
    tables = []
    current = None
    for line in lines:
        cells = line.split("\t")
        assert len(cells) == 2
        if cells == ["field", "value"]:
            if current is not None:
                tables.append(current)
            current = []
        else:
            assert current is not None
            current.append(cells)
    if current is not None:
        tables.append(current)
    assert tables
    reports = []
    for rows in tables:
        assert len(rows) >= 3
        assert [row[0] for row in rows[:3]] == ["document", "evaluated", "result"]
        document = _absolute_path(rows[0][1])
        _timestamp(rows[1][1])
        result = rows[2][1]
        assert result in {"valid", "invalid"}
        findings = []
        for field, message in rows[3:]:
            assert field not in {"document", "evaluated", "result"}
            _nonempty(field)
            _nonempty(message)
            findings.append((field, message))
        errors = [item for item in findings if item[0] != "warning"]
        assert (result == "invalid") == bool(errors)
        reports.append((document, rows[1][1], result, tuple(findings)))
    seen = {}
    for report in reports:
        if report[0] in seen:
            assert seen[report[0]] == report
        else:
            seen[report[0]] = report
    return reports


def _check_verify(text, result):
    reports = _parse_verify_tables(text)
    if result is not None:
        assert all(item[2] == result for item in reports)


def _check_search(text):
    rows = _parse_tsv("search", text)
    seen = set()
    for document, document_type, subtype, tags, title in rows:
        _relative_path(document)
        assert document not in seen
        seen.add(document)
        assert document_type in {"Concept", "Reference"}
        _tag_list(tags)
        _nonempty(title)
        if subtype:
            _nonempty(subtype)


def _check_connections(text):
    rows = _parse_tsv("connections", text)
    rows_seen = set()
    edges = {}
    for source, target, origin, predicate, basis, document_type, shared in rows:
        _absolute_path(source)
        _absolute_path(target)
        _nonempty(origin)
        _nonempty(predicate)
        _nonempty(basis)
        assert document_type in {"Concept", "Reference"}
        assert (origin, basis) in {
            ("authored", "Markdown link"),
            ("authored", "ontology assertion"),
            ("derived", "OWL 2 RL"),
        }
        if shared:
            _tag_list(shared)
        row = (source, target, origin, predicate, basis, document_type, shared)
        assert row not in rows_seen
        rows_seen.add(row)
        edge = row[:5]
        assert edge not in edges
        edges[edge] = row


def _check_confidence(text):
    rows = _parse_tsv("confidence", text)
    assert rows
    seen = set()
    for concept, score in rows:
        _absolute_path(concept)
        assert concept not in seen
        seen.add(concept)
        _score(score)


def _check_investment(text):
    rows = _parse_tsv("investment", text)
    fields = [row[0] for row in rows]
    assert all(len(row) == 2 for row in rows)
    assert len(fields) == len(set(fields))
    if "connection" in fields:
        ordered = [
            "concept", "evaluated", "confidence", "consistency",
            "applicable", "fulfilled", "open", "qualifying_links", "target", "connection",
            "investment",
        ]
    else:
        ordered = ["concept", "evaluated", "confidence", "consistency", "applicable", "fulfilled", "open", "qualifying_links", "investment"]
    assert fields == ordered
    values = dict(rows)
    _absolute_path(values["concept"])
    _timestamp(values["evaluated"])
    confidence = _score(values["confidence"])
    consistency = _score(values["consistency"])
    assert consistency >= 0.0
    investment = _score(values["investment"])
    if "connection" in values:
        fulfilled = _count(values["fulfilled"])
        open_count = _count(values["open"])
        qualifying = _count(values["qualifying_links"])
        target = _positive_count(values["target"])
        connection = _score(values["connection"])
        assert _count(values["applicable"]) == fulfilled + open_count
        assert abs(connection - fulfilled / max(fulfilled + open_count, target)) <= 1e-6
        product = confidence * consistency * connection
    else:
        product = confidence * consistency
    assert abs(investment - product) <= 3e-6


def _check_terms(text):
    rows = _parse_tsv("ontology terms", text)
    seen = set()
    for concept, tag, term, kind, match in rows:
        _absolute_path(concept)
        _nonempty(tag)
        _iri(term)
        assert kind in {"class", "property", "individual"}
        assert match in {"rdfs:label", "IRI local name"}
        key = (concept, tag)
        assert key not in seen
        seen.add(key)


def _valid_authored_endpoint(path):
    if not _is_absolute_path(path):
        return False
    if "->" in path or "→" in path:
        return False
    return re.search(r"[ \t]*[;,][ \t]*/", path) is None


def _valid_authored_links(link):
    _nonempty(link)
    if not all(character.isprintable() for character in link):
        return False
    if not link.startswith("/"):
        return False
    separator = re.compile(r"[ \t]*(?:->|→|,|;)[ \t]*")

    def complete(tokens):
        if len(tokens) % 2:
            return False
        pairs = [
            (tokens[index], tokens[index + 1])
            for index in range(0, len(tokens), 2)
        ]
        return bool(pairs) and len(pairs) == len(set(pairs))

    def parse(position, tokens):
        if link[position] != "/":
            return False
        for match in re.finditer(r"\.md(?![A-Za-z0-9_.-])", link[position:]):
            end = position + match.end()
            token = link[position:end]
            if not _valid_authored_endpoint(token):
                continue
            if end == len(link):
                if complete([*tokens, token]):
                    return True
                continue
            boundary = separator.match(link, end)
            if boundary is None:
                continue
            next_position = boundary.end()
            if next_position >= len(link) or link[next_position] != "/":
                continue
            if parse(next_position, [*tokens, token]):
                return True
        return False

    return parse(0, [])


def _check_facts(text):
    rows = _parse_tsv("ontology facts", text)
    triples = set()
    for subject, predicate, obj, source, link in rows:
        for term in (subject, predicate, obj):
            _iri(term)
        triple = (subject, predicate, obj)
        assert triple not in triples
        triples.add(triple)
        assert source in {"asserted", "inferred"}
        # Intrinsic/module assertions are asserted without a Markdown link;
        # only inferred rows require an empty link cell.
        if source == "inferred":
            assert link == ""
        elif link:
            assert _valid_authored_links(link), link


def _check_requirements(text):
    rows = _parse_tsv("ontology requirements", text)
    groups = {}
    for concept, source_class, property_name, filler, direction, link, question in rows:
        assert question.strip()
        _absolute_path(concept)
        assert _valid_class_expression(source_class), source_class
        _iri(property_name)
        assert _valid_class_expression(filler), filler
        assert direction in {"outbound", "inbound"}
        if link:
            _absolute_path(link)
        item = (concept, source_class, property_name, filler, direction, link)
        key = item[:-1]
        assert item not in groups.get(key, set())
        groups.setdefault(key, set()).add(item)
        assert not ("" in {value[-1] for value in groups[key]} and len(groups[key]) > 1)


def check_report(
    report,
    text,
    *,
    outcome=None,
    result=None,
    expected_paths=None,
    navigation_paths=None,
):
    if report == "read":
        _check_read(text, expected_paths, navigation_paths)
        return
    if report == "validate":
        _check_validate(text, outcome)
        return
    if report == "verify":
        _check_verify(text, result)
        return
    {
        "search": _check_search,
        "connections": _check_connections,
        "confidence": _check_confidence,
        "investment": _check_investment,
        "ontology terms": _check_terms,
        "ontology facts": _check_facts,
        "ontology requirements": _check_requirements,
    }[report](text)
