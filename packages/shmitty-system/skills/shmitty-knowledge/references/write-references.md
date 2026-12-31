# Write a Reference

For user direction or belief, follow [Declarations](#declarations). For an external source, use the following procedure.

1. Follow search results to the persistent source. For a code contract use online source at a release tag or commit. Locate the ordinary source by normalized resource before adding a document.
2. Create or revise that account first. For installed packages follow [Tools](tools.md). For reproducible evidence follow [sanctioned executions](sanctioned-executions.md). Match each derived resource to its ordinary source.
3. Check the body against the resource when available. Preserve the last verified content and timestamp if access fails. Report the limitation. Refresh the timestamp when the source changes.
4. Apply the [document format](document-format.md). Represent another resource separately. Link through a permitted internal path or explain the relationship in a Concept.

## Declarations

1. Accept direct user wording or wording the user explicitly confirmed. Locate any existing statement and its citing Concepts before editing. A Declaration establishes what the user said or believes. Support claims about the world separately.
2. Store one statement directly in `user/declarations/<name>.md`. Use ordinary Topic Concepts and ontology modules for both ancestor directories. Apply the [document format](document-format.md) with `type: Reference`, `reference_type: Declaration`, a permanent tree-unique string `id`, nonempty `attribution` naming the speaker, and `timestamp` of the statement or confirmation. Omit `resource` and `resource_type`. Preserve the wording in the body. Keep interpretation and citations to external evidence in a Concept.
3. For a correction or partial withdrawal, edit the original in place, preserve its ID and update the timestamp. For a full withdrawal or retraction remove it. Repair the contents list and every dependent citation and claim in the same change.
4. For a distinct superseding directive, retain the earlier Declaration. Cite both in the affected Concept and explain which directive applies in each scope and which use is historical. Never infer priority from timestamp alone.
5. Compare the rendered statement with the user input and verify affected Concepts. Confidence measures support for attribution and cannot establish current applicability.

## External References

An external Reference documents one external source without analysis. Its body states only information present in that source. Create a concept for comparisons, deductions, recommendations, or synthesis.

Write every non-index Reference, including Command and Computation, for a reader without web access. Include the source-defined contracts, field meanings, constraints, procedures, and complete formatted templates needed to apply its subject. Put abstracts only in `index.md` bodies. Use online source code at a release tag or commit as the resource for code-defined contracts. When resource access is available, verify the reference against its `resource`, correct or refine its body, and update its timestamp when the source changes. When access is unavailable, preserve the last verified content and do not claim a new verification.

Capture only persistent sources as references. Command output, operational logs, receipts, search results, generated previews, temporary files, and other ephemeral artifacts are evidence rather than knowledge material. Follow a search result to its persistent source and reference that source.

Keep repository-specific implementation findings in the source repository and session memory. A published source file may support a Reference when its online version is the declared `resource`.

Reference frontmatter also requires:

| Field | Meaning |
|---|---|
| `resource` | Persistent absolute canonical HTTP or HTTPS URL of the documented source. |
| `resource_type` | Source kind, such as `Webpage`, `Repository`, `Database`, `Image`, or `Video`. |
| `timestamp` | Time when the external source last changed. |

Set `timestamp` to the source's last-modified time. When that time is unavailable, use the time the source was observed. Keep timestamp provenance and fallback notes out of the source-faithful reference body.

One tree contains at most one ordinary source reference for a given normalized `resource` URL. Every Tool and sanctioned execution `resource` MUST match the normalized `resource` of an ordinary source Reference. Tools and sanctioned executions MAY share that URL. Normalize scheme and host casing, remove fragments, and preserve query parameters that select distinct content. A resource collision between ordinary source references means the existing reference is the update target. Keep source-faithful detail in that reference and move analysis to a concept.

Every parent-directory name between a Reference and the knowledge root is a required topical tag. At least one additional term tag is required. Topical tags identify progressively narrower groups as the tree deepens; they do not represent source coverage.

```yaml
---
type: Reference
title: Widget API guide
description: Describes authentication and request limits for the Widget API.
tags: [widget, api]
resource: https://docs.example.com/widget-api
resource_type: Webpage
timestamp: 2026-09-18T20:15:00Z
---
```
