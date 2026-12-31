# Context for the filesystem

Start with the current directory. The client reports where the session runs. Use
`shmitty-project-manager` to locate a requested project or establish a missing registration.
Git identifies the checkout whose files will change.

## Contents

- [Workspace and project boundaries](#workspace-and-project-boundaries)
- [Discovery](#discovery)
  - [Client lifecycle](#client-lifecycle)
- [Discovery and setup](#discovery-and-setup)
- [Dependencies](#dependencies)

## Workspace and project boundaries

A **workspace root** contains `.agents/` and the Git projects that share its task documents and
knowledge. It resolves to a physical directory other than `${HOME}`. A symbolic link under
`${HOME}/.agents/workspaces/<workspace-name>` registers the workspace with an absolute target.

A **project root** is the verified root of a Git repository at or below the workspace root. The
workspace root can also be a project root.

```text
${HOME}/.agents/workspaces/
└── <workspace-name> ─────────────► {workspace-root}/
                                     ├── .agents/
                                     │   ├── knowledge/   shared knowledge tree
                                     │   └── tasks/       shared task documents
                                     ├── worktrees/       planned-work Git worktrees
                                     ├── {project-a}/
                                     │   └── .git/
                                     └── {project-b}/
                                         └── .git/
```

Project-specific knowledge uses a topic named for the project inside
`{workspace-root}/.agents/knowledge`. Shared concepts and references can connect every project in
the workspace. When the workspace root is also a project root, its `.git/info/exclude` contains
`/worktrees/`.

## Discovery

Shmitty System reports the current filesystem context through one workspace-registration algorithm
and native Claude Code, Codex, Pi, and DSH adapters. The Python implementation supplies the shared
Claude Code and Codex hook and the separate [knowledge root selection](knowledge-tree.md#tree-selection-and-policy) used by `knowledge-cli`. The TypeScript
implementation supplies Pi and DSH context and follows the same workspace conformance cases.

```text
                        absolute cwd
                             │
                             ▼
               ┌──────────────────────────┐
               │ Workspace registration   │
               └────────────┬─────────────┘
     workspace links        │            Git inspection
${HOME}/.agents/workspaces/ │      project root + Git directories
               ┌────────────┴─────────────┐
               ▼                          ▼
    matching workspace roots    project checkout kind
               └────────────┬─────────────┘
                            │ formatted guidance
           ┌────────────────┼────────────────┐
           ▼                ▼                ▼
         Python        Pi extension      DSH plugin
    Claude/Codex hook
```

Workspace discovery accepts an absolute working directory and `${HOME}`. It compares the working
directory with the absolute target stored by each symbolic link under `${HOME}/.agents/workspaces/`.
Path-component containment defines a match. The result contains the matching root with the greatest
path depth, so a nested workspace takes precedence over each workspace that contains it. Link
aliases to the selected root produce one result.

Each workspace result gives the absolute workspace root and directs the agent to
`{workspace-root}/.agents/tasks` for task documents. The symbolic-link name is registry data and
does not enter model context.

Git supplies the project result. `git rev-parse --show-toplevel` gives the project root. Absolute
`--git-dir` and `--git-common-dir` values classify equal directories as the main checkout and
different directories as a linked worktree. Linked-worktree guidance directs the agent to use
`shmitty-version-control` directly.

When both results exist for a linked worktree, the formatted context is:

```text
Workspace root: {workspace-root}
Find workspace task documents at {workspace-root}/.agents/tasks.

Project root: {project-root}
This is a linked worktree.
Use the `shmitty-version-control` skill for work in this project.
```

For a main checkout, the combined output is

```text
Workspace root: {workspace-root}
Find workspace task documents at {workspace-root}/.agents/tasks.

Project root: {project-root}
This is the main checkout.
```

A workspace without a project produces

```text
Workspace root: {workspace-root}
Find workspace task documents at {workspace-root}/.agents/tasks.
```

A main checkout without a workspace produces

```text
Project root: {project-root}
This is the main checkout.
```

A linked worktree without a workspace produces

```text
Project root: {project-root}
This is a linked worktree.
Use the `shmitty-version-control` skill for work in this project.
```

A missing registry behaves like an empty one. Git inspection still runs. The rendered guidance
ends at the final period. When inspection fails the context is empty and stderr carries the
diagnosis followed by a newline.

```text
{inspection-error}
```

When only one result exists, the context contains only its block and does not contain the blank line
between blocks.

Workspace and project results are independent. A successful inspection formats only identified
results; an empty result produces an empty string. Only symbolic links in the workspace registry are
registrations; ordinary files and directories are ignored. An unreadable registry or an unexpected
Git error fails the complete inspection. Every adapter reports the failure to standard error and continues the session.
Claude Code and Codex receive empty stdout and status `0`. Pi sends no message. DSH supplies
an empty context string.

### Client lifecycle

| Client event | Adapter state | Context action |
|---|---|---|
| Claude Code or Codex `SessionStart` | Client plugin data directory | Inspect, store the working directory, and emit |
| Claude Code or Codex compact `SessionStart` | Client plugin data directory | Inspect and emit |
| Claude Code or Codex `UserPromptSubmit` | Stored working directory comparison | Emit after the working directory changes |
| Pi `session_start` | Extension runtime working directory | Inspect, store the working directory, and emit |
| Pi `session_compact` | Extension runtime working directory | Inspect and emit |
| Pi `before_agent_start` | Runtime working directory comparison | Emit after the working directory changes |
| DSH `session/created` | Cordis session projection | Refresh dynamic context |
| DSH `compaction/end` | Cordis session projection | Restore dynamic context |
| DSH `working-directory/change` | Cordis session projection | Refresh dynamic context |

The Python hook stores one normalized absolute working directory per `session_id`. It selects
`${PLUGIN_DATA}` when Codex supplies it and otherwise selects `${CLAUDE_PLUGIN_DATA}`. Claude Code
supplies `${CLAUDE_PLUGIN_DATA}`; Codex supplies it as a compatibility alias. The hook uses atomic
replacement. Pi keeps the last normalized absolute working directory in its extension runtime. DSH
reads the current session projection through a dynamic system-prompt context provider; Cordis
suppresses unchanged context snapshots.

Pi loads `src/pi-shmitty-system/index.ts` and `skills/` from `package.json`. DSH loads
`dist/dsh/index.js` through `cordis.patch.yml` and registers a filesystem skill provider for
`skills/`. Both entries append `bin/` to their process `PATH` once.

Claude Code reads `.claude-plugin/plugin.json`. Codex reads `.codex-plugin/plugin.json`. Both
clients discover `hooks/hooks.json`; `${CLAUDE_PLUGIN_ROOT}` resolves the installed plugin path in
both clients. Codex loads the workflows from `skills/` and loads the MCP registration from
`.mcp.json`. The registration starts `python3 -I` with `bin/python-bootstrap.py knowledge-cli mcp`,
forwards `SHMIT_KNOWLEDGE_ROOT` from the client environment, and sets the installed plugin root as
the server working directory. The relative bootstrap path selects the cached package copy.

## Discovery and setup

Discovery inspects registered symbolic links and selects a workspace that contains the current
location or requested project. A usable target contains `.agents/tasks/`. Candidate Git roots are
checked with `git rev-parse --show-toplevel`; the worktree directory is excluded from project
search. Ambiguous workspace matches return candidates for selection.

Workspace setup selects an existing registration when it contains the intended location. New setup
resolves physical paths, creates the workspace and its `.agents/tasks/` directory, selects or
creates `.agents/knowledge`, and registers the absolute target. A registration that resolves to a
different root pauses setup for the user's intended name or target.

Project setup selects a root within the workspace, preserves repository history and unrelated
changes, and initializes Git when needed. The project becomes ready when Git reports the selected
directory as its repository root.

## Dependencies

Git supplies project inspection. Native client packages supply lifecycle events and context
injection. See [Hook development](dependencies.md#hook-development) for installation and checks.
