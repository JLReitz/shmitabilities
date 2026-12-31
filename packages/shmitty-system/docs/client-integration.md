# Shmitty System client integration

Shmitty System supplies workflow skills, filesystem context, and knowledge commands through native
client adapters and a packaged Python runtime.

## Contents

- [Package selection](#package-selection)
- [Codex and Claude Code](#codex-and-claude-code)
- [Package boundaries](#package-boundaries)
  - [Packaged Python runtime](#packaged-python-runtime)
- [Filesystem context](#filesystem-context)
- [Validated knowledge index](#validated-knowledge-index)
- [Knowledge MCP tools](#knowledge-mcp-tools)
- [Dependencies](#dependencies)

## Package selection

Each skill package registers its own Pi skills and DSH provider. Shmitty
System registers Shmitty skills, context adapters, and its `bin/` PATH support through its own Pi
extension and DSH patch. Install each package whose capabilities are needed.

## Codex and Claude Code

For Codex, `.agents/plugins/marketplace.json` is the repository catalog. Its `./packages/shmitty-base` and
`./packages/shmitty-system` paths resolve from the checkout root. Register a checkout once with
`codex plugin marketplace add /absolute/path/to/checkout`, then install
`shmitty-base@shmitabilities` and `shmitty-system@shmitabilities` separately with `codex plugin
add`. Codex caches each installed plugin; changing the checkout does not change an existing cached
copy until it is refreshed or reinstalled. Codex does not append a plugin `bin/` directory to the
shell PATH. The standalone plugin starts `python3 -I bin/python-bootstrap.py knowledge-cli mcp` from
its cached root and exposes named knowledge validation and query tools. The package supplies the
selected Python dependencies and HermiT JAR; the host supplies the supported Python and Java
runtimes listed under [Knowledge ontology tooling](dependencies.md#knowledge-ontology-tooling). The
catalog lives in Git, so another checkout can use the same registrations without recreating a
personal marketplace file. The catalog belongs to the checkout.
Use the standalone manifests or a distribution marketplace for installed packages.

For Claude Code, `.claude-plugin/marketplace.json` is the repository catalog. Each package has a `.claude-plugin/plugin.json` manifest and each plugin discovers its own `skills/`. Register a checkout once with `claude plugin
marketplace add /absolute/path/to/checkout`, then install `shmitty-base@shmitabilities` and
`shmitty-system@shmitabilities` separately with `claude plugin install`. A local directory
marketplace reads plugins from the checkout. The `shmitty-system` manifest declares the
`shmitty-knowledge` MCP server inline because the Codex `.mcp.json` uses Codex-only keys. Claude
Code starts `python3 -I ${CLAUDE_PLUGIN_ROOT}/bin/python-bootstrap.py knowledge-cli mcp` and
forwards `SHMIT_KNOWLEDGE_ROOT`; the same [Knowledge ontology
tooling](dependencies.md#knowledge-ontology-tooling) requirements apply. Check the connection with
`claude mcp list`.

## Package boundaries

```text
┌──────────────────────────────────────────┐
│ Pi / DSH package entries                 │
└───────┬──────────────────────────────────┘
        │ skills + PATH + context
        ▼
┌──────────────────────────────────────────┐
│ skills/ + bin/ + runtime/                │
└──────────────────────────────────────────┘
        ▲
        │ skills + lifecycle hooks + MCP calls
┌───────┴──────────────────────────────────┐
│ Claude Code / Codex plugins              │
└──────────────────────────────────────────┘
```

`skills/` defines the agent workflows. `bin/knowledge-cli` is the knowledge command entry point.
`bin/context-hook` is the Claude Code and Codex lifecycle hook. `bin/knowledge_cli/` contains the
knowledge operations shared by the CLI and MCP interfaces. `bin/shmitty_core/` supplies common
frontmatter, TSV, error, root-selection, and workspace-context primitives. `bin/python-bootstrap.py`
starts the commands in Python isolated mode and selects the package-owned dependency directory that
matches the host Python ABI, operating system, and processor architecture. `runtime/python/`
contains those dependencies, and `runtime/ontology/` contains the HermiT OWL API JAR. The host
supplies only a compatible `python3` and Java runtime.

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

Client adapters invoke the shared workspace and project inspection and inject its formatted result.
[Context for the filesystem](context-for-filesystem.md) describes discovery, result formatting, client
events, persistent state, and error handling.

## Validated knowledge index

CLI and MCP operations use the same published `index.json`. Validate the selected tree before
indexed operations and repeat validation when tree inputs change. [Knowledge
format](knowledge-format.md#validated-index) describes publication, freshness, recovery, and the
stored graph.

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
`SHMIT_KNOWLEDGE_ROOT` when set, then `${HOME}/.agents/knowledge`. Document paths can be relative to
the selected root or absolute paths inside it. A directory resolves to its `index.md`; a path
outside the selected root fails.

The `knowledge_read` Markdown report includes an `Execution` YAML block for each sanctioned
execution. A Command block contains `runtime`, `command`, `args`, `receipt`, and `attester`. A
Computation block contains `commands`, `receipt`, and `attester`. The block omits `reference_type`;
an absent Command `args` value appears as an empty list.

`knowledge_validate` has `readOnlyHint: false` because it can replace `index.json`; it advertises
`destructiveHint: true`. The indexed operations retain `readOnlyHint: true`.

`knowledge_validate` returns validation findings and a publication result. `knowledge_verify`
returns findings stored for the requested document. A failure to run an operation returns its
`KnowledgeError` text with `isError: true`. Malformed MCP requests and unknown tool names return
JSON-RPC protocol errors. Server stdout carries newline-delimited UTF-8 protocol messages.
Diagnostics use stderr. The server offers `2025-11-25` at initialization, including when a client
proposes an unsupported version. Clients unable to use that version can disconnect.

| Condition | Response |
|---|---|
| Invalid request or null ID | JSON-RPC error -32600 |
| Unknown method | JSON-RPC error -32601 |
| Invalid method parameters or unknown tool | JSON-RPC error -32602 |
| Known tool rejects its inputs or cannot run | Text diagnosis with `isError: true` |
| Completed operation including negative findings | [Report text](knowledge-output.md) with `isError` absent or false |

The [MCP tools specification](https://modelcontextprotocol.io/specification/2025-11-25/server/tools#error-handling)
explains the distinction. A client can correct tool inputs and retry. A protocol error calls for
repairing the request itself.

The server runs each call in its own thread. A `notifications/cancelled` notification signals the
matching operation. The operation checks the signal during Python work and suppresses its result
when cancellation wins the completion race. Native and Java calls can delay the next check, so
cancellation has no fixed latency. Cancelled validation does not replace the published index.

## Dependencies

Install the [Shmitty Python CLI tooling](dependencies.md#shmitty-python-cli-tooling) for the
supported host Python and Java versions. The package supplies PyYAML, RDFLib, OWL-RL, JPype1, and
HermiT. `SHMIT_OWL_JAR` does not select another artifact for packaged commands.

