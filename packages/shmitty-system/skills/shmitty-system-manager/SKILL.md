---
name: shmitty-system-manager
description: Set up system knowledge, resolve live host context, and manage packages and source builds.
compatibility: Requires shmitty-knowledge and access to local system inspection interfaces. Package retrieval may require network access.
---

# System management

## Resolve system context

1. Use the `shmitty-knowledge` skill to open the selected knowledge tree. Search for type `Concept` with tags `system` and `host-context`. Read the entry Concept and follow its directions for the active system and execution layer.
2. Use [Set up system knowledge](references/setup.md) when the entry Concept or an applicable profile is missing, when the system changes, or when the user requests setup or policy review.
3. Use applicable sanctioned inspections for current platform, account, paths, and regional settings. Keep their receipts for the current task. Use symbolic user paths and project-relative paths in durable records.

## Classify decisions

- Record environment requirements and defaults under the applicable profile in `system/`. Include package routes, checkout conventions, approval rules, and choices the user explicitly establishes as policy for that environment.
- Record a standing preference under `user/` after the user confirms it as their own. Link its scope when it applies to specific systems, projects, or tasks. Treat installed tools, inherited policy, and one-time instructions as evidence of their own scope.

## Manage packages

1. Read the package rules in the matched system profile. For project work, inspect the project's declarations and lockfile. Apply system requirements and project constraints. Choose among permitted routes using a confirmed preference in `user/` when one applies. Otherwise use the matched system's documented default. Use [Set up system knowledge](references/setup.md) when a conflict or missing rule prevents a decision.
2. Verify the selected executable, manager, installation scope, and exact package or artifact. Use sanctioned executions from `tools/` for repeatable inspections and lifecycle operations. Use [Run from source](references/run-from-source.md) for a local build.
3. Obtain authorization for global installation or system-wide changes unless existing authorization covers the operation. Apply the selected system's approval rules.
4. Attest the result and follow [Maintain package knowledge](references/package-knowledge.md).
