# Structural semantic-work acceptance

**Result:** canonical equality passed for every required comparison. The cold run parsed 429 documents once each after 26596 cache requests; one semantic graph and one confidence result served the command; 17 OWL RL expansions and 17 HermiT constructions completed the cold evaluation. Invalid and interrupted runs retained the prior published index. Timing is diagnostic and has no pass threshold.

## Fixture

The gate copied the preserved fixture at `/home/jensen/workspace/shmitabilities/.agents/migration/staged-root` to an isolated work tree. The overlay at `packages/shmitty-system/tests/fixtures/structural-acceptance/overlay` supplies the two confidence remediation links defined by the predecessor support-document task; no other source file changed.

| Artifact | Files | Markdown | Turtle | SHA-256 |
| --- | --- | --- | --- | --- |
| source fixture | 460 | 443 | 16 | sha256:cbacfb8af651b80fcd85f874479a4372187daec7af0a0e0fc042db20c014c895 |
| overlay | 2 | 2 | 0 | sha256:549c0aef4126341c944223de94a66f6f6d480e31d1f0f546131ec49268ef6238 |
| isolated gate fixture | 460 | 443 | 16 | sha256:07587f721fc08105441a3a365db29cb3e3864c1a45ddafb505fa2d823967756d |

The isolated tree contains 52 Concept and 376 Reference records. The source fixture is the preserved tree at `/home/jensen/workspace/shmitabilities/.agents/migration/staged-root`; the gate never reads or writes the live managed tree.

## Environment

| Item | Value |
| --- | --- |
| Captured | 2026-11-28T07:39:39.763108+00:00 |
| Platform | Linux-6.6.87.2-microsoft-standard-WSL2-x86_64-with-glibc2.39 |
| Machine | x86_64 |
| Python | 3.12.3 (main, Aug 31 2026, 10:18:26) [GCC 13.3.0] |
| Execution interpreter | /home/jensen/workspace/shmitabilities/worktrees/shmit-fxp.2/.venv/bin/python |
| rdflib / owlrl / JPype1 / PyYAML | 7.6.0 / 7.6.2 / 1.5.2 / 6.0.3 |
| HermiT JAR | .venv/hermit-packaged.jar |
| HermiT JAR SHA-256 | sha256:420d504d163ee1ce1a0082b212308344b018cc07c02195c8bc19218753e418be |
| CPU count | 32 |

## Gate procedure

1. Copy the fixture and apply the overlay to an isolated work directory.
2. Run cold validation with no previous index.
3. Run unchanged-warm validation with the cold index.
4. Append one valid term tag to `codex-sandboxing/protected-symlinks.md`, then run selective-warm validation with the warm index and a separate cold reference on the same changed tree.
5. Replace that Concept's tags with only its topical tag, run invalid validation, and verify the previous index.
6. Restore the selective tree, interrupt validation during document verification with SIGINT, and verify the previous index.
7. Compare canonical index values, aggregate operation counts, and record relative wall time. Run the staged-closure oracle cases.

```bash
.venv/bin/python packages/shmitty-system/tests/structural_acceptance.py --fixture /home/jensen/workspace/shmitabilities/.agents/migration/staged-root --baseline /home/jensen/workspace/shmitabilities/.agents/tasks/validate-spec-conforming-knowledge-support-documents/validation-timing-pre-infrastructure-fix.jsonl --report docs/knowledge-validation-acceptance.md
```

## Required runs

| Run | Tree state | Prior index | Wall seconds | Relative to cold | Measured phases | Result |
| --- | --- | --- | --- | --- | --- | --- |
| cold | original | none | 11.778 | 1.000x | 5.361 | published |
| unchanged-warm | original | cold | 6.543 | 0.556x | 0.936 | published |
| selective cold reference | selective | none | 11.781 | 1.000x | 5.316 | published |
| selective-warm | selective | unchanged-warm | 7.466 | 0.634x | 1.734 | published |
| invalid | invalid | selective-warm | 7.303 | 0.620x | 1.760 | invalid |
| interrupted | selective | selective-warm | 2.136 | 0.181x | 0.721 | interrupted |

Wall time includes interpreter startup and complete command work. Measured phases sum the timing-log seconds only. The interrupted run was terminated after the configured delay, so its wall time measures elapsed work before interruption rather than completed evaluation. The relative-to-cold column divides each run's wall time by the new cold run's wall time. It sets no threshold.

## Baseline comparison

Baseline evidence: `/home/jensen/workspace/shmitabilities/.agents/tasks/validate-spec-conforming-knowledge-support-documents/validation-timing-pre-infrastructure-fix.jsonl` (sha256:3bf1b1b4c3cca8125b998511858c2adf1a39173131adcbe66027aa90037213d4). The baseline is a partial run on a different fixture: it was interrupted after 254 completed ontology scopes, and its fixture contained 447 parsed Markdown paths and 54 Concepts against the isolated fixture's 443 Markdown files and 52 Concepts. Its totals are disclosed context, not a speedup measurement.

| Measurement | Baseline (partial, different fixture) | New cold (isolated fixture) |
| --- | --- | --- |
| Markdown parse events | 116686 | 429 |
| Ontology view loads | 1500 | 33 |
| OWL profile checks | 508 | 34 |
| OWL RL expansions | 521 | 17 |
| HermiT constructions | 508 | 17 |

The baseline recorded 414.155 seconds of measured phase work before interruption; the new cold run records 5.361 seconds of measured phase work and completes evaluation and publication. The baseline stopped after 254 completed ontology scopes and parsed 447 unique paths; the new cold run parsed 429 unique paths in the smaller isolated fixture. These absolute totals are context from a partial baseline run on different input; the gate states no baseline-relative speedup.

## Canonical output comparison

| Candidate | Reference | Index bytes | Semantic links | Confidence | Validation | Ontology | Parsed sources | Sources | Tag map |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| unchanged-warm | cold | equal | equal | equal | equal | equal | equal | equal | equal |
| selective-warm | selective-cold | equal | equal | equal | equal | equal | equal | equal | equal |
| invalid | selective-warm | equal | equal | equal | equal | equal | equal | equal | equal |
| interrupted | selective-warm | equal | equal | equal | equal | equal | equal | equal | equal |

Each comparison reads the published `index.json`; equal index bytes imply equal stored semantic links, provenance, confidence, validation units, ontology scope snapshots, parsed documents, and source fingerprints. The semantic-link value includes every inbound and outbound link with its origin, predicate, and basis.

## Published index identity

| Run | Index bytes SHA-256 | Prior index | Current index | Retained prior |
| --- | --- | --- | --- | --- |
| cold | sha256:bb091ded16b7798276847227bed2db213481da25466fe837aa22ef7d65506e59 | none | sha256:bb091ded16b7798276847227bed2db213481da25466fe837aa22ef7d65506e59 | no |
| unchanged-warm | sha256:bb091ded16b7798276847227bed2db213481da25466fe837aa22ef7d65506e59 | sha256:bb091ded16b7798276847227bed2db213481da25466fe837aa22ef7d65506e59 | sha256:bb091ded16b7798276847227bed2db213481da25466fe837aa22ef7d65506e59 | yes |
| selective-cold | sha256:03a875d3b769ad6b8d62206682d30c955c2a95df95a3c4943eab7719b20acee4 | none | sha256:03a875d3b769ad6b8d62206682d30c955c2a95df95a3c4943eab7719b20acee4 | no |
| selective-warm | sha256:03a875d3b769ad6b8d62206682d30c955c2a95df95a3c4943eab7719b20acee4 | sha256:bb091ded16b7798276847227bed2db213481da25466fe837aa22ef7d65506e59 | sha256:03a875d3b769ad6b8d62206682d30c955c2a95df95a3c4943eab7719b20acee4 | no |
| invalid | sha256:03a875d3b769ad6b8d62206682d30c955c2a95df95a3c4943eab7719b20acee4 | sha256:03a875d3b769ad6b8d62206682d30c955c2a95df95a3c4943eab7719b20acee4 | sha256:03a875d3b769ad6b8d62206682d30c955c2a95df95a3c4943eab7719b20acee4 | yes |
| interrupted | sha256:03a875d3b769ad6b8d62206682d30c955c2a95df95a3c4943eab7719b20acee4 | sha256:03a875d3b769ad6b8d62206682d30c955c2a95df95a3c4943eab7719b20acee4 | sha256:03a875d3b769ad6b8d62206682d30c955c2a95df95a3c4943eab7719b20acee4 | yes |

## Operation counts

| Measurement | cold | unchanged-warm | selective-cold | selective-warm | invalid | interrupted |
| --- | --- | --- | --- | --- | --- | --- |
| markdown_parsing | 429 | 429 | 429 | 429 | 429 | 135 |
| document_cache_hit | 26167 | 25556 | 26167 | 25560 | 25132 | 620 |
| document_cache_miss | 429 | 429 | 429 | 429 | 429 | 135 |
| ontology_view_loading | 33 | 33 | 33 | 33 | 33 | 32 |
| ontology_view_cache_hit | 462 | 443 | 462 | 444 | 444 | 63 |
| ontology_view_cache_miss | 18 | 18 | 18 | 18 | 18 | 17 |
| ontology_term_index_cache_hit | 593 | 412 | 593 | 416 | 416 | 35 |
| ontology_term_index_cache_miss | 18 | 16 | 18 | 16 | 16 | 14 |
| ontology_context_cache_hit | 105 | 0 | 105 | 1 | 1 | 0 |
| ontology_context_cache_miss | 17 | 0 | 17 | 1 | 1 | 0 |
| intrinsic_closure_cache_hit | 214 | 0 | 214 | 3 | 3 | 0 |
| intrinsic_closure_cache_miss | 17 | 0 | 17 | 1 | 1 | 0 |
| authored_closure_cache_hit | 0 | 0 | 0 | 0 | 0 | 0 |
| authored_closure_cache_miss | 0 | 0 | 0 | 0 | 0 | 0 |
| authored_closure_skipped | 122 | 0 | 122 | 2 | 2 | 0 |
| owl_rl_expansion | 17 | 0 | 17 | 1 | 1 | 0 |
| profile_checking | 34 | 0 | 34 | 2 | 2 | 0 |
| hermit_construction | 17 | 0 | 17 | 1 | 1 | 0 |
| hermit_query | 0 | 0 | 0 | 0 | 0 | 0 |
| scope_cache_miss | 0 | 0 | 0 | 0 | 0 | 0 |
| ontology_scope_discovered | 174 | 174 | 174 | 174 | 174 | 174 |
| ontology_scope_rebuilt | 174 | 0 | 174 | 3 | 3 | 0 |
| ontology_scope_reused | 0 | 174 | 0 | 171 | 171 | 174 |
| semantic_graph_build | 1 | 1 | 1 | 1 | 1 | 1 |
| confidence_result_build | 1 | 1 | 1 | 1 | 1 | 1 |
| confidence_concept_evaluated | 52 | 0 | 52 | 1 | 1 | 0 |
| confidence_concept_reused | 0 | 52 | 0 | 51 | 51 | 52 |
| confidence_concept_error | 0 | 0 | 0 | 0 | 1 | 0 |
| tree_evaluation_build | 1 | 1 | 1 | 1 | 1 | 1 |
| index_publication | 1 | 1 | 1 | 1 | 1 | 0 |

The cold run requested each document from the command cache 26596 times and parsed 429 of them; every later request was a hit. Unchanged-warm reused 174 ontology scopes and 52 confidence scores without a live ontology context or reasoner session. The selective change rebuilt 3 scopes, evaluated 1 Concept score, reused 171 scopes and 51 scores, and prepared 1 ontology context. Every run built exactly one semantic graph and one confidence result.

Elimination is measured inside the isolated fixture. Unchanged-warm reuses 174 of 174 scopes and 52 confidence scores, performs 0 OWL RL expansions and 0 HermiT constructions, and takes 6.543 s (0.556x of cold) with 0.936 s of measured phases. Selective-warm reuses 171 of 174 scopes, evaluates 1 Concept score, performs 1 OWL RL expansion, and takes 7.466 s (0.634x of cold) with 1.734 s of measured phases. Cold performs 17 OWL RL expansions and 17 HermiT constructions for 429 parses. These internal comparisons carry the timing evidence; the baseline remains disclosed context.

### Targeted path evidence

| Targeted path | New evidence | Baseline (partial, different fixture) |
| --- | --- | --- |
| Duplicate parsing | 429 parses for 26596 cache requests; no path parsed twice | 116686 parse events for 447 unique paths |
| Ontology preparation | 17 context misses, 18 view misses, 33 view loads | 1500 view loads, 508 profile checks, 508 HermiT constructions |
| Reasoning | 17 OWL RL expansions, 17 HermiT constructions | 521 expansions, 508 HermiT constructions |
| Graph discovery | 1 semantic graph build per command; no ordered Concept-pair enumeration | 2,862 ordered Concept-pair path before interruption (accepted baseline fact) |
| Confidence evaluation | 1 result build; 52 Concept evaluations cold; 52 reused warm | duplicate confidence walks before this change; no baseline counter |

## Cache behavior

| Cache | Hit measurement | Miss measurement | Cold hits | Cold misses | Warm hits | Warm misses |
| --- | --- | --- | --- | --- | --- | --- |
| parsed documents | document_cache_hit | document_cache_miss | 26167 | 429 | 25556 | 429 |
| ontology views | ontology_view_cache_hit | ontology_view_cache_miss | 462 | 18 | 443 | 18 |
| term indices | ontology_term_index_cache_hit | ontology_term_index_cache_miss | 593 | 18 | 412 | 16 |
| ontology contexts | ontology_context_cache_hit | ontology_context_cache_miss | 105 | 17 | 0 | 0 |
| intrinsic closures | intrinsic_closure_cache_hit | intrinsic_closure_cache_miss | 214 | 17 | 0 | 0 |

The unchanged-warm run performs no context preparation, profile check, HermiT construction, or OWL RL expansion because every persisted scope remains reusable. It still verifies every consumable document, so each verification read parses a document once; no path is parsed twice.

## Rebuild and invalidation

| Run | Scopes discovered | Scopes rebuilt | Scopes reused | Rebuild reasons |
| --- | --- | --- | --- | --- |
| cold | 174 | 174 | 0 | absent (174) |
| unchanged-warm | 174 | 0 | 174 | none |
| selective-cold | 174 | 174 | 0 | absent (174) |
| selective-warm | 174 | 3 | 171 | dependencies-changed (3) |
| invalid | 174 | 3 | 171 | dependencies-changed (3) |
| interrupted | 174 | 0 | 174 | none |

Selective invalidation propagated through these changed dependencies:

| Scope | Changed dependency |
| --- | --- |
| concept:codex-sandboxing/protected-symlinks.md | component:codex-sandboxing/protected-symlinks.md:tags |
| intrinsic-context:codex-sandboxing/protected-symlinks.md | component:codex-sandboxing/protected-symlinks.md:tags |
| intrinsic-context:codex-sandboxing/protected-symlinks.md | scope:concept:codex-sandboxing/protected-symlinks.md |
| structural-link:codex-sandboxing/index.md -> codex-sandboxing/protected-symlinks.md | component:codex-sandboxing/protected-symlinks.md:tags |
| structural-link:codex-sandboxing/index.md -> codex-sandboxing/protected-symlinks.md | scope:intrinsic-context:codex-sandboxing/protected-symlinks.md |

The selectively rebuilt scopes and their reasons:

| Scope | Reason |
| --- | --- |
| concept:codex-sandboxing/protected-symlinks.md | dependencies-changed |
| intrinsic-context:codex-sandboxing/protected-symlinks.md | dependencies-changed |
| structural-link:codex-sandboxing/index.md -> codex-sandboxing/protected-symlinks.md | dependencies-changed |

## Publication state

| Run | Exit | Reported result | Index before | Index after | Outcome |
| --- | --- | --- | --- | --- | --- |
| cold | 0 | published | none | sha256:bb091ded16b7798276847227bed2db213481da25466fe837aa22ef7d65506e59 | published new index |
| unchanged-warm | 0 | published | sha256:bb091ded16b7798276847227bed2db213481da25466fe837aa22ef7d65506e59 | sha256:bb091ded16b7798276847227bed2db213481da25466fe837aa22ef7d65506e59 | republished identical index |
| selective-cold | 0 | published | none | sha256:03a875d3b769ad6b8d62206682d30c955c2a95df95a3c4943eab7719b20acee4 | published new index |
| selective-warm | 0 | published | sha256:bb091ded16b7798276847227bed2db213481da25466fe837aa22ef7d65506e59 | sha256:03a875d3b769ad6b8d62206682d30c955c2a95df95a3c4943eab7719b20acee4 | published new index |
| invalid | 1 | invalid | sha256:03a875d3b769ad6b8d62206682d30c955c2a95df95a3c4943eab7719b20acee4 | sha256:03a875d3b769ad6b8d62206682d30c955c2a95df95a3c4943eab7719b20acee4 | invalid; prior index retained |
| interrupted | -2 | no result row | sha256:03a875d3b769ad6b8d62206682d30c955c2a95df95a3c4943eab7719b20acee4 | sha256:03a875d3b769ad6b8d62206682d30c955c2a95df95a3c4943eab7719b20acee4 | interrupted; prior index retained |

The invalid run reported error findings and retained the selective-warm index. The interrupted run received SIGINT after 2.136 seconds and recorded 0 publication events; it retained the prior index byte for byte.

## Staged-closure oracle

The gate ran `.venv/bin/python -m pytest packages/shmitty-system/tests/test_ontology_contexts.py -q`. Result: 13 passed, 0 failed, 1.584 seconds, exit status 0.

The cases compare direct cold saturation with staged intrinsic-then-authored expansion on the same module graph, intrinsic assertions, and authored assertions. Covered cases: individual membership, subproperties, inverse properties, equivalent classes, intersections, property chains, structural links with an empty authored batch, and the published SOSA fixture. The oracle case is owned by the external compatibility oracle; this gate references it and does not redefine it.

## Limits

- The preserved fixture lost four browser-automation documents after the baseline run, and the gate adds two documented confidence-remediation links. Counts are compared as structures and magnitudes, not as identical tree populations.
- The baseline timing log records an interrupted run with no complete publication. No historical baseline exists for unchanged-warm, selective-warm, invalid, or interrupted scenarios; those runs are reported relative to the new cold wall time.
- The bundled JPype/HermiT environment can terminate the pytest process after it emits the oracle result. The gate records the exit status and uses the reported pass/fail counts; a nonzero exit with zero failures does not mark an oracle case failed.
- Timing includes filesystem and host variance. It is diagnostic evidence only; canonical equality and operation counts gate acceptance.
