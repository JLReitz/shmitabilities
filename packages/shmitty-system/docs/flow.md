# Shmitty workflows

The Shmitty skills connect workspace and project discovery, planning, evidence, durable knowledge,
task tracking, system management, and Git work. External workspace or project instructions select
the local task tracker. The workflow invokes only the skills needed for the current work.

## Contents

- [Flow graph](#flow-graph)
- [Tracing a dependency in a linked worktree](#tracing-a-dependency-in-a-linked-worktree)

## Flow graph

```text
          ┌─────────────────────────┐        ┌───────────────────────┐
          │ shmitty-project-manager │        │ shmitty-brainstorming │
          └─────┬───────────┬───────┘        └──────────┬────────────┘
                │ current   │ workspace                 │ factual
                │ branch    │ knowledge                 │ questions
                ▼           │                           ▼
┌─────────────────────────┐ │                  ┌──────────────────┐
│ shmitty-version-control │ │                  │ shmitty-research │
└─────────────────────────┘ │                  └────────┬─────────┘
                            │                           │ evidence
                            │                           │
                            └──────────────┬────────────┘
                                           ▼
                                  ┌───────────────────┐
                                  │ shmitty-knowledge │
                                  └──────────┬────────┘
                                         ▲   │ host context and package references
   package state and sanctioned commands │   ▼
                                ┌────────┴───────────────┐
                                │ shmitty-system-manager │
                                └────────────────────────┘
```

Each Shmitty skill accepts direct use. The graph shows the skill handoffs in the project workflow.

## Tracing a dependency in a linked worktree

A project check fails after a tool update. Which executable did the check use?

1. **Find the checkout.** Read the [client context](context-for-filesystem.md) and check
   `git rev-parse --show-toplevel`. Inspect the failing revision's manifest and lockfile
   there. The main checkout can contain different requirements.
2. **Recover the check.** Use [Context for a task](context-for-task.md) to find
   the plan, the failing command and any recorded output. Follow the linked
   [design decision](agentic-development-design-implementation.md) if the reason for a version constraint is unclear.
3. **Select the evidence.** Pass the workspace's `.agents/knowledge` directory as
   [the knowledge root](knowledge-tree.md#tree-selection-and-policy). Use
   [Research and evidence gathering](research-and-evidence-gathering.md) to find the host entry guide.
4. **Identify the provider.** Follow [Context for the host](context-for-host.md) in the
   environment that ran the check. Compare executable resolution, version and package ownership
   there with the project constraint. An installed version alone cannot identify which copy ran.
5. **Check the result.** If the provider needs to change, use
   [Context for system installs](context-for-system-installs.md) within the authorized scope. If the
   project needs to change, use [Context for projects](context-for-projects.md).
   Repeat the original check in the same environment.

Keep the observed path, version and check result with the task. If the investigation establishes
a reusable inspection procedure, record its supporting evidence and
[validate the knowledge tree](knowledge-tree.md#validation-and-publication).
