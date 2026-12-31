"""Compute one command-level confidence result from parsed semantic inputs."""

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Optional, Set, Tuple

from .catalog import ParsedCatalog
from .document import Document, DocumentCache, load_document
from .errors import KnowledgeError
from .index_format import DocumentRecord, KnowledgeIndex, ParsedDocumentRecord
from .measurements import count
from .semantic_graph import SemanticGraph
from .tsv import row


@dataclass(frozen=True)
class ConfidenceResult:
    """Store one score or error for every Concept in one command.

    ``scores`` holds completed Concept scores and ``errors`` holds the failure
    message that prevents a score. ``concept_links`` and ``reference_links``
    name the graph targets each Concept score consumes. ``rebuilt`` and
    ``reused`` name evaluated and previously stored Concepts.
    """

    scores: Mapping[Path, float]
    errors: Mapping[Path, str]
    concept_links: Mapping[Path, Tuple[Path, ...]]
    reference_links: Mapping[Path, Tuple[Path, ...]]
    rebuilt: Tuple[Path, ...]
    reused: Tuple[Path, ...]

    def score(self, path: Path) -> float:
        """Return one Concept score.

        Args:
            path: Concept document path.

        Returns:
            The completed score for the Concept.

        Raises:
            KnowledgeError: The Concept failed or has no result.
        """
        key = Path(path).resolve()
        failure = self.errors.get(key)
        if failure is not None:
            raise KnowledgeError(failure)
        try:
            return self.scores[key]
        except KeyError as exc:
            raise KnowledgeError(f"{key}: confidence is unavailable") from exc

    def error(self, path: Path) -> Optional[str]:
        """Return the failure message for one Concept, when present."""
        return self.errors.get(Path(path).resolve())

    def concept_paths(self, path: Path, recursive: bool) -> Tuple[Path, ...]:
        """Return the Concept and its direct or recursively linked Concepts.

        Args:
            path: Concept from which traversal starts.
            recursive: Whether to continue through linked Concepts.

        Returns:
            Concept paths in deterministic traversal order.
        """
        start = Path(path).resolve()
        if not recursive:
            return (start,) + tuple(self.concept_links.get(start, ()))
        result: List[Path] = []
        pending = [start]
        while pending:
            current = pending.pop(0)
            if current in result:
                continue
            result.append(current)
            pending.extend(self.concept_links.get(current, ()))
        return tuple(result)


def citation_coverage(
    path: Path,
    terms: Iterable[str],
    reference_tags: Iterable[Iterable[str]],
) -> float:
    """Return the fraction of Concept term tags covered by Reference tags.

    Args:
        path: Concept whose coverage is evaluated, for failure messages.
        terms: Original-text term tags of the Concept.
        reference_tags: Tag values of each linked Reference.

    Returns:
        Covered term count divided by total term count.

    Raises:
        KnowledgeError: The Concept has no term tags.
    """
    topics = set(terms)
    if not topics:
        raise KnowledgeError(f"{path}: at least one term tag is required")
    covered: Set[str] = set()
    for tags in reference_tags:
        covered.update(topics.intersection(tags))
    return len(covered) / len(topics)


def combine_confidence(coverage: float, linked_average: float) -> float:
    total = coverage + linked_average
    return total / 2.0 if coverage and linked_average else total


def evaluate_confidence(
    root: Path,
    catalog: ParsedCatalog,
    semantic_graph: SemanticGraph,
    previous: Optional[KnowledgeIndex] = None,
) -> ConfidenceResult:
    """Evaluate one confidence result for every Concept in a command.

    Each Concept score uses catalog tag records and the shared semantic
    graph. A completed score or failure is cached by path. A link to a
    Concept on the active evaluation path is excluded from the linked
    average. Concepts whose inputs match a published record reuse its stored
    ``confidence`` value; inputs that change rebuild that Concept and every
    Concept whose linked score depends on it. Changes to unshared Reference
    tags alone do not invalidate a score. Use available catalog inputs without
    reopening documents. On failure return errors for the affected Concept
    and every dependent. Preserve independent scores.

    Args:
        root: Knowledge tree root.
        catalog: Parsed source and document records for the current tree.
        semantic_graph: Complete graph shared by the command.
        previous: Published index whose Concept scores and edges may be
            reused. An absent value evaluates every Concept.

    Returns:
        One result with a score or error for every current Concept.
    """
    root = root.resolve()
    count("confidence_result_build")
    concept_records = {
        _resolved(root, relative): relative
        for relative, record in catalog.documents.items()
        if record.document_type == "Concept"
    }
    concept_links, reference_links = _graph_links(root, semantic_graph, concept_records)
    dirty = _dirty_concepts(
        root,
        catalog,
        previous,
        concept_records,
        concept_links,
        reference_links,
    )
    scores: Dict[Path, float] = {}
    errors: Dict[Path, str] = {}
    active: Set[Path] = set()
    if previous is not None:
        for path, relative in concept_records.items():
            if path in dirty:
                continue
            scores[path] = previous.documents[relative].confidence
            count("confidence_concept_reused", relative)

    def resolve(path: Path) -> Optional[float]:
        if path in scores:
            return scores[path]
        failure = errors.get(path)
        if failure is not None:
            raise KnowledgeError(failure)
        if path in active:
            return None
        active.add(path)
        try:
            relative = concept_records[path]
            count("confidence_concept_evaluated", relative)
            terms = _concept_terms(root, relative, catalog.documents[relative])
            coverage = citation_coverage(
                root / relative,
                terms,
                (
                    _validated_tags(
                        root,
                        _relative(root, target),
                        catalog.documents[_relative(root, target)],
                    )
                    for target in reference_links.get(path, ())
                ),
            )
            linked_scores = []
            for target in concept_links.get(path, ()):
                linked = resolve(target)
                if linked is not None:
                    linked_scores.append(linked)
            linked_average = sum(linked_scores) / len(linked_scores) if linked_scores else 0.0
            score = combine_confidence(coverage, linked_average)
            scores[path] = score
            return score
        except KnowledgeError as exc:
            count("confidence_concept_error", _relative(root, path))
            errors[path] = str(exc)
            raise
        finally:
            active.discard(path)

    for path in sorted(concept_records):
        if path in scores or path in errors:
            continue
        try:
            resolve(path)
        except KnowledgeError:
            pass

    return ConfidenceResult(
        scores=scores,
        errors=errors,
        concept_links=concept_links,
        reference_links=reference_links,
        rebuilt=tuple(sorted(dirty)),
        reused=tuple(sorted(set(concept_records) - dirty)),
    )


def evaluate_document_confidence(
    root: Path,
    document: Document,
    document_cache: Optional[DocumentCache] = None,
    semantic_graph: Optional[SemanticGraph] = None,
) -> float:
    """Return one Concept score through the complete confidence result.

    Args:
        root: Knowledge tree root.
        document: Concept whose confidence is requested.
        document_cache: Command-scoped lazy document owner.
        semantic_graph: Graph shared by the caller. A direct caller omits it
            so the current tree supplies one.

    Returns:
        The score for the Concept.

    Raises:
        KnowledgeError: The Concept failed or is not a Concept document.
    """
    from .catalog import build_catalog
    from .connections import build_tree_semantic_graph

    if document_cache is None:
        document_cache = DocumentCache(loader=load_document)
    catalog = build_catalog(root, document_cache=document_cache)
    graph = semantic_graph or build_tree_semantic_graph(root, document_cache)
    return evaluate_confidence(root, catalog, graph).score(document.path)


def render_confidence(
    root: Path,
    document: Document,
    result: ConfidenceResult,
    recursive: bool,
) -> str:
    lines = [row(("concept", "confidence"))]
    for path in result.concept_paths(document.path, recursive):
        lines.append(row((_tree_path(root, path), f"{result.score(path):.6f}")))
    return "\n".join(lines) + "\n"


def _graph_links(
    root: Path,
    semantic_graph: SemanticGraph,
    concept_records: Mapping[Path, str],
) -> Tuple[
    Dict[Path, Tuple[Path, ...]],
    Dict[Path, Tuple[Path, ...]],
]:
    concept_links: Dict[Path, Tuple[Path, ...]] = {}
    reference_links: Dict[Path, Tuple[Path, ...]] = {}
    for path in sorted(concept_records):
        concepts: List[Path] = []
        references: List[Path] = []
        for edge in semantic_graph.edges_from(path):
            document_type = semantic_graph.document_types.get(edge.target)
            if document_type == "Concept":
                if edge.target not in concepts:
                    concepts.append(edge.target)
            elif document_type == "Reference":
                if edge.target not in references:
                    references.append(edge.target)
        concept_links[path] = tuple(concepts)
        reference_links[path] = tuple(references)
    return concept_links, reference_links


def _dirty_concepts(
    root: Path,
    catalog: ParsedCatalog,
    previous: Optional[KnowledgeIndex],
    concept_records: Mapping[Path, str],
    concept_links: Mapping[Path, Tuple[Path, ...]],
    reference_links: Mapping[Path, Tuple[Path, ...]],
) -> Set[Path]:
    if previous is None:
        return set(concept_records)
    dirty: Set[Path] = set()
    for path, relative in concept_records.items():
        record = catalog.documents[relative]
        previous_record = previous.documents.get(relative)
        previous_source = previous.parsed_documents.get(relative)
        if (
            previous_record is None
            or previous_source is None
            or previous_record.document_type != "Concept"
            or _concept_inputs_changed(
                root,
                catalog,
                previous.parsed_documents,
                relative,
                record,
                previous_record,
                previous_source,
                concept_links.get(path, ()),
                reference_links.get(path, ()),
            )
        ):
            dirty.add(path)
    dependents: Dict[Path, Set[Path]] = {}
    for source, targets in concept_links.items():
        for target in targets:
            dependents.setdefault(target, set()).add(source)
    pending = list(sorted(dirty))
    while pending:
        target = pending.pop()
        for source in sorted(dependents.get(target, ())):
            if source in dirty:
                continue
            dirty.add(source)
            pending.append(source)
    return dirty


def _concept_inputs_changed(
    root: Path,
    catalog: ParsedCatalog,
    previous_documents: Mapping[str, ParsedDocumentRecord],
    relative: str,
    record: ParsedDocumentRecord,
    previous_record: DocumentRecord,
    previous_source: ParsedDocumentRecord,
    concepts: Iterable[Path],
    references: Iterable[Path],
) -> bool:
    tags = tuple(record.tags)
    if set(tags) != set(previous_source.tags):
        return True
    if len(tags) != len(set(tags)):
        return True
    topical = set(Path(relative).parent.parts)
    if not topical.issubset(tags):
        return True
    current_concepts = {_relative(root, target) for target in concepts}
    previous_concepts = {
        link.file
        for link in previous_record.outbound
        if previous_documents.get(link.file) is not None and previous_documents[link.file].document_type == "Concept"
    }
    if current_concepts != previous_concepts:
        return True
    current_reference_paths = {_relative(root, target) for target in references}
    previous_references = {
        link.file
        for link in previous_record.outbound
        if previous_documents.get(link.file) is not None and previous_documents[link.file].document_type == "Reference"
    }
    if current_reference_paths != previous_references:
        return True
    terms = {tag for tag in tags if tag not in topical}
    for target in references:
        target_relative = _relative(root, target)
        target_record = catalog.documents[target_relative]
        previous_target = previous_documents.get(target_relative)
        if previous_target is None:
            return True
        try:
            _validated_tags(root, target_relative, target_record)
        except KnowledgeError:
            return True
        if terms.intersection(target_record.tags) != terms.intersection(previous_target.tags):
            return True
    return False


def _concept_terms(
    root: Path,
    relative: str,
    record: ParsedDocumentRecord,
) -> Set[str]:
    tags, topical = _record_tags(root, relative, record)
    return {tag for tag in tags if tag not in topical}


def _validated_tags(
    root: Path,
    relative: str,
    record: ParsedDocumentRecord,
) -> Set[str]:
    tags, topical = _record_tags(root, relative, record)
    if not set(tags) - topical:
        raise KnowledgeError(f"{root / relative}: at least one term tag is required")
    return set(tags)


def _record_tags(
    root: Path,
    relative: str,
    record: ParsedDocumentRecord,
) -> Tuple[Set[str], Set[str]]:
    tags = set(record.tags)
    topical = set(Path(relative).parent.parts)
    if len(tags) != len(record.tags):
        raise KnowledgeError(f"{root / relative}: duplicate tags are not allowed")
    for tag in topical:
        if tag not in tags:
            raise KnowledgeError(f"{root / relative}: missing required topical tag: {tag}")
    return tags, topical


def _relative(root: Path, path: Path) -> str:
    return path.resolve().relative_to(root).as_posix()


def _resolved(root: Path, relative: str) -> Path:
    return (root / relative).resolve()


def _tree_path(root: Path, path: Path) -> str:
    return "/" + _relative(root, path)
