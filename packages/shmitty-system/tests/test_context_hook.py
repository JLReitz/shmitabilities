"""Public behavior for the packaged filesystem context hook."""

import importlib
import io
import json
import os
import sys
from pathlib import Path

BIN = Path(__file__).resolve().parents[1] / "bin"
sys.path.insert(0, str(BIN))


def load_hook():
    return importlib.import_module("shmitty_core.context_hook")


def invoke(tmp_path, event, inspect):
    output = io.StringIO()
    errors = io.StringIO()
    status = load_hook().run(
        io.StringIO(json.dumps(event)),
        output,
        errors,
        tmp_path / "state",
        inspect,
    )
    return status, output.getvalue(), errors.getvalue()


def test_emits_at_startup_and_after_directory_change(tmp_path):
    first = tmp_path / "one"
    second = tmp_path / "two"
    first.mkdir()
    second.mkdir()
    def inspect(cwd):
        return f"context:{cwd}"

    startup = invoke(
        tmp_path,
        {"hook_event_name": "SessionStart", "session_id": "a", "cwd": str(first)},
        inspect,
    )
    unchanged = invoke(
        tmp_path,
        {"hook_event_name": "UserPromptSubmit", "session_id": "a", "cwd": str(first)},
        inspect,
    )
    changed = invoke(
        tmp_path,
        {"hook_event_name": "UserPromptSubmit", "session_id": "a", "cwd": str(second)},
        inspect,
    )

    assert startup == (0, f"context:{first.resolve()}", "")
    assert unchanged == (0, "", "")
    assert changed == (0, f"context:{second.resolve()}", "")


def test_reports_inspection_failure_without_stopping_session(tmp_path):
    cwd = tmp_path / "one"
    cwd.mkdir()

    def inspect(_cwd):
        raise OSError("registry unreadable")

    status, output, errors = invoke(
        tmp_path,
        {"hook_event_name": "SessionStart", "session_id": "a", "cwd": str(cwd)},
        inspect,
    )

    assert status == 0
    assert output == ""
    assert errors == "registry unreadable\n"


def test_main_accepts_claude_plugin_data(tmp_path, monkeypatch):
    """Cover the README client lifecycle state directory for Claude Code."""
    hook = load_hook()
    output = io.StringIO()
    errors = io.StringIO()
    cwd = tmp_path / "workspace"
    cwd.mkdir()
    monkeypatch.setattr(hook, "format_context", lambda _cwd, _home: "")

    status = hook.main(
        environment={"CLAUDE_PLUGIN_DATA": os.fspath(tmp_path / "claude-data")},
        input_stream=io.StringIO(
            json.dumps(
                {
                    "hook_event_name": "SessionStart",
                    "session_id": "claude-session",
                    "cwd": os.fspath(cwd),
                }
            )
        ),
        output_stream=output,
        error_stream=errors,
    )

    assert status == 0
    assert output.getvalue() == ""
    assert errors.getvalue() == ""
    assert (tmp_path / "claude-data" / "claude-session").read_text(
        encoding="utf-8"
    ) == os.fspath(cwd.resolve())


def test_main_prefers_codex_plugin_data(tmp_path, monkeypatch):
    """Cover the README client lifecycle state-directory precedence."""
    hook = load_hook()
    cwd = tmp_path / "workspace"
    cwd.mkdir()
    monkeypatch.setattr(hook, "format_context", lambda _cwd, _home: "")

    status = hook.main(
        environment={
            "PLUGIN_DATA": os.fspath(tmp_path / "codex-data"),
            "CLAUDE_PLUGIN_DATA": os.fspath(tmp_path / "claude-data"),
        },
        input_stream=io.StringIO(
            json.dumps(
                {
                    "hook_event_name": "SessionStart",
                    "session_id": "shared-session",
                    "cwd": os.fspath(cwd),
                }
            )
        ),
        output_stream=io.StringIO(),
        error_stream=io.StringIO(),
    )

    assert status == 0
    assert (tmp_path / "codex-data" / "shared-session").exists()
    assert not (tmp_path / "claude-data").exists()


def test_hook_manifest_uses_portable_plugin_root():
    """Cover the README client registration path shared by both clients."""
    package_root = Path(__file__).resolve().parents[1]
    manifest = json.loads(
        (package_root / "hooks" / "hooks.json").read_text(encoding="utf-8")
    )

    commands = [
        hook["command"]
        for event_hooks in manifest["hooks"].values()
        for registration in event_hooks
        for hook in registration["hooks"]
    ]

    assert commands == [
        'python3 "${CLAUDE_PLUGIN_ROOT}/bin/context-hook"',
        'python3 "${CLAUDE_PLUGIN_ROOT}/bin/context-hook"',
    ]
