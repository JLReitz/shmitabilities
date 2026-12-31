# Knowledge format

Which camera does the rover Perseverance use? A link from the rover’s page to the
camera’s page can answer that question. With a rule describing what the link means,
software can also answer the reverse question. Which rover uses that camera?

A **knowledge tree** is a directory of linked documents. A **Concept** explains a subject.
A **Reference** preserves what a source says. Authors write both in Markdown. They define
the vocabulary and rules for interpreting links in an **ontology**, stored in Turtle text
files. Validation checks the files together and saves the results in `index.json`.

[Tree layout](#tree-layout) shows where the documents live.
[Ontology modules](#ontology-modules) shows how the rover and camera are connected.

## Contents

- [Tree layout](#tree-layout)
- [Document shape](#document-shape)
- [Relationships](#relationships)
- [Ontology modules](#ontology-modules)
  - [Classes and individuals](#classes-and-individuals)
  - [Properties and subproperties](#properties-and-subproperties)
  - [Assertions and inference](#assertions-and-inference)
  - [Relationship questions](#relationship-questions)
  - [Module scope](#module-scope)
  - [Individual ownership](#individual-ownership)
- [Validated index](#validated-index)
- [Indexed operations](#indexed-operations)
- [Known limits](#known-limits)
- [Verification and diagnostics](#verification-and-diagnostics)

## Tree layout

The **knowledge root** is the top directory. Paths in the tree start here. A **topic**
groups related Concepts in a directory. Its `index.md` is a **Topic Concept** that explains
the group and lists its children. Its `ontology.ttl` is a **module**, the part of the
ontology that applies here and below. A navigation index only helps readers find documents.

The layout below combines several kinds of collections. A **Tool** records an installed package. Its **Command** and
**Computation** pages describe approved ways to run a program or calculate a result.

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
    ├── ontology.ttl         topic vocabulary and rules
    ├── log.md               update history
    └── <concept>.md         supported Concept
```

A **Declaration** preserves a user’s own statement as a Reference. It lives directly under `user/declarations/`. Both ancestor indexes are Topic Concepts.
The declaration itself supplies evidence, so it omits `resource` and `resource_type`. Validation checks
ID collisions against other documents. Changing another document’s ID can invalidate a cached
Declaration check. The author checks wording, identity across revisions and applicability.

Root navigation indexes, logs, and Turtle files support the graph. Concepts and References form its
document nodes. A document’s root-relative path identifies it in reports. A move changes that path and
requires updated incoming links. A Declaration’s permanent `id` identifies the statement across moves.

## Document shape

**Frontmatter** is the block between the first two `---` lines. It uses YAML, a text
format for named values and lists. A **tag** is a case-sensitive label. A **topical tag**
names a parent directory. A **term tag** describes the subject. In `Perseverance/index.md`,
`Perseverance` names the directory and `Rover` describes its subject.

The Markdown body follows the frontmatter. In a Topic Concept, the opening explanation
is the **abstract**. Another `---` separates it from the list of children. The
command-line interface (CLI) can show the abstract before a child so readers get the
parent's explanation without the entire list.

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
| External Reference | Information from one persistent external source | Within its source or tool hierarchy |
| Declaration (Reference) | User wording with permanent string `id`, `attribution` and `timestamp` in place of URL-based evidence | Within `user/declarations/` |
| Concept | Supported analysis, conclusion, or procedure | Supporting References and related Concepts |
| Topic Concept | A topic's abstract and immediate child list | Authored links in the abstract; children in Contents |

A repeated key in one YAML mapping invalidates the document. The `confidence.required`
setting accepts `true` or `false`. Unknown extension fields remain available.
The CLI checks frontmatter, path scope, tags, source identity, history, and child membership.
[Knowledge storage and validation](knowledge-tree.md) describes document creation and maintenance.

## Relationships

A **graph** consists of things called **nodes** and connections called **edges**.
Read a directed edge from its **source** to its **target**. The name of the relationship
is the **predicate**. A **triple** states a subject, predicate and object, such as
`Perseverance uses Mastcam-Z`. The documents provide the evidence for that statement.

An **authored** link is one you wrote in the body. An **asserted** relationship is a
statement the software recognizes directly from that link and the tags at both ends.
An **inferred** relationship follows from a rule. The **evaluator** is the software
that interprets the documents using those rules. The report's **basis** identifies
which mechanism produced an edge.

Local image embeds in a topic supply illustrations. Only internal Markdown file paths ending in `.md` supply document links.
A directory target names its `index.md` explicitly. External links, including email autolinks and
remote images, produce findings even though the extractor skips them. A local Reference records
the external resource URL. Fenced examples supply no links.

Link definitions stay with their uses on the same side of the index separator. The contents
list only immediate children. Abstract links point outside the index subtree. Concept links
cannot point to an ordinary Concept or index in a strict ancestor topic. Sibling branches
may link to each other. Ancestor abstracts arrive through `read` automatically.

Authored links and ontology facts form the **semantic graph**. Directory containment
adds **structural context**. It tells the reader which topic a document belongs to.
A **requirement** is a relationship the author wants to document. The report tracks
which questions about it have answers.

```text
                 ┌───────────────┐
                 │ Topic Concept │
                 └───────┬───────┘
                         │ contains
                         ▼
┌───────────┐ citation ┌─────────┐ relationship ┌─────────────────┐
│ Reference │◄─────────┤ Concept ├─────────────►│ Related Concept │
└───────────┘          └─────────┘              └─────────────────┘
```

`connections` visits direct neighbors before more distant ones. It continues through
Concepts and stops at References. Rows
identify source, target, origin, predicate, basis, type, and shared tags. Structural
containment supplies ancestor context and can fulfill parent requirements. Authored links
and ontology relationships appear in the semantic connection report.

| Input | Result |
|---|---|
| Body link | `links` edge with `Markdown link` basis |
| Asserted ontology relationship | Edge with `ontology assertion` basis |
| Relationship derived by the OWL 2 RL rule set | Edge with `OWL 2 RL` basis |
| Class tag | Document membership in the class |
| Named-individual tag | Shared subject for Concepts about one particular thing, descriptive tag on a Reference |
| Topic child entry | Containment checked against the filesystem |

Matching categories at both ends allow a link to express a relationship. The tags alone create no link. Each distinct edge appears once.
Equivalent graph results have the same representation.

## Ontology modules

Perseverance takes photographs with Mastcam-Z, a camera system. Read upward for
classification and across for relationships. The upper rows describe categories.
The bottom row shows how the rover and its camera relate.

```text
┌──────────────┐          uses           ┌──────────────┐
│ Vehicle      ├────────────────────────►│ Instrument   │
│              │◄────────────────────────┤              │
└──────────────┘         usedBy          └──────────────┘
        ▲                                        ▲
        │ subclass of                            │ subclass of
┌───────┴──────┐    photographsWith      ┌───────┴──────┐
│ Rover        ├────────────────────────►│ Camera       │
│              │◄────────────────────────┤              │
└──────────────┘        cameraFor        └──────────────┘
        ▲                                        ▲
        │ instance of                            │ instance of
┌───────┴──────┐    photographsWith      ┌───────┴──────┐
│ Perseverance ├────────────────────────►│ Mastcam-Z    │
│              │◄────────────────────────┤              │
│              │        cameraFor        │              │
│              │          uses           │              │
│              ├────────────────────────►│              │
│              │◄────────────────────────┤              │
└──────────────┘         usedBy          └──────────────┘
```

Each leftward arrow names the **inverse** of the relationship above it.
“Perseverance uses Mastcam-Z” and “Mastcam-Z is used by Perseverance” state the
same fact from opposite ends.

### Classes and individuals

A **class** is a category. A **subclass** is a narrower category. An **individual**
is one particular thing. In Turtle, `a` states membership and prefixes abbreviate
identifiers. `owl:` names Web Ontology Language terms. `rdfs:` supplies classification
and relationship terms.

```turtle
:Vehicle a owl:Class .
:Instrument a owl:Class .
:Rover a owl:Class ; rdfs:subClassOf :Vehicle .
:Camera a owl:Class ; rdfs:subClassOf :Instrument .

:Perseverance a owl:NamedIndividual, :Rover .
:MastcamZ a owl:NamedIndividual, :Camera .
```

Every rover is a vehicle, so Perseverance is a vehicle. Likewise, Mastcam-Z is an instrument.

### Properties and subproperties

An **object property** names a relationship. Its **domain** selects the starting
category and its **range** the destination. Together they form its **signature**.

A **subproperty** is a narrower relationship. `photographsWith` implies `uses`.
Using an instrument alone tells us nothing about photography.

```turtle
:uses a owl:ObjectProperty ;
    rdfs:domain :Vehicle ; rdfs:range :Instrument ;
    sk:outbound "Which instruments does this vehicle use?" ;
    sk:inbound "Which vehicles use this instrument?" .

:photographsWith a owl:ObjectProperty ;
    rdfs:subPropertyOf :uses ;
    rdfs:domain :Rover ; rdfs:range :Camera ;
    sk:outbound "Which cameras does this rover use for photographs?" ;
    sk:inbound "Which rovers take photographs with this camera?" .
```

The inverse rules belong to the [Inference view](#module-scope).

```turtle
:usedBy a owl:ObjectProperty .
:cameraFor a owl:ObjectProperty .
:uses owl:inverseOf :usedBy .
:photographsWith owl:inverseOf :cameraFor .
```

### Assertions and inference

The body of `Perseverance/index.md` links to the camera’s page.

```markdown
Perseverance takes photographs with [Mastcam-Z](/MastcamZ/index.md).
```

The evaluator matches the classifications at both ends against explicit signatures.
The verb in the sentence plays no part in matching.

| From | Relationship | To | Basis |
|---|---|---|---|
| Perseverance | `photographsWith` | Mastcam-Z | Rover and Camera match. |
| Perseverance | `uses` | Mastcam-Z | Vehicle and Instrument match. |
| Mastcam-Z | `cameraFor` | Perseverance | Inverse of `photographsWith`. |
| Mastcam-Z | `usedBy` | Perseverance | Inverse of `uses`. |

The [facts report](knowledge-output.md#ontology-reports) marks both forward facts
`asserted`. Direct evidence takes precedence even though the subproperty also implies
`uses`. Both inverses are `inferred` from the single link.

### Relationship questions

A complete signature defines a **requirement**. `sk:outbound` asks the rover which
camera it uses. `sk:inbound` asks the camera which rover uses it. One link answers
both directions for both properties. Each property counts separately.

The evaluator reads unique domain and range pairs before inference. Multiple domains
or ranges apply together. Subclasses and individuals inherit questions. Inherited
constraints alone cannot establish a narrower property. A requirement cannot answer
itself or change another link’s meaning.

Validation rejects complete properties without questions and questions on incomplete
properties. Comments, existence restrictions and value restrictions add no questions.

A subject matching both ends needs both answers when both directions apply.
An immediate child can answer only its parent’s outbound question. Inverses and
**property chains**, rules combining consecutive relationships, can establish facts
without supplying authored answers.

### Module scope

Each document uses the root `ontology.ttl` and its enclosing topic modules. Tags
match locally within that chain. Links combine both endpoints’ chains.

An **axiom** is a starting statement for reasoning. Its role selects a **view**,
the set of statements used for a particular check. The default role is Shared.

| View | Purpose |
|---|---|
| Shared | Interpret vocabulary, tags and common relationships. |
| Shared + Requirement | Check signatures and existence restrictions against the OWL 2 EL language profile. HermiT checks what follows logically. |
| Shared + Inference | Check derivation rules against the OWL 2 RL profile and apply them until they yield no further facts. |

Shmitty supplies `@prefix sk: <urn:shmitty:knowledge:> .` Each inverse needs a
role annotation identifying its exact statement. For `usedBy` this is

```turtle
[] a owl:Axiom ;
    owl:annotatedSource :uses ; owl:annotatedProperty owl:inverseOf ;
    owl:annotatedTarget :usedBy ; sk:role "Inference" .
```

Tags match exact labels before local names. `:Mission a owl:Ontology ; sk:plainTag "Tutorial" .`
declares a search label. Only literal values on ontologies are valid. Matched terms
take precedence. Root tag policy governs unmatched tags only.

### Individual ownership

Each topic index selects a local class or individual with `topic_tag`. Directory
tags stay explicit. Under a parent class Shmitty generates `rdfs:subClassOf` for
child classes and `rdf:type` for individuals. The navigation root supplies no parent.
Individual topics end the hierarchy.

The Perseverance index owns its explicit classification, which affects links in
both directions. Supporting pages retain their paths, tags, confidence and document
questions. Evidence across pages can imply additional types and complete property
chains. References can mention the rover. Competing owners cause a validation finding.

Authored links retain their endpoints. Relationships without a Markdown origin
connect authoritative indexes. Any supporting page can answer a question about
the rover. The evaluator counts it once on the index.

## Validated index

The **validated index** is a generated snapshot of the tree. A **fingerprint** is a
value that lets the software detect a change to an input. A **validation unit** groups
a check with the inputs that affect it. An ontology **scope** identifies the part of
the graph evaluated together.

`knowledge-cli validate [--root <tree-root>]` validates the complete tree and publishes
`index.json`. Evaluator `knowledge-evaluator/5` invalidates earlier scope results.
Publication records directional questions for the applicable endpoint or its authoritative index.
The CLI and Model Context Protocol (MCP) reports combine supporting links across files for that owner. Open
requirements remain visible when connection scoring is disabled. Explicit `--root` takes precedence over `SHMIT_KNOWLEDGE_ROOT`, then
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
matching dependency fingerprints; rebuilt scopes merge into the same snapshot as an evaluation from scratch.
Reasoner sessions are disposed when the command exits, including failure and interruption paths.

Equivalent results have identical representations. A new file fingerprint can change index
bytes without changing any fact. Equivalent Turtle and unrelated outgoing links preserve
unaffected work. A change to a topic selector can affect generated relationships even when
its tags and Turtle stay fixed. Validation groups individual tags by identity once per evaluation.
Each document depends on its own content, applicable modules, policy, directory inventory
and the types of linked documents and enclosing indexes. Concepts also depend on their own
confidence and any competing claims to the same individual. A specialized Reference depends
on the existence of a matching ordinary source. Changing one Concept’s confidence leaves
unrelated Reference checks reusable.

Each published document has retrievable findings. A document
whose stored validation unit matches the current inputs keeps its stored findings, so a
finding for invalid authoring — for example history extending beyond an earlier evaluation
time — persists until a validation recomputes it. Readers accept unknown fields in supported
formats while checking required fields and known values.

A Reference tag change that leaves shared coverage unchanged preserves the score. A failed
calculation leaves the affected Concept and its dependents without scores. Independent scores
remain available during evaluation. An invalid tree cannot replace the published index.

## Indexed operations

An **indexed operation** reads a previously validated result. Use `read` to inspect
the source text, `connections` to follow relationships and `verify` to inspect findings.
The [tree policy](knowledge-tree.md#tree-selection-and-policy) explains the scores.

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
| `ontology terms`, `facts`, `requirements` | Term matches, assertions, derived facts, fulfilled and open requirements |

Confidence combines citation coverage with the average confidence of linked Concepts. Coverage uses
Concept term tags shared by linked References; active-path cycle links are excluded, and consumed
score errors propagate. Consistency and investment depend on the requested `as_of` time, with
current UTC as the default. Validation is the operation that refreshes the publication.

## Known limits

A fact stores one triple with separate `(source, target)` origins. Its rendered link cell joins
those origins with `, ` and ` -> `. A source path that itself contains that punctuation makes the
rendered cell ambiguous; stored values stay unambiguous.

An individual documented by more than one topic index has no authoritative owner. Validation
reports competing owners and the semantic graph adds no intrinsic edge for that individual.

A `reachable-chain` scope tracks links on routes from its source to its target. With
`A → B → C`, adding `B → D` preserves the result for `A → C` while D has no route to C.
Adding `D → C` makes that branch relevant and triggers a new evaluation.

A published index keeps the findings of unchanged documents. A check whose answer depends on
wall-clock time, such as a future-dated `history.updates` entry, keeps its stored finding until
the next validation recomputes it.

## Verification and diagnostics

Install [Knowledge ontology tooling](dependencies.md#knowledge-ontology-tooling) before running
package tests from the repository root:

```bash
python3 -m pytest packages/shmitty-system/tests
```

Set `SHMIT_KNOWLEDGE_TIMING_LOG` to append flushed JSON measurement records for parsing, context
preparation, reasoning, scope reuse, confidence, and publication. Measurements support diagnosis;
they do not change reports or validation results. Each JSON line has a measurement name, optional
scope, unit and numeric value. A count adds one and durations use seconds. Measurement names are
internal to the tooling. With logging disabled, no file is written.
