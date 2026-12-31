"""Resolve workspaces from the Shmitty workspace registry."""

from __future__ import annotations

import os
import subprocess
from collections.abc import Mapping
from pathlib import Path


def _contains(root: Path, candidate: Path) -> bool:
    try:
        candidate.relative_to(root)
    except ValueError:
        return False
    return True


def find_workspace(cwd: Path, home: Path) -> Path | None:
    """Return the deepest registered workspace containing ``cwd``.

    Return None for a missing or empty registry or no match. Propagate
    other registry inspection errors.
    """
    normalized_cwd = Path(os.path.abspath(cwd))
    registry = Path(os.path.abspath(home)) / ".agents" / "workspaces"
    try:
        entries = tuple(registry.iterdir())
    except FileNotFoundError:
        return None

    matches = set()
    for entry in entries:
        if not entry.is_symlink():
            continue
        target = Path(os.path.abspath(registry / os.readlink(entry)))
        if _contains(target, normalized_cwd):
            matches.add(target)
    if not matches:
        return None
    return max(matches, key=lambda path: len(path.parts))


def find_task_root(cwd: Path, home: Path) -> Path | None:
    """Return the task root for the registered workspace that contains ``cwd``."""
    workspace = find_workspace(cwd, home)
    return None if workspace is None else workspace / ".agents" / "tasks"


def find_knowledge_root(
    explicit: Path | str | None,
    environment: Mapping[str, str],
    home: Path,
) -> Path:
    """Return the explicit, environment, or default knowledge root."""
    selected = explicit
    if selected is None:
        selected = environment.get("SHMIT_KNOWLEDGE_ROOT")
    if selected is None:
        selected = home / ".agents" / "knowledge"
    return Path(selected).resolve()


def find_project(cwd: Path) -> tuple[Path, str] | None:
    """Return the containing Git root and its checkout kind."""
    result = subprocess.run(
        (
            "git",
            "-C",
            str(cwd),
            "rev-parse",
            "--path-format=absolute",
            "--show-toplevel",
            "--git-dir",
            "--git-common-dir",
        ),
        check=False,
        capture_output=True,
        encoding="utf-8",
        env={**os.environ, "LC_ALL": "C"},
    )
    if (result.returncode == 128) and ("not a git repository" in result.stderr):
        return None
    if result.returncode != 0:
        raise OSError(result.stderr.strip() or "Git project inspection failed")
    values = result.stdout.rstrip("\n").split("\n")
    if len(values) != 3:
        raise OSError("Git project inspection returned an incomplete result")
    root, git_directory, common_directory = values
    checkout = "main" if git_directory == common_directory else "worktree"
    return Path(root), checkout


def format_context(cwd: Path, home: Path) -> str:
    """Return literal workspace and project blocks separated by a blank line.

    Omit missing blocks and the final newline. Use "This is the main checkout."
    for the main checkout and "This is a linked worktree." with version control
    guidance for a linked worktree.
    """
    blocks = []
    workspace = find_workspace(cwd, home)
    if workspace is not None:
        blocks.append(
            "\n".join(
                (
                    f"Workspace root: {workspace}",
                    f"Find workspace task documents at {workspace / '.agents' / 'tasks'}.",
                )
            )
        )
    project = find_project(cwd)
    if project is not None:
        root, checkout = project
        lines = [
            f"Project root: {root}",
            "This is a linked worktree."
            if checkout == "worktree"
            else "This is the main checkout.",
        ]
        if checkout == "worktree":
            lines.append(
                "Use the `shmitty-version-control` skill for work in this project."
            )
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)
