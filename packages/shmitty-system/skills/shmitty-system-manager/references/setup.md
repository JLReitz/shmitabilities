# Set up system knowledge

After each review, wait for feedback or confirmation before continuing. Recheck affected findings and present any corrections when feedback changes the scope or conclusions. Keep the stage open while a decision needed for the next stage is unresolved. Follow **Record findings** as answers arrive.

## 1. Open the knowledge tree

Establish the knowledge root with the `shmitty-knowledge` skill. Read the host-context Concept if present. Identify the system from read-only local interfaces, then select the applicable directions. If the knowledge tooling needs a dependency first, inspect what's needed for that bootstrap, use an authorized route from the user or the tooling's installation instructions, and return to setup when the tree is accessible.

## 2. Discover the host context

Identify the active OS, release, architecture, shell, and execution layer. Distinguish a native host, guest, container, or remote session from any integration host it can reach. Discover the account and relevant filesystem scopes. Inspect regional settings when they affect work. Use matching sanctioned executions where available. Keep raw values, temporary mounts, and receipts in the current session.

## 3. Review the host context with the user

Present the active system, execution layer, account and filesystem scope, and any uncertainty about which profile applies. Ask which environments and scopes to include. Confirm the scope before starting the inventory.

## 4. Inventory package managers and installations

Inventory package managers, toolchain managers, project environments, and source builds relevant to the user's work. Start with current command resolution, the platform's package database, and project declarations. Cover system, account, and project scopes in each relevant execution layer. For each detected manager, check its executable, any service or environment it needs, and which packages it owns. Check versions separately from installation and ownership. Distinguish missing, inaccessible, and unverified results.

## 5. Review the inventory with the user

Present the detected managers, toolchains, environments, and source builds by scope. Highlight inaccessible or unverified results. Ask which tools and managers to prioritize, which findings need follow-up, and which installation, update, removal, or environment changes require approval. Use the response to scope the conflict investigation.

## 6. Investigate conflicts and unexpected findings

Investigate conflicting versions and unexpected findings. Check aliases, shims, path order, links, the active runtime or environment, and each candidate's version and installation owner. Check whether a project pin or a different execution layer explains the difference. Include unmanaged binaries, unconfirmed source builds, and unexpected service dependencies in the findings.

## 7. Review conflicts and unexpected findings with the user

Present the competing versions or providers, the evidence for what selects them, and any unresolved findings. Ask how to choose among them and what exceptions apply. Confirm whether each recurring choice is a personal preference or an environment rule. Record project-specific constraints in their applicable scope.

## 8. Verify setup

Verify the host-context entry routes to the right system and that package discovery, system rules, and any confirmed preferences are discoverable. Report unresolved decisions that affect the work.

## Record findings

Record each durable answer as it arrives. Maintain `system/host-context.md` as a Concept tagged `system` and `host-context`. Give it the live checks and selection conditions that route to system-specific directions. Store the matched profile, repeatable inspections, and package manager ownership under `system/`. Use `system/package-discovery.md` to route to inventory and ownership checks. Keep package and execution references in `tools/`. Apply **Classify decisions** to each answer. If it contains both a system rule and a confirmed preference, write each as its own Concept.

Give each claim its own Concept and stable identity. Attribute confirmed choices in the Concept body to the user or existing policy, with scope and confirmation date when known. Link tool documentation or sanctioned inspections to the claims they support. Record repeatable checks and useful dispositions. Keep receipts, raw inventory, and secrets in their original scope. Update the existing Concept when a new answer revises it. Track unanswered questions through the knowledge workflow.

Validate the affected knowledge as answers are recorded.
