---
name: shmitty-knowledge
description: Retrieve, develop, verify, and maintain knowledge when answering questions, incorporating evidence, or identifying unanswered questions.
compatibility: Requires the packaged knowledge-cli on PATH or the shmitty-knowledge MCP server. The package runs on CPython 3.12 for Linux x86-64 with Java 8+ and bundles Python dependencies and HermiT.
allowed-tools: Bash(knowledge-cli:*), mcp__plugin_shmitty-system_shmitty-knowledge__*
---

# Knowledge

## Vocabulary

- **Knowledge root** — Directory containing one knowledge tree and its policy.
- **Document ID** — Root-relative document path without the final `.md`.
- **Subject** — Thing being described.
- **Class** — Category of things.
- **Individual** — One particular thing.
- **Concept** — Supported explanation, interpretation, or synthesis.
- **Subject Concept** — Authoritative Concept for one named individual.
- **Reference** — Source-faithful account of one persistent resource or a user Declaration.
- **Topic** — Subject organized as a directory of related knowledge.
- **Topic Concept** — The Concept in a topic's `index.md`.
- **Relationship** — Directed assertion connecting subjects.
- **Requirement** — Expected relationship declared by an object property. The predicate names the relationship. An outbound question applies to its domain and an inbound question to its range.
- **Open requirement** — Applicable property with at least one unanswered direction.
- **Confidence** — Measure of evidentiary support for a Concept.
- **Connection** — Fraction of distinct properties fully answered against the larger of the applicable count and the development target.
- **Consistency** — Predicted probability of no meaningful revision during the policy horizon.
- **Investment** — Combined evaluation of a Concept under the root policy.

## Select the operation

1. Identify the intended outcome. If unclear, inspect the relevant knowledge and clarify any remaining ambiguity.
2. Select [MCP](references/knowledge-mcp.md) or the [CLI](references/knowledge-cli.md). Resolve the root and read its policy when present. Keep the same root throughout the operation.
3. Load the procedure for the selected outcome.

| Outcome | Procedure |
|---|---|
| Answer a question or inform a decision | [Use knowledge](references/use-knowledge.md) |
| Incorporate evidence, explain a subject or record a question | [Develop knowledge](references/develop-knowledge.md) |
| Diagnose, repair or reorganize existing knowledge | [Maintain knowledge](references/maintain-knowledge.md) |
| Decide what to retain from work | [Record work knowledge](references/record-work-knowledge.md) |
| Establish a tree | [Set up knowledge](references/set-up-knowledge.md) |

## Preserve meaning

1. Before drawing conclusions or editing, find existing subjects, documents and requirements. Read the relevant explanations and supporting evidence. Reuse matching subjects and resources.
2. Distinguish source statements, derived conclusions and unanswered questions. Preserve the scope and authority of each claim.
3. On a missing, stale or incompatible index, follow [publication recovery](references/verify-changes.md#publication). After any source change, [verify the change](references/verify-changes.md) before reporting success.
