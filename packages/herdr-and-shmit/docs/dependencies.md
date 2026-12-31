# Dependencies

The session CLI uses Python and hc. Each client owns authentication and model selection.

## Contents

- [Runtime](#runtime)
- [Client registration](#client-registration)
  - [Ownership in a client sandbox](#ownership-in-a-client-sandbox)

## Runtime

Use Bash for Pi and Claude Code launches (check with `bash --version`). Use a Linux host with readable process ancestry under /proc. Provision Python 3.9 or newer,
herdr-core with hc on PATH and the interactive clients selected for the work through the host
package manager. Check the selected programs before installation.

```bash
python3 --version
hc --version
hc ls --json
codex --version
claude --version
pi --version
dsh --version
```

A working hc connection supplies the terminal list. The coordinator runs inside an hc terminal. The
package uses Python's standard library. Archive inspection uses [npm package
manifests](../../../docs/dependencies.md#npm-package-manifests).

## Client registration

Use the [Install](../README.md#install). In disposable profiles inspect `codex plugin list`, `claude
plugin list`, `pi list` from the receiving project or `dsh --profile "$PROFILE" --dump-config`. DSH loads the package Cordis
patch. Open a fresh client and locate herdr-core-dination and herdr-communication. Run `python3
scripts/session --help` from the installed herdr-core-dination directory. Compare operations across
clients. Only Codex and Claude Code register launch hooks.

### Ownership in a client sandbox

The shell invoking the CLI needs to see the hc terminal root in its Linux process ancestry.
A sandbox can preserve HC_TERMINAL_ID and hide the host process. The command then stops
before creation. Check the parent chain and compare it to the root PID in `hc get`.
DSH profile registration and skill discovery can succeed independently of this check.
The package leaves the host's sandbox policy in place.
