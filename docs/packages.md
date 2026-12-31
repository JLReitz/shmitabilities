# How packages work

You install a package in your client. The agent can then use individual skills
from that package. For instance, `shmitty-base` includes `based-software-dev`
and `based-python-dev`.

## Contents

- [How a client finds a skill](#how-a-client-finds-a-skill)
- [What changes during a request](#what-changes-during-a-request)
- [When a task needs software](#when-a-task-needs-software)

## How a client finds a skill

The client needs a location to read. Codex and Claude Code look up the plugin in
the marketplace and install a copy. Pi and DSH accept a path to the package.
Both routes give the client a directory of skills to list in a session.

```text
 Codex or Claude Code                  Pi or DSH
          │ plugin name                    │ package path
          ▼                                ▼
 ┌───────────────────┐            ┌───────────────────┐
 │ Marketplace entry │            │ Package directory │
 └────────┬──────────┘            └────────┬──────────┘
          │ installed copy                 │ registered package
          └────────────────┬───────────────┘
                           ▼
               ┌───────────────────────┐
               │ Client skill catalog  │
               └───────────────────────┘
```

In `shmitty-base@shmitabilities`, the part before `@` selects the plugin and the
part after it selects the marketplace. Registering the marketplace alone leaves the
plugin uninstalled. If you edit a local source file, a client using a cached copy
can still show the old instructions. [Check the installed package](dependencies.md#check-your-installation).

## What changes during a request

The client lists each available skill by name and description. You can ask for
a skill by name, or the agent can select one that fits your request.

When the agent opens a skill, it reads instructions for doing the work. The
project files supply details specific to your project, such as which commands
run its tests. The client controls whether the agent can run those commands.

## When a task needs software

A skill can describe a procedure. Carrying it out may require a separate program,
a running service or permission to change files.

| Task | What does the work |
|---|---|
| Saving an issue for later | [beads-and-shmit](../packages/beads-and-shmit/docs/index.md) guides the agent through Beads. The shared database stores the issue. |
| Preserving a project decision | [shmitty-system](../packages/shmitty-system/docs/client-integration.md) supplies project context and tools for recording knowledge. |
| Coordinating work across sessions | [herdr-and-shmit](../packages/herdr-and-shmit/docs/index.md) connects sessions through herdr. |

Two other packages change the setup around the task. [agent-native-and-shmit](../packages/agent-native-and-shmit/docs/index.md)
guides creation of an app that connects to agents. [llamas-and-shmit](../packages/llamas-and-shmit/docs/index.md)
connects Pi or DSH to a local model. Its [settings reader](../packages/llamas-and-shmit/docs/settings.md)
belongs to that router.
