# Shmitty System documentation

Start with the question you need to answer. The client reports the current location. Git,
the tracker, the knowledge tree and live inspections each supply a different part of the answer.
[Shmitty workflows](flow.md) follows a package question across those boundaries.

## Contents

- [Location and work](#location-and-work)
- [Host and software](#host-and-software)
- [Evidence and knowledge](#evidence-and-knowledge)
- [Client setup](#client-setup)

## Location and work

| Question | Feature |
|---|---|
| Which workspace and checkout contain this directory? | [Context for the filesystem](context-for-filesystem.md) |
| What was in progress and where can I resume it? | [Context for a task](context-for-task.md) |
| Which choices block the next step and why? | [Agentic development design and implementation](agentic-development-design-implementation.md) |
| Which branch contains the change and how do I check it? | [Context for projects](context-for-projects.md) |

## Host and software

| Question | Feature |
|---|---|
| Where will this command run and which rules apply? | [Context for the host](context-for-host.md) |
| Which package supplies this executable and how do I change it? | [Context for system installs](context-for-system-installs.md) |

## Evidence and knowledge

New to the knowledge tree? Start with [Knowledge storage and validation](knowledge-tree.md)
to see how explanations and sources fit together. The [rover graph](knowledge-format.md#ontology-modules)
shows how one link produces several facts in the [ontology reports](knowledge-output.md#ontology-reports).

| Question | Feature |
|---|---|
| What supports this claim and what remains open? | [Research and evidence gathering](research-and-evidence-gathering.md) |
| Which tree am I reading and how do changes become visible? | [Knowledge storage and validation](knowledge-tree.md) |
| How do documents, topics and relationships fit together? | [Knowledge format](knowledge-format.md) |
| How do I interpret a report or error? | [Knowledge output templates](knowledge-output.md) |

## Client setup

- [Shmitty System client integration](client-integration.md) covers adapter loading and tool calls.
- [Shmitty System dependencies](dependencies.md) covers installation and runtime checks.
