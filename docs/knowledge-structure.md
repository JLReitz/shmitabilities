# Knowledge structure

A knowledge root is the filesystem boundary of one knowledge tree. Markdown knowledge documents are graph nodes. A directed document link is a connection. The filesystem still supplies the storage hierarchy and the immediate containment relationship of each topic.

```text
knowledge root
├── index.md             navigation and policy
├── ontology.ttl         shared ontology module
├── sources/             source faithful References
│   └── <domain>/index.md
├── tools/               Tool, Command, and Computation References
│   └── <tool>/index.md
└── <topic>/             Concept hierarchy
    ├── index.md         topic Concept
    ├── ontology.ttl     topic ontology module
    └── <concept>.md
```

The Topic Concept at `<topic>/index.md` describes the topic in its abstract. Its table of contents lists each immediate consumable child. The filesystem defines a structural connection from that Topic Concept to each child; the table of contents is the readable serialization of that set. The CLI verifies exact membership. A malformed immediate Markdown child is reported rather than silently omitted. Ontology files, logs, and navigation indexes are support artifacts, not graph nodes.

`read` adds ancestor abstracts for a requested Concept or Reference. For References, the ancestors come from the containing `sources/` or `tools/` hierarchy. `connections` follows authored and ontology-derived document relationships through Concepts and stops at References. Its rows expose depth, source, target, origin, predicate, basis, type, and shared tags. Structural containment stays internal to operations that use context, requirements, confidence, or investment. A qualifying immediate structural child can fulfill a Topic Concept's connection requirement and raise its investment, while the child receives no corresponding structural contribution. Ontology facts remain available in the ontology report.

## Validated index

`index.json` is the root-local result of complete-tree validation. Markdown and Turtle files remain
authoritative. The index stores reusable parsed values, validation results, graph values, and
ontology snapshots together with the fingerprints that determine them.

A **source fingerprint** identifies the bytes and path state of one Markdown or Turtle source. A
**component fingerprint** identifies one derived input such as metadata, tags, links, structure,
history, or ontology reasoning content. A **validation unit** stores one reusable result and the
source or component fingerprints that determine it. A **freshness gate** compares every stored
fingerprint with the current tree before an indexed operation returns a result.

The index contains these capability-level records:

- Format, parser, evaluator, and root-policy identifiers select compatible reusable values.
- Source records contain content hashes and directory-inventory inputs. File size and modification
  time can reject a changed source early; the content hash proves byte equality.
- Parsed-document records contain normalized frontmatter, extracted links, identity, tags, and
  structural relationships. Body text and index-separator state remain command-scoped. A stored
  record with the same content hash and parser format stays lazy during catalog construction.
- Source records retain the complete source content hash for exact source identity, unchanged
  record reuse, byte-identical move reuse, and the final publication freshness check.
- Document records contain the path, type, subtype, title, semantic inbound and outbound links,
  connection score, and confidence score. Inbound and outbound links are the semantic graph edges.
  The tag-to-files map stores tag lookup separately.
- Validation units contain findings and their direct or dynamically discovered dependency keys.
- Ontology scope snapshots contain a kind, endpoints, structural source, mergeable terms, facts,
  requirements, qualifying links, and the component and upstream-result dependencies that
  determine them.

Consistency and investment scores depend on the requested evaluation time and remain runtime
values. An explicit `as_of` selects that time; the current UTC time applies when `as_of` is absent.

### Complete-tree validation

`knowledge-cli validate [--root <tree-root>]` and `knowledge_validate({root?})` validate every
consumable document and publish the root `index.json`. An explicit root takes precedence. An
omitted root selects `SHMIT_KNOWLEDGE_ROOT` when set, then `${HOME}/.agents/knowledge`.

Validation discovers the tree once. A command-scoped document cache owns every Markdown parse for
that command: catalog construction requests only new or changed non-support documents, so an
unchanged persisted record stays lazy until a later phase requests its body. Every downstream phase
receives that same cache, including ontology preparation, verification, and index-candidate
construction. A successfully parsed path is therefore parsed at most once per command, however many
phases consume it. Catalog construction and scoped ontology construction
exclude support indexes and logs; policy and tag checks still request the root `index.md` through
the same cache when they consume its declarations.

Validation compares metadata, tag, link, structure, history, path, directory-inventory, and
ontology fingerprints, then rebuilds each affected validation unit and its transitive dependents.
Added, removed, and moved documents enter the same dependency path through their source path and
containing-directory inventory. The complete source content hash remains available for exact
source identity and final publication freshness even when component fingerprints preserve
unchanged derived values.

One complete-tree evaluation produces every publication input. It builds the catalog, calls
`evaluate_ontology` once, builds one semantic graph, computes one confidence result, verifies every
consumable document, and, when no finding has error severity, builds one complete index candidate.
Validation consumes that evaluation directly; the candidate and the findings it publishes come
from the same runtime snapshot, persistent scopes, semantic graph, and confidence result. An
invalid evaluation carries findings and no candidate.

A module byte change whose canonical fingerprint stays equal rebuilds no scope. A canonical
vocabulary change rebuilds term and reasoned scopes in each affected module union. A canonical
reasoning change rebuilds reasoned scopes while term-only scopes keep their values. Rebuilt scopes
request their endpoint documents directly from the command cache rather than walking the complete
Markdown tree. Reused scopes keep their persisted records without constructing a live ontology
context.

Ontology evaluation discovers five scope kinds from the catalog. A **concept** scope records one
Concept's term matches. An **intrinsic-context** scope records the intrinsic facts and
requirements from one Concept's module chain and tag assertions. An **authored-link** scope
records the facts, requirements, and qualifying links of one directed authored link. A
**structural-link** scope records the requirements and qualifying links of one topic-to-child
containment relation. A **reachable-chain** scope records derived facts between two Concepts that
an authored path connects without a direct link.

Each scope key starts with its kind and a colon. Component dependencies name the exact tags, links,
or structure input that determines the scope. Upstream dependencies name the result fingerprint of
a lower stage: intrinsic-context depends on its concept scope, link scopes depend on their endpoint
intrinsic-context scopes, and reachable-chain depends on the concept scopes and authored-link
scopes on its path. A stored scope is reused only when its kind, endpoints, structural source,
complete component dependency tuple, and complete upstream-result dependency tuple match. Scope
dependencies use component fingerprints and canonical ontology hashes rather than the complete
Markdown source hash, so unrelated prose preserves reuse. Rebuilt and reused scopes merge into one
runtime snapshot with the same terms, facts, requirements, and qualifying links as a cold
evaluation. `build_snapshot` remains a compatibility wrapper that evaluates the same cold scope
pipeline with no stored values.

A **command-scoped ontology context** owns one sorted module set's shared, EL, and RL views, its EL
and RL profile checks, one query-only EL reasoner session, cached normalized EL query results, and
its RL closures. The context cache keys each context by the sorted module path tuple. Tag matching
uses an endpoint's local module chain, so a sibling topic's terms do not resolve a tag on the
endpoint. Cross-endpoint reasoning uses the sorted union of the participating endpoints' chains.
Context preparation failures are cached and returned to every dependent scope. The cache disposes
each reasoner session once when the command exits, including error and interruption paths.

An **intrinsic closure** expands one module union with the complete batch of named-individual class
assertions that its scope supplies. An **authored closure** clones the intrinsic result, adds the
authored property assertions whose link endpoints qualify, and expands once. Structural scopes and
scopes without authored assertions read the intrinsic closure directly. The result records the
module graph, intrinsic assertions, authored assertions, and derived delta separately. Facts are
therefore classified as asserted or derived from their input stage, independently of the final
graph contents. Staged evaluation produces the same membership, subproperty, inverse, equivalent
class, intersection, property-chain, structural-link, and SOSA results as direct cold evaluation.

### Semantic graph

One **semantic graph** holds every document relationship available to a command. An edge names its
source document, target document, predicate, origin, and basis. The graph takes three inputs: parsed
authored body links, stated ontology facts, and reachable OWL 2 RL results from the ontology scopes.

- An authored body link creates a `links` edge with basis `Markdown link`.
- A fact with link provenance creates an ontology edge. Its basis is `ontology assertion` when
  stated and `OWL 2 RL` when derived.
- A stated fact without link provenance joins the documents that tag its named individuals.
- A derived fact without link provenance joins its reporting scope endpoints, or the documents that
  tag its named individuals.
- Domain and range compatibility without a link or fact creates no edge.
- A class tag classifies its document. A named-individual tag identifies the document node as that
  individual.
- Table-of-contents entries and structural-link scopes supply containment only. They create no
  edge.

Edges are unique and sorted by source, target, origin, predicate, and basis. Connection collection
traverses the graph breadth first from the requested Concept, emits each reached Concept's edges
once, and stops at References. Validation builds one graph from its shared ontology evaluation and
passes it to verification and index construction. Graph construction and traversal never enumerate
Concept pairs.

Validation serializes the evaluated candidate beside `index.json`. It compares the candidate's
complete fingerprint set with the tree immediately before same-directory atomic replacement. An
invalid document, invalid finding, failed evaluation, failed final comparison, interrupted
operation, or other failure retains the last published index; temporary candidate state is not a
valid index.

### Confidence result

One command-level confidence result holds a score or error for every Concept. It takes the parsed
catalog and the complete semantic graph as its inputs, so it reads document types, term tags, and
Reference tags from parsed records and never reparses a Reference.

Each Concept score combines its citation coverage with the average score of the Concepts its edges
target. Coverage is the fraction of the Concept's term tags shared by its linked References. The
evaluation visits Concepts in sorted path order, caches each completed score or failure by path, and
excludes a link whose target is on the active evaluation path. A failure in a Concept or in any
score it consumes remains an error.

Validation and index-candidate construction consume the same result. The published
`DocumentRecord.confidence` comes from the result validation consumed. A later command reuses that
value when the Concept's tags, Reference targets and their shared term tags, and Concept edge
targets match the published records. A changed input rebuilds that Concept and every Concept whose
linked score depends on it, including members of a cycle.

### Indexed operations

`read`, `search`, `connections`, `confidence`, `investment`, `verify`, and the ontology reports use
the same freshness gate in the CLI and MCP server. Each operation checks every fingerprint stored
in `index.json`, including fingerprints outside the requested result. It then reads only the index
records required for that result.

A missing index returns a missing-index error that directs the caller to validation. Any mismatch
returns a stale-index error that identifies the stale fingerprint key, expected value, and observed
value. Indexed operations return neither a partial result nor a directly evaluated fallback.

`verify` reports stored validation findings for the requested documents. `validate` is the only
operation that creates or refreshes `index.json`.

The path relative to the knowledge root identifies a document. Moving a document changes that path ID while preserving the Reference's semantic type, subtype, resource, and content. Incoming links must be updated when a document moves. Repository examples use the current `sources/` and `tools/` paths.

## Topic modeling workflow

Start a topic by creating its Concept `index.md` and local `ontology.ttl`. The index's `topic_tag` names one class declared in that module. A nested topic class has a Shared subclass axiom pointing to its immediate parent topic class. Give every Concept at least one tag that matches a class, property, or named individual in its effective ontology. Ontology terms match by exact label, then IRI local name; a repeated `sk:plainTag` annotation on the ontology declares an intentional retrieval-only tag. The root index's `ontology.term_tags` setting selects required errors, warnings, or no unmatched-tag check.

Give a class a meaningful axiom or requirement when it changes inference or documentation obligations. Use a plain tag for a retrieval category without those effects. Model an unanswered relationship question as an open existence requirement: the missing fulfilling connection appears in `ontology requirements` and reduces connection investment. Creating a placeholder Concept for the missing answer would instead satisfy the requirement and hide the gap.

The CLI evaluates each Concept against the root and its ancestor topic modules. For a relationship between Concepts, the directly participating endpoints select the ontology views. Shared axioms enter both profile checks; Requirement axioms enter the OWL 2 EL view; Inference axioms enter the OWL 2 RL view. A Concept's tags resolve against its own module chain, while a cross-topic operation prepares the union once for reasoning. Authored Concept links can assert property facts. Derived facts can appear in `connections` with their origin and basis, while structural topic children remain separate and can contribute only to the parent topic's investment. One intrinsic RL closure prepares the module union and named-individual membership. Each distinct authored link batch then expands from a clone of that intrinsic result.

## Distributed ontology

The root index selects unmatched tag reporting through `ontology.term_tags`:
`required` makes unmatched term tags verification errors, `warn` reports them
as warnings, and an omitted value disables that report. Ontology terms match
first by label, then by IRI local name. A vocabulary ontology can annotate
intentional plain tags with repeated `sk:plainTag` string literals using
the `sk:` prefix mapped to `urn:shmitty:knowledge:`; plain tags are considered after
ontology terms. A Concept still needs at least one ontology term tag even when
unmatched tag reporting is disabled.

`ontology.ttl` at the root supplies shared terms across the tree. A topic's
`ontology.ttl` adds terms and axioms for that topic and its descendants. The
CLI selects modules by the endpoint documents' containing topics; an authored
link joins only the effective ontologies of its two endpoints. It never loads
unrelated sibling modules or follows `owl:imports`.

Entity declarations and labels enter both views as Shared vocabulary. Each
other logical Turtle axiom has an `owl:Axiom` annotation with
`sk:role` set to `Shared`, `Requirement`, or
`Inference`. The loader puts Shared axioms in both reasoning views, joins
Requirement axioms for OWL 2 EL checks, and joins Inference axioms for OWL 2 RL
checks. RDF list and restriction triples travel with their annotated axiom.
Repeated axioms keep the same role across modules; a conflicting role stops
validation. The source path remains available in conflict diagnostics.

The `topic_tag` frontmatter field designates a topic Concept's class. That
class is declared in the topic's own module. Nested topic classes have an
authored Shared subclass relationship to their immediate parent topic class.
Top-level topics have no parent class because the root index is navigation and
policy rather than a topic Concept.

Ontology validation uses the Python RDF and OWL packages and the packaged
HermiT JAR. [Ontology dependencies](dependencies.md#knowledge-ontology-tooling)
lists installation and verification commands.

## Ontology evaluation measurements

Set `SHMIT_KNOWLEDGE_TIMING_LOG` to a file path to append one JSON object after each measured
operation. Each object names the measurement, its elapsed seconds or count, and the active ontology
scope when available. The logger flushes each object so an interrupted command retains completed
measurements. It does not change command reports or validation results.

The measurements separate work by the component that performs it. A measurement has a stable name,
an optional scope, and either elapsed seconds or a count of one event.

- Document parsing: `markdown_parsing` times each completed parse. `document_cache_miss` and
  `document_cache_hit` count each request to the command-scoped document cache. Parsed paths equal
  misses in one command because every later request for the same path is a hit.
- Ontology preparation: `ontology_view_cache_hit` and `ontology_view_cache_miss` count module-view
  preparation. `ontology_term_index_cache_hit` and `ontology_term_index_cache_miss` count term
  index preparation. `ontology_context_cache_hit` and `ontology_context_cache_miss` count prepared
  effective contexts. `ontology_view_loading`, `profile_checking`, and `hermit_construction` time
  the view load, profile check, and reasoner session that a context miss performs.
- Reasoning: `intrinsic_closure_cache_hit` and `intrinsic_closure_cache_miss` count intrinsic OWL
  RL closures. `authored_closure_cache_hit`, `authored_closure_cache_miss`, and
  `authored_closure_skipped` count authored expansions; a structural or intrinsic scope with no
  authored assertions skips expansion. `owl_rl_expansion` times each expansion, and `hermit_query`
  times each entailment query.
- Scope evaluation: `ontology_scope_discovered` counts each discovered scope by kind.
  `ontology_scope_reused` and `ontology_scope_rebuilt` count persisted values reused and rebuilt by
  kind. `ontology_scope_rebuild_reason` names the scope and one reason: `absent`, `key-changed`,
  `kind-changed`, `endpoints-changed`, `structural-source-changed`, or `dependencies-changed`.
  `ontology_dependency_changed` names each dependency key whose fingerprint differs from the
  persisted scope.
- Downstream evaluation: `tree_evaluation_build` counts complete-tree evaluations,
  `semantic_graph_build` counts semantic graph constructions, and `confidence_result_build` counts
  command-level confidence results. `confidence_concept_evaluated`, `confidence_concept_reused`,
  and `confidence_concept_error` count per-Concept outcomes. `index_publication` records
  `published`, `invalid-retained`, or `failure-retained`.

Use elapsed totals to attribute validation time. Count measurements prove that one semantic input
set is prepared and consumed once. Treat phase attribution as a source-supported hypothesis until a
representative command produces these measurements.

The CLI is implemented in `packages/shmitty-system/bin/knowledge_cli/`. Filesystem behavior maps to
`packages/shmitty-system/tests/test_structure.py`; validated index behavior maps to
`packages/shmitty-system/tests/test_knowledge_index.py`; ontology context reuse and staged
cold-equivalence behavior maps to `packages/shmitty-system/tests/test_ontology_contexts.py`;
persisted scope discovery and reuse maps to
`packages/shmitty-system/tests/test_ontology_index.py`; scope mutation selectivity maps to
`packages/shmitty-system/tests/test_ontology_scope_snapshot.py`; the unified evaluation transaction,
canonical cold and indexed publication, atomic replacement, and failure retention map to
`packages/shmitty-system/tests/test_index_validation.py`; semantic graph
relationships, provenance, duplicate elimination, and traversal order map to
`packages/shmitty-system/tests/test_connection_graph.py`; the confidence result and selective score
invalidation map to `packages/shmitty-system/tests/test_confidence_result.py`; MCP parity maps to
`packages/shmitty-system/tests/test_mcp.py`. Install
[Knowledge ontology tooling](dependencies.md#knowledge-ontology-tooling), then run
`python3 -m pytest packages/shmitty-system/tests` from the repository root.

The structural acceptance harness is `packages/shmitty-system/tests/structural_acceptance.py`. It
copies a preserved knowledge fixture to an isolated work directory, applies the repository overlay,
and runs cold, unchanged-warm, selective-warm, invalid, and interrupted validation. It compares
canonical index values, aggregates the measurements above, runs the staged-closure oracle cases, and
writes JSON evidence. [Structural semantic-work acceptance](knowledge-validation-acceptance.md)
records one gate result on the preserved fixture.
