# Shmitty System dependencies

Shmitty System uses Node.js for client adapters and packaged Python tooling for knowledge
operations.

## Contents

- [Hook development](#hook-development)
- [Shmitty Python CLI tooling](#shmitty-python-cli-tooling)
- [Knowledge ontology tooling](#knowledge-ontology-tooling)

## Hook development

`packages/shmitty-system/package.json` declares TypeScript, Node.js types, dprint,
`@dprint/typescript`, and Vitest for filesystem-context hook development. Install its development
dependencies and run its checks from the package directory:

```bash
npm install
npm run format:check
npm run typecheck
npm run typecheck:test
npm test
npm run build
npm pack --dry-run --json
```

The package also requires Git at runtime for project-root and worktree inspection. Pi supplies
`@earendil-works/pi-coding-agent`. DSH supplies `@deepseek-ai/cordis`, `@deepseek-ai/dsh-agent`,
`@deepseek-ai/dsh-session`, `@deepseek-ai/dsh-system-prompt`, and
`@deepseek-ai/dsh-working-directory`. The manifest declares these host APIs as optional peers and
development dependencies. Validate each adapter against the selected installed client version
because lifecycle event and context-injection APIs can change between releases.

## Shmitty Python CLI tooling

The packaged `knowledge-cli` command requires CPython 3.12 on Linux x86-64. The package contains the
matching Python dependencies. Pi and DSH add the package `bin/` directory to `PATH`; Codex starts
the inherited `python3` in isolated mode through the packaged bootstrap.

```bash
python3 --version
```

Verify the command launcher:

```bash
packages/shmitty-system/bin/knowledge-cli --help
```

## Knowledge ontology tooling

The ontology commands and MCP tools extend the shared [Shmitty Python CLI
tooling](#shmitty-python-cli-tooling) with Java 8 or later. The package contains RDFLib 7.6.0,
OWL-RL 7.6.2, JPype1 1.5.2, and the HermiT OWL API JAR. The bootstrap selects these artifacts before
it imports application modules.

```bash
java -version
```

The packaged HermiT artifact comes from the upstream [HermiT packaged
JAR](https://raw.githubusercontent.com/owlcs/releases/master/HermiT/org.semanticweb.hermit-packaged-1.4.6.519-SNAPSHOT.jar).
It is stored as `runtime/ontology/hermit-packaged.jar`. Its SHA-256 is
`420d504d163ee1ce1a0082b212308344b018cc07c02195c8bc19218753e418be`. The package build checks this
digest because the upstream artifact is labeled a snapshot. Runtime startup fails when the host
Python ABI or Java runtime is incompatible or when a packaged artifact is absent.
