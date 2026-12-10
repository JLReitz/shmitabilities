# shmitty-relay

`shmitty-relay` writes the context that a fresh agent session needs to continue a bounded task. The
result is a handoff document with artifact links and one first action.

## Contents

- [Inputs and location](#inputs-and-location)
- [Handoff content](#handoff-content)
- [Session transition](#session-transition)
- [Review](#review)

## Inputs and location

The invoking workflow supplies the goal, current state, artifact locations, settled decisions, and
open questions. It also selects the output path. Project management uses `relay.md` in the session
unit's task directory. Brainstorming uses `relay.md` in the idea model's task directory. Each
session replaces the prior relay at that location.

The skill uses the conversation and existing project artifacts. It requires a destination that the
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
tracked item when work remains. See [shmitty-project-manager](shmitty-project-manager.md) for
task-directory organization.
