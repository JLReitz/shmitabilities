# Knowledge format

A knowledge tree stores source-faithful References and supported Concepts as Markdown documents.
Turtle modules define vocabulary and reasoning; `index.json` publishes validated results.

## Contents

- [Tree layout](#tree-layout)
- [Document shape](#document-shape)
- [Relationships](#relationships)
- [Ontology modules](#ontology-modules)
- [Validated index](#validated-index)
- [Indexed operations](#indexed-operations)
- [Verification and diagnostics](#verification-and-diagnostics)

## Tree layout

A **knowledge root** bounds document paths. The filesystem groups References by source or tool and
Concepts by topic. Each topic has an `index.md` Topic Concept and an `ontology.ttl` module.

```text
<knowledge-root>/
├── index.md                 navigation and tree policy
├── ontology.ttl             shared ontology module
├── index.json               validated publication
├── sources/
│   ├── index.md             source navigation
│   └── <domain>/
│       ├── index.md         source Reference
│       └── <source>.md      source Reference
├── tools/
│   ├── index.md             tool navigation
│   └── <tool>/
│       ├── index.md         Tool Reference
│       └── <command>.md     Command or Computation Reference
└── <topic>/
    ├── index.md             Topic Concept
    ├── ontology.ttl         topic vocabulary and axioms
    ├── log.md               update history
    └── <concept>.md         supported Concept
```

Root navigation indexes, logs, and Turtle files support the graph. Concepts and References form its
document nodes. A document's path relative to the root is its ID; a move changes that ID and
requires updated incoming links.

## Document shape

YAML frontmatter identifies a document; its body states the knowledge and its supporting links. The
Topic Concept separates its abstract from its child table of contents with `---`.

```text
┌──────────────────────────────────────────┐
│ YAML frontmatter                         │
│ type, title, description, tags, history  │
│ Reference: resource                      │
│ Topic Concept: topic_tag                 │
└──────────────────────────────────────────┘
        │ document body
        ▼
┌────────────────────────────────────────────┐
│ Source-defined facts or supported analysis │
│ Links to Concepts and References           │
└────────────────────────────────────────────┘
        │ Topic Concept child navigation
        ▼
┌──────────────────────────────────────────┐
│ --- then Contents                        │
│ Links to immediate consumable children   │
└──────────────────────────────────────────┘
```

| Document | Meaning | Links |
|---|---|---|
| Reference | Information from one persistent external source | Within its source or tool hierarchy |
| Concept | Supported analysis, conclusion, or procedure | Supporting References and related Concepts |
| Topic Concept | A topic's abstract and immediate child list | Authored links in the abstract; children in Contents |

The CLI checks frontmatter, path scope, tags, source identity, history, and child membership.
[shmitty-knowledge](shmitty-knowledge.md) describes document creation and maintenance.

## Relationships

Authored links and ontology facts form the **semantic graph**. Filesystem containment supplies
structural context and topic requirements.

```text
┌──────────────────────────────────────────┐
│ Concept                                  │
└──────────────────────────────────────────┘
        │ body citation
        ▼
┌──────────────────────────────────────────┐
│ Reference                                │
└──────────────────────────────────────────┘

┌──────────────────────────────────────────┐
│ Concept                                  │
└──────────────────────────────────────────┘
        │ authored or ontology relationship
        ▼
┌──────────────────────────────────────────┐
│ Related Concept                          │
└──────────────────────────────────────────┘

┌──────────────────────────────────────────┐
│ Topic Concept                            │
└──────────────────────────────────────────┘
        │ immediate containment
        ▼
┌──────────────────────────────────────────┐
│ Child document                           │
└──────────────────────────────────────────┘
```

`connections` follows semantic edges breadth first through Concepts and stops at References. Rows
identify source, target, depth, origin, predicate, basis, type, and shared tags. Structural
containment contributes to context, requirements, confidence, and investment; the semantic
connection report displays authored and ontology relationships.

| Input | Result |
|---|---|
| Body link | `links` edge with `Markdown link` basis |
| Asserted ontology relationship | Edge with `ontology assertion` basis |
| Derived OWL 2 RL relationship | Edge with `OWL 2 RL` basis |
| Class tag | Document membership in the class |
| Named-individual tag | Document identity as that individual |
| Topic child entry | Containment checked against the filesystem |

Domain and range compatibility alone does not establish a graph edge. Duplicate semantic edges are
removed; output order uses source, target, origin, predicate, and basis.

## Ontology modules

Each Concept uses the root module and its ancestor topic modules. A relationship uses the union of
the participating endpoint module chains. Local tag matching uses each endpoint's own chain.

```text
┌──────────────────────────────────────────┐
│ root ontology.ttl                        │
└──────────────────────────────────────────┘
        │ inherited vocabulary and axioms
        ▼
┌──────────────────────────────────────────┐
│ parent-topic/ontology.ttl                │
└──────────────────────────────────────────┘
        │ inherited vocabulary and axioms
        ▼
┌──────────────────────────────────────────┐
│ child-topic/ontology.ttl                 │
└──────────────────────────────────────────┘
        │ effective module chain
        ▼
┌──────────────────────────────────────────┐
│ Concept tags + authored links            │
└──────────────────────────────────────────┘
        │ assertions
        ▼
┌──────────────────────────────────────────┐
│ Shared / Requirement / Inference views   │
└──────────────────────────────────────────┘
```

| View | Contents | Evaluation |
|---|---|---|
| Shared | Terms and common relationships | Tag and relationship interpretation |
| Shared + Requirement | Existence restrictions | OWL 2 EL profile and HermiT entailment checks |
| Shared + Inference | Derivation axioms | OWL 2 RL profile and closure expansion |

A topic's `topic_tag` matches a class declared in its own module. A nested topic class has a Shared
subclass axiom to its immediate parent topic class. Tags match exact `rdfs:label` values, then IRI
local names. `sk:plainTag` declares retrieval tags; root `ontology.term_tags` selects unmatched-tag
errors, warnings, or disabled reporting.

An **open requirement** is an existence restriction that lacks a fulfilling authored or qualifying
structural connection. Its property's `rdfs:comment` states the question. Derived inverse and
property-chain facts supply context; they do not fulfill a required authored link.

## Validated index

`knowledge-cli validate [--root <tree-root>]` validates the complete tree and publishes
`index.json`. Explicit `--root` takes precedence over `SHMIT_KNOWLEDGE_ROOT`, then
`${HOME}/.agents/knowledge` supplies the default.

The publication sequence retains the prior index on invalid input, failure, or interruption:

```text
┌──────────────────────────────────────────┐
│ Markdown + Turtle + root policy          │
└──────────────────────────────────────────┘
        │ discover and fingerprint
        ▼
┌──────────────────────────────────────────┐
│ Catalog + ontology scopes                │
└──────────────────────────────────────────┘
        │ build semantic graph and confidence
        ▼
┌──────────────────────────────────────────┐
│ Document verification                    │
└──────────────────────────────────────────┘
        │ errors → report; retain prior index
        │ valid → candidate
        ▼
┌──────────────────────────────────────────┐
│ Temporary candidate                      │
└──────────────────────────────────────────┘
        │ inputs changed → retain prior index
        │ fingerprints match → atomic replacement
        ▼
┌──────────────────────────────────────────┐
│ Published index.json                     │
└──────────────────────────────────────────┘
```

| Published value | Purpose |
|---|---|
| Format, parser, evaluator, policy identifiers | Compatibility checks |
| Source and directory fingerprints | Freshness and move detection |
| Parsed metadata, tags, links, structure | Reusable document catalog |
| Validation units and dependencies | Selective revalidation |
| Ontology scope snapshots | Reusable terms, facts, and requirements |
| Semantic graph and confidence results | Shared results for indexed operations |

A source fingerprint identifies source bytes and path state. A component fingerprint identifies
metadata, tags, links, structure, history, or ontology inputs. Changed inputs rebuild affected
validation units and their dependents; unrelated prose can preserve ontology scope reuse.

| Ontology scope | Evaluated relationship |
|---|---|
| `concept` | Concept term matches |
| `intrinsic-context` | Module chain and tag assertions |
| `authored-link` | Directed body link between endpoints |
| `structural-link` | Topic-to-child containment |
| `reachable-chain` | Indirect authored path between Concepts |

Command caches share document parses, ontology contexts, and closure results. Reused scopes retain
matching dependency fingerprints; rebuilt scopes merge into the same snapshot as a cold evaluation.
Reasoner sessions are disposed when the command exits, including failure and interruption paths.

## Indexed operations

Each indexed operation checks the current tree against the published fingerprints. A missing,
incompatible, or stale index returns a diagnostic and requires complete-tree validation.

```text
Read / search / connections / scores / verify / ontology
        │ freshness check
        ▼
   Index current? ── no ──► Diagnostic ── validate ──► Retry
        │ yes
        ▼
   Return selected report
```

| Operation | Result |
|---|---|
| `read` | Markdown body with ancestor abstracts and sanctioned execution blocks |
| `search` | Matching document metadata |
| `connections` | Reachable semantic relationships |
| `confidence` | Citation coverage and linked-Concept support |
| `investment` | Requested-time score from connection, consistency, and confidence |
| `verify` | Stored validation findings |
| `ontology terms`, `facts`, `requirements` | Term matches, assertions, derived facts, and open requirements |

Confidence combines citation coverage with the average confidence of linked Concepts. Coverage uses
Concept term tags shared by linked References; active-path cycle links are excluded, and consumed
score errors propagate. Consistency and investment depend on the requested `as_of` time, with
current UTC as the default. Validation is the operation that refreshes the publication.

## Verification and diagnostics

Install [Knowledge ontology tooling](dependencies.md#knowledge-ontology-tooling) before running
package tests from the repository root:

```bash
python3 -m pytest packages/shmitty-system/tests
```

Set `SHMIT_KNOWLEDGE_TIMING_LOG` to append flushed JSON measurement records for parsing, context
preparation, reasoning, scope reuse, confidence, and publication. Measurements support diagnosis;
they do not change reports or validation results.
