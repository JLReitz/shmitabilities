# Shmitabilities

This repository packages Shmitty's capabilities as skills and harness plugin packages.

## Contract ownership

Each capability contract has one normative owner.

- Put agent execution requirements in the owning `SKILL.md` or the focused reference that it directly selects.
- Put exported software API contracts on the owning source declaration using the language-native API documentation format.
- State each contract once, at the narrowest artifact that owns it.
- Include preconditions, required order, valid inputs, ownership and lifetime, outputs, state changes, result meanings, errors, and exception behavior.
- Do not introduce contractual requirements in standing documents, READMEs, examples, or tests. These artifacts MAY explain or validate a contract defined by its owning instruction or source declaration.
- Update the owning instruction or source declaration with every change to contractual behavior.

## Agent evaluation

Behavioral evaluations of skills, prompts, agent instructions, or agent compliance MUST NOT be created or run in this repository. Do not add simulated agent tasks, benchmark prompts, or forward-testing harnesses.

## Documentation

Write human-facing documentation as the complete design of its subject. A reader MUST be able to understand the system boundaries, behavior, dependencies, extension points, and operating procedure without reading skill instructions or source code first. Skill instructions and source declarations remain authoritative for execution and software API contracts.

### Contract boundary

Standing documentation describes capabilities at the component and interaction level.

- Show exact declarations, configuration shapes, commands, and state identifiers when they identify an entry point or a value used by the explanation.
- Explain capability responsibilities, dependency boundaries, value flow, ordered interactions, state models, result mappings, client mechanisms, configuration compatibility, and validation.
- Include an internal operation when its role explains externally observable behavior.
- Describe the effect of a contractual requirement when needed to explain an interaction. Keep the normative requirement only in its owning instruction or source declaration.
- Omit private fields, line-by-line control flow, and implementation steps that do not explain behavior at a capability boundary.

### Organization

Organize standing documentation by package. The root package uses `docs/`; each package under `packages/` MUST contain its technical documentation in its own `docs/` directory. Place cross-package architecture and repository-wide procedures in the root package documentation.

Each package documentation directory MUST contain `index.md`. Maintain the root `docs/index.md` as the repository entry point with links to package documentation indexes. Group related subjects within each package. For Shmitty System, use one document per feature and explain how skills, tools and shared artifacts provide it. Other packages use one document per skill for skill design and responsibilities.

Each human-facing standing document MUST contain a table of contents linked to its sections. `AGENTS.md` MUST NOT contain a table of contents. Each directory index MUST also link its documents and child documentation directories. Update tables of contents and incoming links in the same change as document headings, contents, or locations.

`AGENTS.md` MAY link to `docs/`; standing documents MUST NOT link to `AGENTS.md`.

### READMEs

Each package README MUST introduce its parent package and provide build, verification, and installation instructions derived from the current package manifests and tooling. Link to the package `docs/` entry point for technical design, configuration, and operating details. Maintain a table of contents in each README.

### Dependencies

Maintain repository-wide dependency discovery and shared installation procedures in `docs/dependencies.md`. Put package-specific dependency installation and verification in that package's `docs/dependencies.md`.

A component or workflow document MUST name the dependencies that affect its behavior and link to the exact dependency section for installation and verification.

Derive dependency names and versions from current manifests, requirement files, lockfiles, packaged artifacts, and runtime checks. Do not copy values from stale documents.

### Design coverage

Document each applicable part of the subject:

- Define its entry points, outputs, filesystem artifacts, and literal terminology.
- Describe each component's responsibility and the boundary between components.
- Explain shared execution and control mechanisms before the features that use them.
- Describe operation sequences through the values, calls, commands, and results that cross capability boundaries.
- Explain accepted responses, deadlines, persistent failures, recovery conditions, and observable guarantees at the capability level.
- State configuration, compatibility, dependencies, manual setup, and validation.
- Describe persistent state, ownership, and lifecycle when they affect capability behavior.
- Describe extension and customization boundaries. Put execution and software API requirements in their owning artifacts.
- State deviations and known limits where they affect use or integration.

Do not add empty sections for concerns that do not apply. Do not duplicate detailed execution procedures that belong in a skill or focused supporting document.

### Integration boundaries

Separate reusable component behavior from environment-selected integrations.

For each external integration, document:

- which component invokes it;
- which configuration or policy selects its implementation;
- the inputs, outputs, identifiers, relationships, and state it must supply;
- which component owns configuration, persistence, lifecycle, and validation.

Reusable skills and documents MUST depend on the integration contract rather than a selected implementation unless that implementation is an intrinsic dependency. Put environment-specific selections in the governing agent or workspace instructions.

### Formatted output

Display each formatted CLI and hook output template in the owning package's standing documentation. Show each variant in a preformatted block with placeholders for variable data, its trigger and destination. Describe intentional silence. Assert exact hook output, including whitespace and line breaks, at the client boundary. Keep the templates and tests synchronized with the owning contracts.

### Change consistency

Update standing documentation in the same change as the behavior it describes. Inspect related skills, references, manifests, and existing documents before writing.

When a component, file, term, dependency, or integration changes, update its description, diagrams, incoming links, documentation index entry, and validation instructions together. Preserve unrelated documents and user revisions.
