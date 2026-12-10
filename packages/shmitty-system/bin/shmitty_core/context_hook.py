"""Run the shared lifecycle hook for Shmitty filesystem context."""

from __future__ import annotations

import json
import os
import sys
import tempfile
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TextIO
from urllib.parse import quote

from .workspace import format_context

SUPPORTED_EVENTS = {"SessionStart", "UserPromptSubmit"}


def _parse_input(stream: TextIO) -> tuple[str, str, Path]:
    value = json.load(stream)
    event = value.get("hook_event_name")
    session = value.get("session_id")
    cwd = value.get("cwd")
    if event not in SUPPORTED_EVENTS:
        raise ValueError("Codex context hook failed: hook_event_name is not supported")
    if not isinstance(session, str) or not session:
        raise ValueError("Codex context hook failed: session_id is required")
    if not isinstance(cwd, str) or not cwd:
        raise ValueError("Codex context hook failed: cwd is required")
    return event, session, Path(cwd).resolve()


def _replace_state(path: Path, cwd: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(dir=path.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write(str(cwd))
        temporary.chmod(0o600)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def run(
    input_stream: TextIO,
    output_stream: TextIO,
    error_stream: TextIO,
    plugin_data: Path,
    inspect: Callable[[Path], str],
) -> int:
    """Process one lifecycle event without stopping the client session."""
    try:
        event, session, cwd = _parse_input(input_stream)
        state = plugin_data / quote(session, safe="")
        if event != "SessionStart":
            try:
                if state.read_text(encoding="utf-8") == str(cwd):
                    return 0
            except FileNotFoundError:
                pass
        context = inspect(cwd)
        _replace_state(state, cwd)
        output_stream.write(context)
    except Exception as error:  # The hook cannot stop the client session.
        error_stream.write(f"{error}\n")
    return 0


def main(
    environment: Mapping[str, str] = os.environ,
    input_stream: TextIO = sys.stdin,
    output_stream: TextIO = sys.stdout,
    error_stream: TextIO = sys.stderr,
) -> int:
    """Read one Claude Code or Codex hook event from standard input.

    ``PLUGIN_DATA`` selects Codex state when present. ``CLAUDE_PLUGIN_DATA``
    selects Claude Code state and the Codex compatibility alias.

    Args:
        environment: Client environment that supplies the plugin data directory.
        input_stream: JSON lifecycle event input.
        output_stream: Model context output.
        error_stream: Hook diagnostic output.

    Returns:
        Zero so hook configuration and inspection failures do not stop the
        client session.
    """
    plugin_data = environment.get("PLUGIN_DATA") or environment.get(
        "CLAUDE_PLUGIN_DATA"
    )
    if not plugin_data:
        print(
            "Shmitty context hook failed: PLUGIN_DATA or CLAUDE_PLUGIN_DATA is required",
            file=error_stream,
        )
        return 0
    home = Path(os.path.expanduser("~"))
    return run(
        input_stream,
        output_stream,
        error_stream,
        Path(plugin_data),
        lambda cwd: format_context(cwd, home),
    )
