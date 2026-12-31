# herdr-and-shmit

This Shmitabilities package provides herdr-core-dination, herdr-communication and launch
hooks for interactive agents.

## Contents

- [Build](#build)
- [Verify](#verify)
  - [Coverage](#coverage)
- [Install](#install)
- [Design](#design)

## Build

From this directory, check the [Runtime](docs/dependencies.md#runtime). The Python scripts run from
source. Create the distribution archive with `npm pack`.

## Verify

Run these commands from the package directory. The unit suite uses isolated client observations
and requires the session executable and Python module. Archive inspection requires the
package manifest.

```bash
python3 -m unittest discover -s tests -v
npm pack --dry-run --json
```

Check that the archive includes both skills, the session CLI and the client registration files.
See [Client registration](docs/dependencies.md#client-registration).

### Coverage

| Entry point | Observable checks in `test_commands.py` |
|---|---|
| dispatch | Fresh context, model selection, nested parent, failed ownership, unknown UUID, lost creation response and uncertain delivery |
| fork | Active source, ambiguous source, distinct UUID and failed naming |
| reopen | Exact saved UUID, absent save, invalid selector and mismatched resumed UUID |
| All three | Empty stdin, literal multiline prompt, reporting suffix, one launch, blocked startup, early exit, exact plain text and exit status |

`test_initialization.py` starts the executable against a substitute hc. Missing ownership and
invalid launch arguments produce rejection text before any hc call.
`test_runtime.py` checks process ancestry and startup dialogs at the hc command boundary.

`test_hooks.py` checks native request translation, exact denial text, Codex plaintext checks, independent calls, fallback and untouched follow-up tools. The archive contains hooks/codex.json, hooks/claude.json and hooks/redirect.py.

## Install

From the checkout root, choose the commands for the receiving client. Set PROFILE to the selected
DSH profile.

```bash
codex plugin marketplace add "$PWD"
codex plugin add herdr-and-shmit@shmitabilities
claude plugin marketplace add "$PWD"
claude plugin install herdr-and-shmit@shmitabilities
pi install --local "$PWD/packages/herdr-and-shmit"
dsh plugin --profile "$PROFILE" add "$PWD/packages/herdr-and-shmit"
```

## Design

[herdr-and-shmit](docs/index.md)
