# Record work knowledge

A **knowledge disposition** states whether one meaningful task result created, updated, or duplicated knowledge, was not durable, or lacks a persistent supporting source.

Apply a knowledge disposition as soon as fresh information becomes clear during planning or development, or immediately after either phase.

1. Classify a result as durable when it can guide another project or session, changes a future decision, procedure, constraint, or interpretation, and has support from a persistent source. Keep exact file changes, temporary output, operational receipts, and other implementation evidence in the source repository or task history. Put durable project-specific knowledge in its project bundle.
2. Search for the result by subject, tags, type, and relevant source. An empty search establishes only that no existing document was found. Create a Concept when the result qualifies and no existing Concept expresses it.
3. Update an existing Concept when it expresses the result and the fresh information changes it. Use `duplicate: <document-id>` when an existing Concept already expresses the result without revision.
4. Treat an authoritative skill, source declaration, or standing document as the rule's source. Record a reusable Concept when that rule also qualifies as durable knowledge.
5. Select the disposition. Record completed changes only after step 6. Report pending work and its blocker separately.
   - `created: <document-id>`
   - `updated: <document-id>`
   - `duplicate: <document-id>`
   - `not-durable: project-specific implementation evidence`
   - `not-durable: ephemeral evidence`
   - `blocked: no persistent supporting source`
6. For creation or revision, follow [Develop knowledge](develop-knowledge.md). After verification, record the Concept path, supporting Reference path, verification result, relevant connection or open requirement, and investment result. Include confidence and outstanding findings.
7. Treat session memory as task history. A memory entry does not satisfy the disposition for a durable result.
