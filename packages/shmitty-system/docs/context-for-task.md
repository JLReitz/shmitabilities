# Context for a task

Use the selected tracker's item to find the work, its parent chain to find the task directory,
and the latest relay to find the next action. Compare the relay with current tracker state and
the [checkout](context-for-filesystem.md) before continuing. A moved task can have a new path even
when its tracker ID stays the same.

## Contents

- [Task tracking integration](#task-tracking-integration)
- [Task documents and knowledge](#task-documents-and-knowledge)
- [Inputs and location](#inputs-and-location)
- [Handoff content](#handoff-content)
- [Session transition](#session-transition)
- [Review](#review)

## Task tracking integration

`shmitty-project-manager` selects one tracked item as the **session unit**.
It uses the [workspace root](context-for-filesystem.md) to locate shared documents.
`shmitty-relay` records where the next session can resume.

Workspace or project instructions select the **local task tracker** and state how it records local
work. An **external task tracker** supplies linked source items and external state. Missing local
tracking instructions require the user's selection before tracker-dependent work proceeds.

The local tracker supplies stable IDs, titles, parent relationships, states, claims, and
descriptions that link task documents. For brainstorming, it also supplies story or feature idea
models, question, task, decision, and step roles, blocking relationships, ready queries, comments,
answers, and external references. [Ticket roles](agentic-development-design-implementation.md#ticket-roles) describes those
roles. Each selected integration manages its connection, persistence, and lifecycle.

The linked external ticket ID names a planned task's branch and worktree. Otherwise, the kebab-case
local title names them. The task branch starts from its parent's branch when a parent task exists;
otherwise it starts from the repository HEAD selected for the task.

## Task documents and knowledge

Every project shares `{workspace-root}/.agents/tasks/`. A task directory reproduces its complete
tracker parent hierarchy and contains `index.md` plus documents such as `idea.md`, `design.md`, and
`relay.md`. The task root remains free of Markdown files.

Task-directory names use the kebab-case title, prefixed by the lowercase external ticket ID when one
is linked. Local tracker IDs identify records within the tracker. A title or parent change moves the
affected directory and updates incoming links. Each task index summarizes the outcome and links
documents and direct child task directories; tracker descriptions link needed documents.

`shmitty-knowledge` maintains the [shared knowledge tree](knowledge-tree.md) at `{workspace-root}/.agents/knowledge`.
Reusable concepts apply across projects. Project-specific concepts use a topic named for the
project and connect to shared supporting evidence. Fresh durable findings receive a knowledge
disposition and evidence in the tracked item. A disposition of `blocked: no persistent supporting
source` records its source gap and next action.

## Inputs and location

The invoking workflow supplies the goal, current state, artifact locations, settled decisions, and
open questions. It also selects the output path. Project management uses `relay.md` in the session
unit's task directory. Brainstorming uses `relay.md` in the idea model's task directory. Each
session replaces the prior relay at that location.

`shmitty-relay` uses the conversation and existing project artifacts. It requires a destination that the
agent can write. The invoking workflow supplies tracker access for tracked handoffs.

## Handoff content

| Section | Content |
|---|---|
| Goal | Outcome for the next session. |
| State | Completed, active, and remaining work, with file paths. |
| Artifacts | Paths and URLs for plans, tickets, reviews, and branches. |
| Decisions | Settled choices and their reasons. |
| Open questions | Missing information and the work it blocks. |
| Next action | The first command, edit, or lookup. |

Artifact links provide detailed context. The relay records only the state needed to use those
artifacts. Sensitive information is redacted before the document is written.

## Session transition

The invoking workflow identifies the worked ticket and its state. The next session opens the relay,
reads the linked artifacts, then performs Next action. An unresolved question remains visible with
its blocked work.

```text
┌──────────────────────────────────────────┐
│ Invoking workflow                        │
└──────────────────────────────────────────┘
        │ goal + state + artifact paths
        ▼
┌──────────────────────────────────────────┐
│ shmitty-relay                            │
└──────────────────────────────────────────┘
        │ write handoff
        ▼
┌──────────────────────────────────────────┐
│ relay.md                                 │
└──────────────────────────────────────────┘
        │ context + next action
        ▼
┌──────────────────────────────────────────┐
│ New session                              │
└──────────────────────────────────────────┘
```

The relay persists context across the session boundary. A missing artifact or unresolved question
stays in the handoff so the next session can recover the needed context.

## Review

Review checks artifact links, the state of tracked work, redaction of sensitive values, and an
executable first step in Next action. Project handoffs also identify the session unit and the next
tracked item when work remains. See [Task documents and knowledge](#task-documents-and-knowledge) for task paths.
