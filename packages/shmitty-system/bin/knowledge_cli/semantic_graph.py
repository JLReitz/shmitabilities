"""Build one fact-driven semantic graph from authored and ontology inputs."""

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Optional, Set, Tuple

from .catalog import ParsedCatalog
from .index_format import OntologyFactRecord, OntologyScopeSnapshot
from .measurements import count
from .paths import resolve_internal

CONSUMABLE_TYPES = frozenset({"Concept", "Reference"})
INDIVIDUAL_KIND = "individual"
SKIPPED_PREDICATES = frozenset(
    {
        "http://www.w3.org/1999/02/22-rdf-syntax-ns#type",
        "http://www.w3.org/2002/07/owl#sameAs",
    }
)


@dataclass(frozen=True)
class SemanticEdge:
    """One directed relationship between two knowledge documents.

    ``origin`` is ``authored`` for an authored Markdown link or stated
    ontology assertion and ``derived`` for an OWL 2 RL result. ``basis``
    names the evidence: a Markdown link, an ontology assertion, or OWL 2 RL.
    """

    source: Path
    target: Path
    predicate: str
    origin: str
    basis: str


@dataclass(frozen=True)
class SemanticGraph:
    """Contain every document relationship available to one command.

    Edges are unique and sorted by source, target, origin, predicate, and
    basis. ``document_types`` classifies each consumable document. ``outgoing``
    indexes the same edges by source document.
    """

    edges: Tuple[SemanticEdge, ...]
    document_types: Mapping[Path, str]
    outgoing: Mapping[Path, Tuple[SemanticEdge, ...]]

    def edges_from(self, path: Path) -> Tuple[SemanticEdge, ...]:
        """Return the sorted outgoing edges of one document.

        Args:
            path: Document path inside the knowledge root.

        Returns:
            The document's outgoing edges, or an empty tuple.
        """
        return self.outgoing.get(Path(path).resolve(), ())


def build_semantic_graph(
    root: Path,
    catalog: ParsedCatalog,
    scope_snapshots: Optional[Mapping[str, OntologyScopeSnapshot]] = None,
) -> SemanticGraph:
    """Build the document relationship graph from parsed and ontology inputs.

    Authored body links create ``links`` edges. An authored-link or
    reachable-chain scope contributes ontology-interpreted edges between its
    endpoints. An intrinsic-context scope contributes stated and derived
    relationships between named individuals. Structural links and table-of-
    contents entries supply containment only and create no edge. Domain and
    range compatibility without a link or fact creates no edge.
    Individual facts without an originating link connect their authoritative
    indexes. Preserve actual endpoints when a Markdown link supplies evidence.

    Args:
        root: Knowledge tree root.
        catalog: Parsed source and document records for the current tree.
        scope_snapshots: Persisted or rebuilt ontology scope values.

    Returns:
        One graph with unique edges in sorted order.

    Raises:
        KnowledgeError: A parsed body link escapes the knowledge root.
    """
    root = root.resolve()
    count("semantic_graph_build")
    records = tuple(scope_snapshots.values()) if scope_snapshots else ()
    document_types = {
        (root / path).resolve(): record.document_type
        for path, record in catalog.documents.items()
        if record.document_type in CONSUMABLE_TYPES
    }
    terms_by_concept, individuals = _concept_terms(root, records)
    owners = _owners(individuals)
    edges: Set[SemanticEdge] = set()
    _add_authored_links(root, catalog, document_types, edges)
    for record in sorted(records, key=lambda item: item.key):
        if record.kind in {"authored-link", "reachable-chain"}:
            _add_pair_facts(
                root,
                record,
                terms_by_concept,
                owners,
                edges,
            )
        elif record.kind == "intrinsic-context":
            _add_intrinsic_facts(record, owners, edges)
    ordered = tuple(sorted(edges, key=_edge_key))
    outgoing: Dict[Path, List[SemanticEdge]] = {}
    for edge in ordered:
        outgoing.setdefault(edge.source, []).append(edge)
    return SemanticGraph(
        ordered,
        document_types,
        {path: tuple(items) for path, items in sorted(outgoing.items())},
    )


def _concept_terms(
    root: Path,
    records: Iterable[OntologyScopeSnapshot],
) -> Tuple[Dict[Path, Set[str]], Dict[str, Set[Path]]]:
    terms_by_concept: Dict[Path, Set[str]] = {}
    individuals: Dict[str, Set[Path]] = {}
    for record in records:
        if record.kind != "concept":
            continue
        concept = (root / record.endpoints[0]).resolve()
        terms = terms_by_concept.setdefault(concept, set())
        for term in record.terms:
            terms.add(term.term)
            if INDIVIDUAL_KIND in _kinds(term.kind):
                individuals.setdefault(term.term, set()).add(concept)
    return terms_by_concept, individuals


def _add_authored_links(
    root: Path,
    catalog: ParsedCatalog,
    document_types: Mapping[Path, str],
    edges: Set[SemanticEdge],
) -> None:
    for path in sorted(catalog.documents):
        record = catalog.documents[path]
        if record.document_type not in CONSUMABLE_TYPES:
            continue
        source = (root / path).resolve()
        for link in record.links:
            if link.origin != "body":
                continue
            target = resolve_internal(root, source, link.target)
            if target is None:
                continue
            target = target.resolve()
            if target not in document_types or target == source:
                continue
            edges.add(
                SemanticEdge(
                    source,
                    target,
                    "links",
                    "authored",
                    "Markdown link",
                )
            )


def _add_pair_facts(
    root: Path,
    record: OntologyScopeSnapshot,
    terms_by_concept: Mapping[Path, Set[str]],
    owners: Mapping[str, Path],
    edges: Set[SemanticEdge],
) -> None:
    endpoints = tuple((root / path).resolve() for path in record.endpoints)
    if len(endpoints) != 2:
        return
    source, target = endpoints
    source_terms = terms_by_concept.get(source, set())
    target_terms = terms_by_concept.get(target, set())
    for fact in record.facts:
        if not _usable_fact(fact):
            continue
        if fact.links:
            for link_source, link_target in fact.links:
                edge_source = (root / link_source).resolve()
                edge_target = (root / link_target).resolve()
                if edge_source != edge_target:
                    edges.add(_fact_edge(fact, edge_source, edge_target))
            continue
        if not fact.derived:
            edge_source = owners.get(fact.subject)
            edge_target = owners.get(fact.object)
            if edge_source is None or edge_target is None or edge_source == edge_target:
                continue
            if not {edge_source, edge_target}.issubset(endpoints):
                continue
            edges.add(_fact_edge(fact, edge_source, edge_target))
            continue
        if (
            fact.subject in source_terms
            and fact.object in target_terms
            and fact.subject not in target_terms
            and fact.object not in source_terms
        ):
            edges.add(_fact_edge(fact, source, target))
        elif (
            fact.subject in target_terms
            and fact.object in source_terms
            and fact.subject not in source_terms
            and fact.object not in target_terms
        ):
            edges.add(_fact_edge(fact, target, source))


def _add_intrinsic_facts(
    record: OntologyScopeSnapshot,
    owners: Mapping[str, Path],
    edges: Set[SemanticEdge],
) -> None:
    for fact in record.facts:
        if fact.links or not _usable_fact(fact):
            continue
        source = owners.get(fact.subject)
        target = owners.get(fact.object)
        if source is None or target is None or source == target:
            continue
        edges.add(_fact_edge(fact, source, target))


def _usable_fact(fact: OntologyFactRecord) -> bool:
    return fact.predicate not in SKIPPED_PREDICATES and fact.subject != fact.object


def _fact_edge(
    fact: OntologyFactRecord,
    source: Path,
    target: Path,
) -> SemanticEdge:
    return SemanticEdge(
        source,
        target,
        fact.predicate,
        "derived" if fact.derived else "authored",
        "OWL 2 RL" if fact.derived else "ontology assertion",
    )


def _owners(individuals: Mapping[str, Set[Path]]) -> Mapping[str, Path]:
    """Resolve each individual term to its authoritative owning document.

    A single documented file owns the term. Files of an individual topic
    share one individual; the topic's ``index.md`` owns it as the
    authoritative classification. An individual tagged by several documents
    without one topic index has no owner and supplies no document edge.
    """
    owners: Dict[str, Path] = {}
    for term, paths in individuals.items():
        if len(paths) == 1:
            owners[term] = next(iter(paths))
            continue
        indexes = sorted(path for path in paths if path.name == "index.md")
        if len(indexes) == 1:
            owners[term] = indexes[0]
    return owners


def _kinds(kind: str) -> Tuple[str, ...]:
    return tuple(part.strip() for part in kind.split(","))


def _edge_key(edge: SemanticEdge) -> Tuple[str, str, str, str, str]:
    return (
        edge.source.as_posix(),
        edge.target.as_posix(),
        edge.origin,
        edge.predicate,
        edge.basis,
    )
