# Use knowledge

1. Find the tree root. Run complete-tree validation when `index.json` is missing or an operation reports a stale fingerprint.
2. Read its `index.md` and the indexes on the path to the requested topic.
3. Read from knowledge with [knowledge-cli](./knowledge-cli.md) for the smallest relevant concept set.
4. Distinguish sourced claims from analysis by checking each claim's citation support and the cited Reference bodies.
5. Report knowledge gaps from `ontology requirements` rows with an empty `link`, and quote each property's `rdfs:comment`. [Add knowledge](./add-knowledge.md) to fill them through research when approval is granted.
6. Use the [sanctioned-execution procedure](./sanctioned-executions.md) when a claim requires reproduced evidence. Treat its runtime artifacts as ephemeral evidence.
