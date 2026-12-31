# Shmitty system

`@jlreitz/shmitty-system` supplies Shmitty workflow skills, workspace and project context, and
`knowledge-cli`. Claude Code and Codex use packaged hooks and a knowledge MCP server. Pi and DSH
load native adapters and add the command directory to their process `PATH`.

## Contents

- [Build](#build)
- [Verify](#verify)
- [Install](#install)
- [Technical documentation](#technical-documentation)

## Build

From `packages/shmitty-system/`:

```bash
npm ci
npm run build
```

The packaged command runtime requires CPython 3.12 on Linux x86-64 and Java for ontology work.
[Shmitty Python CLI tooling](docs/dependencies.md#shmitty-python-cli-tooling) and [Knowledge
ontology tooling](docs/dependencies.md#knowledge-ontology-tooling) give runtime installation and
verification procedures.

## Verify

From the package directory:

```bash
npm run format:check
npm run typecheck
npm run typecheck:test
npm test
npm pack --dry-run --json
```

From the repository root, with the Python test dependencies available:

```bash
python3 -m pytest packages/shmitty-system/tests
packages/shmitty-system/bin/knowledge-cli --help
```

After client installation, start a fresh session and confirm filesystem context and the knowledge
tools. Validate a temporary knowledge tree before using indexed operations.

## Install

Register the standalone package in Pi or DSH:

```bash
pi install --local /absolute/path/to/checkout/packages/shmitty-system
pi list
dsh plugin --profile <profile> add /absolute/path/to/checkout/packages/shmitty-system
dsh --profile <profile> --dump-config
```

For Codex, register the checkout marketplace and install the package plugin:

```bash
codex plugin marketplace add /absolute/path/to/checkout
codex plugin add shmitty-system@shmitabilities
```

For Claude Code:

```bash
claude plugin marketplace add /absolute/path/to/checkout
claude plugin install shmitty-system@shmitabilities
```

## Technical documentation

[Shmitty System documentation](docs/index.md) organizes features by the questions they answer. [Shmitty System
client integration](docs/client-integration.md) describes runtime packaging, filesystem adapters,
validated indexes, and MCP operations.
