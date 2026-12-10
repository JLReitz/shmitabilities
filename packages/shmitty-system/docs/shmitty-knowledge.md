# shmitty-knowledge

`shmitty-knowledge` maintains a self-contained Open Knowledge Format tree of source-faithful
References and supported Concepts. Its CLI and MCP tools read, validate, and evaluate the same tree.

## Contents

- [Knowledge documents](#knowledge-documents)
- [Component boundaries](#component-boundaries)
- [Tree selection and policy](#tree-selection-and-policy)
- [Validation and publication](#validation-and-publication)
- [Read and evaluation operations](#read-and-evaluation-operations)
- [Knowledge changes](#knowledge-changes)
- [Knowledge extensions](#knowledge-extensions)
- [Dependencies and verification](#dependencies-and-verification)

## Knowledge documents

A **Reference** preserves information from a persistent external source. Its `resource` URL
identifies that source. Its body contains the source-defined details needed for offline use. A
**Concept** contains supported analysis, conclusions, or procedures. Its body links to References
and related Concepts inside the knowledge tree.

A **Topic Concept** is a topic directory's `index.md`. Its abstract describes the topic; its table
of contents lists immediate consumable children. A **structural connection** is the containment
relationship between that Topic Concept and an immediate child. An **authored connection** is a body
link written in a knowledge document.

An **open requirement** is an ontology existence requirement that has no fulfilling relationship.
Its property's `rdfs:comment` states the unanswered question. Open requirements describe knowledge
gaps and contribute to the connection component of investment.

[Knowledge format](knowledge-format.md) describes filesystem organization, graph behavior, ontology
modules, and the validated index.

## Component boundaries

| Component | Responsibility | Persistent artifacts |
|---|---|---|
| `shmitty-knowledge` | Source classification, document changes, evidence review, maintenance | Markdown documents and Turtle modules |
| `knowledge-cli` | Tree validation, indexed reads, graph and score reports | Root `index.json` |
| `shmitty-knowledge` MCP server | Named tool interface to the CLI operations | Uses the selected tree and its index |
| Invoking workflow | Task context, knowledge-root selection, task history | Project task documents and recorded dispositions |

The workspace workflow selects its shared knowledge tree. Direct use can select another tree.
Ordinary source References are grouped under `sources/`; Tool, Command, and Computation References
are grouped under `tools/`; Concepts are grouped by subject.

A Tool documents an installed package. Command and Computation References describe sanctioned
executions with executable metadata and attestation. Their resource URLs match ordinary source
References. Reproduced runtime output remains evidence in the invoking task's history.

## Tree selection and policy

CLI `--root` and MCP `root` select an explicit knowledge root. Without an explicit root,
`SHMIT_KNOWLEDGE_ROOT` selects the tree; the fallback is `${HOME}/.agents/knowledge`. A directory
document path resolves to its `index.md`. MCP document paths can be root-relative or absolute within
the selected tree.

The root `index.md` contains confidence and investment policy. The settings below show the
configuration shape; the selected tree supplies its policy values.

```yaml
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
ontology:
  term_tags: required
```

`confidence.required` enables the positive-confidence validation gate. Confidence measures direct
Reference tag coverage and recursively linked Concept support. Consistency estimates the probability
of retaining the Concept unchanged over the configured horizon, using its revision history.
Investment combines confidence and consistency; `investment.connection.target` adds a connection
factor based on fulfilled requirements, open requirements, and qualifying relationships.

`ontology.term_tags` selects `required` errors or `warn` warnings for unmatched tags. An omitted
setting disables that unmatched-tag report. Ontology-matched Concept term tags still supply the
semantic model. Root and topic `ontology.ttl` modules define Shared vocabulary, Requirement
existence restrictions, and Inference axioms. Topic modules apply to their directory and
descendants.

## Validation and publication

`knowledge-cli validate --root <tree-root>` and MCP `knowledge_validate` validate the complete tree
and publish its root `index.json`. Markdown and Turtle files remain the source of the knowledge.

Validation reuses unchanged parsed records and reasoning results, builds a complete candidate index,
and checks its fingerprints against the current tree before atomic publication. Invalid input,
interruption, or a failed final comparison preserves the previous published index.

The indexed operations check every stored fingerprint before returning results. A missing or stale
index produces an error. Complete-tree validation restores the index after source corrections.

The publication sequence keeps invalid candidates separate from the published index:

```text
Selected tree ── Markdown + Turtle ──► Complete validation
Complete validation ── findings ──► Correct source ── retry ──► Complete validation
Complete validation ── valid ──► Candidate index
Candidate index ── fingerprints match ──► Published index
Candidate index ── mismatch or interruption ──► Previous index retained
Published index ── fingerprints match ──► Indexed operations
Published index ── stale fingerprints ──► Error; validate again
```

The candidate index reaches the published index only after successful validation and the final
fingerprint comparison. Indexed operations return results from that published state.

## Read and evaluation operations

| CLI operation | MCP tool | Result |
|---|---|---|
| `read <document>...` | `knowledge_read` | Markdown documents with ancestor abstracts |
| `search` | `knowledge_search` | Documents selected by exact tag, type, or subtype |
| `connections <document>` | `knowledge_connections` | Recursive authored and derived document relationships |
| `confidence <document>` | `knowledge_confidence` | Evidence-support scores |
| `investment <document>` | `knowledge_investment` | Confidence, consistency, connection inputs, and investment |
| `verify <document>...` | `knowledge_verify` | Stored document findings and time-dependent checks |
| `ontology terms` | `knowledge_ontology`, report `terms` | Tag-to-term matches |
| `ontology facts` | `knowledge_ontology`, report `facts` | Asserted and inferred triples |
| `ontology requirements` | `knowledge_ontology`, report `requirements` | Fulfilled relationships and open requirements |

`search` combines repeated `--tag` filters by requiring every tag. Tag matches are case-sensitive.
`read` emits each ancestor index once and omits its table of contents; an explicitly requested index
includes its table of contents. Sanctioned executions include their executable YAML metadata.

`connections` follows Concepts and stops at References. It reports each relationship's origin,
predicate, and basis. Structural containment contributes to topic context and applicable requirement
scores; the connection traversal reports authored and derived relationships.

`confidence --all` includes recursively linked Concepts. Investment and verification accept
`--as-of`; MCP uses `as_of`. The current UTC time applies when that value is absent.

CLI operations other than `read` emit TSV. CLI findings and command errors exit with status `1`;
command errors also describe the cause on stderr. MCP returns Markdown for `knowledge_read` and TSV
for other completed reports. MCP `isError: true` identifies an operation that could not run or
complete. A cancelled call can finish without a result; inspect the current tree before retrying.

## Knowledge changes

Addition starts by classifying persistent material as a Reference or Concept and finding existing
source URLs and related Concepts. A matching normalized ordinary source URL selects the existing
Reference for revision. Tools and sanctioned executions can share that URL with the ordinary source
Reference.

Source-faithful detail enters References. Supported interpretation enters Concepts. Index tables of
contents, topical tags, term tags, ontology modules, and links change with the affected documents.
Meaningful Concept revisions append a history timestamp. Reference revisions check the external
resource when access is available and preserve the last verified content when it is unavailable.

After the change, complete-tree validation publishes the index. Document verification, connections,
confidence, and investment show whether the change is supported and connected. Maintenance can
increase evidence coverage, separate Concepts with distinct claim sets, correct links, and resolve
open requirements through supported relationships.

Credible conflicting positions use separate Concepts with their own evidence and scope. The
questions needed to resolve them remain open requirements until supported relationships answer them.

A **knowledge disposition** records how a meaningful work result affects the tree. The invoking task
records `created`, `updated`, `duplicate`, `not-durable`, or `blocked: no persistent supporting
source` with the applicable document identity or reason. Created and updated knowledge records its
supporting Reference, validation, connections, and investment evidence in that task history.

## Knowledge extensions

Projects and other skills can search and read the tree before work and revise supported knowledge
after work. Their integration selects the tree root and supplies task context; `shmitty-knowledge`
supplies document semantics, evidence classification, and the validation path.

Custom `concept_type`, `reference_type`, and frontmatter fields describe additional domain meaning.
Consumers preserve unknown fields and accept unknown extension subtype values. Root policy selects
the evidence and authority settings. Topic ontology modules add domain terms and relationship
requirements within their scope.

## Dependencies and verification

The package supplies the Python libraries and HermiT OWL API JAR used by its launcher. The host
supplies a compatible Python interpreter and Java runtime. Installation and runtime verification are
in [Knowledge ontology tooling](dependencies.md#knowledge-ontology-tooling) and [Shmitty Python CLI
tooling](dependencies.md#shmitty-python-cli-tooling).

Run complete-tree validation after a Markdown or Turtle change, then inspect the affected documents
with verification, connection, confidence, investment, and ontology reports. fixture procedure for
validating index reuse, invalidation, publication, and interrupted work.
