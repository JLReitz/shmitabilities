# Identify the subject

1. Name the thing described. Search for its terms, aliases and existing Subject Concept. Compare what identifies it across documents.
2. Choose a class for a category whose members can differ. Choose a named individual for a particular thing whose identity persists across observations. Use a plain tag for retrieval alone.
3. Choose a standalone Subject Concept for one explanation or an individual topic for several explanations of that same thing. For example, Windows hosts form a class. One managed host is an individual. Its identity and package inventory can change independently while describing the same host. Put its explicit host class on the index and the inventory class on the inventory explanation.
4. Decide which statements apply to all members, to this individual, or only to one document. Carry that scope into [requirements](model-requirements.md).

Choose one authored tag as `topic_tag` and declare its class or named individual in the local module. Shmitty generates a Shared relationship to the immediate parent class. A child class uses `rdfs:subClassOf`. A child individual uses `rdf:type`. The navigation root supplies no parent. An individual topic can contain supporting Concepts and assets. It cannot contain subtopics.

Authored tags match ontology terms by exact, case-sensitive `rdfs:label` first and IRI local name second. Match topical tags too. Named individuals use the same rule. Ambiguous names and multiple taggable kinds are verification errors. Declare an intentional plain tag with a repeated `sk:plainTag` literal on an `owl:Ontology` in the effective `ontology.ttl`. Use literal values on ontology subjects only. Incorrect use invalidates the ontology under every tag policy. Resolve ontology terms before plain tags. Set root index `ontology.term_tags` to `required` for unmatched term-tag errors or `warn` for warnings; omit it to disable unmatched-tag reporting. Every Concept still requires an ontology-matched class, property, or named-individual term tag.

A named individual has one Subject Concept. In a topic designated by that individual, the index and supporting Concepts describe the same individual. Keep its topical tag explicit throughout the subtree. Reject competing Concept claims outside it. References may carry the tag without claiming identity. A standalone Subject Concept or an individual topic index supplies explicit class membership. Class tags on supporting files describe their subjects. Relationships in those files can still entail types for the individual.

Evaluate each individual requirement once across its documents and score it on the index. Keep document-specific requirements and confidence local to the document. Preserve source and destination paths for authored links. Resolve relationships between individual topics without a Markdown origin to their indexes.

Every descendant of a topic is a member of each ancestor topic class, so a topic class means "knowledge about X". For an index-specific question, use a class held only by that index. A Topic Concept contains a class tag in addition to its `topic_tag`.

`ontology.term_tags` applies to References. Declare retrieval-only Reference tags in the root module. Use the templates in [Ontology modules](ontology-modules.md).
