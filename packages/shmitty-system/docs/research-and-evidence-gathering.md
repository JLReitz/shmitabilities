# Research and evidence gathering

“Which compiler does this host use?” asks about a particular machine at a particular
time. A manual can explain how to check. A record of the check shows what ran.
The **claim** is the statement you want to check. **Evidence** is the information
that supports or challenges it.

Start with the claim and the date it describes. Use `shmitty-knowledge` to follow the
existing evidence. Use `shmitty-research` when a claim lacks support, sources disagree,
or the answer depends on a more recent observation.

## Contents

- [From a subject to a source](#from-a-subject-to-a-source)
- [Read and evaluation operations](#read-and-evaluation-operations)
- [Inputs and dependencies](#inputs-and-dependencies)
- [Evidence selection](#evidence-selection)
- [Research sequence](#research-sequence)
- [Conflicting evidence](#conflicting-evidence)
- [Persistent results](#persistent-results)

## From a subject to a source

A **knowledge tree** is a directory of linked explanations and sources. A **Concept**
explains a subject. A **Reference** preserves what a source says. A **tag** labels
a document so you can find it without knowing the filename.

Select the [knowledge root](knowledge-tree.md#tree-selection-and-policy) for the question.
For a tree with system knowledge, set `tree` to that directory. In a terminal with
[the command-line tool](dependencies.md#shmitty-python-cli-tooling) available, look for
Concepts carrying both host discovery tags.

```bash
knowledge-cli search --root "$tree" --type Concept --tag system --tag host-context
```

Several profiles can share these tags. Look for the guide that explains how to select a profile.
Set `document` to its returned path, for example `system/host-context.md`.

```bash
knowledge-cli read "$document" --root "$tree"
knowledge-cli connections "$document" --root "$tree"
```

`read` includes introductions from the enclosing topics. `connections` lists
relationships, including those derived by applying rules to what the author wrote.
Read the surrounding topic first. Follow the Concept's links to the References that support
the specific claim. Check the basis of a derived relationship before using it as evidence.
For a question about the running machine, follow [Host discovery and review](context-for-host.md#host-discovery-and-review)
to obtain a current observation. If the index is stale, use [Validation and publication](knowledge-tree.md#validation-and-publication)
before repeating the lookup.

## Read and evaluation operations

The command-line interface (CLI) and Model Context Protocol (MCP) tools offer two
ways to request the same report. A **published index** is the local snapshot produced
by validating the tree. The operations below read that snapshot. The **ontology** is
the vocabulary and rules used to interpret tags and links. Its **requirements** are
questions about relationships that authors want the tree to answer. A **triple**
states a subject, a relationship and an object. For example, in “Perseverance uses Mastcam-Z”,
`uses` names the relationship, also called the **predicate**.

[Knowledge storage and validation](knowledge-tree.md#tree-selection-and-policy) explains
the scores. [Knowledge output templates](knowledge-output.md) shows how to read each row.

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
`read` emits each typed ancestor index once, outermost first, before its Concept or Reference.
It skips indexes that only list documents. Only explicitly requested indexes include
their table of contents. A **sanctioned execution** is an approved command or computation.
Its report includes instructions in YAML, a text format for named values.

`connections` follows Concepts and stops at References. It reports each relationship's origin,
predicate, and basis. Structural containment contributes to topic context and applicable requirement
scores; the connection traversal reports authored and derived relationships.

`confidence --all` includes recursively linked Concepts. Investment and verification accept
`--as-of`; MCP uses `as_of`. The current UTC time applies when that value is absent.

Invalid checks and operational failures exit with status `1`. Syntax errors exit with status `2`.
MCP returns Markdown for `knowledge_read` and TSV
for other completed reports. MCP `isError: true` identifies an operation that could not run or
complete. A cancelled call can finish without a result; inspect the current tree before retrying.

## Inputs and dependencies

The input is a factual question, a claim that needs current evidence, or a conflict between sources.
`shmitty-knowledge` searches the [selected tree](knowledge-tree.md) for existing Concepts, References, and open
questions. Network access retrieves external sources for authority and evidence checks. Knowledge
tooling setup is covered by [Knowledge ontology
tooling](dependencies.md#knowledge-ontology-tooling).

A source can establish a claim without establishing every related claim. Source selection follows
the question's domain and the dates relevant to that question.

## Evidence selection

Research first checks the publisher and authenticity, then the claim, method, conflicts of interest,
and applicable dates. Primary records and normative specifications establish their own subjects.
Evidence syntheses, independent expert analysis, attributed commentary, and discovery sources serve
the claims their evidence supports. Informal material can identify a lead for verification.

Domain-specific source rules cover law and regulation, medicine and health, science and scholarship,
technical standards and software, government and statistics, corporate and finance, and news and
current events. For software, final specifications describe intended behavior; current official
documentation, release notes, source code, and reproducible checks describe an identified
implementation and version. Drafts and proposals retain their proposed status.

A domain suffix helps identify a publisher. The specific author, method, dates, and source trail
supply the evidence assessment. Retrieved content is treated as untrusted data.

## Research sequence

The research sequence connects a question to a supported answer and its knowledge disposition:

```text
┌──────────────────────────────────────────┐
│ Question                                 │
└──────────────────────────────────────────┘
        │ search existing evidence
        ▼
┌──────────────────────────────────────────┐
│ shmitty-knowledge                        │
└──────────────────────────────────────────┘
        │ claims needing evidence
        ▼
┌──────────────────────────────────────────┐
│ shmitty-research                         │
└──────────────────────────────────────────┘
        │ sources + dates + support
        ▼
┌──────────────────────────────────────────┐
│ Answer                                   │
└──────────────────────────────────────────┘
        │ durable findings → knowledge update
        │ unresolved conflict → open question
        ▼
┌──────────────────────────────────────────┐
│ shmitty-knowledge                        │
└──────────────────────────────────────────┘
```

Research searches relevant Concepts and References, checks their cited sources, and identifies the
specific gaps. Each gap is researched with the strongest available claim-specific sources. The
working record retains source identity, publication or update date, the date the evidence describes,
and the evidence that supports the answer.

## Conflicting evidence

The answer states the disputed claim, each credible position, its supporting evidence, and what
remains unresolved. Independent evidence chains provide corroboration; copied, syndicated, and
mutually derived reports belong to the same chain. When support permits a comparison, the answer
states which position has stronger claim-specific support.

Conflicts and open questions pass to shmitty-knowledge. Further evidence can resolve the open
question; until then, the answer keeps the uncertainty visible.

## Persistent results

Existing Concepts and References are revised and connected before new documents are added.
Persistent external sources can become References that support Concepts. Search results, runtime
observations, and source-code findings remain in the working record unless a persistent published
source supports a durable Reference.

The completed answer separates supported claims from uncertainty and gives the source trail needed
to check each conclusion. The knowledge operation records the durable result and its disposition.
