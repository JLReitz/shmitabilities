# Write ontology modules

Every knowledge root contains `ontology.ttl`; every topic directory contains its own `ontology.ttl`. The root module applies throughout the tree. A topic module applies to its topic and descendants. Do not put ontology modules under `sources/` or `tools/`, and do not use authored `owl:imports`. Declare `@prefix sk: <urn:shmitty:knowledge:> .` in modules that use Shmitty properties.

A module that uses a class from another topic declares it without a label: `:ControlDevice a owl:Class .`

Shmitty declares its annotation vocabulary internally. Logical axioms default to `Shared`. Use an `owl:Axiom` with `sk:role` to restrict an axiom to `Requirement` or `Inference`. Preserve explicit roles and reject conflicting roles. Check Shared plus Requirement against OWL 2 EL and Shared plus Inference against OWL 2 RL. Keep generated assertions outside authored files. Omit Turtle files from tables of contents.

For a router, distinguish the topic category from the class that owns the inventory question. Apply the latter to the router explanation. Declare external classes without labels. Use plain tags for search terms.

```turtle
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix sk: <urn:shmitty:knowledge:> .
@prefix : <https://ontology.invalid/example#> .

<https://ontology.invalid/example> a owl:Ontology ; sk:plainTag "discovery" .
:Routing a owl:Class ; rdfs:label "routing" .
:ModelRouter a owl:Class ; rdfs:label "model-router" .
:InventoryEndpoint a owl:Class .
:reportsInventoryThrough a owl:ObjectProperty ;
    rdfs:domain :ModelRouter ;
    rdfs:range :InventoryEndpoint ;
    sk:outbound "Which endpoint reports this router's inventory?" ;
    sk:inbound "Which router reports inventory here?" .

:localRouter a owl:NamedIndividual, :ModelRouter ;
    rdfs:label "local-router" .
```

A Concept tagged `model-router` has the inventory requirement. A body link to a Concept independently classified as `InventoryEndpoint` asserts `reportsInventoryThrough` and fulfills it. Without a qualifying link the question stays open. Use `local-router` only for the particular instance.
