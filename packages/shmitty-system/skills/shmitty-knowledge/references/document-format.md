# Write knowledge documents

Use UTF-8 Markdown. Preserve unknown fields during edits.

## Knowledge documents

Every knowledge document starts with parseable YAML frontmatter with unique mapping keys and contains a non-empty `type`. Use only `Reference` and `Concept` as the top-level document classes. Use `reference_type` or `concept_type` when a document needs a more specific kind.

```yaml
---
type: Concept
concept_type: Metric
title: Completed customer orders
description: Defines a completed customer order across sales channels.
tags: [commerce, sales, orders]
history:
  created: 2026-09-19T12:00:00-07:00
  updates: []
---
```

All timestamp values use ISO 8601 datetimes with an explicit UTC offset.

### Common fields

| Field | Requirement | Meaning |
|---|---|---|
| `type` | Required | `Reference` or `Concept`. |
| `title` | Required | Human-readable display name. |
| `description` | Required | One sentence that identifies the document's knowledge. |
| `tags` | Required | Unique, case-sensitive strings containing every parent-directory name as a topical tag and at least one other term tag. |

Producers can add fields. Consumers preserve unknown fields when they rewrite a document and accept unknown values in extension fields such as `reference_type` and `concept_type`.

Use structural Markdown such as headings, lists, tables, and fenced code blocks. No body heading is required. `# Schema`, `# Examples`, and `# Computation` have their plain meanings.

## Links and paths

A Concept can link within its topic, down to another topic or across branches. Reject authored links to every Concept in a strict ancestor topic, including typed indexes. Compare the resolved containing directories. A Reference link stays within its `sources/`, `tools/` or `user/declarations/` hierarchy except in an index abstract. Use tree-absolute or relative Markdown file paths.

```markdown
See the [API reference](/sources/example.com/api.md).
```

A link states a directed relationship. The surrounding prose names the relationship. Consumers accept unknown relationship types.

Extract only links to internal files ending in `.md`. Validate destinations before discarding unsupported links. Reject URLs, URI and email autolinks, remote images, fragments, missing files, directory shorthand, non-Markdown links, logs and navigation indexes. Place local images in the topic directory and exclude image embeds from document relationships. Link external claims to a local Reference with the URL in its resource metadata. Ignore fenced code.

Use inline, full, collapsed or shortcut Markdown references. Declare each internal destination once per document. Repeat a reference label to reuse it. Keep definitions in the section that uses them. An index abstract can link to consumable documents outside its subtree subject to the ancestor rule. Only structural links to immediate consumable children belong in the contents.

## Indexes

Each topic, Tool, and Source directory has an `index.md`. Its frontmatter identifies the Concept or Reference. Put its abstract above a horizontal separator (`---`) and its table of contents below. Put a blank line before and after the separator. The table of contents MUST link exactly the immediate consumable child documents and child directories, excluding support files. Name the child’s `index.md` explicitly. Use a relative path and short description for each link. Validation checks the abstract and table of contents separately. When `read` appends a topic Concept as ancestor context, it shows only its abstract; an explicitly requested topic Concept includes the table of contents.

```markdown
---
type: Concept
concept_type: Topic
topic_tag: apis
title: APIs
description: Groups API concepts.
tags: [apis, software]
history:
  created: 2026-09-19T12:00:00Z
  updates: []
---
API concepts describe service interfaces.

---

# Contents

- [Widget API](widget-api.md) - Authentication and request limits.
```

The root `index.md` contains tree policies and navigation. The `sources/index.md` lists source domains. The `tools/index.md` lists tools. These navigation indexes do not represent a topic Concept, Tool, or Source.

CLI commands target a topic directory, reference domain, or Tool by its `index.md` or parent directory. `read` appends the table of contents for an explicitly targeted index and omits it for ancestor indexes.

`read` accepts an explicitly targeted `index.md` when its frontmatter or abstract is missing. Other commands require a conforming knowledge document.

## Logs

Record changes within a directory scope to `log.md`. Use date groups in descending order and ISO 8601 dates.

```markdown
# Update Log

## 2026-09-19

- **Created** - [Widget API reference](/sources/example.com/widget-api.md)
- **Removed** - ...
- **Modified** - ...
  - List of modifications
```
