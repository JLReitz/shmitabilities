# Knowledge output templates

Start with the question behind the report. To find which camera a rover uses, search
for the rover, read its explanation and inspect its connections. To check why a connection
appears, compare the tags, facts and questions in the [ontology reports](#ontology-reports).

A **knowledge tree** is a directory of explanations and their sources. The
`knowledge-cli` command-line tool reads its validated index, a local snapshot of those
documents. A client using the **Model Context Protocol** (MCP) calls a
[named tool](client-integration.md#knowledge-mcp-tools) to get the same report as text.
[Research and evidence gathering](research-and-evidence-gathering.md#read-and-evaluation-operations)
pairs each command with its tool.

Read a template as a sample of the output layout. Braces mark values that change.
**TSV** means tab-separated values. The first line names the columns. Each following
line is a row with literal tabs between cells. A listing with zero matches still prints
its header. An embedded tab or logical newline becomes one space. Literal backticks survive.

## Contents

- [Process outcomes](#process-outcomes)
- [Validation and verification](#validation-and-verification)
- [Reading documents](#reading-documents)
- [Discovery and scoring](#discovery-and-scoring)
- [Ontology reports](#ontology-reports)

## Process outcomes

A shell receives the report on **standard output** (`stdout`), diagnostics on
**standard error** (`stderr`) and a number called the **exit status**. Read the status
first. For status 1, the output stream tells you whether a check found invalid content
or the command itself failed.

Complete reports go to stdout. A successful operation exits 0, including warnings alone.
An invalid tree or document returns a complete report and exits 1. On operational failure
stdout stays empty and stderr gives the cause. Correct the cause and retry. The exit is 1.

```text
knowledge-cli: {diagnosis}
```

Invalid syntax exits 2 with empty stdout and usage on stderr. Help prints usage and options
on stdout and exits 0. The MCP transport reserves stdout for protocol messages.

```text
usage: knowledge-cli {command-and-options}
knowledge-cli {command}: error: {diagnosis}
```

## Validation and verification

Use `validate` after changing source files. It checks the whole tree and attempts to
publish a replacement index, called the **candidate**. Use `verify` to inspect findings
for selected documents against a current index. A **finding** names a problem and
where it occurred. [Validation and publication](knowledge-tree.md#validation-and-publication)
covers recovery when the index is stale.

Validation emits zero or more findings and one final row. The final two cells are empty.
The outcome is `published` or `invalid`. An invalid candidate leaves the previous index intact.

```text
document	field	severity	message
{path}	{field}	{severity}	{message}
result	{outcome}	{empty}	{empty}
```

Verification repeats this table for each input in order. The final finding row repeats as
needed. Warnings use `warning` for the field. Any error makes that document `invalid` and
the batch exits 1. Otherwise the document is `valid`.

```text
field	value
document	{absolute-path}
evaluated	{timestamp}
result	{valid-or-invalid}
{field}	{message}
```

## Reading documents

A **Concept** explains a subject. A **Reference** preserves source information.
A **Declaration** is a Reference that records a user's own words. An **ancestor**
is an enclosing topic. Its **abstract** is the introductory text above its contents.

Each Concept starts a Markdown section. Ancestor sections come first, outermost to innermost,
once per request. A blank line separates sections. Explicitly requested indexes append the
separator and contents shown here. Other sections end after the body.

```text
# /{path}
**Tags:** {comma-separated-tags}
{body}
---

{contents}
```

An external Reference includes the resource URL. A Declaration displays
`**Declaration:** {id} · {attribution} · {timestamp}` in its place after both ancestor
Concept abstracts. A **sanctioned execution** is an approved operation with instructions for running it
and checking the result. Only these References include the Execution block.
[Client integration](client-integration.md#knowledge-mcp-tools) describes the YAML fields.

````text
# /{path}
**Tags:** {comma-separated-tags}
{resource}
**Execution:**
```yaml
{execution-metadata}
```
{body}
````

An explicitly requested navigation index supplies its available content.

```text
# /{path}
{content}
```

## Discovery and scoring

Search lists matching documents. The `type` distinguishes explanations from sources.
The `subtype` gives a more specific role when one exists. The `tags` are labels used to
find or classify the document. Use the `document` path in a read request.

```text
document	type	subtype	tags	title
{path}	{type}	{subtype}	{tags}	{title}
```

A connection row describes one **edge**, a directed relationship. Read it as
`source → predicate → target`. The predicate names the relationship. The origin says
whether it was authored or derived. The basis identifies the link or rule behind it.
The last columns describe the destination and shared labels. Consumers migrating from the earlier layout can select columns by
heading and drop the former depth column. Different paths can reach the same target.

```text
source	target	origin	predicate	basis	type	shared_tags
/{source}	/{target}	{origin}	{predicate}	{basis}	{target-type}	{tags}
```

**Confidence** measures citation support. The report lists the requested Concept
and linked Concepts in scope.

```text
concept	confidence
/{path}	{score}
```

**Investment** combines confidence with **consistency**, the estimated probability
of remaining unchanged, and optionally **connection**, the fraction of expected
relationships fully answered under the [tree policy](knowledge-tree.md#tree-selection-and-policy).
`applicable` counts distinct properties, `fulfilled` counts those with all required
answers and `open` counts the rest. `qualifying_links` counts distinct qualifying
links. Several links can answer the same property. The report omits `target` and
`connection` when connection scoring is disabled.

```text
field	value
concept	{absolute-path}
evaluated	{timestamp}
confidence	{score}
consistency	{score}
applicable	{count}
fulfilled	{count}
open	{count}
qualifying_links	{count}
target	{target}
connection	{score}
investment	{score}
```

## Ontology reports

An **ontology** defines categories and relationships. Use these reports together to
trace a claim from the document to its interpretation. In the
[rover example](knowledge-format.md#ontology-modules), Perseverance uses Mastcam-Z.

| Report | Question | Rover result |
|---|---|---|
| `ontology terms` | How did the tool interpret each tag? | `Rover` matches a class and `Perseverance` matches an individual. |
| `ontology facts` | What relationship follows? | The link asserts `Perseverance uses MastcamZ`. An inverse rule derives `MastcamZ usedBy Perseverance`. |
| `ontology requirements` | Which document answers each question? | The outbound row names the camera and the inbound row names the rover. |

A **class** is a category. A **term** is a named item in the ontology. Its full
identifier is an **IRI**, an internationalized resource identifier. The `kind` column
distinguishes classes, properties and named individuals. The `match` column explains
how a tag selected that term, for example by its local name `Rover`.

```text
concept	tag	term	kind	match
/{path}	{tag}	{iri}	{kind}	{match}
```

A **triple** has a subject, a predicate naming the relationship and an object.
Each triple appears once. An **asserted** fact comes from a qualifying document link.
An **inferred** fact follows from a rule. Authored evidence takes precedence and includes every originating
link. With only inferred evidence the link cell is empty. Removing the final supporting link
leaves an inferred row only if independent inference still establishes the fact.

```text
subject	predicate	object	source	link
{subject}	{predicate}	{object}	asserted	{originating-links}
{object}	{inverse}	{subject}	inferred	{empty}
```

A **requirement** tracks the questions attached to a relationship. Each row belongs
to the Concept in the first column. `class` identifies the starting category, called
the domain. `filler` identifies the destination category, called the range.
An **outbound** row asks where the link goes. An **inbound** row asks where it came
from. The `link` cell names the other document. An empty cell means the question is
open. Each answer gets a row. A property counts as fulfilled once every applicable
direction has an answer.

```text
concept	class	property	filler	direction	link	question
/{path}	{class}	{property}	{filler}	{direction}	{link}	{question}
```
