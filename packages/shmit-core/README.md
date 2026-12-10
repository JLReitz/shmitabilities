# shmit-core

`@jlreitz/shmit-core` supplies account paths and shared TOML settings to Shmitabilities capability
packages. A capability uses the parsed settings to apply its own configuration.

## Contents

- [Build](#build)
- [Verify](#verify)
- [Install](#install)
- [Technical documentation](#technical-documentation)

## Build

From `packages/shmit-core/`, use a Node.js version that satisfies `package.json`:

```bash
npm ci
npm run build
```

The build writes JavaScript and TypeScript declarations under `dist/`.

## Verify

From the package directory:

```bash
npm run format:check
npm run typecheck
npm test
npm pack --dry-run --json
```

## Install

Build the package before installing a local capability that imports it. From the consuming Node.js
project, install the checkout package:

```bash
npm install /absolute/path/to/checkout/packages/shmit-core
```

## Technical documentation

[Shared settings](docs/index.md) describes the exported functions, settings flow, defaults, and
errors. [Other shared packages](../../docs/dependencies.md#other-shared-packages) contains
dependency installation and verification.
