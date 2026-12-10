"""Build and atomically publish complete validated knowledge indexes."""

import os
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, Mapping, Optional, Tuple

from .catalog import PARSER_FORMAT, ParsedCatalog, build_catalog
from .confidence import ConfidenceResult, evaluate_confidence
from .document import DocumentCache
from .errors import KnowledgeError
from .index_format import (
    INDEX_FORMAT,
    DependencyKey,
    DocumentRecord,
    FormatIdentifiers,
    KnowledgeIndex,
    OntologyScopeSnapshot,
    SemanticLink,
    StoredFinding,
    ValidationUnit,
    decode_index,
    encode_index,
)
from .investment import load_policy
from .measurements import count
from .ontology import (
    OntologyContextCache,
    OntologySnapshot,
)
from .ontology_index import OntologyEvaluation, evaluate_ontology
from .semantic_graph import SemanticGraph, build_semantic_graph
from .tsv import row
from .validation import Finding, verify

EVALUATOR_FORMAT = "knowledge-evaluator/1"


@dataclass(frozen=True)
class ValidationOutcome:
    """Report whether complete-tree validation published an index."""

    report: str
    valid: bool
    published: bool


@dataclass(frozen=True)
class TreeEvaluation:
    """Contain every value one complete-tree evaluation produces.

    ``candidate`` holds the complete index value when ``findings`` contain no
    error. The caller publishes that value only after its final source
    fingerprint check.
    """

    catalog: ParsedCatalog
    ontology: OntologyEvaluation
    semantic_graph: SemanticGraph
    confidence: ConfidenceResult
    findings: Tuple[Tuple[str, Finding], ...]
    candidate: Optional[KnowledgeIndex]

    @property
    def snapshot(self) -> OntologySnapshot:
        """Return the merged runtime ontology snapshot."""
        return self.ontology.snapshot

    @property
    def ontology_snapshots(self) -> Mapping[str, OntologyScopeSnapshot]:
        """Return the persistent ontology scope values."""
        return self.ontology.snapshots

    @property
    def valid(self) -> bool:
        """Return whether every finding has warning severity."""
        return not any(finding.severity == "error" for _, finding in self.findings)


def evaluate_tree(
    root: Path,
    previous: Optional[KnowledgeIndex] = None,
    document_cache: Optional[DocumentCache] = None,
    contexts: Optional[OntologyContextCache] = None,
) -> TreeEvaluation:
    """Evaluate one complete tree into every publication input.

    The evaluation builds the catalog, evaluates ontology scopes, builds the
    semantic graph, computes confidence, verifies every consumable document,
    and, when no finding has error severity, builds the complete index
    candidate. It owns its document cache and ontology context cache when the
    caller omits either value.

    Args:
        root: Knowledge tree root.
        previous: Published index whose reusable values may be consumed.
        document_cache: Command-scoped lazy document owner.
        contexts: Command-scoped ontology context owner.

    Returns:
        The runtime snapshot, persistent scopes, semantic graph, confidence
        result, findings, and complete candidate.

    Raises:
        KnowledgeError: A source, ontology, or evaluator input is invalid.
    """
    root = root.resolve()
    count("tree_evaluation_build")
    cache = document_cache or DocumentCache()
    owned = contexts is None
    active = contexts or OntologyContextCache(root)
    try:
        catalog = build_catalog(root, previous, document_cache=cache)
        ontology = evaluate_ontology(
            root,
            catalog,
            previous.ontology_snapshots if previous is not None else None,
            cache,
            active,
        )
        semantic_graph = build_semantic_graph(
            root,
            catalog,
            ontology.snapshots,
        )
        confidence = evaluate_confidence(
            root,
            catalog,
            semantic_graph,
            _reusable_index(previous),
        )
        findings = _validate_documents(
            root,
            catalog,
            ontology.snapshot,
            cache,
            active,
            semantic_graph,
            confidence,
        )
        candidate = None
        if not any(finding.severity == "error" for _, finding in findings):
            candidate = _candidate(
                root,
                catalog,
                ontology.snapshot,
                ontology.snapshots,
                findings,
                previous,
                cache,
                semantic_graph,
                confidence,
            )
        return TreeEvaluation(
            catalog,
            ontology,
            semantic_graph,
            confidence,
            findings,
            candidate,
        )
    finally:
        if owned:
            active.close()


def validate_and_publish(root: Path) -> ValidationOutcome:
    """Validate one complete tree and atomically publish its index.

    One evaluation produces every publication input. Invalid source or
    evaluation results return a normal unpublished outcome. An operational
    failure raises ``KnowledgeError``. Every path that exits before atomic
    replacement retains the last published index.

    Args:
        root: Knowledge tree root.

    Returns:
        Complete-tree findings and publication state.

    Raises:
        KnowledgeError: The root or an operational dependency is unavailable,
            or the tree changes during the final fingerprint check.
    """
    root = root.resolve()
    if not root.is_dir():
        raise KnowledgeError(f"{root}: knowledge tree root is not a directory")
    previous = _load_previous(root / "index.json")
    with OntologyContextCache(root) as contexts:
        try:
            evaluation = evaluate_tree(
                root,
                previous,
                DocumentCache(),
                contexts,
            )
        except KnowledgeError as exc:
            count("index_publication", "failure-retained")
            return ValidationOutcome(_failure_report(str(exc)), False, False)
        if not evaluation.valid:
            count("index_publication", "invalid-retained")
            return ValidationOutcome(_findings_report(evaluation.findings, False), False, False)
        candidate = evaluation.candidate
        if candidate is None:
            raise KnowledgeError(f"{root}: valid evaluation produced no index candidate")
        try:
            encoded = encode_index(candidate)
            _publish(root, candidate, encoded)
            count("index_publication", "published")
        except KnowledgeError:
            raise
        except OSError as exc:
            raise KnowledgeError(f"{root}: cannot publish index: {exc}") from exc
    return ValidationOutcome(_findings_report(evaluation.findings, True), True, True)


def _reusable_index(
    previous: Optional[KnowledgeIndex],
) -> Optional[KnowledgeIndex]:
    if previous is None or previous.formats.parser != PARSER_FORMAT or previous.formats.evaluator != EVALUATOR_FORMAT:
        return None
    return previous


def _load_previous(path: Path) -> Optional[KnowledgeIndex]:
    if not path.is_file():
        return None
    try:
        return decode_index(path.read_bytes())
    except (OSError, ValueError):
        return None


def _validate_documents(
    root: Path,
    catalog: ParsedCatalog,
    snapshot: OntologySnapshot,
    document_cache: DocumentCache,
    contexts: OntologyContextCache,
    semantic_graph: SemanticGraph,
    confidence: ConfidenceResult,
) -> Tuple[Tuple[str, Finding], ...]:
    evaluated = datetime.now(timezone.utc)
    result = []
    for path, record in sorted(catalog.documents.items()):
        if record.document_type not in {"Concept", "Reference"}:
            continue
        document = document_cache.document(root / path)
        result.extend(
            (path, finding)
            for finding in verify(
                root,
                document,
                evaluated,
                ontology_checked=True,
                ontology_snapshot=snapshot,
                document_cache=document_cache,
                contexts=contexts,
                semantic_graph=semantic_graph,
                confidence=confidence,
            )
        )
    return tuple(result)


def _candidate(
    root: Path,
    catalog: ParsedCatalog,
    snapshot: OntologySnapshot,
    ontology_snapshots: Mapping[str, OntologyScopeSnapshot],
    findings: Iterable[Tuple[str, Finding]],
    previous: Optional[KnowledgeIndex],
    document_cache: DocumentCache,
    semantic_graph: SemanticGraph,
    confidence: ConfidenceResult,
) -> KnowledgeIndex:
    findings_by_path: Dict[str, list[Finding]] = {}
    for path, finding in findings:
        findings_by_path.setdefault(path, []).append(finding)
    documents = {}
    tag_to_files: Dict[str, list[str]] = {}
    for path, record in sorted(catalog.documents.items()):
        if record.document_type not in {"Concept", "Reference"}:
            continue
        for tag in record.tags:
            tag_to_files.setdefault(tag, []).append(path)
        score = confidence.score(root / path) if record.document_type == "Concept" else 0.0
        documents[path] = DocumentRecord(
            path=path,
            document_type=record.document_type,
            subtype=record.subtype,
            title=record.title,
            inbound=(),
            outbound=_graph_links(root, catalog, semantic_graph, path),
            connection=_connection_score(
                root,
                snapshot,
                root / path,
                document_cache,
            ),
            confidence=score,
        )
    inbound: Dict[str, list[SemanticLink]] = {}
    for source, document in documents.items():
        for link in document.outbound:
            inbound.setdefault(link.file, []).append(SemanticLink(source, link.origin, link.predicate, link.basis))
    documents = {
        path: DocumentRecord(
            path=value.path,
            document_type=value.document_type,
            subtype=value.subtype,
            title=value.title,
            inbound=tuple(sorted(inbound.get(path, ()), key=_semantic_key)),
            outbound=value.outbound,
            connection=value.connection,
            confidence=value.confidence,
        )
        for path, value in documents.items()
    }
    computed_units = {
        path: ValidationUnit(
            key=path,
            dependencies=_document_dependencies(catalog, path),
            findings=tuple(
                StoredFinding(item.field, item.message, item.severity) for item in findings_by_path.get(path, ())
            ),
        )
        for path in documents
    }
    reusable_units = (
        previous.validation_units
        if previous is not None
        and previous.formats.parser == PARSER_FORMAT
        and previous.formats.evaluator == EVALUATOR_FORMAT
        else {}
    )
    units = {
        path: reusable_units[path]
        if path in reusable_units
        and reusable_units[path].dependencies == unit.dependencies
        and reusable_units[path].findings == unit.findings
        else unit
        for path, unit in computed_units.items()
    }
    root_policy = catalog.sources.get("index.md")
    return KnowledgeIndex(
        formats=FormatIdentifiers(
            INDEX_FORMAT,
            PARSER_FORMAT,
            EVALUATOR_FORMAT,
            root_policy.content_hash if root_policy else "",
        ),
        sources=catalog.sources,
        parsed_documents=catalog.documents,
        documents=documents,
        tag_to_files={tag: tuple(sorted(paths)) for tag, paths in tag_to_files.items()},
        validation_units=units,
        ontology_snapshots=ontology_snapshots,
    )


def _graph_links(
    root: Path,
    catalog: ParsedCatalog,
    semantic_graph: SemanticGraph,
    source: str,
) -> Tuple[SemanticLink, ...]:
    links = []
    for edge in semantic_graph.edges_from(root / source):
        relative = edge.target.relative_to(root).as_posix()
        if relative in catalog.documents:
            links.append(
                SemanticLink(
                    relative,
                    edge.origin,
                    edge.predicate,
                    edge.basis,
                )
            )
    return tuple(sorted(set(links), key=_semantic_key))


def _semantic_key(link: SemanticLink) -> Tuple[str, str, str, str]:
    return link.file, link.origin, link.predicate, link.basis


def _connection_score(
    root: Path,
    snapshot: OntologySnapshot,
    path: Path,
    document_cache: DocumentCache,
) -> float:
    target = load_policy(root, document_cache).connection_target
    if target is None:
        return 1.0
    fulfilled, open_count, qualifying = snapshot.connection_counts(path)
    coverage = fulfilled / (fulfilled + open_count) if fulfilled + open_count else 1.0
    breadth = (fulfilled + qualifying) / (fulfilled + qualifying + max(target - qualifying, 0))
    return coverage * breadth


def _document_dependencies(
    catalog: ParsedCatalog,
    path: str,
) -> Tuple[DependencyKey, ...]:
    source = catalog.sources[path]
    dependencies = [DependencyKey("source", path, source.content_hash)]
    dependencies.extend(DependencyKey("component", f"{path}:{key}", value) for key, value in source.components.items())
    dependencies.append(
        DependencyKey(
            "directory-inventory",
            "" if Path(path).parent.as_posix() == "." else Path(path).parent.as_posix(),
            source.directory_inventory,
        )
    )
    return tuple(sorted(dependencies, key=lambda item: (item.kind, item.key)))


def _publish(root: Path, candidate: KnowledgeIndex, encoded: bytes) -> None:
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".index.json.",
        suffix=".tmp",
        dir=str(root),
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        current = build_catalog(root, candidate)
        if current.sources != candidate.sources:
            raise KnowledgeError(f"{root}: knowledge tree changed during final fingerprint check")
        os.replace(temporary, root / "index.json")
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass


def _findings_report(
    findings: Iterable[Tuple[str, Finding]],
    published: bool,
) -> str:
    lines = [row(("document", "field", "severity", "message"))]
    for path, finding in findings:
        lines.append(row((path, finding.field, finding.severity, finding.message)))
    lines.append(row(("result", "published" if published else "invalid", "", "")))
    return "\n".join(lines) + "\n"


def _failure_report(message: str) -> str:
    return (
        "\n".join(
            (
                row(("document", "field", "severity", "message")),
                row(("", "validation", "error", message)),
                row(("result", "invalid", "", "")),
            )
        )
        + "\n"
    )
