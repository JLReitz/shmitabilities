"""Shared text-report operations for the knowledge CLI and MCP server."""

import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional, Sequence, Set, Tuple, Union

from shmitty_core.workspace import find_knowledge_root

from .document import Document
from .errors import KnowledgeError
from .investment import (
    Investment,
    property_counts,
    as_datetime,
    history_inputs,
    load_policy,
)
from .index_access import require_fresh_index
from .index_format import KnowledgeIndex, StoredFinding
from .paths import resolve_document_path
from .reading import expand_read, render_read
from .tsv import row


def select_root(root: Optional[Union[str, Path]]) -> Path:
    """Return the explicit, environment, or default knowledge tree root."""
    return find_knowledge_root(
        root,
        os.environ,
        Path(os.path.expanduser("~")),
    )


def evaluation_time(raw: Optional[str]) -> datetime:
    """Return an explicit UTC evaluation time or the current UTC time."""
    return as_datetime(raw, "--as-of") if raw else datetime.now(timezone.utc)


def read_report(root: Path, documents: Sequence[str]) -> str:
    """Render documents and their required ancestor context as Markdown."""
    require_fresh_index(root)
    return render_read(
        root,
        expand_read(root, tuple(Path(document) for document in documents)),
    )


def search_report(
    root: Path,
    tags: Sequence[str] = (),
    document_type: Optional[str] = None,
    subtype: Optional[str] = None,
) -> str:
    """Render matching knowledge documents as TSV."""
    index = require_fresh_index(root)
    candidates = set(index.documents)
    for tag in tags:
        candidates.intersection_update(index.tag_to_files.get(tag, ()))
    lines = [row(("document", "type", "subtype", "tags", "title"))]
    for path in sorted(candidates):
        document = index.documents[path]
        if document_type is not None and document.document_type != document_type:
            continue
        if subtype is not None and document.subtype != subtype:
            continue
        parsed = index.parsed_documents[path]
        lines.append(row((path, document.document_type, document.subtype,
                          ", ".join(parsed.tags), document.title)))
    return "\n".join(lines) + "\n"


def connections_report(root: Path, document: str) -> str:
    """Render source, target, origin, predicate, basis, type and shared_tags as TSV."""
    index = require_fresh_index(root)
    selected = _index_path(root, index, document)
    if index.documents[selected].document_type != "Concept":
        raise KnowledgeError(f"{root / selected}: connections apply only to Concept documents")
    requested_tags = set(index.parsed_documents[selected].tags)
    lines = [row(("source", "target", "origin", "predicate", "basis", "type", "shared_tags"))]
    visited = set()

    def walk(source: str) -> None:
        if source in visited:
            return
        visited.add(source)
        for link in index.documents[source].outbound:
            target = index.documents.get(link.file)
            if target is None:
                continue
            shared = tuple(
                tag for tag in index.parsed_documents[link.file].tags
                if tag in requested_tags
            )
            lines.append(row(("/" + source, "/" + link.file,
                              link.origin, link.predicate, link.basis,
                              target.document_type, ", ".join(shared))))
            if target.document_type == "Concept":
                walk(link.file)

    walk(selected)
    return "\n".join(lines) + "\n"


def confidence_report(
    root: Path, document: str, recursive: bool = False
) -> str:
    """Render confidence for one Concept and selected linked Concepts."""
    index = require_fresh_index(root)
    selected = _index_path(root, index, document)
    if index.documents[selected].document_type != "Concept":
        raise KnowledgeError(f"{root / selected}: confidence applies only to Concept documents")
    paths = _concept_paths(index, selected, recursive)
    lines = [row(("concept", "confidence"))]
    lines.extend(row(("/" + path, f"{index.documents[path].confidence:.6f}")) for path in paths)
    return "\n".join(lines) + "\n"


def investment_report(
    root: Path, document: str, as_of: Optional[str] = None
) -> str:
    """Render the investment components for one Concept."""
    index = require_fresh_index(root)
    selected = _index_path(root, index, document)
    record = index.documents[selected]
    if record.document_type != "Concept":
        raise KnowledgeError(f"{root / selected}: investment applies only to Concept documents")
    evaluated = evaluation_time(as_of)
    policy = load_policy(root)
    parsed = index.parsed_documents[selected]
    proxy = Document(root / selected, dict(parsed.metadata), "")
    updates, exposure = history_inputs(proxy, policy, evaluated)
    consistency = ((policy.beta + exposure) / (
        policy.beta + exposure + policy.horizon
    )) ** (policy.alpha + updates)
    fulfilled, open_count, qualifying = _connection_counts(index, selected)
    score = Investment(
        record.confidence,
        consistency,
        record.connection if policy.connection_target is not None else None,
        fulfilled,
        open_count,
        qualifying,
    )
    lines = [
        row(("field", "value")),
        row(("concept", root / selected)),
        row(("evaluated", evaluated.isoformat())),
        row(("confidence", f"{score.confidence:.6f}")),
        row(("consistency", f"{score.consistency:.6f}")),
    ]
    lines.extend((
        row(("applicable", fulfilled + open_count)),
        row(("fulfilled", fulfilled)),
        row(("open", open_count)),
        row(("qualifying_links", qualifying)),
    ))
    if score.connection is not None:
        lines.extend((
            row(("target", load_policy(root).connection_target)),
            row(("connection", f"{score.connection:.6f}")),
        ))
    lines.append(row(("investment", f"{score.total:.6f}")))
    return "\n".join(lines) + "\n"


def verification_report(
    root: Path, document: str, as_of: Optional[str] = None
) -> Tuple[str, bool]:
    """Render verification findings and return whether the document is valid."""
    return verification_reports(root, (document,), as_of)


def verification_reports(
    root: Path,
    documents: Sequence[str],
    as_of: Optional[str] = None,
) -> Tuple[str, bool]:
    """Render verification findings for documents with one ontology snapshot.

    Args:
        root: Knowledge tree root.
        documents: Document paths to verify in report order.
        as_of: Optional ISO 8601 evaluation time.

    Returns:
        One field/value table per document in request order and whether all
        are valid. Include document, evaluated and result before findings.
        Errors give invalid. Warnings alone or no findings give valid.

    Raises:
        KnowledgeError: A document path or evaluation time is invalid.
    """
    index = require_fresh_index(root)
    evaluated = evaluation_time(as_of)
    reports = []
    valid = True
    for document in documents:
        selected = _index_path(root, index, document)
        findings = list(index.validation_units[selected].findings)
        parsed = index.parsed_documents[selected]
        if parsed.document_type == "Concept":
            try:
                history_inputs(
                    Document(root / selected, dict(parsed.metadata), ""),
                    load_policy(root),
                    evaluated,
                )
            except KnowledgeError as exc:
                findings.append(StoredFinding("history", str(exc), "error"))
        report, document_valid = _stored_verification_report(
            root, selected, evaluated, findings
        )
        reports.append(report)
        valid = valid and document_valid
    return "".join(reports), valid


def _stored_verification_report(
    root: Path,
    document: str,
    evaluated: datetime,
    findings: Sequence[StoredFinding],
) -> Tuple[str, bool]:
    errors = [finding for finding in findings if finding.severity == "error"]
    lines = [
        row(("field", "value")),
        row(("document", root / document)),
        row(("evaluated", evaluated.isoformat())),
        row(("result", "invalid" if errors else "valid")),
    ]
    for finding in findings:
        field = finding.field if finding.severity == "error" else "warning"
        lines.append(row((field, finding.message)))
    return "\n".join(lines) + "\n", not errors


def ontology_report(root: Path, report: str) -> str:
    """Render one ontology report as TSV.

    Facts group authored origins by triple and leave inferred origins empty.
    Requirements list the owner's applicable directional questions with
    one row per answering peer or one blank link when unanswered.
    """
    index = require_fresh_index(root)
    snapshots = tuple(index.ontology_snapshots.values())
    if report == "terms":
        lines = [row(("concept", "tag", "term", "kind", "match"))]
        terms = {item for snapshot in snapshots for item in snapshot.terms}
        for item in sorted(terms, key=lambda term: (term.concept, term.tag, term.term, term.kind)):
            lines.append(row(("/" + item.concept, item.tag, item.term, item.kind, item.match)))
        return "\n".join(lines) + "\n"
    if report == "facts":
        lines = [row(("subject", "predicate", "object", "source", "link"))]
        support: Dict[Tuple[str, str, str], Tuple[bool, Set[Tuple[str, str]]]] = {}
        for snapshot in snapshots:
            for item in snapshot.facts:
                key = (item.subject, item.predicate, item.object)
                asserted, links = support.get(key, (False, set()))
                if not item.derived:
                    asserted = True
                    links = links | set(item.links)
                support[key] = (asserted, links)
        for (subject, predicate, object_), (asserted, links) in sorted(support.items()):
            lines.append(row((
                subject,
                predicate,
                object_,
                "inferred" if not asserted else "asserted",
                ", ".join(
                    f"/{source} -> /{target}" for source, target in sorted(links)
                ),
            )))
        return "\n".join(lines) + "\n"
    lines = [row((
        "concept", "class", "property", "filler", "direction", "link", "question"
    ))]
    requirements = {}
    for snapshot in snapshots:
        for item in snapshot.requirements:
            key = (
                item.concept,
                item.source_class,
                item.property,
                item.target_class,
                item.direction,
                item.question,
            )
            requirements.setdefault(key, set()).update(item.links)
    for item, links in sorted(requirements.items()):
        concept, source_class, property_name, target_class, direction, question = item
        for link in sorted(links) or (None,):
            lines.append(row((
                "/" + concept,
                source_class,
                property_name,
                target_class,
                direction,
                "/" + link if link is not None else "",
                question,
            )))
    return "\n".join(lines) + "\n"


def _index_path(root: Path, index: KnowledgeIndex, raw: str) -> str:
    path = resolve_document_path(root, Path(raw))
    try:
        relative = path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError as exc:
        raise KnowledgeError(f"{path}: document is outside the tree root") from exc
    if relative not in index.documents:
        raise KnowledgeError(f"{path}: target must be a Concept or Reference document")
    return relative


def _concept_paths(index: KnowledgeIndex, selected: str, recursive: bool) -> Tuple[str, ...]:
    direct = tuple(
        link.file for link in index.documents[selected].outbound
        if index.documents.get(link.file) is not None
        and index.documents[link.file].document_type == "Concept"
    )
    if not recursive:
        return tuple(dict.fromkeys((selected,) + direct))
    result = []
    pending = [selected]
    while pending:
        path = pending.pop(0)
        if path in result:
            continue
        result.append(path)
        pending.extend(
            link.file for link in index.documents[path].outbound
            if index.documents.get(link.file) is not None
            and index.documents[link.file].document_type == "Concept"
        )
    return tuple(result)


def _connection_counts(index: KnowledgeIndex, selected: str) -> Tuple[int, int, int]:
    requirements = []
    qualifying = set()
    for snapshot in index.ontology_snapshots.values():
        # A supporting file can fulfill an obligation owned by its index.
        for item in snapshot.requirements:
            if item.concept != selected:
                continue
            requirements.append(item)
        for item in snapshot.qualifying_links:
            if item.concept == selected:
                qualifying.update(item.links)
    return *property_counts(requirements), len(qualifying)
