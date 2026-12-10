# Shmitty workflows

The Shmitty skills connect workspace and project discovery, planning, evidence, durable knowledge,
task tracking, system management, and Git work. External workspace or project instructions select
the local task tracker. The workflow invokes only the skills needed for the current work.

## Contents

- [Flow graph](#flow-graph)
- [Workspace artifacts](#workspace-artifacts)
- [Project workflow](#project-workflow)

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

## Workspace artifacts

A **workspace root** is a directory other than `${HOME}` that contains `.agents/` and every project
in one agent workspace. A symbolic link at `${HOME}/.agents/workspaces/<workspace-name>` identifies
the root and provides a stable navigation entry. A **project root** is the root of a Git repository
at or below that workspace root. A workspace can contain multiple projects, and a project can start
at the workspace root.

The workspace contains one knowledge tree, one task-document directory, and one worktree parent.
Each project is a Git repository.

```text
${HOME}/.agents/workspaces/
└── <workspace-name> ─────────────► {workspace-root}/
                                     ├── .agents/
                                     │   ├── knowledge/   shared knowledge tree
                                     │   └── tasks/       shared task documents
                                     ├── worktrees/       planned-work Git worktrees
                                     ├── {project-a}/
                                     │   └── .git/
                                     └── {project-b}/
                                         └── .git/
```

Project-specific knowledge uses a topic named for the project inside
`{workspace-root}/.agents/knowledge`. Shared concepts and references can connect every project in
the workspace. When the workspace root is also a project root, its `.git/info/exclude` contains
`/worktrees/`.

## Project workflow

1. `shmitty-project-manager` resolves a registered workspace link, then verifies Git repositories at
   or below that workspace root.
2. `shmitty-project-manager` selects one local ticket as the session unit. Planned work gets a task
   branch and a worktree under `{workspace-root}/worktrees/`; tracked ad hoc work uses the current
   working branch.
3. `shmitty-brainstorming` converts a rough idea into a local-tracker-backed idea model when design
   work remains. The externally selected tracker supplies its item and task-document operations. The
   initial session forms the idea model and its child tickets. Later sessions work one child ticket
   at a time.
4. `shmitty-research` answers factual questions. `shmitty-knowledge` supplies existing evidence
   before research and stores durable findings after research.
5. `shmitty-version-control` performs the work and records progress commits on the selected branch.
   `shmitty-project-manager` rebases and consolidates completed local-tracker work.
6. `shmitty-knowledge` retains reusable outcomes in the shared workspace tree. Shared task documents
   retain project-specific plan and design context.
7. `shmitty-relay` records the session unit, state, artifacts, and next ticket for a fresh session.
