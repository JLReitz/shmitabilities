# Shmitty workflows

The Shmitty skills connect workspace and project discovery, planning, evidence, durable knowledge,
task tracking, system management, and Git work. External workspace or project instructions select the local task
tracker. The workflow invokes only the skills needed for the current work.

## Flow graph

```text
┌─────────────────────────┐  current branch  ┌─────────────────────────┐
│ shmitty-project-manager │ ───────────────► │ shmitty-version-control │
└─────────────────────────┘                 └─────────────────────────┘

┌─────────────────────────┐  workspace knowledge  ┌───────────────────┐
│ shmitty-project-manager │ ─────────────────────► │ shmitty-knowledge │
└─────────────────────────┘                       └───────────────────┘

┌─────────────────────────┐  session handoff  ┌───────────────┐
│ shmitty-project-manager │ ─────────────────► │ shmitty-relay │
└─────────────────────────┘                   └───────────────┘

┌───────────────────────┐  factual questions  ┌──────────────────┐  durable findings  ┌───────────────────┐
│ shmitty-brainstorming │ ───────────────────► │ shmitty-research │ ──────────────────► │ shmitty-knowledge │
└───────────────────────┘                     └──────────────────┘                    └───────────────────┘

┌───────────────────────┐  session handoff  ┌───────────────┐
│ shmitty-brainstorming │ ─────────────────► │ shmitty-relay │
└───────────────────────┘                 └───────────────┘
```

All shmitty skills also accept direct use. Their position in the graph shows how they connect to
the project workflow, not a requirement to start every factual query with project setup.

## Workspace artifacts

A **workspace root** is a directory other than `${HOME}` that contains `.agents/` and every
project in one agent workspace. A symbolic link at
`${HOME}/.agents/workspaces/<workspace-name>` identifies the root and provides a stable navigation
entry. A **project root** is the root of a Git repository at or below that workspace root. A
workspace can contain multiple projects, and a project can start at the workspace root.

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

Project-specific knowledge uses a bundle named for the project inside
`{workspace-root}/.agents/knowledge`. Shared concepts and references can connect every project in
the workspace. When the workspace root is also a project root, its `.git/info/exclude` contains
`/worktrees/`.

## Project workflow

1. `shmitty-project-manager` resolves a registered workspace link, then verifies Git repositories
   at or below that workspace root.
2. `shmitty-project-manager` selects one local ticket as the session unit. Planned work gets a task
   branch and a worktree under `{workspace-root}/worktrees/`; tracked ad hoc work uses the current
   working branch.
3. `shmitty-brainstorming` converts a rough idea into a local-tracker-backed idea model when design
   work remains. The externally selected tracker supplies its item and task-document operations.
   The initial session forms the idea model and its child tickets. Later sessions work one child
   ticket at a time.
4. `shmitty-research` answers factual questions. `shmitty-knowledge` supplies existing evidence
   before research and stores durable findings after research.
5. `shmitty-version-control` performs the work and records progress commits on the selected branch.
   `shmitty-project-manager` rebases and consolidates completed local-tracker work.
6. `shmitty-knowledge` retains reusable outcomes in the shared workspace tree. Shared task
   documents retain project-specific plan and design context.
7. `shmitty-relay` records the session unit, state, artifacts, and next ticket for a fresh session.

## Skill responsibilities

### `shmitty-project-manager`

`shmitty-project-manager` creates or selects the workspace before setting up a project. It resolves
workspace roots through `${HOME}/.agents/workspaces/`, confirms each project root with
`git rev-parse --show-toplevel`, and treats the Git repository as the complete project boundary.

The workspace uses `{workspace-root}/.agents/knowledge` for knowledge and the single
`{workspace-root}/.agents/tasks/` directory for every project's task documents. Task topic
directories reproduce the complete local tracker parent hierarchy. The task root does not contain
an `index.md`. Each task directory has an `index.md` that summarizes the tracked outcome and links
its documents and direct child task directories. Long-lived content uses descriptive names such as
`idea.md`, `design.md`, and `relay.md`. Local tracker descriptions link the documents needed by
their items.

The manager distinguishes local task tracking from external task tracking. Workspace or project
instructions select the local tracker that defines executable work, local IDs, relationships, and
state. An external task tracker supplies linked source items and external state. The user supplies
local tracking instructions when the workspace and project do not state them clearly.

Each session works one local ticket. The user can explicitly extend the session to identified
additional tickets. The manager uses `shmitty-relay` at the session boundary so remaining work
starts from the next tracked item.

For planned work, the manager creates the task branch and worktree before planning changes project
files. The completed plan maps every acceptance criterion to a behavior test or validation command.
As the last planning step in that worktree, the agent applies the planned standing-document
outcomes, mapped tests, and validation support. The user confirms these artifacts with the completed
plan before production implementation starts.

```text
┌────────────────┐ last planning work ┌─────────────────────────────────────────┐
│ Completed plan ├───────────────────►│ Standing documents + tests + validation │
└───────┬────────┘                    └──────────────────┬──────────────────────┘
        │                                                │
        └────────────── presented together ──────────────┘
                              │
                              ▼
                    ┌───────────────────┐
                    │ User confirmation │
                    └─────────┬─────────┘
                              │ confirmed
                              ▼
                    ┌───────────────────┐
                    │ Implementation    │
                    └───────────────────┘
```

If implementation changes a confirmed goal, behavior, interface, or constraint, the agent updates
the plan and its applied specification artifacts together and requests renewed confirmation.

### `shmitty-brainstorming`

`shmitty-brainstorming` turns an unformed idea into a complete implementation plan. It creates a
story or feature as the idea model, stores its narrative in `idea.md`, and represents remaining
work as child tickets:

- A **question** needs factual research.
- A **task** needs a runnable experiment.
- A **decision** needs user judgment.
- A **step** implements the approved design in one bounded session.

Questions invoke `shmitty-research`. Decisions remain open until the user confirms their final
description. Steps stay blocked by the decisions that constrain them. After initial formation,
each session works one child ticket and uses `shmitty-relay` to identify the next ready ticket.
Brainstorming finishes when the ready set is empty, the implementation plan exists, and open
decisions do not block its steps.

### `shmitty-relay`

`shmitty-relay` writes a handoff for a fresh agent session. The invoking workflow selects its
location. Project management stores it as `relay.md` in the session unit's task directory;
brainstorming stores it under the idea model's task directory. Each write replaces the prior
relay. The handoff references the tracked ticket and durable artifacts, records settled decisions
and open questions, and gives one next action without copying content already stored in those
sources.

### `shmitty-research`

`shmitty-research` answers factual questions with current, claim-specific evidence. It searches
the knowledge tree first, identifies the evidence gap, then ranks sources by their authority for
the exact claim. It records source identity, relevant dates, support, uncertainty, and credible
conflicts.

Persistent external sources can become References and support Concepts through
`shmitty-knowledge`. Search results, runtime observations, and source-code findings remain working
evidence unless a persistent published source supports a durable Reference.

### `shmitty-knowledge`

`shmitty-knowledge` maintains one self-contained Open Knowledge Format tree. References preserve
source-defined information. Concepts combine supported claims and link to their evidence. Open
requirements represent unanswered relationship questions.

The tree root configures confidence, investment, and unmatched-term policy. Root and topic
`ontology.ttl` modules carry Shared vocabulary, Requirement existence restrictions, and Inference
axioms. `knowledge-cli` reads, checks, and evaluates a selected tree. Codex
calls the read, search, connection, confidence, investment, verification, and ontology operations
through the packaged `shmitty-knowledge` MCP server.

The `shmitty-system` package supplies `PyYAML==6.0.3`, `rdflib==7.6.0`, `owlrl==7.6.2`,
`JPype1==1.5.2`, and the HermiT OWL API JAR to `knowledge-cli`. The host supplies the compatible
Python interpreter and Java 8 or later. See
[Knowledge ontology tooling](dependencies.md#knowledge-ontology-tooling) for verification.

### `shmitty-system-manager`

System setup pairs three discovery stages with user reviews. After identifying the platform,
execution layer, and account, the manager reviews which environments are in scope. After
inventorying package managers, toolchains, and source builds, it reviews priorities and approval
rules. After tracing conflicting versions and unexpected results through command resolution,
environment selection, and project pins, it reviews how to handle them. Each review pauses
setup for feedback or confirmation. Confirmed answers enter the selected knowledge tree during
the stage that produced them.

The `system/host-context.md` Concept is the discovery entry point. It routes the agent from a
platform and execution layer to the matching system directions. The `system/package-discovery.md`
Concept leads to inventory and ownership checks. `system/` contains system profiles, repeatable
inspections, and environment requirements and defaults. `user/` contains the user's confirmed
standing preferences. A system default such as a package manager or checkout location belongs to
the environment profile. `tools/` keeps the package and lifecycle execution catalog. Installed
packages built locally from source carry the `local-build` tag. `sources/`
supplies persistent external evidence.
Command output and resolved versions are current-session evidence.

The selected system profile and project declarations constrain the package and toolchain routes.
A confirmed preference selects among allowed options when it applies. The matched profile supplies
the default for other decisions. The manager verifies ownership and scope before changing an
installation and checks the result with the corresponding lifecycle execution. An unresolved
system match or decision returns to discovery and the user interview. The host supplies local inspection
interfaces and package programs. See
[Shmitty Python CLI tooling](dependencies.md#shmitty-python-cli-tooling) and
[Knowledge ontology tooling](dependencies.md#knowledge-ontology-tooling) for knowledge tooling
installation and verification.

### `shmitty-version-control`

`shmitty-version-control` performs work and records progress commits on the current working branch.
It reads project material from the current worktree and resolves shared task documents and
knowledge through `shmitty-project-manager`.

For work defined in the local task tracker, `shmitty-project-manager` creates
`{workspace-root}/worktrees/<task-name>/`, invokes `shmitty-version-control`, then rebases the
working branch and consolidates its task commits into one commit. Ad hoc work remains on the branch
that was current when the request began.

## Integration boundaries

### Local and external task tracking

Workspace or project instructions select the **local task tracker** and state how agents use it.
The local tracker defines work performed in the workspace. An **external task tracker** supplies
items from another system; local tracking instructions define how those items link to or mirror
local items.

For `shmitty-brainstorming`, the local tracker supplies:

- story or feature idea models;
- task, question, decision, and step roles, either natively or through a stable mapping;
- parent-child and blocking relationships;
- ready-state queries, claims, status changes, comments, and answers;
- external references for items mirrored from an external task tracker;
- its task-document creation and organization procedure.

For `shmitty-project-manager`, the local tracker supplies stable titles, parent relationships,
local task IDs, and item descriptions that can link `.agents/tasks/` documents. The task title's
kebab-case form names both the branch and its worktree directory.
`shmitty-version-control` receives the selected branch and does not access either tracker.

Each tracker integration owns its storage, connection, and lifecycle. External workspace or project
instructions select one integration and the task document root. Every integration uses the same
task-directory hierarchy and human-facing `index.md` contract. `beads-task-tracking` keeps tracker
records in Dolt.
Shmitty owns the idea-model semantics and Git workflow that consume the selected tracker state.

### Knowledge extensions

External projects, skills, etc. may integrate with durable knowledge through `shmitty-knowledge`.
They can search Concepts and References before work, then propose source-backed revisions after
work. They must use the knowledge format and tree policies instead of writing unrelated files into
the tree.

Workspace-specific ontology files customize terms and relationship requirements. Root confidence
and investment settings customize the acceptance and authority model for every Concept in the
tree.
