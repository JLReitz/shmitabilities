# Write a Concept

1. State the question answered and the subject. Define the terms needed to understand the answer. Explain the mechanism, assumptions and consequences.
2. Keep claims together when they answer one question and change together. Separate claims with independent subjects, evidence or revision conditions. For a measure, distinguish the mathematical result, model assumptions, engineering choice and configured values. Give units, valid inputs and boundary cases. For a running system, distinguish documented capability, installed component, selected configuration and observed outcome. Place citations beside the claims they support.
3. Distinguish provenance (where a statement came from), authority (who sets a rule) and support (what evidence establishes it). A publisher can define release channels. Only evidence of the user's direction can establish their preference. Preserve unsupported direction in its original context and report the missing support.
4. Apply the [document format](document-format.md). Start a new history at creation with an empty updates list.

## Concepts

A concept combines supported claims into useful knowledge. Its body links are its evidence and relationships.

A Concept MAY link to any document whose top-level `type` is `Reference`, including an ordinary source Reference and the `Tool`, `Command`, and `Computation` subtypes. `reference_type` does not change linkability, evidence treatment, or path rules.

Every parent-directory name between a Concept and the knowledge root is a required topical tag. At least one additional term tag is required. A tag exactly equal to any parent-directory name is always a topical tag and never contributes to citation coverage.

Every topic directory contains a topic Concept. The filesystem derives a structural connection to each immediate consumable child document and child topic Concept. Its table of contents MUST list exactly these children. Structural connections supply containment and ancestor context; they do not become authored body links or ontology property assertions. A structural child MAY fulfill a matching requirement and count toward the parent Topic Concept's investment, but MUST NOT count for the child. Recursive `connections` traversal follows authored and ontology-derived document relationships through Concepts and stops at References. It MUST omit structural connections and report each authored or derived edge with its origin, predicate, and basis.

Every direct body link whose resolved target has `type: Reference`, including `index.md` and every Reference subtype, counts as local evidence. For each linked Reference, the original-text tags it shares with the Concept cover those term tags. Citation coverage is the size of the union of all covered term tags divided by the Concept's total number of term tags. Linked Concepts contribute through recursive confidence.

Use prose near each link to identify the claim it supports. Use Markdown footnotes when claim-level attribution is repeated or would otherwise be ambiguous; keep the footnote target as the reference document path.

A topic Concept's body includes its abstract and table of contents. Every Concept MUST have positive confidence from direct Reference coverage, linked Concepts, or both.

Concept frontmatter also requires `history`:

```yaml
history:
  created: 2024-01-15T09:00:00Z
  updates:
    - 2024-06-03T17:20:00Z
    - 2025-02-12T11:45:00Z
```

`created` begins authoritative revision tracking. Append one timestamp to `updates` for each later meaningful revision. Keep update timestamps ordered oldest to newest. Cosmetic edits do not add updates.

### Conflicting evidence

When credible evidence supports positions that do not converge in the current task context, model each position as a separate Concept or topic. State the scope of each position, cite its supporting References, and link the related position Concepts. Keep the positions distinct while the conflict remains unresolved in that context.

Represent each unanswered question needed to resolve the conflict as an [open requirement](model-requirements.md). Link the position Concepts when their relationship is supported. Keep the requirement open until evidence supports a fulfilling Concept relationship.
