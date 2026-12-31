"""Translate only representable native launches and deny after possible creation."""

import argparse
import json
import os
import re
import sys
from io import StringIO
from pathlib import Path
from uuid import uuid4

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "skills/herdr-core-dination/scripts")
)
from coordination.cli import UUID, run
from coordination.runtime import Runtime

PREFIX = (
    "Native agent tooling is blocked, use the `herdr-core-dination` skill instead. "
)


def _deny(reason):
    """Build a PreToolUse refusal for the calling client.

    Args:
        reason: Guidance to display to the agent.

    Returns:
        The hook response with the native call denied.
    """
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }


def _message(data):
    """Extract the Codex V1 prompt without discarding nontext items.

    Args:
        data: Tool input for a spawn request.

    Returns:
        The string message if supplied, otherwise newline-joined text items.
        Return None for missing, mixed or malformed items.
    """
    message = data.get("message")
    if isinstance(message, str):
        return message
    items = data.get("items")
    if not isinstance(items, list):
        return None
    texts = []
    for item in items:
        if (
            not isinstance(item, dict)
            or item.get("type") != "text"
            or not isinstance(item.get("text"), str)
        ):
            return None
        texts.append(item["text"])
    return "\n".join(texts)


def _codex_version(tool, data):
    """Classify a Codex spawn by its normalized name and input fields.

    Args:
        tool: Native tool name, possibly qualified.
        data: Tool input mapping.

    Returns:
        "v1" for bare legacy names without V2 fields, "v2" for other names
        containing both spawn and agent, or None for unrelated tools.
    """
    if not isinstance(tool, str):
        return None
    compact = re.sub(r"[^a-z0-9]", "", tool.lower())
    if "spawn" not in compact or "agent" not in compact:
        return None
    if compact in ("spawnagent", "agentspawn") and not (
        "task_name" in data or "fork_turns" in data
    ):
        return "v1"
    return "v2"


def _empty_marker_in_transcript(path, call_id):
    """Check the first function call matching the hook's call ID.

    Args:
        path: JSON Lines transcript path from the hook.
        call_id: Exact tool use identifier.

    Returns:
        True only for an explicit empty encryption list on the matching call.
        Missing identifiers, file access errors and absent matches yield False.

    Raises:
        UnicodeDecodeError: The transcript contains invalid UTF-8.
    """
    if (
        not isinstance(path, str)
        or not path
        or not isinstance(call_id, str)
        or not call_id
    ):
        return False
    try:
        with open(path, encoding="utf-8") as stream:
            for line in stream:
                try:
                    record = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(record, dict):
                    continue
                payload = record.get("payload")
                if (
                    not isinstance(payload, dict)
                    or payload.get("type") != "function_call"
                    or payload.get("call_id") != call_id
                ):
                    continue
                marker = payload.get("encrypted_function_args")
                return isinstance(marker, list) and len(marker) == 0
    except OSError:
        return False
    return False


def _codex_plaintext(event):
    """Check whether the Codex V2 prompt can be forwarded.

    Args:
        event: PreToolUse mapping for the spawn.

    Returns:
        An explicit encryption marker takes precedence and permits only an
        empty list. Without one, accept a Code Mode exec- ID or an empty
        marker in the matching transcript entry. Otherwise return False.

    Raises:
        UnicodeDecodeError: The transcript contains invalid UTF-8.
    """
    # An explicit marker overrides both the call ID and older transcript data.
    if "encrypted_function_args" in event:
        marker = event["encrypted_function_args"]
        return isinstance(marker, list) and len(marker) == 0
    tool_use_id = event.get("tool_use_id")
    if isinstance(tool_use_id, str) and tool_use_id.startswith("exec-"):
        return True
    return _empty_marker_in_transcript(event.get("transcript_path"), tool_use_id)


def _codex_v1(data):
    """Translate a legacy spawn request.

    Args:
        data: Codex V1 tool input.

    Returns:
        The fork flag (default False) and possibly missing prompt, or None
        for a nonboolean fork flag.
    """
    fork = data.get("fork_context", False)
    if not isinstance(fork, bool):
        return None
    message = _message(data)
    return fork, message


def _codex_v2(data):
    """Translate a Codex spawn after verifying plaintext delivery.

    Args:
        data: Codex V2 tool input.

    Returns:
        The history inheritance flag and message. Omitted fork_turns inherits
        all history. Return None for unknown modes or a nonstring message.
    """
    fork_turns = data.get("fork_turns", "all")
    if fork_turns not in ("all", "none"):
        return None
    message = data.get("message")
    if not isinstance(message, str):
        return None
    return fork_turns == "all", message


def _claude(tool, data):
    """Identify Claude launches that request inherited history.

    Args:
        tool: Native tool name.
        data: Claude tool input.

    Returns:
        The fork flag and supplied prompt for Agent or Fork, otherwise None.
        Agent inherits history only for the fork subtype.
    """
    if tool not in ("Agent", "Fork"):
        return None
    subtype = data.get("subagent_type")
    fork = tool == "Fork" or (isinstance(subtype, str) and subtype.lower() == "fork")
    return fork, data.get("prompt")


class HookRuntime(Runtime):
    """Bind fork selection to the client and conversation in this callback."""

    def __init__(self, client, sid):
        """Capture the callback identity for one launch attempt.

        Args:
            client: Either "claude" or "codex".
            sid: Callback session UUID, or None if unavailable.
        """
        self.expected_client = client
        self.sid = sid

    def source(self):
        """Resolve the hook session after owner identifies the terminal.

        Returns:
            The client, session UUID and fork argument (the same UUID), or None
            if the app, environment or saved session fails verification.

        Raises:
            OSError: Session storage could not be inspected.
        """
        expected = "claude-code" if self.expected_client == "claude" else "codex"
        if (
            self.app != expected
            or not isinstance(self.sid, str)
            or not re.fullmatch(UUID, self.sid)
        ):
            return None
        key = (
            "CODEX_THREAD_ID"
            if self.expected_client == "codex"
            else "CLAUDE_CODE_SESSION_ID"
        )
        if os.environ.get(key, self.sid) != self.sid or not self.saved(
            self.expected_client, self.sid
        ):
            return None
        return self.expected_client, self.sid, self.sid


def redirect(event, client):
    """Decide whether to suppress a native launch and start an hc child.

    Attempt at most one launch. Deny native execution once creation is
    possible because fallback could otherwise duplicate the child.

    Args:
        event: Decoded hook input, left unchanged.
        client: Plugin selected by the hook manifest, "codex" or "claude".

    Returns:
        A denial with guidance alone for unverified Codex V2 plaintext or
        with the launch diagnostic after a creation attempt. Return None for
        unrelated events, unsupported inputs or preflight rejection.

    Raises:
        UnicodeDecodeError: The Codex transcript contains invalid UTF-8.
    """
    if (
        client not in ("codex", "claude")
        or not isinstance(event, dict)
        or event.get("hook_event_name") != "PreToolUse"
    ):
        return None
    data = event.get("tool_input")
    if not isinstance(data, dict):
        return None
    if client == "codex":
        version = _codex_version(event.get("tool_name"), data)
        if version is None:
            return None
        if version == "v2" and not _codex_plaintext(event):
            return _deny(PREFIX)
        request = _codex_v1(data) if version == "v1" else _codex_v2(data)
    else:
        request = _claude(event.get("tool_name"), data)
    if not request:
        return None
    fork, prompt = request
    if not isinstance(prompt, str) or not prompt.strip():
        return None
    name = data.get("task_name", data.get("name", "child-" + uuid4().hex[:12]))
    if not isinstance(name, str) or not re.fullmatch("[a-z0-9_-]{1,32}", name):
        return None
    args = ["fork"] if fork else ["dispatch", "--client", client]
    args.append("--name=" + name)
    if "model" in data:
        model = data["model"]
        if fork or not isinstance(model, str) or not model or model.startswith("-"):
            return None
        args.append("--model=" + model)
    runtime = HookRuntime(client, event.get("session_id"))
    code, line = run(args, StringIO(prompt), runtime)
    if code == 1:
        return None
    return _deny(PREFIX + line)


def main(argv=None):
    """Read one JSON event from stdin and print only a denial decision.

    Args:
        argv: Hook options excluding the program name. None uses process arguments.

    Raises:
        SystemExit: Argument parsing stopped, or unreadable input was ignored
            with exit status zero.
        OSError: The decision could not be written.
        UnicodeDecodeError: The Codex transcript contains invalid UTF-8.
    """
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--client", required=True, choices=("codex", "claude"))
    args = parser.parse_args(argv)
    try:
        event = json.load(sys.stdin)
    except (ValueError, OSError):
        sys.exit(0)
    decision = redirect(event, args.client)
    if decision:
        print(json.dumps(decision))


if __name__ == "__main__":
    main()
