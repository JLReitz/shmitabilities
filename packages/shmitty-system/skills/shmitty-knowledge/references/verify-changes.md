# Verify changes

## Publication

1. Run complete-tree `validate` after editing the tree or when an indexed operation reports a missing, stale or incompatible index. Use the same interface version and root for validation and subsequent reads.
2. Confirm publication of `index.json`. On failure, preserve the previous index. Distinguish operational errors from document findings. For a concurrent change, inspect the changed inputs before retrying.
3. For invalid sources, inspect the named files directly for diagnosis. Group findings by shared cause. For example, check one missing ordinary source before editing six derived resources. Apply [maintenance](maintain-knowledge.md) within scope and retry after corrections. If blocked, report the root, findings, needed action and unavailable indexed checks. Stop before interpreting stale results.
4. For recovery during retrieval, retry the original operation after publication. For a change, continue below.

## Check meaning

1. Run `verify` on changed and affected documents. Review warnings and resolve errors. For a move, check both old and new parent indexes and incoming links.
2. Compare `ontology terms` with expected tag meanings. Compare `ontology facts` with expected triples, asserted paths and inferred relationships. Inspect both endpoints of a changed assertion.
3. Compare `ontology requirements` with expected owners, directions and fillers. An empty link indicates an open question. Read the property's directional question, domain and range. Check for a missing answer, a misleading classification or a domain that asks the question too broadly. Check unexpected answers for overly broad ranges. Check individual obligations on the Subject Concept and document obligations locally.
4. Inspect `connections` for affected Concepts. Check structural children in index contents separately because this report excludes containment. Check `confidence --all` for direct and recursive support and `investment` for each affected Concept under the active policy. With connection scoring disabled, inspect requirements separately. Compare investment at one evaluation time under the same policy. Trace score changes to coverage, linked support, qualifying relationships and revision history. Preserve accurate scope when a score falls.
5. If meaning differs from expectations, revisit the affected decision and repeat publication after corrections. Report publication, document findings, evidence, observed relationships, open requirements and scores. Identify any outstanding mismatch.
