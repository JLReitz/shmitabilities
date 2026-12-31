# Knowledge storage and validation

A **knowledge tree** is a directory where people keep explanations together with their
sources. Suppose you need to know which camera a rover uses. You can read the
explanation, follow its links to the evidence and check whether anyone has recorded
a more recent observation.

Authors edit text files. **Validation** checks those files together. **Publication**
saves the checked result as a local file called `index.json`. Readers use this **index**
to search the collection. Publication does not send anything to an external service.

Use [Research and evidence gathering](research-and-evidence-gathering.md) for an existing
question. For an example of how a link answers a question, see the
[rover graph](knowledge-format.md#ontology-modules).

## Contents

- [Knowledge documents](#knowledge-documents)
- [Component boundaries](#component-boundaries)
- [Tree selection and policy](#tree-selection-and-policy)
- [Validation and publication](#validation-and-publication)
- [Knowledge changes](#knowledge-changes)
- [Knowledge extensions](#knowledge-extensions)
- [Dependencies and verification](#dependencies-and-verification)

## Knowledge documents

An external **Reference** preserves information from a persistent external source. Its `resource` URL
identifies that source. Its body contains the source-defined details needed for offline use. A
**Concept** contains supported analysis, conclusions, or procedures. Its body links to References
and related Concepts inside the knowledge tree.

A **Declaration** is a Reference that preserves the user’s own words. The user supplies the
authority for a directive. A Concept cites it and explains how it applies. Corrections and withdrawals
change or remove the original. A distinct superseding directive coexists with the earlier statement
so the Concept can distinguish their scopes.

A **topic** groups related explanations in a directory. Its **Topic Concept** is the directory’s `index.md`.
Its **abstract** introduces the topic. Its table
of contents lists the documents and topics directly inside it. A **structural connection** is the containment
relationship between that Topic Concept and an immediate child. An **authored connection** is a body
link written in a knowledge document.

A **relationship** connects two subjects. An **object property** names the relationship
and describes the kinds of subjects it connects. For example, `uses` connects a vehicle to
an instrument. The starting category is the **domain** and the destination category is the
**range**. The author can ask an outbound question of the vehicle, an inbound question of
the instrument, or both.

A **requirement** tracks the questions for one property. It is **open** while any
applicable direction lacks an answer. A tree can pass validation with open questions.
The [rover graph](knowledge-format.md#ontology-modules) shows how one link can answer both.

## Component boundaries

The `shmitty-knowledge` skill guides the agent through reading and editing. You can run
the same checks in a terminal through the **command-line interface** (CLI). An agent
client can request them through the **Model Context Protocol** (MCP), which lets a
client call a server's named tools. Both interfaces read the tree you select.

A **module** is a file of vocabulary and relationship rules written in a text format
called Turtle. These files together form the tree's **ontology**.

| Component | Responsibility | Persistent artifacts |
|---|---|---|
| `shmitty-knowledge` | Source classification, document changes, evidence review, maintenance | Markdown documents and Turtle modules |
| `knowledge-cli` | Tree validation, indexed reads, graph and score reports | Root `index.json` |
| `shmitty-knowledge` MCP server | Named tool interface to the CLI operations | Uses the selected tree and its index |
| Invoking workflow | Task context, knowledge-root selection, task history | Project task documents and recorded dispositions |

The workspace workflow selects its shared knowledge tree. Direct use can select another tree.
Ordinary source References are grouped under `sources/`; Tool, Command, and Computation References
are grouped under `tools/`; Concepts are grouped by subject.

A Tool documents an installed package. Command and Computation References describe
**sanctioned executions**, approved ways to run a program or calculate a result. The
record identifies how to run the operation and how to check its result. That check
against observed evidence is **attestation**. Their resource URLs match ordinary source
References. Reproduced runtime output remains evidence in the invoking task's history.

## Tree selection and policy

The **knowledge root** is the directory containing the tree's top-level `index.md`.
A filesystem hook is client code that reports the workspace containing your current
directory. The knowledge tools select their root separately. For project work,
pass `{workspace-root}/.agents/knowledge` explicitly on each call or configure the client
environment to select it. Changing directories alone leaves the default unchanged.

CLI `--root` and MCP `root` select an explicit knowledge root. Without an explicit root,
`SHMIT_KNOWLEDGE_ROOT` selects the tree; the fallback is `${HOME}/.agents/knowledge`. A directory
document path resolves to its `index.md`. MCP document paths can be root-relative or absolute within
the selected tree.

To check which documents an existing tree contains, set `tree` to its root and run

```bash
knowledge-cli search --root "$tree"
```

Each row gives a path relative to that root. If the index is missing or out of date,
follow [Validation and publication](#validation-and-publication). If the list is
unexpected, check the selected directory before editing.

The root `index.md` contains the **policy**, the settings that control checks and scores.
**Confidence** measures support from citations. **Consistency** estimates the probability
that a Concept will remain unchanged over a chosen time span. **Connection** measures
how many expected relationships have answers. **Investment** combines these measures
to help an author decide where to spend effort. The settings below show the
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

With `confidence.required: true`, a Concept with zero confidence fails validation.
A **tag** is a label on a document. Confidence measures how many subject tags on a
Concept appear on its cited References and includes support from linked Concepts.
Consistency uses revision history. In this example the model starts with assumptions
set by `alpha` and `beta`, measures time in days and looks ahead 30 days.
Investment combines confidence and consistency; `investment.connection.target` adds a connection
factor `F / max(A, T)`. A counts distinct applicable properties. F counts those with
every applicable direction answered. T is a positive minimum. At the development
target of three, two fully answered properties out of three yield 2/3. A fourth
unanswered property reduces that to 2/4. Extra links to a property add no credit.

Comparing revisions at a common evaluation time isolates changes in evidence, relationships and
revision history from elapsed time. A precise classification can reduce coverage. A correction adds
a revision and may reduce predicted stability. Review therefore checks the claims and the document
paths behind each assertion, including several document links that support the same subject, relationship and object. For runtime claims
it distinguishes component capabilities from observed execution. For metrics it distinguishes model
assumptions from policy choices.

`ontology.term_tags` selects `required` errors or `warn` warnings for unmatched tags. An omitted
setting disables that unmatched-tag report. A **term tag** describes a subject. Matching it to an ontology term gives
the evaluator a category or identity to use. A topic's `ontology.ttl` applies to that
directory and its descendants. [Module scope](knowledge-format.md#module-scope)
explains how the evaluator selects shared rules, checks requirements and derives facts.

## Validation and publication

`knowledge-cli validate --root <tree-root>` and MCP `knowledge_validate` validate the complete tree
and publish its root `index.json`. Markdown and Turtle files remain the source of the knowledge.

A **fingerprint** records enough information to tell whether an input has changed.
The validator builds a temporary **candidate**, the proposed next index. **Atomic
publication** replaces the old file in one step so a reader sees a complete version.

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

## Knowledge changes

The `shmitty-knowledge` skill selects an operation based on the goal.
Retrieval follows an existing explanation to its evidence.
Development incorporates new evidence or records a question. Maintenance diagnoses existing
material. Setup establishes the root and publishes its initial index.

Development starts with the subject and the question. The author distinguishes a category from a
particular member and chooses which document owns each claim. For example, a managed host can
have one **Subject Concept**, the authoritative account of that host, and separate
explanations of identity and package inventory. A host requirement is evaluated once across those documents. Their confidence remains local.

The author identifies persistent sources before creating derived records. A matching normalized ordinary source URL selects the existing
Reference for revision. Tools and sanctioned executions can share that URL with the ordinary source
Reference.

Source-faithful detail enters References. Supported interpretation enters Concepts. Index tables of
contents, topical tags, term tags, ontology modules, and links change with the affected documents.
Meaningful Concept revisions append a history timestamp. External Reference revisions check the external
resource when access is available and preserve the last verified content when it is unavailable.

The author carries the affected paths, expected assertions and questions into verification.
Complete-tree validation publishes the index. A missing, incompatible or stale index requires
publication before indexed reads can resume. When validation fails, the previous index remains in
place. Source findings guide repairs. After publication the term, fact and requirement reports
show how the evaluator interpreted the change. A matching immediate child can satisfy a parent
requirement without asserting an ontology fact.

Measurements guide diagnosis. For example, a high connection score can reflect omitted questions
and a high consistency score can reflect missing revision history. Document verification, connections,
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

**Frontmatter** is the metadata block at the start of a Markdown file.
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
with verification, connection, confidence, investment, and ontology reports.
