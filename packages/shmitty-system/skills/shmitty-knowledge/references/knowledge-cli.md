# Evaluate and verify knowledge

Run the launcher on PATH.

```bash
knowledge-cli investment <concept-path> [--as-of <timestamp>] [--root <tree-root>]
knowledge-cli confidence <concept-path> [--root <tree-root>] [-a|--all]
knowledge-cli connections <concept-path> [--root <tree-root>]
knowledge-cli validate [--root <tree-root>]
knowledge-cli verify <document-path> [<document-path> ...] [--root <tree-root>]
knowledge-cli read <document-path> [<document-path> ...] [--root <tree-root>]
knowledge-cli search [--tag <tag>]... [--type Concept|Reference] [--subtype <subtype>] [--root <tree-root>]
knowledge-cli ontology terms [--root <tree-root>]
knowledge-cli ontology facts [--root <tree-root>]
knowledge-cli ontology requirements [--root <tree-root>]
```

An explicit `--root` takes precedence. Otherwise, the command uses `SHMIT_KNOWLEDGE_ROOT` when set, then `${HOME}/.agents/knowledge`.

## Validate the tree

Run `validate` after setup and after each source change. It validates every consumable Markdown document and applicable Turtle module, then publishes one complete `index.json` at the knowledge root. The command does not require an existing index. Its optional `--root` follows the standard explicit-root and `SHMIT_KNOWLEDGE_ROOT` precedence.

Validation reuses unchanged parsed records, validation units, and endpoint ontology snapshots from the last published index. It recomputes each unit affected by changed metadata, tags, links, structure, history, paths, directory inventories, ontology modules, parser behavior, evaluator behavior, root policy, or index format.

The command writes a complete candidate beside `index.json`, confirms every candidate fingerprint against the current tree, and atomically replaces the published index. Invalid input, interruption, or a failed final comparison retains the last published index. A successful TSV report states that the index was published; validation errors exit with status `1` and do not publish the candidate.

## Use the validated index

`read`, `search`, `connections`, `confidence`, `investment`, `verify`, and the ontology reports require a published index. Before returning a result, each command checks every stored fingerprint against the current tree and current format, parser, evaluator, and root policy. The command then uses only the records needed for its result.

A missing index or any stale fingerprint prints an error to stderr and exits with status `1`. The stale-index error identifies the fingerprint key, expected value, and observed value. Run `validate` to create or refresh the index. Indexed commands do not return partial results and do not fall back to direct evaluation.

`investment` prints the recursive confidence, consistency, and total investment at `--as-of`. It uses the current UTC time when `--as-of` is absent.

`investment` reports distinct `applicable`, `fulfilled` and `open` property counts and diagnostic `qualifying_links`. When the root sets a positive `investment.connection.target`, it also reports `target` and `connection`. The multiplier is fulfilled divided by the larger of applicable and target.

`ontology terms` lists each exact tag match to a defined ontology term. Columns are `concept`, `tag`, `term`, `kind`, and `match`. `match` identifies `rdfs:label` or IRI local name. `ontology facts` lists asserted and inferred triples with `subject`, `predicate`, `object`, `source`, and `link`. Report each distinct triple once. Show all contributing authored links as asserted even when inference also supports the triple. With only inferred evidence, show inferred and an empty link cell. Omit unsupported triples. `ontology requirements` lists `concept`, `class`, `property`, `filler`, `direction`, `link` and `question`. Read class and filler as domain and range. Each row identifies an answering peer or leaves the link empty for an open direction. Group by owner and property to see partial answers. These commands use the root and applicable topic `ontology.ttl` modules. They check the EL and RL role views independently.

The ontology reports cover the whole tree. Filter by subject and contributing paths when [checking meaning](verify-changes.md#check-meaning).

`verify` accepts independent document paths and reports the validation findings stored for each document. It evaluates time-dependent history and score inputs at `--as-of`, or at the current UTC time when `--as-of` is absent. `validate` performs ontology reasoning and index publication.

Set `SHMIT_KNOWLEDGE_TIMING_LOG` to a writable file path to append flushed JSON Lines measurements
for unique scope-cache misses, ontology-view loading, profile checking, OWL RL expansion, HermiT
construction, HermiT queries, and Markdown parsing. The measurements do not change the command
report. Use them to measure the elapsed-time distribution before attributing a slow command to one
phase.

Report commands except `read` emit TSV. Replace each logical newline (including CRLF) or tab in a cell with zero or one space. Preserve literal backticks without adding wrappers.

`confidence` prints the confidence of the requested concept and each concept it directly links to. Add `-a` or `--all` to print every recursively linked concept once. Investment uses the same confidence evaluation.

`connections` recursively lists authored and ontology-derived document relationships from a Concept. It follows Concepts, stops at References, and prints `source`, `target`, `origin`, `predicate`, `basis`, `type`, and `shared_tags`. Structural containment is excluded.

`search` lists knowledge documents by exact, case-sensitive tag, top-level type, or subtype. Repeat `--tag` to require every tag. `--subtype` matches `concept_type` on Concepts and `reference_type` on References; add `--type` to limit which field it checks. Without filters, it lists all readable knowledge documents. Results include the tree-relative document path, type, subtype, tags, and title in TSV format.

When a command or inline link targets a directory, it targets that directory's `index.md`. A topic Concept is the Concept `index.md` representing a topic directory. Its abstract supplies authored links. Its table of contents serializes structural connections to immediate consumable children; those links are excluded from authored connections and ontology property assertions.

`verify` checks required metadata, topical and term tags, typed index separators, index table-of-contents coverage, body links, duplicate internal filepath declarations, Concept history, root policies, ontology files and profiles, ambiguous ontology tag matches, individual-tag uniqueness, identical explicitly declared property domain and range pairs, required ancestor indexes, Reference subtype fields, and ordinary source matches for Tool and sanctioned execution resources. Link checks apply the destination and section rules in shmitty-knowledge. They reject URI and email autolinks and ignore link-like text in backtick and tilde fenced code blocks. Each resolved internal filepath may have one inline destination or reference definition per document. Repeat a link through one reference-style definition. Concept and Reference body links reject external URLs, fragments, missing targets, non-Markdown targets, logs, and untyped navigation indexes. Reference links also reject targets outside their containing `sources/` or `tools/` hierarchy, except in an index abstract. Index abstracts follow the subtree and ancestor exclusions. Each index table of contents must link exactly the immediate consumable child documents and child directories directly beside the index, excluding support files. When root `confidence.required` is `true`, verification rejects each Concept whose confidence is `0.0`. An open ontology requirement is a documentation gap in `ontology requirements` and investment; it does not invalidate the document. Warnings alone allow status `0`. Any invalid document yields status `1`. Each requested document gets a `field`, `value` table in request order with `document`, `evaluated` and `result` (`valid` or `invalid`) followed by findings.

Operational failures print a diagnosis to stderr and exit with status `1`. Invalid syntax prints usage to stderr and exits with status `2`. Both leave stdout empty. Help exits with status `0`.

`read` emits each document as Markdown: a level-one tree-absolute path heading, the comma-separated tags, a Reference resource URL when applicable, and the body. A sanctioned execution includes an `Execution` YAML block after its resource URL. A Command block contains `runtime`, `command`, `args`, `receipt`, and `attester`. A Computation block contains `commands`, `receipt`, and `attester`. The block omits `reference_type`; an absent Command `args` value is emitted as an empty list. For each Reference, `read` first emits typed indexes from the first directory below `sources/` or `tools/` through the parent directory, outermost first. For each Concept, it first emits the required concept indexes from the topic through the Concept's parent directory. Each ancestor index is emitted once per command without its table of contents. An explicitly targeted index includes its table of contents and remains readable when its frontmatter or abstract is missing.
