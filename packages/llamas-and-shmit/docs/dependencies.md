# Local model dependencies

## Contents

- [Build tools](#build-tools)
- [Client installation and loading](#client-installation-and-loading)
- [Local model routing dependencies](#local-model-routing-dependencies)

## Build tools

`packages/llamas-and-shmit` uses Node.js, npm, TypeScript, dprint, `@dprint/typescript`, Vitest and `smol-toml`. It declares the host APIs needed by its Pi and DSH interfaces. Read each manifest's
`engines`, `dependencies`, `peerDependencies`, and `devDependencies` fields for the supported
versions. Each lockfile selects its installed dependency graph.

Run the build and tests from the repository root.

```bash
(cd packages/llamas-and-shmit && npm ci && npm run format:check && npm run typecheck && npm test && npm run build)
```

The build emits JavaScript and type declarations under `dist/`. Check
shipped contents with `npm pack --dry-run` from the package directory. Confirm the
`llamas-and-shmit` archive contains `src/pi-llamas-and-shmit/index.ts`,
`dist/dsh-llamas-and-shmit/index.js`, its public core entry, and `cordis.patch.yml`.

## Client installation and loading

Install Pi and DeepSeek Harness versions compatible with the package's current host peer
requirements. Keep the checkout and its dependencies outside DSH's mutable profile directory. After
building, choose the commands for your client. Replace `web` with your DSH profile.

```bash
pi install --local /absolute/path/to/checkout/packages/llamas-and-shmit
pi list
dsh plugin --profile web add /absolute/path/to/checkout/packages/llamas-and-shmit
dsh --profile web --dump-config
```

`pi install --local` registers the package in the current project's Pi settings. Grant project trust
and start Pi to check extension loading. DSH's add command registers the bundle in the selected
profile; confirm its plugin row appears in the composed configuration, then start that profile to
check loading. Select the native model configured in [Local model
routing](index.md#local-model-routing) to exercise the runtime
path.



## Local model routing dependencies

`llamas-and-shmit` targets llama.cpp 1.x on Linux or WSL, with v1.0.0 as its compatibility baseline.
The host supplies GGUF model files and `llama-server` with native `--models-preset` support and a
`/models` inventory.

Install llama.cpp through the host's package-management procedure or the [v1.0.0 build
guide](https://github.com/ggml-org/llama.cpp/blob/v1.0.0/docs/build.md). For a local build of the
v1.0.0 tag, configure CMake with `-DLLAMA_BUILD_IS_DEV=OFF` to report the release version. Select an
executable build with the required compute backend. Verify the selected executable before
configuring the package:

```bash
llama-server --version
llama-server --help
```

Check that the version is 1.x and help includes `--models-preset`, `--host`, and `--port`. If shared
settings select a custom executable, run these checks against it. Create the native preset file and
client registrations described in [Local model
routing](index.md#local-model-routing). After a client starts or
connects to the router, inspect its reported inventory:

```bash
curl --fail http://127.0.0.1:8080/models
```

Use the configured port in this command. Confirm the selected native client model ID appears in the
response. A valid inventory verifies the router connection; model generation also requires a
readable GGUF and sufficient compute resources.
