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


def test_emits_main_checkout_without_registry(tmp_path):
    import subprocess
    from shmitty_core.workspace import format_context

    project = tmp_path / "project"
    subprocess.run(["git", "init", "-q", str(project)], check=True)
    event = {"hook_event_name": "SessionStart", "session_id": "a", "cwd": str(project)}

    result = invoke(tmp_path, event, lambda cwd: format_context(cwd, tmp_path))

    assert result == (0, f"Project root: {project}\nThis is the main checkout.", "")


def test_emits_workspace_only_guidance_without_project(tmp_path):
    from shmitty_core.workspace import format_context

    home = tmp_path / "home"
    workspace = tmp_path / "workspace"
    cwd = workspace / "notes"
    registry = home / ".agents" / "workspaces"
    registry.mkdir(parents=True)
    cwd.mkdir(parents=True)
    (registry / "workspace").symlink_to(workspace, target_is_directory=True)
    event = {"hook_event_name": "SessionStart", "session_id": "a", "cwd": str(cwd)}

    result = invoke(tmp_path, event, lambda path: format_context(path, home))

    assert result == (
        0,
        "\n".join(
            (
                f"Workspace root: {workspace}",
                f"Find workspace task documents at {workspace / '.agents' / 'tasks'}.",
            )
        ),
        "",
    )


def test_emits_worktree_only_guidance_without_registry(tmp_path):
    import subprocess
    from shmitty_core.workspace import format_context

    repository = tmp_path / "main"
    worktree = tmp_path / "linked"
    subprocess.run(["git", "init", "-q", str(repository)], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(repository),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "--allow-empty",
            "-qm",
            "init",
        ],
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(repository), "worktree", "add", "-q", str(worktree)],
        check=True,
    )
    event = {"hook_event_name": "SessionStart", "session_id": "a", "cwd": str(worktree)}

    result = invoke(tmp_path, event, lambda path: format_context(path, tmp_path / "home"))

    assert result == (
        0,
        "\n".join(
            (
                f"Project root: {worktree}",
                "This is a linked worktree.",
                "Use the `shmitty-version-control` skill for work in this project.",
            )
        ),
        "",
    )


def test_reports_complete_failure_without_partial_git_guidance(tmp_path, monkeypatch):
    from shmitty_core.workspace import format_context

    home = tmp_path / "home"
    workspace = tmp_path / "workspace"
    cwd = workspace / "notes"
    registry = home / ".agents" / "workspaces"
    registry.mkdir(parents=True)
    cwd.mkdir(parents=True)
    (registry / "workspace").symlink_to(workspace, target_is_directory=True)
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    git = fake_bin / "git"
    git.write_text(
        (
            "#!/bin/sh\n"
            "printf 'Project root: /partial\\n'\n"
            "printf 'git inspection failed\\n' >&2\n"
            "exit 2\n"
        ),
        encoding="utf-8",
    )
    git.chmod(0o755)
    monkeypatch.setenv("PATH", f"{fake_bin}{os.pathsep}{os.environ['PATH']}")
    event = {"hook_event_name": "SessionStart", "session_id": "a", "cwd": str(cwd)}

    result = invoke(tmp_path, event, lambda path: format_context(path, home))

    assert result == (0, "", "git inspection failed\n")


def test_reports_inspection_failure_without_stopping_session(tmp_path):
    def inspect(cwd):
        raise OSError("registry unreadable")

    event = {"hook_event_name": "SessionStart", "session_id": "a", "cwd": str(tmp_path)}

    result = invoke(tmp_path, event, inspect)

    assert result == (0, "", "registry unreadable\n")
