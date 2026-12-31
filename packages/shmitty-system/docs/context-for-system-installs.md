# Context for system installs

Start with the [active host profile](context-for-host.md) and the project's requirements.
Use `shmitty-system-manager` to identify the executable that runs and the manager that owns it.
`shmitty-knowledge` supplies the documented commands and records the verified result through
[Knowledge storage and validation](knowledge-tree.md).

## Contents

- [Package decisions](#package-decisions)
- [Package lifecycle](#package-lifecycle)
- [Source builds](#source-builds)
- [Verification and recovery](#verification-and-recovery)
- [Dependencies](#dependencies)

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

[Context for the host](context-for-host.md#dependencies) describes inspection tools and
knowledge runtime setup. The selected profile identifies the package manager and its procedures.
