import importlib
import json
import subprocess
import sys
from pathlib import Path

import pytest


BIN = Path(__file__).resolve().parents[1] / "bin"
CASES = Path(__file__).parent / "fixtures" / "workspace-context-cases.json"
sys.path.insert(0, str(BIN))


def load_core(name):
    return importlib.import_module(f"shmitty_core.{name}")


def test_frontmatter_reports_duplicate_keys_without_losing_body(tmp_path):
    document = tmp_path / "index.md"
    document.write_text(
        "---\ntitle: First\ntitle: Second\ntags: []\n---\n\nBody\n",
        encoding="utf-8",
    )

    parsed = load_core("frontmatter").load_frontmatter(document)

    assert parsed.metadata == {"title": "Second", "tags": []}
    assert parsed.duplicate_keys == ("title",)
    assert parsed.body == "\nBody\n"


def test_tsv_removes_cell_control_characters():
    tsv = load_core("tsv")

    assert tsv.row(("a\tb", "c\r\nd", "`e`")) == "a b\tc  d\te"


@pytest.mark.parametrize("case", json.loads(CASES.read_text(encoding="utf-8")))
def test_workspace_resolution_matches_shared_cases(tmp_path, case):
    home = tmp_path / "home"
    home.mkdir()
    cwd = tmp_path.joinpath(*case["cwd"])
    cwd.mkdir(parents=True)
    registry = home / ".agents" / "workspaces"
    if case["registry"] is not None:
        registry.mkdir(parents=True)
        for entry in case["registry"]:
            link = registry / entry["name"]
            if entry["kind"] == "directory":
                link.mkdir()
                continue
            target = tmp_path.joinpath(*entry["target"])
            target.mkdir(parents=True, exist_ok=True)
            value = target
            if entry["relative"]:
                value = Path("..").joinpath("..", "..", *entry["target"])
            link.symlink_to(value, target_is_directory=True)

    result = load_core("workspace").find_workspace(cwd, home)

    expected = (
        None if case["expected"] is None
        else tmp_path.joinpath(*case["expected"])
    )
    assert result == expected


def test_root_selection_uses_shared_workspace_resolution(tmp_path):
    home = tmp_path / "home"
    registry = home / ".agents" / "workspaces"
    workspace = tmp_path / "workspace"
    cwd = workspace / "project"
    registry.mkdir(parents=True)
    cwd.mkdir(parents=True)
    (registry / "workspace").symlink_to(workspace, target_is_directory=True)
    roots = load_core("workspace")

    task_root = roots.find_task_root(cwd, home)
    knowledge_root = roots.find_knowledge_root(None, {}, home)

    assert task_root == workspace / ".agents" / "tasks"
    assert knowledge_root == home / ".agents" / "knowledge"


def test_knowledge_root_precedence(tmp_path):
    roots = load_core("workspace")
    home = tmp_path / "home"
    environment_root = tmp_path / "environment"
    explicit_root = tmp_path / "explicit"

    selected = roots.find_knowledge_root(
        explicit_root,
        {"SHMIT_KNOWLEDGE_ROOT": str(environment_root)},
        home,
    )

    assert selected == explicit_root.resolve()


def test_context_formats_registered_workspace_and_git_project(tmp_path):
    home = tmp_path / "home"
    registry = home / ".agents" / "workspaces"
    workspace = tmp_path / "workspace"
    repository = workspace / "project"
    registry.mkdir(parents=True)
    repository.mkdir(parents=True)
    (registry / "workspace").symlink_to(workspace, target_is_directory=True)
    subprocess.run(("git", "init", "-q", str(repository)), check=True)

    context = load_core("workspace").format_context(repository, home)

    assert context == "\n".join(
        (
            f"Workspace root: {workspace}",
            f"Find workspace task documents at {workspace}/.agents/tasks.",
            "",
            f"Project root: {repository}",
            "This is the main checkout.",
        )
    )
