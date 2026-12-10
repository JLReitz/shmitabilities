# shmitty-version-control

`shmitty-version-control` performs project work and records progress commits on the current Git
branch. The invoking workflow selects the worktree and branch before this skill starts.

## Contents

- [Inputs and dependencies](#inputs-and-dependencies)
- [Worktree context](#worktree-context)
- [Progress commits](#progress-commits)
- [Planned-work completion](#planned-work-completion)
- [Validation](#validation)

## Inputs and dependencies

The skill uses Git and a registered Shmitty workspace. The current branch, authorized work, and
acceptance criteria come from the invoking workflow. The invoking project supplies its Git
installation and workspace registration.

[shmitty-project-manager](shmitty-project-manager.md) resolves the workspace and selects a work
path. For planned work, it creates the task branch and worktree. Ad hoc work uses the branch that
was current when the request began. Tracker selection and tracker state remain with the invoking
workflow.

## Worktree context

Tracked `.agents` material comes from the current project worktree. Shared task documents come from
`{workspace-root}/.agents/tasks/`, and shared knowledge comes from
`{workspace-root}/.agents/knowledge`. These paths keep task state shared while each Git worktree
provides the project files for its selected branch.

The skill performs the authorized work in that worktree and creates follow-on commits on its current
working branch.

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
action before a [shmitty-relay](shmitty-relay.md) handoff.

## Validation

Progress review checks the current branch and working-tree diff. The task's mapped tests and
commands validate the changed behavior. Planned-work completion compares the consolidated diff and
commit with the confirmed acceptance criteria.
