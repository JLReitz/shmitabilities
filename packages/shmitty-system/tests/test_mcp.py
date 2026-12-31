"""Black-box tests for the packaged knowledge MCP interface."""

import os
import select
import time

import pytest

from report_fixture import (
    TOOL_NAMES,
    McpClient,
    call_tool,
    client,
    initialize,
    knowledge_root,
    packaged_server,
)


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
    assert tools["knowledge_validate"]["annotations"]["destructiveHint"] is True


def test_offers_supported_version_for_unsupported_proposal():
    server = McpClient()
    try:
        initialize(server, "2000-01-01")
    finally:
        server.close()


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


@pytest.mark.parametrize(("method", "params", "code"), [
    ("tools/call", {"name": "knowledge_unknown"}, -32602),
    ("tools/call", {}, -32602),
    ("tools/call", {"name": "knowledge_read", "arguments": []}, -32602),
    ("unknown", {}, -32601),
])
def test_protocol_error_for_unavailable_operation(client, method, params, code):
    client.send({"jsonrpc": "2.0", "id": 9, "method": method, "params": params})

    response = client.receive()

    assert response["id"] == 9
    assert "result" not in response
    assert response["error"]["code"] == code


@pytest.mark.parametrize("tool", sorted(TOOL_NAMES))
def test_tool_error_for_invalid_known_input(client, tool):
    response = call_tool(client, 8, tool, {"root": 42})

    assert "error" not in response
    assert response["result"]["isError"] is True
    assert response["result"]["content"][0]["text"].strip()


@pytest.mark.parametrize("bad_id", [None, []])
def test_base_protocol_ping_and_invalid_request_id(client, bad_id):
    client.send({"jsonrpc": "2.0", "id": 10, "method": "ping"})
    ping = client.receive()
    client.send({"jsonrpc": "2.0", "id": bad_id, "method": "tools/list"})
    invalid = client.receive()

    assert ping == {"jsonrpc": "2.0", "id": 10, "result": {}}
    assert "error" in invalid and "result" not in invalid
    assert invalid["id"] is None
    assert invalid["error"]["code"] == -32600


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
