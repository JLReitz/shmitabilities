# Set up knowledge

1. Confirm the packaged interface. Run `knowledge-cli --help` for the CLI or check for `knowledge_validate` and the read operations on MCP. The bootstrap checks CPython 3.12 on Linux x86-64 and selects bundled Python dependencies and HermiT.
2. If the runtime check or ontology startup fails, use the `shmitty-system-manager` skill to resolve missing host prerequisites, including Java 8 or later. Restore missing package artifacts from the package.
3. Choose one directory as the knowledge root. Set `SHMIT_KNOWLEDGE_ROOT` to that directory or keep its path available for an explicit CLI option or MCP `root` argument.
4. Create `index.md` in that directory with the frontmatter example below. Choose the consistency values for this tree. Leave the navigation body ready to link new topics and source domains.
5. Create `ontology.ttl` at the root. Start with the prefixes and Shared vocabulary that apply throughout the tree. Use `@prefix sk: <urn:shmitty:knowledge:> .` when the module uses `sk:role` or `sk:plainTag`. An empty Turtle module is sufficient until the first topic needs shared terms.
6. Create `sources/index.md` and `tools/index.md` as navigation documents. Add their contents links when source domains and tools are added. Keep ontology modules out of these directories.
7. [Publish the tree](verify-changes.md#publication). When material is ready, [develop the first topic](develop-knowledge.md) and add it to root navigation.

The initial tree has this shape:

```text
<tree-root>/
  index.md
  ontology.ttl
  sources/
    index.md
  tools/
    index.md
```

Start `index.md` with this frontmatter:

```yaml
---
knowledge_format_version: "1.0"
investment:
  consistency:
    model: gamma-poisson
    time_unit: day
    alpha: 1.0
    beta: 365.0
    horizon: 30.0
---
```

The consistency fields are required policy choices; the numbers above are starter values, not implicit defaults. Omitting `confidence.required` gives `false`. Omitting `ontology.term_tags` disables unmatched-tag reporting. Omitting `investment.connection` disables connection investment. Add these optional fields when the tree needs their behavior.

The root `index.md`, `sources/index.md`, and `tools/index.md` are support documents. A topic index, source-domain index, or tool index becomes a knowledge document when its directory is created.

## Configure root policy

```yaml
---
knowledge_format_version: "1.0"
confidence:
  required: true
investment:
  consistency:
    model: gamma-poisson
    time_unit: day
    alpha: 1.0
    beta: 365.0
    horizon: 30.0
  connection:
    target: 3
---
```

When present, `confidence.required` must be a boolean. Set `confidence.required` to `true` to make verification reject a Concept with confidence `0.0`. An absent or false value leaves this gate disabled.

Use `second`, `minute`, `hour`, or `day` as `time_unit`. Set `alpha`, `beta`, and `horizon` to positive numbers. Interpret `beta` and `horizon` in `time_unit`.

Set `investment.connection.target` to a positive integer to activate connection scoring across the tree.
