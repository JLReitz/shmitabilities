# Context for projects

Use the [tracked item](context-for-task.md) to identify the requested change. The plan and
acceptance checks describe the expected result. Git records the files that produced it.
Inspect `git status --short --branch` in the selected checkout before comparing the diff
with those checks.

## Contents

- [Inputs and dependencies](#inputs-and-dependencies)
- [Worktree context](#worktree-context)
- [Planned work](#planned-work)
- [Ad hoc work and session handoff](#ad-hoc-work-and-session-handoff)
- [Progress commits](#progress-commits)
- [Planned-work completion](#planned-work-completion)
- [Change review](#change-review)
- [Dependencies and validation](#dependencies-and-validation)

## Inputs and dependencies

`shmitty-version-control` uses Git and a registered Shmitty workspace. The current branch, authorized work, and
acceptance criteria come from the invoking workflow. The invoking project supplies its Git
installation and workspace registration.

`shmitty-project-manager` resolves the workspace and selects a work
path. For planned work, it creates the task branch and worktree. Ad hoc work uses the branch that
was current when the request began. Tracker selection and tracker state remain with the invoking
workflow.

## Worktree context

Tracked `.agents` material comes from the current project worktree. Shared task documents come from
`{workspace-root}/.agents/tasks/`, and shared knowledge comes from
`{workspace-root}/.agents/knowledge`. These paths keep task state shared while each Git worktree
provides the project files for its selected branch.

`shmitty-version-control` performs the authorized work in that worktree and creates follow-on commits on its current
working branch.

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

`shmitty-version-control` performs the confirmed work and records
progress commits. A change to a confirmed goal, behavior, interface, or constraint updates the plan,
standing documents, tests, and validations together and returns to user confirmation.

## Ad hoc work and session handoff

An ad hoc request becomes a local tracked item and proceeds on the current branch through
shmitty-version-control. Each session works its selected item. An explicit user request can extend
the session to identified additional items; discovered work becomes tracked work for later sessions.

[Session transition](context-for-task.md#session-transition) explains how the next session finds the
work and its evidence.

## Progress commits

A commit has a concise title, an Overview paragraph describing the required behavior or gap, and
Solution bullets explaining the resulting behavior and the mechanisms needed to understand it.

```text
Task title

**Overview:**
Required behavior or gap.

**Solution:**
- Resulting behavior and its relevant mechanism.
```

The diff supplies implementation detail. The message supplies the reason and the observable result.

## Planned-work completion

Project management coordinates rebase and consolidation after the planned task meets its acceptance
criteria. The version-control skill supplies the commit format used for the consolidated commit.

The selected branch crosses the boundary from project management to version-control work:

```text
┌─────────────────────────┐ branch + worktree + authorized plan ┌─────────────────────────┐
│ shmitty-project-manager ├────────────────────────────────────►│ shmitty-version-control │
└─────────────────────────┘                                     └────────────┬────────────┘
             ▲                                                               │
             ├────────────── completed work + progress commits ──────────────┘
             │ completion review
             ▼
   ┌──────────────────────┐
   │ Rebase + consolidate │
   └──────────────────────┘
```

A failed validation remains task evidence. The invoking workflow records blockers and the next
action before a [session handoff](context-for-task.md).

## Change review

Progress review checks the current branch and working-tree diff. The task's mapped tests and
commands validate the changed behavior. Planned-work completion compares the consolidated diff and
commit with the confirmed acceptance criteria.

## Dependencies and validation

Project management uses Git, symbolic-link support, the configured tracker, shmitty-knowledge,
shmitty-relay, and shmitty-version-control. Software planning also uses `based-software-dev` to map
behavior tests and artifact validations. [Hook development](dependencies.md#hook-development) describes package tooling;
[Dependencies](../../../docs/dependencies.md#check-your-installation) describes shared repository tooling.

Operational checks verify the registered target, task directory, Git root, current branch, and
mapped acceptance checks. These checks establish the workspace and project selected for the work;
the tracker and skill integrations supply their own state and result validation.
