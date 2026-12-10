"""Compose role-annotated root ontology modules for ontology behavior tests."""

from pathlib import Path

ROLE_SOURCES = (
    ("shared.ttl", "Shared"),
    ("requirements.ttl", "Requirement"),
    ("inferences.ttl", "Inference"),
)


def _shared_declaration(triple, rdf):
    return triple[1] in (rdf.RDFS.label, rdf.RDFS.comment) or (
        triple[1] == rdf.RDF.type
        and triple[2]
        in (
            rdf.OWL.Ontology,
            rdf.OWL.AnnotationProperty,
            rdf.OWL.Class,
            rdf.RDFS.Class,
            rdf.OWL.ObjectProperty,
            rdf.OWL.DatatypeProperty,
            rdf.OWL.NamedIndividual,
            rdf.RDF.Property,
        )
    )


def write_role_ontology(root):
    """Write root/ontology.ttl from role-separated Turtle fixture files."""
    import rdflib as rdf

    root = Path(root)
    graph = rdf.Graph()
    role_property = rdf.URIRef("urn:shmitty:knowledge:role")
    graph.add((role_property, rdf.RDF.type, rdf.OWL.AnnotationProperty))
    assignments = {}
    for name, role in ROLE_SOURCES:
        path = root / name
        if not path.is_file():
            continue
        local = rdf.Graph()
        local.parse(path.as_posix(), format="turtle")
        for triple in local:
            if _shared_declaration(triple, rdf):
                graph.add(triple)
                continue
            assignments[triple] = role
            graph.add(triple)
    for triple, role in assignments.items():
        node = rdf.BNode()
        graph.add((node, rdf.RDF.type, rdf.OWL.Axiom))
        graph.add((node, rdf.OWL.annotatedSource, triple[0]))
        graph.add((node, rdf.OWL.annotatedProperty, triple[1]))
        graph.add((node, rdf.OWL.annotatedTarget, triple[2]))
        graph.add((node, role_property, rdf.Literal(role)))
    (root / "ontology.ttl").write_text(
        graph.serialize(format="turtle"), encoding="utf-8"
    )
