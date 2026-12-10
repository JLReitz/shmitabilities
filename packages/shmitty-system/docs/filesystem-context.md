# Shmitty filesystem context

## Contents

- [Discovery](#discovery)
  - [Client lifecycle](#client-lifecycle)
- [Dependencies](#dependencies)

## Discovery

Shmitty System reports the current filesystem context through one workspace-registration algorithm
and native Claude Code, Codex, Pi, and DSH adapters. The Python implementation supplies the shared
Claude Code and Codex hook and the root selection used by `knowledge-cli`. The TypeScript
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

When only one result exists, the context contains only its block and does not contain the blank line
between blocks.

Workspace and project results are independent. A successful inspection formats only identified
results; an empty result produces an empty string. Only symbolic links in the workspace registry are
registrations; ordinary files and directories are ignored. An unreadable registry or an unexpected
Git error fails the complete inspection. Every adapter reports that failure to standard error, emits
an empty model-context value, and continues the client session. A Codex command hook also returns
status `0` and writes an empty standard-output stream.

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


## Dependencies

Git supplies project inspection. Native client packages supply lifecycle events and context
injection. See [Hook development](dependencies.md#hook-development) for installation and checks.
