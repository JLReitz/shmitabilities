# Shmitabilities

Shmitabilities gives an AI coding assistant reusable instructions for work you do often,
from explaining a change in plain language to tracking unfinished tasks across sessions.

My friends call me Shmitty, capability names build on that.

## Contents

- [How agentic development works](#how-agentic-development-works)
- [Packages](#packages)
- [Build](#build)
- [Install](#install)
- [Verify](#verify)
- [Technical documentation](#technical-documentation)

## How agentic development works

Imagine a reader gets stuck installing your app. You want to know which step is missing.
You could paste the instructions into a chat. An **agent** can also open the project,
compare the instructions with the app's files and propose a correction.
Giving an agent a goal and letting it take steps toward that goal is **agentic development**.

The **client** is the program where you make the request. It controls which files and
tools the agent can use. A **skill** is a set of written instructions the agent can follow.

Here, the skill defines best general practices and the project files supply specific facts:
```text
┌──────────────┐    goal     ┌──────────────┐
│     You      ├────────────►│    Agent     │◄── writing guidance ── Skill
│              │◄────────────┤              │◄── setup details ───── Project files
└──────────────┘    draft    └──────────────┘
```

## Packages

A **package** groups skills or adds tools to a client. Choose a package
for the work you want the agent to do.

| I want to… | Package and setup |
|---|---|
| Give the agent consistent writing and coding practices | [shmitty-base](packages/shmitty-base/README.md) |
| Plan work and keep project knowledge for later sessions | [shmitty-system](packages/shmitty-system/README.md) |
| Track tasks and which ones depend on others | [beads-and-shmit](packages/beads-and-shmit/README.md) |
| Create an Agent Native app and connect it to a client | [agent-native-and-shmit](packages/agent-native-and-shmit/README.md) |
| Coordinate agents working in separate terminal sessions | [herdr-and-shmit](packages/herdr-and-shmit/README.md) |
| Run a local model through llama.cpp in Pi or DeepSeek Harness | [llamas-and-shmit](packages/llamas-and-shmit/README.md) |

## Build

The client reads the skills in `shmitty-base`, `beads-and-shmit` and
`agent-native-and-shmit` directly. These packages need no build.
For packages that include software, follow the build instructions linked in the table.

## Install

Open a terminal in your local copy of this repository, in the folder containing this
README. Run **only the commands for your client**. Each example installs shmitty-base.

Codex and Claude Code call an installed package a **plugin**. Add the repository as
a **marketplace**, a catalog of available plugins, once per client. If you already
registered it, skip the first command.

**Codex**

```bash
codex plugin marketplace add "$PWD"
codex plugin add shmitty-base@shmitabilities
```

**Claude Code**

```bash
claude plugin marketplace add "$PWD"
claude plugin install shmitty-base@shmitabilities
```

**Pi** registers the package directory for your user account.

```bash
pi install "$PWD/packages/shmitty-base"
```

**DeepSeek Harness (DSH)** registers the package in a profile, a named set of
settings. Replace `web` if you use a different profile.

```bash
dsh plugin --profile web add "$PWD/packages/shmitty-base"
```

## Verify

Start a new session in your client. If you installed `shmitty-base`, look for
`based-software-dev` in the available skills. If it is missing,
[check the registration](docs/dependencies.md#check-your-installation).

## Technical documentation

[Explore the documentation](docs/index.md) to see how skills reach the agent, what each
package adds and which tools it needs.
