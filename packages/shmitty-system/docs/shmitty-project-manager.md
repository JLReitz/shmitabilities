# shmitty-project-manager

`shmitty-project-manager` locates workspaces and Git projects, selects a bounded work item, and
coordinates planning, project changes, shared task documents, and session handoff.

## Contents

- [Workspace and project boundaries](#workspace-and-project-boundaries)
- [Discovery and setup](#discovery-and-setup)
- [Task tracking integration](#task-tracking-integration)
- [Task documents and knowledge](#task-documents-and-knowledge)
- [Planned work](#planned-work)
- [Ad hoc work and session handoff](#ad-hoc-work-and-session-handoff)
- [Dependencies and validation](#dependencies-and-validation)

## Workspace and project boundaries

A **workspace root** contains `.agents/` and the Git projects that share its task documents and
knowledge. It resolves to a physical directory other than `${HOME}`. A symbolic link under
`${HOME}/.agents/workspaces/<workspace-name>` registers the workspace with an absolute target.

A **project root** is the verified root of a Git repository at or below the workspace root. The
workspace root can also be a project root. A **session unit** is the local tracked item selected for
the current session.

[Shmitty workflows](flow.md) shows the filesystem layout and skill handoffs. [Shmitty filesystem
context](filesystem-context.md) describes the client hooks that report the current workspace and
project to an agent.

## Discovery and setup

Discovery inspects registered symbolic links and selects a workspace that contains the current
location or requested project. A usable target contains `.agents/tasks/`. Candidate Git roots are
checked with `git rev-parse --show-toplevel`; the worktree directory is excluded from project
search. Ambiguous workspace matches return candidates for selection.

Workspace setup selects an existing registration when it contains the intended location. New setup
resolves physical paths, creates the workspace and its `.agents/tasks/` directory, selects or
creates `.agents/knowledge`, and registers the absolute target. A registration that resolves to a
different root pauses setup for the user's intended name or target.

Project setup selects a root within the workspace, preserves repository history and unrelated
changes, and initializes Git when needed. The project becomes ready when Git reports the selected
directory as its repository root.

## Task tracking integration

Workspace or project instructions select the **local task tracker** and state how it records local
work. An **external task tracker** supplies linked source items and external state. Missing local
tracking instructions require the user's selection before tracker-dependent work proceeds.

The local tracker supplies stable IDs, titles, parent relationships, states, claims, and
descriptions that link task documents. For brainstorming, it also supplies story or feature idea
models, question, task, decision, and step roles, blocking relationships, ready queries, comments,
answers, and external references. [shmitty-brainstorming](shmitty-brainstorming.md) describes those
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

[shmitty-knowledge](shmitty-knowledge.md) maintains the shared `{workspace-root}/.agents/knowledge`
tree. Reusable concepts apply across projects. Project-specific concepts use a topic named for the
project and connect to shared supporting evidence. Fresh durable findings receive a knowledge
disposition and evidence in the tracked item. A disposition of `blocked: no persistent supporting
source` records its source gap and next action.

## Planned work

Planning starts after the selected item is claimed and its branch and worktree exist under
`{workspace-root}/worktrees/<task-name>/`. When the workspace is also the project root,
`/worktrees/` is added to `.git/info/exclude` before worktree creation.

The plan defines acceptance criteria and maps each criterion to a behavior test or validation
command. User decisions resolve the intended outcome and scope. As the last planning work, affected
standing documents present the planned behavior, and mapped tests and validation support are
applied. The user reviews these artifacts with the completed plan before production implementation.

The confirmation boundary connects the plan, documents, tests, and checks to implementation. A
revised plan returns through the same artifact review before implementation continues:

```text
┌──────────────────┐ acceptance criteria ┌────────────────────────────┐
│ Plan in worktree ├────────────────────►│ Documents + tests + checks │
└──────────────────┘                     └────────────┬───────────────┘
                                                      │ review artifacts
                           updated documents,         ▼
          ┌──────────────┐ tests, and checks ┌───────────────────┐
          │              ├──────────────────►│ User confirmation │
          │ Revised plan │◄──────────────────┤                   │
          └──────────────┘  revised scope    └────────┬──────────┘
                                                      │ confirmed
                                                      ▼
                                             ┌─────────────────┐
                                             │ Implementation  │
                                             └─────────────────┘
```

[shmitty-version-control](shmitty-version-control.md) performs the confirmed work and records
progress commits. A change to a confirmed goal, behavior, interface, or constraint updates the plan,
standing documents, tests, and validations together and returns to user confirmation.

Completion means the implementation and specification artifacts meet the confirmed acceptance
criteria. Project management rebases the working branch onto repository HEAD, consolidates task
commits, and inspects the resulting diff and commit. The tracked item records state, evidence,
blockers, and next action.

## Ad hoc work and session handoff

An ad hoc request becomes a local tracked item and proceeds on the current branch through
shmitty-version-control. Each session works its selected item. An explicit user request can extend
the session to identified additional items; discovered work becomes tracked work for later sessions.

[shmitty-relay](shmitty-relay.md) writes `relay.md` in the session unit's task directory and
replaces the prior relay. It identifies the session unit, state, artifacts, and the next tracked
item when work remains. Durable results remain active until their knowledge disposition is recorded.

## Dependencies and validation

Project management uses Git, symbolic-link support, the configured tracker, shmitty-knowledge,
shmitty-relay, and shmitty-version-control. Software planning also uses `based-software-dev` to map
behavior tests and artifact validations. [Dependencies](dependencies.md) describes package tooling;
[Dependencies](../../../docs/dependencies.md) describes shared repository tooling.

Operational checks verify the registered target, task directory, Git root, current branch, and
mapped acceptance checks. These checks establish the workspace and project selected for the work;
the tracker and skill integrations supply their own state and result validation.
