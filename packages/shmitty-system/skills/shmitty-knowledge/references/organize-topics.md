# Organize topics

1. Locate the narrowest existing topic that owns the explanation. Keep shared context in the common ancestor. Read descendants with their ancestor context. For example, place a system-wide release policy in the system topic and omit upward links from each host.
2. Create a topic for a coherent group of related explanations. Apply [subject ownership](model-subjects.md) before nesting it. For a move, inspect incoming links, inherited tags, applicable modules and requirements at both locations.
3. Update immediate parent contents, navigation and existing scoped logs using the [document format](document-format.md). Recheck both branches after a move.

## Tree structure

Organize concepts by subject. Place [Declarations](write-references.md#declarations) in the user topic. Organize ordinary source References first by source domain under `sources/`, then by meaningful source boundaries such as a website, webpage, repository, or database. Place Tool, Command, and Computation References under `tools/`.

```text
<tree-root>/
  index.md
  ontology.ttl
  sources/
    index.md
    <domain>/
      index.md
      <source>.md
      <source>/
        index.md
        <contained-source>.md
  tools/
    index.md
    <tool>/
      index.md
      <command>.md
  <topic>/
    index.md
    ontology.ttl
    log.md
    <concept>.md
    <subtopic>/
      index.md
      <concept>.md
```

Every source domain under `sources/` and tool directory under `tools/` MUST contain `index.md` with Reference frontmatter, an abstract, a horizontal separator, and a table of contents. Set its `resource` to the persistent resource represented by the entire directory.

Use `<source>.md` when one document represents the source. Use `<source>/index.md` when the source contains separately referenced sources. Model source boundaries by meaning, not by splitting each URL path segment into a directory.

The reserved filenames are:

| Filename | Meaning |
|---|---|
| `index.md` | Topic Concept, Tool, or standard Reference abstract followed by a horizontal separator and a table of contents. |
| `log.md` | Chronological update history. |

`index.md` is a consumable `Concept` or `Reference` knowledge document according to its tree location. The root `index.md`, `sources/index.md`, `tools/index.md`, and `log.md` are support documents.

Every topic directory contains a topic Concept. The filesystem derives a structural connection to each immediate consumable child document and child topic Concept. Its table of contents MUST list exactly these children. Structural connections supply containment and ancestor context; they do not become authored body links or ontology property assertions. A structural child MAY fulfill a matching requirement and count toward the parent Topic Concept's investment, but MUST NOT count for the child. Recursive `connections` traversal follows authored and ontology-derived document relationships through Concepts and stops at References. It MUST omit structural connections and report each authored or derived edge with its origin, predicate, and basis.
