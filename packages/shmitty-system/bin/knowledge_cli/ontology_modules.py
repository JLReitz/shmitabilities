"""Load role-annotated topic ontology modules.

Logical triples default to Shared. Explicit roles use an ``owl:Axiom`` annotation with
``<urn:shmitty:knowledge:role>`` and exactly one literal value from
``Shared``, ``Requirement``, or ``Inference``. The root module applies to all
documents; each topic module applies to that topic and its descendants.
"""

from pathlib import Path
from typing import Optional
from urllib.parse import unquote

from .document import DocumentCache
from .errors import KnowledgeError, OperationalError
from .measurements import timed

ROLE_IRI = "urn:shmitty:knowledge:role"
PLAIN_TAG_IRI = "urn:shmitty:knowledge:plainTag"
ROLES = frozenset(("Shared", "Requirement", "Inference"))


def _axiom_key(graph, triple):
    """Represent a structural axiom independently of blank-node labels."""
    import rdflib as rdf

    def node_key(node, seen):
        if not isinstance(node, rdf.BNode):
            return (type(node).__name__, str(node))
        if node in seen:
            raise KnowledgeError("cyclic blank-node axiom structure")
        return (
            "BNode",
            tuple(
                sorted(
                    (str(predicate), node_key(target, seen | {node}))
                    for predicate, target in graph.predicate_objects(node)
                )
            ),
        )

    return tuple(node_key(node, set()) for node in triple)


def module_paths(root: Path, document: Path):
    """Yield root and ancestor-topic modules for a document in one tree.

    The root must contain ``ontology.ttl`` and the document must be inside
    the root. Topic modules are yielded from general to specific. Source and
    tool hierarchies use only the root module. Missing root or out-of-root
    paths raise ``KnowledgeError``.
    """
    root = root.resolve()
    document = document.resolve()
    try:
        relative = document.relative_to(root)
    except ValueError as exc:
        raise KnowledgeError(f"{document}: outside knowledge root {root}") from exc
    base = root / "ontology.ttl"
    if not base.is_file():
        raise KnowledgeError(f"{base}: required ontology file is missing")
    yield base
    directory = root
    for part in relative.parts[:-1]:
        directory /= part
        if part in ("sources", "tools"):
            break
        module = directory / "ontology.ttl"
        if module.is_file():
            yield module


def _scope(root: Path, endpoints) -> str:
    root = root.resolve()
    return " -> ".join(str(Path(endpoint).resolve().relative_to(root)) for endpoint in endpoints)


def _module_scope(root: Path, paths) -> str:
    root = root.resolve()
    return " + ".join(str(Path(path).resolve().relative_to(root)) for path in paths)


def load_views(root: Path, endpoints):
    """Return shared, EL, and RL graphs for the endpoints' module union.

    ``endpoints`` contains document paths inside ``root``. This function
    reads each selected module once without changing files. A repeated
    logical axiom must retain its role. Role annotations are support metadata
    and do not enter the reasoning views. Unannotated nonlogical label/comment
    and ontology declarations enter all views. Include the generated Shared
    hierarchy relationships selected by the topic indexes. Supply the
    plainTag, outbound and inbound annotation properties internally. Invalid Turtle, imports,
    malformed annotations and conflicting roles raise
    ``KnowledgeError`` with source-path context.
    """
    paths = sorted({path for endpoint in endpoints for path in module_paths(root, endpoint)})
    return load_module_views(root, paths)


@timed("ontology_view_loading", _module_scope)
def load_module_views(root: Path, paths):
    """Return shared, EL, and RL graphs for selected ontology module paths.

    Args:
        root: Knowledge tree root.
        paths: Module paths inside ``root``. The order is immaterial.

    Returns:
        Shared, EL, and RL graphs. Callers treat each graph as immutable.

    Raises:
        KnowledgeError: A selected module is invalid or has conflicting roles.
    """
    shared, requirements, inferences, shared_parts, parsed = _module_graphs(root, paths)
    _generate_hierarchy(root, paths, shared, shared_parts, parsed)
    return shared, shared + requirements, shared + inferences


def _module_graphs(root: Path, paths):
    """Parse selected modules into role-partitioned graphs exactly once.

    Return the shared, requirement, and inference graphs, the shared-role
    triples retained per source module, and the parsed graphs per module.
    No hierarchy generation happens here. Callers form each topic's
    effective-chain view from the retained per-module triples, so a union
    load never rereads or reparses an ancestor module and a union view
    never widens a topic match.
    """
    try:
        import rdflib as rdf
    except ImportError as exc:
        raise OperationalError("ontology support requires rdflib") from exc
    shared, requirements, inferences = (rdf.Graph() for _ in range(3))
    assignments = {}
    structural_roles = {}
    shared_parts = {}
    parsed = {}
    role_property = rdf.URIRef(ROLE_IRI)
    plain_property = rdf.URIRef(PLAIN_TAG_IRI)
    # Shmitty owns its annotation vocabulary; the property declaration is
    # supplied internally instead of repeated by every author. The root
    # module belongs to every module chain, so it carries this declaration.
    base = (root / "ontology.ttl").resolve()
    synthetic = (plain_property, rdf.RDF.type, rdf.OWL.AnnotationProperty)
    shared_parts[base] = [synthetic]
    shared.add(synthetic)
    directions = tuple(rdf.URIRef("urn:shmitty:knowledge:" + name)
                       for name in ("inbound", "outbound"))
    for direction in directions:
        declaration = (direction, rdf.RDF.type, rdf.OWL.AnnotationProperty)
        shared.add(declaration)
        shared_parts[base].append(declaration)
    for path in paths:
        graph = rdf.Graph()
        try:
            graph.parse(path.as_posix(), format="turtle", publicID=path.as_uri())
        except Exception as exc:
            raise KnowledgeError(f"{path}: invalid Turtle: {exc}") from exc
        parsed[path] = graph
        if any(graph.triples((None, rdf.OWL.imports, None))):
            raise KnowledgeError(f"{path}: owl:imports is unsupported")
        for subject, value in graph.subject_objects(plain_property):
            if (subject, rdf.RDF.type, rdf.OWL.Ontology) not in graph or not isinstance(value, rdf.Literal):
                raise KnowledgeError(f"{path}: plainTag must be a literal annotation on an ontology")
        annotated = set()
        local_roles = {}
        axiom_nodes = set(graph.subjects(rdf.RDF.type, rdf.OWL.Axiom))
        for node in axiom_nodes:
            sources = list(graph.objects(node, rdf.OWL.annotatedSource))
            predicates = list(graph.objects(node, rdf.OWL.annotatedProperty))
            targets = list(graph.objects(node, rdf.OWL.annotatedTarget))
            roles = list(graph.objects(node, role_property))
            if (len(sources), len(predicates), len(targets), len(roles)) != (
                1,
                1,
                1,
                1,
            ):
                raise KnowledgeError(f"{path}: axiom {node} requires one triple and one role")
            role = roles[0]
            if not isinstance(role, rdf.Literal) or str(role) not in ROLES:
                raise KnowledgeError(f"{path}: axiom {node} has invalid role {role}")
            triple = (sources[0], predicates[0], targets[0])
            if triple not in graph:
                raise KnowledgeError(f"{path}: annotated axiom is absent: {triple}")
            key = _axiom_key(graph, triple)
            structural_previous = structural_roles.get(key)
            if structural_previous and structural_previous[0] != str(role):
                raise KnowledgeError(
                    f"{path}: conflicting role for axiom; {structural_previous[1]} uses {structural_previous[0]}"
                )
            structural_roles[key] = (str(role), path)
            previous = assignments.get(triple)
            if previous and previous[0] != str(role):
                raise KnowledgeError(f"{path}: conflicting role for {triple}; {previous[1]} uses {previous[0]}")
            assignments[triple] = (str(role), path)
            local_roles[triple] = str(role)
            annotated.add(triple)
        # OWL restrictions and RDF lists are part of the annotated axiom.
        pending = list(annotated)
        while pending:
            current = pending.pop()
            target = current[2]
            if not isinstance(target, rdf.BNode):
                continue
            for nested in graph.triples((target, None, None)):
                role = local_roles[current]
                previous = assignments.get(nested)
                if previous and previous[0] != role:
                    raise KnowledgeError(f"{path}: structural axiom role conflict: {nested}")
                assignments[nested] = (role, path)
                local_roles[nested] = role
                if nested not in annotated:
                    annotated.add(nested)
                    pending.append(nested)
        for triple in graph:
            if triple in annotated:
                continue
            if triple[0] in axiom_nodes:
                continue
            if triple[1] == rdf.OWL.imports:
                continue
            if triple[1] in (
                rdf.RDFS.label,
                rdf.RDFS.comment,
                plain_property,
                *directions,
            ) or (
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
            ):
                shared.add(triple)
                shared_parts.setdefault(path, []).append(triple)
                continue
            # Logical axioms default to the Shared reasoning view unless an
            # explicit owl:Axiom role assigns them elsewhere. An unannotated
            # occurrence carries the Shared role and competes with any
            # explicit role for the same structural axiom.
            key = _axiom_key(graph, triple)
            structural_previous = structural_roles.get(key)
            if structural_previous and structural_previous[0] != "Shared":
                raise KnowledgeError(
                    f"{path}: conflicting role for axiom; {structural_previous[1]} uses {structural_previous[0]}"
                )
            previous = assignments.get(triple)
            if previous and previous[0] != "Shared":
                raise KnowledgeError(f"{path}: conflicting role for {triple}; {previous[1]} uses {previous[0]}")
            structural_roles.setdefault(key, ("Shared", path))
            assignments.setdefault(triple, ("Shared", path))
            shared.add(triple)
    for triple, (role, path) in assignments.items():
        {"Shared": shared, "Requirement": requirements, "Inference": inferences}[role].add(triple)
        if role == "Shared":
            shared_parts.setdefault(path, []).append(triple)
    return shared, requirements, inferences, shared_parts, parsed


def _match_topic_term(tag: str, shared, rdf, index: Path):
    """Resolve one topic_tag against classes and individuals in one chain view.

    Every ``rdfs:label`` of a term participates, so a term with several
    labels matches any of them and graph iteration order cannot change the
    result. Labels take precedence over IRI local names. Return the matched
    term and its ``"class"`` or ``"individual"`` kind. A term carrying both
    kinds, an ambiguous match, and an empty match are errors.
    """
    classes = {
        str(subject)
        for kind in (rdf.OWL.Class, rdf.RDFS.Class)
        for subject in shared.subjects(rdf.RDF.type, kind)
    }
    individuals = {str(subject) for subject in shared.subjects(rdf.RDF.type, rdf.OWL.NamedIndividual)}
    labels: dict = {}
    for subject, label in shared.subject_objects(rdf.RDFS.label):
        labels.setdefault(str(subject), set()).add(str(label))

    def local_name(iri):
        return unquote(iri.rsplit("#", 1)[-1].rsplit("/", 1)[-1])

    candidates = classes | individuals
    matches = {iri for iri in candidates if tag in labels.get(iri, ())}
    if not matches:
        matches = {iri for iri in candidates if local_name(iri) == tag}
    if len(matches) != 1:
        raise KnowledgeError(f"{index}: topic_tag {tag!r} must match exactly one class or individual")
    term = next(iter(matches))
    if term in classes and term in individuals:
        raise KnowledgeError(
            f"{index}: topic_tag {tag!r} selects {term}, which has both class and individual kinds"
        )
    return term, ("individual" if term in individuals else "class")


def _generate_hierarchy(root: Path, paths, shared, shared_parts, parsed):
    """Add the Shared hierarchy relationships selected by topic declarations.

    Each topic directory inside the selected module set resolves its
    ``topic_tag`` against the shared-role triples retained for its own
    module chain, so sibling modules in a union cannot create matches or
    ambiguities and no module is reread or reparsed. The selected term must
    be declared in the topic's own ``ontology.ttl`` as a class or named
    individual. A child of a class parent receives a Shared
    ``rdfs:subClassOf`` axiom; a child that is itself an individual receives
    a Shared ``rdf:type`` axiom. The navigation root supplies no parent. A
    child beneath an individual topic is an error. Directories without a
    usable topic declaration contribute nothing; ``validate_topics`` owns
    rejecting incomplete declarations.
    """
    from .connections import document_tags
    from .document import load_document

    root = root.resolve()
    import rdflib as rdf

    cache = DocumentCache(loader=load_document)
    chain_views = {}
    directories = sorted(
        (path.parent for path in paths if path.parent != root),
        key=lambda directory: (len(directory.relative_to(root).parts), directory.as_posix()),
    )
    resolved = {}
    for directory in directories:
        index = directory / "index.md"
        if not index.is_file():
            continue
        document = cache.document(index)
        if document.metadata.get("type") != "Concept":
            continue
        tag = document.metadata.get("topic_tag")
        if not isinstance(tag, str) or tag not in document_tags(document):
            continue
        chain = tuple(sorted(module_paths(root, index)))
        chain_view = chain_views.get(chain)
        if chain_view is None:
            chain_view = rdf.Graph()
            for module in chain:
                for triple in shared_parts.get(module, ()):
                    chain_view.add(triple)
            chain_views[chain] = chain_view
        term, kind = _match_topic_term(tag, chain_view, rdf, index)
        local = (directory / "ontology.ttl").resolve()
        local_graph = parsed.get(local)
        if local_graph is None:
            raise KnowledgeError(f"{local}: topic ontology file is missing")
        declared_kinds = (
            (rdf.OWL.Class, rdf.RDFS.Class) if kind == "class" else (rdf.OWL.NamedIndividual,)
        )
        if not any((rdf.URIRef(term), rdf.RDF.type, declared) in local_graph for declared in declared_kinds):
            raise KnowledgeError(f"{local}: topic {kind} {term} must be declared locally")
        parent = resolved.get(directory.parent)
        if parent is not None:
            parent_term, parent_kind = parent
            if parent_kind == "individual":
                raise KnowledgeError(
                    f"{index}: individual topic {parent_term} terminates the hierarchy"
                )
            predicate = rdf.RDF.type if kind == "individual" else rdf.RDFS.subClassOf
            shared.add((rdf.URIRef(term), predicate, rdf.URIRef(parent_term)))
        resolved[directory] = (term, kind)


def validate_topics(
    root: Path,
    document_cache: Optional[DocumentCache] = None,
) -> None:
    """Check the locally designated class or individual and its parent.

    The root module and each topic module must exist. ``topic_tag`` names
    one locally declared class or named individual. Generate the Shared
    subclass or type relationship to the immediate parent class. Individual
    topics terminate the hierarchy. Invalid topics raise ``KnowledgeError``.

    Args:
        root: Knowledge tree root.
        document_cache: Command-scoped lazy document owner.

    Raises:
        KnowledgeError: A topic module or Concept index is invalid.
    """
    import rdflib as rdf

    from .connections import document_tags
    from .document import load_document

    root = root.resolve()
    if document_cache is None:
        document_cache = DocumentCache(loader=load_document)
    for partition in ("sources", "tools"):
        for forbidden in (root / partition).rglob("ontology.ttl"):
            raise KnowledgeError(f"{forbidden}: ontology modules are forbidden in {partition}/")
    topic_classes = {}
    for index in sorted(
        root.rglob("index.md"),
        key=lambda path: (len(path.relative_to(root).parts), path.as_posix()),
    ):
        directory = index.parent
        if directory == root or any(part in ("sources", "tools") for part in directory.relative_to(root).parts):
            continue
        document = document_cache.document(index)
        if document.metadata.get("type") != "Concept":
            continue
        tag = document.metadata.get("topic_tag")
        if not isinstance(tag, str) or tag not in document_tags(document):
            raise KnowledgeError(f"{index}: topic_tag must designate one of the Concept tags")
        shared, _, _ = load_views(root, (index,))
        term, kind = _match_topic_term(tag, shared, rdf, index)
        local = directory / "ontology.ttl"
        if not local.is_file():
            raise KnowledgeError(f"{local}: topic ontology file is missing")
        local_graph = rdf.Graph()
        local_graph.parse(local.as_posix(), format="turtle", publicID=local.as_uri())
        declared_kinds = (
            (rdf.OWL.Class, rdf.RDFS.Class)
            if kind == "class"
            else (rdf.OWL.NamedIndividual,)
        )
        if not any((rdf.URIRef(term), rdf.RDF.type, declared) in local_graph for declared in declared_kinds):
            raise KnowledgeError(f"{local}: topic {kind} {term} must be declared locally")
        parent = topic_classes.get(directory.parent)
        if parent and parent[1] == "individual":
            raise KnowledgeError(
                f"{index}: individual topic {parent[0]} terminates the hierarchy"
            )
        topic_classes[directory] = (term, kind)
