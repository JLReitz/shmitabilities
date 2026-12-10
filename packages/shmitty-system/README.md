# Shmitty system

`@jlreitz/shmitty-system` supplies the Shmitty workflow skills and the Python `knowledge-cli`
implementation. Pi and DSH add `bin/` to their process `PATH`. Claude Code and Codex
load the same skills and start the knowledge implementation as a packaged stdio MCP server.

## Package boundaries

```text
                                      ┌──────────────────────────────┐
Pi package entry ── skills + PATH ──► │                              │
                                      │ skills/                      │
DSH package entry ─ skills + PATH ──► │ bin/knowledge-cli            │
                                      │ bin/python-bootstrap.py      │
                                      │ bin/shmitty_core/            │
                                      │ bin/knowledge_cli/           │
                                      │ runtime/python/              │
                                      │ runtime/ontology/            │
Claude Code and Codex plugins ──────► │                              │
                                      └──────────────────────────────┘
```

`skills/` defines the agent workflows. `bin/knowledge-cli` is the knowledge command
entry point. `bin/context-hook` is the Claude Code and Codex lifecycle hook.
`bin/knowledge_cli/` contains the
knowledge operations shared by the CLI and MCP interfaces. `bin/shmitty_core/` supplies common
frontmatter, TSV, error, root-selection, and workspace-context primitives. `bin/python-bootstrap.py` starts
the commands in Python isolated mode and selects the
package-owned dependency directory that matches the host Python ABI, operating system, and
processor architecture. `runtime/python/` contains those dependencies, and `runtime/ontology/`
contains the HermiT OWL API JAR. The host supplies only a compatible `python3` and Java runtime.

### Packaged Python runtime

The command launchers enter `python3 -I` before they import application modules. The bootstrap
removes system `site-packages` and `dist-packages` paths, adds the matching package dependency
directory and `bin/`, and sets `SHMIT_OWL_JAR` to the packaged JAR. Python isolated mode ignores
`PYTHONPATH`, user site-packages, and other `PYTHON*` settings. `SHMIT_KNOWLEDGE_ROOT` remains a
client-selected knowledge-tree location.

The packaged dependency directory supports CPython 3.12 on Linux x86-64. A different Python ABI,
operating system, or processor fails before command dispatch and reports the expected and actual
runtime values. Source development can use another supported Python version with the dependencies
from `pyproject.toml` installed in that interpreter.

## Filesystem context

Shmitty System reports the current filesystem context through one workspace-registration algorithm
and native Claude Code, Codex, Pi, and DSH adapters. The Python implementation supplies the shared
Claude Code and Codex hook and the root selection used by `knowledge-cli`. The
TypeScript implementation supplies Pi and DSH context and follows the same workspace conformance
cases.

```text
                                  absolute cwd
                                       │
                                       ▼
                         ┌──────────────────────────┐
                         │ Workspace registration   │
                         └────────────┬─────────────┘
               workspace links        │            Git inspection
       ${HOME}/.agents/workspaces/    │      project root + Git directories
                         ┌────────────┴─────────────┐
                         ▼                          ▼
              matching workspace roots    project checkout kind
                         └────────────┬─────────────┘
                                      │ formatted guidance
                     ┌────────────────┼────────────────┐
                     ▼                ▼                ▼
       Python Claude/Codex hook   Pi extension      DSH plugin
```

Workspace discovery accepts an absolute working directory and `${HOME}`. It compares the working
directory with the absolute target stored by each symbolic link under
`${HOME}/.agents/workspaces/`. Path-component containment defines a match. The result contains
the matching root with the greatest path depth, so a nested workspace takes precedence over each
workspace that contains it. Link aliases to the selected root produce one result.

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

When only one result exists, the context contains only its block and does not contain the blank
line between blocks.

Workspace and project results are independent. A successful inspection formats only identified
results; an empty result produces an empty string. Only symbolic links in the workspace registry
are registrations; ordinary files and directories are ignored. An unreadable registry or an
unexpected Git error fails the complete inspection. Every adapter
reports that failure to standard error, emits an empty model-context value, and continues the
client session. A Codex command hook also returns status `0` and writes an empty standard-output
stream.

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
replacement. Pi keeps the last normalized absolute working directory in its extension runtime.
DSH reads the current session projection through a dynamic system-prompt context provider; Cordis
suppresses unchanged context snapshots.

Pi loads `src/pi-shmitty-system/index.ts` and `skills/` from `package.json`. DSH loads
`dist/dsh/index.js` through `cordis.patch.yml` and registers a filesystem skill provider for
`skills/`. Both entries append `bin/` to their process `PATH` once.

Claude Code reads `.claude-plugin/plugin.json`. Codex reads `.codex-plugin/plugin.json`. Both
clients discover `hooks/hooks.json`; `${CLAUDE_PLUGIN_ROOT}` resolves the installed plugin path in
both clients. Codex loads the workflows from `skills/` and loads the MCP registration from
`.mcp.json`. The registration starts `python3 -I` with
`bin/python-bootstrap.py knowledge-cli mcp`, forwards `SHMIT_KNOWLEDGE_ROOT` from the client
environment, and sets the installed plugin root as the server working directory. The relative
bootstrap path selects the cached package copy.

## Validated knowledge index

`knowledge-cli validate [--root <tree-root>]` and the `knowledge_validate` MCP tool validate the
complete selected tree and publish `index.json` at its root. Both accept an optional root, then use
`SHMIT_KNOWLEDGE_ROOT`, then `${HOME}/.agents/knowledge`.

The index stores content and component fingerprints, normalized parsed-document records, document
and tag records, dependency-keyed validation units, and endpoint ontology snapshots. Markdown and
Turtle remain authoritative. Consistency and investment remain request-time values.

Validation reuses unchanged records and recomputes units affected by source, directory inventory,
ontology, policy, parser, evaluator, or format changes. It serializes one complete candidate,
confirms every candidate fingerprint against the tree, and atomically replaces `index.json` only
after successful validation. Invalid, failed, and interrupted validation retains the last published
index.

Every read or inspection operation compares all stored fingerprints with the current tree before
it returns a result. A missing or stale index is an operation error. The caller must run validation;
operations do not return partial or directly evaluated fallback results.

## Knowledge MCP tools

The `shmitty-knowledge` server exposes index publication and indexed knowledge operations as named
tools.

| Tool | Inputs | Text result |
|---|---|---|
| `knowledge_validate` | Optional `root` | Complete validation report and publication result |
| `knowledge_read` | `documents`: nonempty string array; optional `root` | Complete Markdown read report |
| `knowledge_search` | Optional `tags`, `type`, `subtype`, and `root` | Complete TSV search report |
| `knowledge_connections` | `document`; optional `root` | Complete TSV connection report |
| `knowledge_confidence` | `document`; optional `all` and `root` | Complete TSV confidence report |
| `knowledge_investment` | `document`; optional `as_of` and `root` | Complete TSV investment report |
| `knowledge_verify` | `document`; optional `as_of` and `root` | Complete TSV verification report |
| `knowledge_ontology` | `report`: `terms`, `facts`, or `requirements`; optional `root` | Complete selected TSV ontology report |

Each explicit `root` selects the knowledge tree for that call. An absent `root` selects
`SHMIT_KNOWLEDGE_ROOT` when set, then `${HOME}/.agents/knowledge`. Document paths can be relative
to the selected root or absolute paths inside it. A directory resolves to its `index.md`; a path
outside the selected root fails.

The `knowledge_read` Markdown report includes an `Execution` YAML block for each sanctioned
execution. A Command block contains `runtime`, `command`, `args`, `receipt`, and `attester`. A
Computation block contains `commands`, `receipt`, and `attester`. The block omits
`reference_type`; an absent Command `args` value appears as an empty list.

`knowledge_validate` has `readOnlyHint: false` because it can replace `index.json`; its destructive
hint remains false. The indexed operations retain `readOnlyHint: true`.

`knowledge_validate` returns validation findings and a publication result. `knowledge_verify`
returns findings stored for the requested document. A failure to run an operation returns its
`KnowledgeError` text with `isError: true`. Malformed MCP requests and unknown tool names return
JSON-RPC protocol errors. Server stdout contains protocol messages; diagnostics use stderr.

The server runs each call in its own thread. A `notifications/cancelled` notification signals the
matching operation. The operation checks the signal during Python work and suppresses its result
when cancellation wins the completion race. Native and Java calls can delay the next check, so
cancellation has no fixed latency. Cancelled validation does not replace the published index.

## Dependencies

Install the [Shmitty Python CLI tooling](../../docs/dependencies.md#shmitty-python-cli-tooling) for
the supported host Python and Java versions. The package supplies PyYAML, RDFLib, OWL-RL, JPype1,
and HermiT. `SHMIT_OWL_JAR` does not select another artifact for packaged commands.

## Build and validation

Run `npm run format:check`, `npm run typecheck`, `npm run typecheck:test`, and `npm test` from
`packages/shmitty-system/`. Build the DSH entry with `npm run build`. The `prepare` script builds
it for source installation.
Check changed Python source with `ruff check` and `ruff format --check` under the package's
`pyproject.toml`, then run the complete Python tests with the declared ontology environment.
Check the package payload with `npm pack --dry-run --json`; it must contain `dist/`, `src/`,
`skills/`, the knowledge command launcher, the Codex hook, the Python bootstrap, the packaged runtime, the
Python packages, `hooks/`,
`.codex-plugin/plugin.json`, `.mcp.json`, `pyproject.toml`, and `package.json`.

The Python hook tests map Codex startup and directory-change behavior. The TypeScript contract
tests map Pi and DSH context behavior. Together they exercise compaction, main checkouts, linked
worktrees, nested workspaces, absent results, and inspection failures.

Shared Python behavior maps to `tests/test_shmitty_core.py`; Codex hook behavior maps to
`tests/test_context_hook.py`; packaged isolation maps to `tests/test_runtime_launch.py`; validated index
behavior maps to `tests/test_knowledge_index.py`; MCP behavior and the packaged Codex registration
map to `tests/test_mcp.py`. Run the mapped tests with:

```bash
python3 -m pytest packages/shmitty-system/tests
```

Install or refresh `shmitty-system@shmitabilities`, then start a new Codex session. List the
`shmitty-knowledge` tools, call `knowledge_validate` with an explicit temporary root, and call each
indexed tool against the published index. This installed-copy check remains manual because it
crosses the Codex plugin cache and a new client session.
