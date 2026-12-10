---
name: shmitty-project-manager
description: Locate and set up agent workspaces and their Git projects, organize shared task documents, and route planned or ad hoc project work.
compatibility: Requires Git, symbolic-link support, based-software-dev for software work, shmitty-knowledge, shmitty-relay, shmitty-version-control, and a configured local task-tracker.
allowed-tools: Bash(git:*), Bash(ln:*)
---

# Project management

## Vocabulary

- **Workspace root**: A directory other than `${HOME}` that contains `.agents/` and all projects in one agent workspace. `${HOME}/.agents/workspaces/<workspace-name>` is a symbolic link to it.
- **Project root**: The root of a Git repository at or below a workspace root. A project may start at the workspace root, and a workspace may contain multiple projects.
- **Local task tracker**: The tracker selected by workspace or project instructions to define and coordinate work performed in the workspace.
- **External task tracker**: Another system that supplies external items, identifiers, relationships, and state. Link or mirror its items through the local task tracker according to the local tracking instructions.
- **External ticket ID**: The identifier that an external task tracker assigns to an item linked to a local tracked item.
- **Plan**: Task documentation that states the intended outcomes, work, acceptance criteria, mapped tests, and validation commands.
- **Standing document**: A version-controlled project document outside production implementation that describes goals, behavior, interfaces, constraints, or operating procedures.
- **Production implementation**: Source, configuration, generated artifacts, and other files that make the planned behavior work.
- **Session unit**: The one local tracked item selected for work in the current session.

## Locate or set up workspaces and projects

Create or select the workspace before setting up a project. Read [workspace setup](references/workspace-setup.md) to create or register a workspace. Read [project setup](references/project-setup.md) to create or register a Git project inside that workspace. Read [project search](references/project-search.md) to locate either root.

Treat the Git repository as the complete project boundary.

## Select the work path

Use the local task tracker only when workspace or project instructions clearly select it and state how to track local work. Ask the user to provide local task-tracking instructions when they are not clear. Do not select a tracker from an external item alone.

When the request is defined in the local task tracker, follow [planned work](references/planned-work.md). Record an ad hoc request as one local tracked item, then complete it on the current working branch with `shmitty-version-control`.

## Bound the session

Select one session unit before changing project files. Work only that item during the session. Record discovered work as separate local tracked items for later sessions.

Extend the session to additional items only when the user explicitly requests the extension. Limit the extension to the items that request identifies.

End the session with `shmitty-relay`. Write the handoff as `relay.md` in the session unit's task directory and replace the prior `relay.md`. The handoff MUST identify the session unit, its state, its artifacts, and the next tracked item when work remains.

## Place workspace task documents

Store long-lived or frequently revised documents for every project under the single `{workspace-root}/.agents/tasks/` directory. Keep the task root free of Markdown files.

Give each local tracked item a task directory. Nest each child task directory directly under its parent task directory so the directory tree matches the complete local tracker parent hierarchy. Name a task directory with the kebab-case form of its title: lowercase, each run of characters other than `a-z` and `0-9` replaced by one hyphen, no hyphen at either end. Prefix the lowercase external ticket ID and a hyphen when the local item mirrors an external item. Do not use local tracker IDs.

Give each task directory an `index.md` that summarizes the tracked outcome and links its documents and direct child task directories. Name documents for their content, such as `idea.md`, `design.md`, or `relay.md`, and write their content for human readers.

Move the affected task directory and fix incoming links when a tracked item's title or parent changes.

Link a document from the description of any tracked item that needs it. Keep that description focused on the tracked outcome and document links.

Treat a document as infrastructure material when skills produce, maintain, and read it as long-standing task context, such as `idea.md`. Infrastructure material may contain local and external task IDs and links to relevant items, sources, and documents inside or outside `.agents/tasks/`. Use descriptive titles in prose; use IDs when they identify an exact task or relationship.

## Place workspace knowledge

Use the `shmitty-knowledge` skill to access and maintain one shared tree at `{workspace-root}/.agents/knowledge` for every project in the workspace.

- Generalize reusable methods, constraints, and decisions into concepts that any project can use.
- Group knowledge whose meaning depends on one project's goals, design, domain, or decisions in a topic named for that project.
- Link project-specific concepts to reusable concepts and shared references within the tree.

Apply the Record work knowledge operation when fresh information becomes clear during planning or development, or immediately after either phase. Record each structured disposition and its evidence in the local tracked item at the same time. Include dispositions from ad hoc work in its final handoff.

Keep the work active while a durable result has no disposition. For `blocked: no persistent supporting source`, state the source gap and the next action.
