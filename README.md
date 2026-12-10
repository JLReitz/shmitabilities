# Shmitabilities

Shmitabilities packages agent skills and client integrations. My friends call me Shmitty, so the
package names build on that name: Shmitabilities, shmitty-system, shmit-core, and llamas-and-shmit.

## Contents

- [Packages](#packages)
- [Build](#build)
- [Verify](#verify)
- [Install](#install)
- [Technical documentation](#technical-documentation)

## Packages

| Package | Introduction |
|---|---|
| `@jlreitz/shmitabilities` | Based skills in this checkout's `skills/` directory. |
| `@jlreitz/shmitty-system` | [Shmitty system](packages/shmitty-system/README.md): workflow skills, filesystem context, and knowledge commands. |
| `@jlreitz/shmit-core` | [shmit-core](packages/shmit-core/README.md): account paths and shared TOML settings. |
| `@jlreitz/llamas-and-shmit` | [llamas-and-shmit](packages/llamas-and-shmit/README.md): a persistent local llama.cpp router for Pi and DSH. |

## Build

The root package ships skill files directly. Install its npm metadata from the checkout root:

```bash
npm ci
```

Build a selected capability with the commands in its README. `llamas-and-shmit` builds after
`shmit-core`.

## Verify

Inspect the root package payload:

```bash
npm pack --dry-run --json
```

The root manifest defines build and test commands only in the capability packages. Run their checks
from their package directories.

## Install

Register the root checkout for based skills in Pi or DSH:

```bash
pi install --local /absolute/path/to/checkout
pi list
dsh plugin --profile <profile> add /absolute/path/to/checkout
dsh --profile <profile> --dump-config
```

For Codex, register the checkout marketplace and install its based plugin:

```bash
codex plugin marketplace add /absolute/path/to/checkout
codex plugin add shmitabilities@shmitabilities
```

For Claude Code:

```bash
claude plugin marketplace add /absolute/path/to/checkout
claude plugin install shmitabilities@shmitabilities
```

## Technical documentation

[Documentation](docs/index.md) routes package designs and workflows.
[Dependencies](docs/dependencies.md) contains dependency discovery and manual tooling procedures.
