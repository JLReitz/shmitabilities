# herdr-and-shmit

The package lets an agent start interactive sessions and exchange messages through hc.
Use **herdr-core-dination** to manage children. Any participant can use **herdr-communication**.

## Contents

- [Lifecycle events](#lifecycle-events)
- [Hooks](#hooks)
- [Session data](#session-data)
- [Setup and verification](#setup-and-verification)

## Lifecycle events

Follow a task from launch to a reply. Closing ends the program. Reopening a saved conversation
gives it a new terminal address.

```text
  Dispatch or fork ──► Ready ──► Task ──► Reply ──► Idle ──► Close
                         ▲         ▲                 │         │
                         │         └── Next task ────┘         │
                         └──────────── Reopen saved session ◄──┘
```

- [herdr-core-dination](herdr-core-dination.md) covers launch, intervention, close and reopen.
- [Launch](herdr-core-dination.md#launch) shows the exact parent output and child prompt.
- [herdr-communication](herdr-communication.md) covers sending, receiving and missing replies.

## Hooks

[Launch hooks](hooks.md) shows how Codex and Claude Code redirect a native call and when the
parent receives an instruction to activate herdr-core-dination.

## Session data

[Session data](herdr-core-dination.md#session-data) follows one terminal address and one conversation UUID through
a close and reopen. It also explains what happens if a hook response disappears.

## Setup and verification

- [Dependencies](dependencies.md)
- [Verify](../README.md#verify)
