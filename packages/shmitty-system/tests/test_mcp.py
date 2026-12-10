"""Black-box tests for the packaged knowledge MCP interface."""

import json
import os
import select
import subprocess
import sys
import time
from pathlib import Path

import pytest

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

    def receive_stderr(self, timeout=0.2):
        assert self.process.stderr is not None

        ready, _, _ = select.select([self.process.stderr], [], [], timeout)
        if not ready:
            return ""

        return self.process.stderr.readline()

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


def test_manifest_registers_only_supported_servers():
    manifest = json.loads((PACKAGE_ROOT / ".mcp.json").read_text(encoding="utf-8"))

    assert set(manifest["mcpServers"]) == {"shmitty-knowledge"}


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


def test_packaged_registration_starts_isolated_server(tmp_path):
    (tmp_path / "sitecustomize.py").write_text(
        "raise RuntimeError('PYTHONPATH reached packaged MCP server')\n",
        encoding="utf-8",
    )
    result = packaged_server("shmitty-knowledge", {"PYTHONPATH": str(tmp_path)})
    try:
        initialize(result)

        diagnostics = result.receive_stderr()
    finally:
        result.close()

    assert diagnostics == ""


def test_packaged_registration_uses_packaged_ontology_runtime(knowledge_root):
    result = packaged_server(
        "shmitty-knowledge",
        {"SHMIT_OWL_JAR": "/missing/user-selected-hermit.jar"},
    )
    try:
        initialize(result)
        result.send(
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {
                    "name": "knowledge_validate",
                    "arguments": {"root": str(knowledge_root)},
                },
            }
        )

        response = result.receive(timeout=30.0)
    finally:
        result.close()

    assert "error" not in response
    assert response["result"].get("isError") is not True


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


def initialize(client):
    client.send(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "pytest", "version": "1"},
            },
        }
    )
    response = client.receive()
    assert response["id"] == 1
    assert response["result"]["protocolVersion"] == PROTOCOL_VERSION
    client.send({"jsonrpc": "2.0", "method": "notifications/initialized"})


def test_tool_catalog_matches_documented_contract(client):
    client.send({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})

    response = client.receive()
    tools = {tool["name"]: tool for tool in response["result"]["tools"]}
    assert set(tools) == TOOL_NAMES
    assert tools["knowledge_read"]["inputSchema"]["required"] == ["documents"]
    assert tools["knowledge_ontology"]["inputSchema"]["properties"]["report"]["enum"] == [
        "terms",
        "facts",
        "requirements",
    ]
    assert not tools["knowledge_validate"]["annotations"]["readOnlyHint"]
    assert all(tool["annotations"]["readOnlyHint"] for name, tool in tools.items() if name != "knowledge_validate")
    assert all(not tool["annotations"]["destructiveHint"] for tool in tools.values())


def test_read_and_search_return_complete_existing_text(client, knowledge_root):
    validation = call_tool(client, 2, "knowledge_validate", {"root": str(knowledge_root)})
    search = call_tool(
        client,
        3,
        "knowledge_search",
        {"root": str(knowledge_root), "tags": ["test"], "type": "Reference"},
    )
    read = call_tool(
        client,
        4,
        "knowledge_read",
        {"root": str(knowledge_root), "documents": ["sources/example.com/page.md"]},
    )

    assert validation["result"].get("isError") is not True
    assert (knowledge_root / "index.json").is_file()
    search_text = search["result"]["content"][0]["text"]
    read_text = read["result"]["content"][0]["text"]
    assert search["result"].get("isError") is not True
    assert "document\ttype\tsubtype\ttags\ttitle" in search_text
    assert "sources/example.com/page.md\tReference" in search_text
    assert read["result"].get("isError") is not True
    assert read_text.endswith("Complete report sentinel.\n")


def test_read_returns_sanctioned_execution_metadata(client, knowledge_root):
    command = knowledge_root / "sources" / "example.com" / "command.md"
    command.write_text(
        """---
type: Reference
reference_type: Command
title: Example command
description: Reproduces example evidence.
tags: [sources, example.com, test]
resource: https://example.com/page
resource_type: Webpage
timestamp: 2026-01-01T00:00:00Z
runtime: python3
command: run-example --value "${value}"
args:
  - {name: value, type: string, required: true}
receipt: [result]
attester:
  command: attest-example "${receipt_file}"
  args:
    - {name: receipt_file, type: path, required: true}
---
Example command body.
""",
        encoding="utf-8",
    )
    source_index = knowledge_root / "sources" / "example.com" / "index.md"
    source_index.write_text(
        source_index.read_text(encoding="utf-8").replace(
            "- [Page](page.md)",
            "- [Command](command.md)\n- [Page](page.md)",
        ),
        encoding="utf-8",
    )

    validation = call_tool(client, 39, "knowledge_validate", {"root": str(knowledge_root)})
    response = call_tool(
        client,
        40,
        "knowledge_read",
        {
            "root": str(knowledge_root),
            "documents": ["sources/example.com/command.md"],
        },
    )

    assert validation["result"].get("isError") is not True
    text = response["result"]["content"][0]["text"]
    assert response["result"].get("isError") is not True
    assert "**Execution:**\n```yaml\nruntime: python3" in text
    assert 'command: run-example --value "${value}"' in text
    assert "args:\n- name: value" in text
    assert "receipt:\n- result" in text
    assert 'command: attest-example "${receipt_file}"' in text
    assert "reference_type:" not in text


def test_invalid_verification_is_normal_result(client, knowledge_root):
    validation = call_tool(client, 4, "knowledge_validate", {"root": str(knowledge_root)})
    response = call_tool(
        client,
        5,
        "knowledge_verify",
        {
            "root": str(knowledge_root),
            "document": "topic/target.md",
            "as_of": "2025-01-02T00:00:00Z",
        },
    )

    assert validation["result"].get("isError") is not True
    assert response["result"].get("isError") is not True
    assert "result\tinvalid" in response["result"]["content"][0]["text"]


def test_environment_root_fallback_and_explicit_precedence(knowledge_root, tmp_path):
    client = McpClient({"SHMIT_KNOWLEDGE_ROOT": str(knowledge_root)})
    try:
        initialize(client)

        validation = call_tool(client, 5, "knowledge_validate", {})
        fallback_result = call_tool(client, 6, "knowledge_search", {"tags": ["test"]})
    finally:
        client.close()

    client = McpClient({"SHMIT_KNOWLEDGE_ROOT": str(tmp_path / "missing")})
    try:
        initialize(client)

        explicit_result = call_tool(
            client,
            7,
            "knowledge_search",
            {"root": str(knowledge_root), "tags": ["test"]},
        )
    finally:
        client.close()

    assert validation["result"].get("isError") is not True
    assert fallback_result["result"].get("isError") is not True
    assert explicit_result["result"].get("isError") is not True


def test_invalid_validation_retains_published_index(client, knowledge_root):
    validation = call_tool(client, 8, "knowledge_validate", {"root": str(knowledge_root)})
    assert validation["result"].get("isError") is not True
    index = knowledge_root / "index.json"
    published = index.read_bytes()
    target = knowledge_root / "topic" / "target.md"
    target.write_text("invalid document\n", encoding="utf-8")

    invalid = call_tool(client, 9, "knowledge_validate", {"root": str(knowledge_root)})

    assert invalid["result"].get("isError") is not True
    assert "invalid" in invalid["result"]["content"][0]["text"].lower()
    assert index.read_bytes() == published


INDEXED_TOOL_ARGUMENTS = (
    ("knowledge_read", {"documents": ["topic/target.md"]}),
    ("knowledge_search", {"tags": ["test"]}),
    ("knowledge_connections", {"document": "topic/target.md"}),
    ("knowledge_confidence", {"document": "topic/target.md"}),
    (
        "knowledge_investment",
        {
            "document": "topic/target.md",
            "as_of": "2026-01-02T00:00:00Z",
        },
    ),
    (
        "knowledge_verify",
        {
            "document": "topic/target.md",
            "as_of": "2026-01-02T00:00:00Z",
        },
    ),
    ("knowledge_ontology", {"report": "terms"}),
)


@pytest.mark.parametrize("tool_name,arguments", INDEXED_TOOL_ARGUMENTS)
def test_indexed_tool_requires_index(client, knowledge_root, tool_name, arguments):
    response = call_tool(
        client,
        10,
        tool_name,
        {"root": str(knowledge_root), **arguments},
    )

    assert response["result"]["isError"] is True
    assert "index" in response["result"]["content"][0]["text"].lower()


@pytest.mark.parametrize("tool_name,arguments", INDEXED_TOOL_ARGUMENTS)
def test_indexed_tool_rejects_stale_fingerprint(client, knowledge_root, tool_name, arguments):
    validation = call_tool(client, 11, "knowledge_validate", {"root": str(knowledge_root)})
    assert validation["result"].get("isError") is not True
    source = knowledge_root / "sources" / "example.com" / "page.md"
    source.write_text(
        source.read_text(encoding="utf-8") + "\nChanged.\n",
        encoding="utf-8",
    )

    response = call_tool(
        client,
        12,
        tool_name,
        {"root": str(knowledge_root), **arguments},
    )

    assert response["result"]["isError"] is True
    assert "stale" in response["result"]["content"][0]["text"].lower()


def test_malformed_calls_and_unknown_tools_are_protocol_errors(client):
    missing_input = call_tool(client, 8, "knowledge_read", {})
    unknown_tool = call_tool(client, 9, "knowledge_unknown", {})

    assert missing_input["error"]["code"] == -32602
    assert unknown_tool["error"]["code"] == -32601


def test_base_protocol_ping_and_invalid_request_id(client):
    client.send({"jsonrpc": "2.0", "id": 10, "method": "ping"})
    ping = client.receive()
    client.send({"jsonrpc": "2.0", "id": [], "method": "tools/list"})
    invalid = client.receive()

    assert ping == {"jsonrpc": "2.0", "id": 10, "result": {}}
    assert invalid["id"] is None
    assert invalid["error"]["code"] == -32600


@pytest.mark.parametrize("tool_name", sorted(TOOL_NAMES - {"knowledge_search"}))
def test_knowledge_errors_are_tool_errors(client, tmp_path, tool_name):
    arguments = {"root": str(tmp_path / "missing")}
    if tool_name == "knowledge_validate":
        pass
    elif tool_name == "knowledge_read":
        arguments["documents"] = ["missing.md"]
    elif tool_name == "knowledge_ontology":
        arguments["report"] = "terms"
    else:
        arguments["document"] = "missing.md"

    response = call_tool(client, 20, tool_name, arguments)

    assert response["result"]["isError"] is True
    assert response["result"]["content"][0]["text"]


def test_requests_run_concurrently_and_cancelled_result_is_omitted(client, knowledge_root, tmp_path):
    validation = call_tool(client, 29, "knowledge_validate", {"root": str(knowledge_root)})
    assert validation["result"].get("isError") is not True
    blocked_root = tmp_path / "blocked-root"
    blocked_root.mkdir()
    blocked = blocked_root / "blocked.md"
    os.mkfifo(blocked)
    client.send(
        {
            "jsonrpc": "2.0",
            "id": 30,
            "method": "tools/call",
            "params": {
                "name": "knowledge_validate",
                "arguments": {"root": str(blocked_root)},
            },
        }
    )
    client.send(
        {
            "jsonrpc": "2.0",
            "id": 31,
            "method": "tools/call",
            "params": {
                "name": "knowledge_search",
                "arguments": {"root": str(knowledge_root), "tags": ["test"]},
            },
        }
    )

    concurrent = client.receive()
    assert concurrent["id"] == 31
    client.send(
        {
            "jsonrpc": "2.0",
            "method": "notifications/cancelled",
            "params": {"requestId": 30, "reason": "test cancellation"},
        }
    )
    deadline = time.monotonic() + 2.0
    while True:
        try:
            descriptor = os.open(blocked, os.O_WRONLY | os.O_NONBLOCK)
            break
        except OSError:
            assert time.monotonic() < deadline
            time.sleep(0.01)
    with os.fdopen(descriptor, "w", encoding="utf-8") as fifo:
        fifo.write("---\ntype: Concept\ntitle: Blocked\ntags: [test]\n---\n")
    client.send({"jsonrpc": "2.0", "id": 32, "method": "tools/list", "params": {}})

    follow_up = client.receive()
    assert follow_up["id"] == 32
    assert not select.select([client.process.stdout], [], [], 0.2)[0]
    assert not (blocked_root / "index.json").exists()
