# Installation checks and dependencies

A **dependency** is something a package needs to do its job. If a skill is missing from
the client, check its registration first. If the skill appears but a command fails,
check the tools that package uses.

## Contents

- [Check your installation](#check-your-installation)
- [Find the tools for your package](#find-the-tools-for-your-package)
- [npm package manifests](#npm-package-manifests)

## Check your installation

After [installing shmitty-base](../README.md#install), run the check for your client.
Use the same account and project where you plan to work.

| Client | Command | What to look for |
|---|---|---|
| Codex | `codex plugin list` | An enabled `shmitty-base@shmitabilities` plugin |
| Claude Code | `claude plugin list` | An enabled `shmitty-base@shmitabilities` plugin |
| Pi | `pi list` | A path ending in `packages/shmitty-base` |
| DeepSeek Harness | `dsh --profile web --dump-config` | A `shmitty-base-skills` entry with a `customSkillDirs` path to the skills |

If the entry is missing, check which account or profile you installed into.
Pi's `--local` option limits registration to a project. DSH profiles have separate
package lists, so substitute your profile name for `web`.

If the entry is present, start a fresh session and look for `based-software-dev`.
In Pi, check the project's trust settings. In Codex and Claude Code, check whether
the installed copy includes the latest changes from your checkout.

## Find the tools for your package

| Package | Installation and checks |
|---|---|
| shmitty-base | [Tools selected by the project](../packages/shmitty-base/docs/dependencies.md#setup) |
| shmitty-system | [Hooks, Python commands and knowledge tools](../packages/shmitty-system/docs/dependencies.md) |
| beads-and-shmit | [Beads and the shared Dolt server](../packages/beads-and-shmit/docs/dependencies.md#setup) |
| agent-native-and-shmit | [Workspace and client setup skills](../packages/agent-native-and-shmit/docs/dependencies.md#setup) |
| herdr-and-shmit | [Terminal sessions and messaging](../packages/herdr-and-shmit/docs/dependencies.md#runtime) |
| llamas-and-shmit | [Build tools, client loading and llama.cpp](../packages/llamas-and-shmit/docs/dependencies.md) |

## npm package manifests

For maintainers, a **manifest** is the package's `package.json` file. It lists the
dependencies the package requests. A lockfile records the versions selected during
installation, including dependencies those tools bring in.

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
install. The second command shows build scripts, supported runtimes, client registrations
and files included in the package.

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
