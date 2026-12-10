# shmitty-system-manager

`shmitty-system-manager` resolves the active host and its package rules, then manages packages and
source builds within the selected scope. System knowledge supplies discovery procedures and policy;
live inspections establish the current environment and installation state.

## Contents

- [Entry points and inputs](#entry-points-and-inputs)
- [Knowledge boundaries](#knowledge-boundaries)
- [Host discovery and review](#host-discovery-and-review)
- [Package decisions](#package-decisions)
- [Package lifecycle](#package-lifecycle)
- [Source builds](#source-builds)
- [Verification and recovery](#verification-and-recovery)
- [Dependencies](#dependencies)

## Entry points and inputs

Direct requests can establish system knowledge, inspect the current host, or change an installation.
Project work supplies package declarations, lockfiles, build documentation, and the requested
installation scope. The selected knowledge tree supplies environment rules, confirmed preferences,
and sanctioned inspection and lifecycle procedures through
[shmitty-knowledge](shmitty-knowledge.md).

The initial lookup searches Concepts tagged `system` and `host-context`. Its entry Concept routes
through live checks and selection conditions to the applicable system profile. Missing routing, a
missing profile, a changed system, or an explicit policy-review request starts system setup.

A **system profile** describes one environment's requirements and defaults. An **execution layer**
is the native host, guest, container, or remote session in which a command runs. Reachable
integration hosts can have separate profiles and package scopes.

## Knowledge boundaries

| Location | Content | Role in a decision |
|---|---|---|
| `system/host-context.md` | Live checks and profile-selection conditions | Selects the applicable system |
| `system/package-discovery.md` | Inventory and ownership checks | Finds managers and installed packages |
| Applicable profile under `system/` | Environment requirements, package routes, checkout conventions, approval rules, defaults | Constrains package actions |
| `user/` | Confirmed personal preferences with their scope | Selects among permitted routes |
| `tools/` | Package, manager, toolchain, and execution References | Describes inspection and lifecycle operations |
| `sources/` | Persistent external source References | Supports source-defined knowledge |
| Project declarations and lockfiles | Project dependencies and version constraints | Constrains the project's installation |
| Current task history | Receipts, raw inventory, resolved versions, temporary paths | Records observed state |

Durable records use symbolic user paths and project-relative paths. A system rule and a personal
preference have separate Concepts when one answer establishes each. Confirmed choices identify their
source, scope, and confirmation date when available. Fresh inspections establish executable
selection and installed versions for the current action.

## Host discovery and review

Setup first opens the selected knowledge tree and reads existing host-context guidance. Read-only
inspection identifies the operating system, release, architecture, shell, execution layer, account,
and relevant filesystem scope. Regional settings enter the investigation when they affect the work.

Setup then alternates discovery with user review:

| Discovery | Review | Result needed for the next stage |
|---|---|---|
| Platform, execution layer, account, filesystem scope | Which environments and scopes apply | Confirmed inventory scope |
| Package managers, toolchains, project environments, source builds | Priorities, follow-up findings, approval rules | Scope of the conflict investigation |
| Competing versions, providers, and unexpected dependencies | Selection rules, exceptions, personal preferences, environment rules | Decisions that allow package work |

Each review waits for feedback or confirmation. Changed feedback causes affected findings to be
checked again. A decision needed by the next stage keeps the current stage open.

The setup sequence records durable answers during discovery and returns unresolved decisions to the
applicable review:

```text
Host inspection ── observed platform and scope ──► Host review
Host review ── confirmed scope ──► Package inventory
Package inventory ── managers and owners ──► Inventory review
Inventory review ── priorities and approval rules ──► Conflict investigation
Conflict investigation ── selection evidence ──► Conflict review
Conflict review ── confirmed rules ──► Setup verification
Any review ── unresolved decision ──► Same review
Any review ── durable answer ──► Knowledge update and validation
```

Inventory checks command resolution, platform package databases, project declarations, and relevant
system, account, and project environments. Installed state, accessible state, version, and ownership
are distinct findings. Conflict investigation checks aliases, shims, path order, links, active
runtimes, project pins, execution layers, unmanaged binaries, and service dependencies.

Setup verification checks that the host-context entry selects the right profile and that inventory
procedures, system rules, and confirmed preferences can be found from the knowledge tree.

## Package decisions

Package work starts from the matched system profile and the project's declarations and lockfile.
System requirements and project constraints define permitted routes. A confirmed personal preference
selects among those routes when it applies; otherwise the system profile supplies the default. A
conflict or missing rule that prevents a decision returns to setup and user review.

Before a change, inspection identifies the selected executable, package manager, installation scope,
and exact package or artifact. Existing authorization and the system profile's approval rules govern
global installations and system-wide changes. A scope change can require a new authorization when
the existing instruction does not cover it.

## Package lifecycle

Sanctioned executions describe repeatable existence, version, installation, maintenance, and removal
operations. The selected operation runs in the verified environment and produces attested evidence.
The result then updates the package catalog through `shmitty-knowledge`.

Package tags identify catalog state and responsibility: `installed`, `manager`, `toolchain`,
`virtual-system`, the managing tool, `system` for host-image packages, and `local-build` for
installed source builds. Catalog entries describe the installation method and link lifecycle
commands. An attested version command supplies the current version when needed.

After an attested removal, the package Reference, source References, and lifecycle commands remain
available. The catalog removes `installed` and obsolete state tags. `Host state` marks a path or
setting `Not present` only after an inspection attests its absence.

## Source builds

Source work selects the repository's default branch or the requested revision. The system's package
route supplies the checkout location and repository client. An existing checkout is preserved and
its remote and revision are checked before reuse.

The build reads project instructions, build documentation, declarations, and lockfiles before it
installs dependencies with the supported toolchain. Build artifacts remain in the checkout, and the
requested installation scope selects their destination. The source launcher or built artifact then
establishes the result through the project's supported check.

An update resolves the selected revision, restores locked dependencies when needed, rebuilds, and
repeats that check. The tools catalog records the installation method, source path, lifecycle
commands, and attested outcome.

## Verification and recovery

Verification checks both the result of the requested package operation and the knowledge that
records its lifecycle. Knowledge changes pass complete-tree validation; current command receipts
remain in task history.

An inaccessible manager or environment remains an unverified finding until inspection succeeds. A
version conflict returns to executable resolution and installation ownership before a provider is
selected. An unresolved system match or package decision returns to the applicable setup review. A
bootstrap dependency needed to open the knowledge tree uses an authorized route from the user or the
tooling's installation instructions, then setup resumes with the accessible tree.

## Dependencies

System management uses `shmitty-knowledge`, local inspection interfaces, and the package programs
selected by the active profile. Package retrieval can require network access. [Shmitty Python CLI
tooling](dependencies.md#shmitty-python-cli-tooling) and [Knowledge ontology
tooling](dependencies.md#knowledge-ontology-tooling) describe installation and verification for the
knowledge tooling. Package-specific dependencies come from the inspected project's current
declarations and build documentation.
