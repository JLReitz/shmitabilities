# Dependencies

Evaluate direct dependency declarations from the current manifest files before installing or
updating a package. The commands below list every declared development, runtime, peer, optional, and
bundled dependency by the file that controls it. The npm and Cargo lockfiles record resolved
transitive dependencies and versions.

## Contents

- [npm package manifests](#npm-package-manifests)
- [Default Pi and DSH skills](#default-pi-and-dsh-skills)
- [Shared Node packages](#shared-node-packages)
  - [Other shared packages](#other-shared-packages)
  - [Client installation and loading](#client-installation-and-loading)
  - [Local model routing dependencies](#local-model-routing-dependencies)
- [Shmitty System dependencies](#shmitty-system-dependencies)
- [herdr-and-shmit dependencies](#herdr-and-shmit-dependencies)

## npm package manifests

Run this command from the repository root. It reads the root package and each capability package
manifest, including nested native package manifests. An empty group means the manifest declares no
dependency in that group.

```bash
python3 - <<'PY'
import json
from pathlib import Path

paths = [Path('package.json')]
paths.extend(sorted(Path('packages').glob('*/package.json')))
paths.extend(sorted(Path('packages').glob('*/native/package.json')))
groups = ('dependencies', 'devDependencies', 'peerDependencies',
          'optionalDependencies', 'bundledDependencies', 'bundleDependencies')
for path in paths:
    data = json.loads(path.read_text())
    print(f'\n{path}')
    for group in groups:
        values = data.get(group, {})
        if isinstance(values, dict):
            items = [f'{name}: {version}' for name, version in sorted(values.items())]
        else:
            items = list(values)
        print(f'  {group}: {", ".join(items) if items else "none"}')
PY
```

Inspect the `scripts`, `engines`, `pi`, `dsh`, and `files` fields in the same manifests before an
install. The root package loads skills for Pi and DSH without a nested package install. Install and
build a capability package separately when it is selected.

```bash
python3 - <<'PY'
import json
from pathlib import Path
paths = [Path('package.json')]
paths.extend(sorted(Path('packages').glob('*/package.json')))
for path in paths:
    data = json.loads(path.read_text())
    fields = {key: data.get(key) for key in ('scripts', 'engines', 'pi', 'dsh', 'files')}
    print(path, json.dumps(fields, indent=2))
PY
```

## Default Pi and DSH skills

The root package supplies `skills/` to Pi through `pi.skills` and to DSH through its
`dsh.bundle.patch`. Install the checkout in each client scope that should load these skills:

```bash
pi install --local /absolute/path/to/checkout
pi list
dsh plugin --profile <profile> add /absolute/path/to/checkout
dsh --profile <profile> --dump-config
```

Grant Pi project trust before checking the skill catalog. In the DSH config dump, find the
`shmitabilities-skills` row and its `customSkillDirs` path, then check the skill catalog in a
session. The root bundle supplies based skills. Install `packages/shmitty-system` separately for
Shmitty skills, client context adapters, and `knowledge-cli`.

## Shared Node packages

### Other shared packages

`packages/shmit-core` and `packages/llamas-and-shmit` use Node.js, npm, TypeScript, dprint,
`@dprint/typescript`, and Vitest. `shmit-core` supplies TOML parsing. `llamas-and-shmit` imports
that package and declares the host APIs needed by its Pi and DSH interfaces. Read each manifest's
`engines`, `dependencies`, `peerDependencies`, and `devDependencies` fields for the supported
versions. Each lockfile selects its installed dependency graph.

The root package has no test script. Run each package's tests from its own directory so its
dependencies and test configuration apply. Build `shmit-core` before its consuming capability. Run
from the repository root:

```bash
(cd packages/shmit-core && npm ci && npm run format:check && npm run typecheck && npm test && npm run build)
(cd packages/llamas-and-shmit && npm ci && npm run format:check && npm run typecheck && npm test && npm run build)
```

The builds emit public JavaScript entries and type declarations under each package's `dist/`. Check
shipped contents with `npm pack --dry-run` from each package directory. Confirm the
`llamas-and-shmit` archive contains `src/pi-llamas-and-shmit/index.ts`,
`dist/dsh-llamas-and-shmit/index.js`, its public core entry, and `cordis.patch.yml`.

### Client installation and loading

Install Pi and DeepSeek Harness versions compatible with the package's current host peer
requirements. Keep the checkout and its dependencies outside DSH's mutable profile directory. After
the builds, install the local package into the intended client scope:

```bash
pi install --local /absolute/path/to/checkout/packages/llamas-and-shmit
pi list
dsh plugin --profile <profile> add /absolute/path/to/checkout/packages/llamas-and-shmit
dsh --profile <profile> --dump-config
```

`pi install --local` registers the package in the current project's Pi settings. Grant project trust
and start Pi to check extension loading. DSH's add command registers the bundle in the selected
profile; confirm its plugin row appears in the composed configuration, then start that profile to
check loading. Select the native model configured in [Local model
routing](../packages/llamas-and-shmit/docs/index.md#local-model-routing) to exercise the runtime
path.

Install from a checkout that retains the sibling package layout described in the [llamas-and-shmit
package README](../packages/llamas-and-shmit/docs/index.md#build-and-validation).

### Local model routing dependencies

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
routing](../packages/llamas-and-shmit/docs/index.md#local-model-routing). After a client starts or
connects to the router, inspect its reported inventory:

```bash
curl --fail http://127.0.0.1:8080/models
```

Use the configured port in this command. Confirm the selected native client model ID appears in the
response. A valid inventory verifies the router connection; model generation also requires a
readable GGUF and sufficient compute resources.

## Shmitty System dependencies

[Shmitty System dependencies](../packages/shmitty-system/docs/dependencies.md) describes hook
development, Python CLI tooling, and ontology runtime requirements.

## herdr-and-shmit dependencies

See [herdr-and-shmit runtime dependencies](../packages/herdr-and-shmit/docs/dependencies.md#runtime) for interactive session management.
