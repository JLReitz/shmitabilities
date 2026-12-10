# llamas-and-shmit

`@jlreitz/llamas-and-shmit` connects Pi and DeepSeek Harness (DSH) to a persistent local llama.cpp
router. Each client supplies its native model registration; the package starts or connects to the
router and checks the selected model against its inventory.

## Contents

- [Build](#build)
- [Verify](#verify)
- [Install](#install)
- [Technical documentation](#technical-documentation)

## Build

Keep `shmit-core` beside this package: the manifest declares `file:../shmit-core`. From the
repository root:

```bash
cd packages/shmit-core
npm ci
npm run build
cd ../llamas-and-shmit
npm ci
npm run build
```

## Verify

From `packages/llamas-and-shmit/`:

```bash
npm run format:check
npm run typecheck
npm test
npm pack --dry-run --json
```

For runtime verification, configure a model, start a client, and request a completion. [Local model
routing](docs/index.md) describes the router inventory and failure checks.

## Install

After building, register the checkout in the selected client scope:

```bash
pi install --local /absolute/path/to/checkout/packages/llamas-and-shmit
pi list
dsh plugin --profile <profile> add /absolute/path/to/checkout/packages/llamas-and-shmit
dsh --profile <profile> --dump-config
```

The host supplies llama.cpp and GGUF model files. Follow [Local model routing
dependencies](../../docs/dependencies.md#local-model-routing-dependencies) for installation and
executable verification. Configure the preset and native client provider before selecting the model.

## Technical documentation

[Local model routing](docs/index.md) describes configuration, presets, client adapters, startup,
compatibility, process lifetime, and distribution limits.
