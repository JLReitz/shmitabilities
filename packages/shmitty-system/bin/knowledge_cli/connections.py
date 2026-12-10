from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from .document import Document, DocumentCache, load_document
from .errors import KnowledgeError
from .semantic_graph import SemanticGraph, build_semantic_graph
from .tsv import row


@dataclass(frozen=True)
class Connection:
    source: Path
    target: Path
    document_type: str
    shared_tags: Tuple[str, ...]
    depth: int
    origin: str = "authored"
    predicate: str = "links"
    basis: str = "Markdown link"


@dataclass(frozen=True)
class ConnectionTraversal:
    """Store the connections reached from one Concept.

    ``connections`` lists each edge once in breadth-first order. ``concepts``
    holds the reached Concept documents, and the link maps name the Concept
    and Reference targets of each reached document.
    """

    connections: Tuple[Connection, ...]
    concepts: Dict[Path, Document]
    concept_links: Dict[Path, Tuple[Path, ...]]
    reference_links: Dict[Path, Tuple[Path, ...]]


def document_tags(document: Document) -> Tuple[str, ...]:
    tags = document.metadata.get("tags", [])
    if not isinstance(tags, list) or any(not isinstance(tag, str) for tag in tags):
        raise KnowledgeError(f"{document.path}: tags must be a list of strings")
    return tuple(tags)


def topical_tags(root: Path, document: Document) -> Tuple[str, ...]:
    try:
        relative = document.path.resolve().relative_to(root.resolve())
    except ValueError as exc:
        raise KnowledgeError(f"{document.path}: document is outside the tree root") from exc
    return tuple(relative.parent.parts)


def term_tags(root: Path, document: Document) -> Tuple[str, ...]:
    topical = set(topical_tags(root, document))
    return tuple(tag for tag in document_tags(document) if tag not in topical)


def require_valid_tags(root: Path, document: Document) -> None:
    tags = document_tags(document)
    if len(tags) != len(set(tags)):
        raise KnowledgeError(f"{document.path}: duplicate tags are not allowed")
    for tag in topical_tags(root, document):
        if tag not in tags:
            raise KnowledgeError(f"{document.path}: missing required topical tag: {tag}")
    if not term_tags(root, document):
        raise KnowledgeError(f"{document.path}: at least one term tag is required")


def implicit_index_targets(
    source: Document,
    document_cache: Optional[DocumentCache] = None,
) -> Tuple[Path, ...]:
    """Return consumable immediate children of one typed index.

    Args:
        source: Index document whose immediate children are inspected.
        document_cache: Command-scoped lazy document owner.

    Returns:
        Existing Concept and Reference children in path order.
    """
    if source.path.name != "index.md" or source.metadata.get("type") not in {"Concept", "Reference"}:
        return ()
    if document_cache is None:
        document_cache = DocumentCache(loader=load_document)
    targets = []
    for child in source.path.parent.iterdir():
        if child.resolve() == source.path.resolve() or child.name in {"index.md", "log.md"}:
            continue
        if child.is_dir():
            targets.append(child / "index.md")
        elif child.suffix == ".md":
            targets.append(child)
    consumable = []
    for path in targets:
        if not path.exists():
            continue
        try:
            document = document_cache.document(path)
        except KnowledgeError:
            continue
        if document.metadata.get("type") in {"Concept", "Reference"}:
            consumable.append(path.resolve())
    return tuple(sorted(consumable))


def collect_connections(
    root: Path,
    concept: Document,
    document_cache: Optional[DocumentCache] = None,
    contexts=None,
    semantic_graph: Optional[SemanticGraph] = None,
) -> ConnectionTraversal:
    """Traverse one semantic graph from a Concept.

    Traversal is breadth first. Each reached Concept contributes its outgoing
    edges once, in sorted edge order. Reference targets appear in the result
    and are not traversed further. Structural containment supplies no edge.

    Args:
        root: Knowledge tree root.
        concept: Concept at which traversal starts.
        document_cache: Command-scoped lazy document owner.
        contexts: Optional command-scoped ontology context owner. It applies
            only when this call builds the graph.
        semantic_graph: Graph to traverse. A command supplies its shared graph;
            a direct caller omits it to build one from the current tree.

    Returns:
        The connections and reached documents from the selected Concept.

    Raises:
        KnowledgeError: The selected document, a reached document, or a
            graph input is invalid.
    """
    if concept.metadata.get("type") != "Concept":
        raise KnowledgeError(f"{concept.path}: connections apply only to Concept documents")

    root = root.resolve()
    if document_cache is None:
        document_cache = DocumentCache(loader=load_document)
    require_valid_tags(root, concept)
    if semantic_graph is None:
        semantic_graph = build_tree_semantic_graph(root, document_cache, contexts)
    requested_tags = set(document_tags(concept))
    start = concept.path.resolve()
    concepts: Dict[Path, Document] = {start: concept}
    concept_links: Dict[Path, Tuple[Path, ...]] = {}
    reference_links: Dict[Path, Tuple[Path, ...]] = {}
    connections: List[Connection] = []
    pending = [start]
    scheduled: Set[Path] = {start}
    visited: Set[Path] = set()
    depths: Dict[Path, int] = {start: 1}
    while pending:
        source_path = pending.pop(0)
        if source_path in visited:
            continue
        visited.add(source_path)
        linked_concepts: List[Path] = []
        linked_references: List[Path] = []
        for edge in semantic_graph.edges_from(source_path):
            target_document = document_cache.document(edge.target)
            require_valid_tags(root, target_document)
            document_type = target_document.metadata.get("type")
            if document_type not in {"Concept", "Reference"}:
                continue
            shared_tags = tuple(tag for tag in document_tags(target_document) if tag in requested_tags)
            connections.append(
                Connection(
                    source_path,
                    edge.target,
                    document_type,
                    shared_tags,
                    depths[source_path],
                    edge.origin,
                    edge.predicate,
                    edge.basis,
                )
            )
            if document_type == "Concept":
                concepts.setdefault(edge.target, target_document)
                if edge.target not in linked_concepts:
                    linked_concepts.append(edge.target)
                if edge.target not in scheduled:
                    scheduled.add(edge.target)
                    depths[edge.target] = depths[source_path] + 1
                    pending.append(edge.target)
            elif edge.target not in linked_references:
                linked_references.append(edge.target)
        concept_links[source_path] = tuple(linked_concepts)
        reference_links[source_path] = tuple(linked_references)
    return ConnectionTraversal(tuple(connections), concepts, concept_links, reference_links)


def build_tree_semantic_graph(
    root: Path,
    document_cache: Optional[DocumentCache] = None,
    contexts=None,
) -> SemanticGraph:
    """Build the current tree's semantic graph for a direct caller.

    A command passes its shared graph to the consuming operation instead of
    calling this operation.
    """
    from .catalog import build_catalog
    from .ontology import OntologyContextCache
    from .ontology_index import evaluate_ontology

    if document_cache is None:
        document_cache = DocumentCache(loader=load_document)
    catalog = build_catalog(root, document_cache=document_cache)
    if not (root / "ontology.ttl").exists():
        return build_semantic_graph(root, catalog, None)
    owned = contexts is None
    active = contexts or OntologyContextCache(root)
    try:
        evaluation = evaluate_ontology(
            root,
            catalog,
            None,
            document_cache,
            active,
        )
    finally:
        if owned:
            active.close()
    return build_semantic_graph(root, catalog, evaluation.snapshots)


def tree_path(root: Path, path: Path) -> str:
    return "/" + path.resolve().relative_to(root.resolve()).as_posix()


def render_connections(root: Path, concept: Document, graph: ConnectionTraversal) -> str:
    lines = [row(("depth", "source", "target", "origin", "predicate", "basis", "type", "shared_tags"))]
    for connection in graph.connections:
        tags = ", ".join(connection.shared_tags)
        lines.append(
            row(
                (
                    connection.depth,
                    tree_path(root, connection.source),
                    tree_path(root, connection.target),
                    connection.origin,
                    connection.predicate,
                    connection.basis,
                    connection.document_type,
                    tags,
                )
            )
        )
    return "\n".join(lines) + "\n"
