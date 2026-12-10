"""Build reusable parsed knowledge catalogs and dependency closures."""

import hashlib
import json
import os
from dataclasses import dataclass, replace
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, Mapping, Optional, Tuple

from .document import DocumentCache, load_document
from .index_format import (
    DependencyKey,
    ExtractedLink,
    KnowledgeIndex,
    ParsedDocumentRecord,
    SourceFingerprint,
    ValidationUnit,
)
from .paths import markdown_targets, resolve_internal

PARSER_FORMAT = "knowledge-markdown/1"
SOURCE_SUFFIXES = frozenset({".md", ".ttl"})
SUPPORT_INDEXES = frozenset({"index.md", "sources/index.md", "tools/index.md"})


@dataclass(frozen=True)
class ParsedCatalog:
    """Contain one discovered source set and its reusable Markdown records."""

    sources: Mapping[str, SourceFingerprint]
    documents: Mapping[str, ParsedDocumentRecord]


@dataclass(frozen=True)
class InvalidationClosure:
    """Name affected validation units and one changed path to each unit."""

    paths: Mapping[str, Tuple[str, ...]]

    @property
    def affected(self) -> Tuple[str, ...]:
        """Return affected validation-unit keys in stable order."""
        return tuple(sorted(self.paths))


def build_catalog(
    root: Path,
    previous: Optional[KnowledgeIndex] = None,
    parser_format: str = PARSER_FORMAT,
    document_cache: Optional[DocumentCache] = None,
) -> ParsedCatalog:
    """Discover source files and build reusable parsed-document records.

    The operation walks the tree once. It reuses a prior parsed record when
    its content hash and parser format match. A reused record receives its
    current path so a byte-identical move does not require Markdown parsing.
    Only new or changed Markdown documents are requested from the shared
    command-scoped document cache.

    Args:
        root: Knowledge tree root.
        previous: Previously published index, when one exists.
        parser_format: Parser contract identifier for created records.
        document_cache: Command-scoped lazy document owner. A private cache
            applies when omitted.

    Returns:
        Current source fingerprints and parsed Markdown documents.

    Raises:
        OSError: A discovered source cannot be read or inspected.
        KnowledgeError: A changed Markdown source cannot be parsed.
    """
    if document_cache is None:
        document_cache = DocumentCache(loader=load_document)
    discovered, inventories = _discover(root)
    previous_documents = (
        previous.parsed_documents if previous is not None and previous.formats.parser == parser_format else {}
    )
    reusable_by_hash = _reusable_documents(previous, parser_format)
    sources: Dict[str, SourceFingerprint] = {}
    documents: Dict[str, ParsedDocumentRecord] = {}

    for relative_path, source in discovered.items():
        components: Mapping[str, str] = {}
        if source["suffix"] == ".md" and not is_support_document(relative_path):
            prior = previous_documents.get(relative_path)
            if prior is not None and prior.content_hash == source["content_hash"]:
                parsed = prior
            else:
                reusable = reusable_by_hash.get(source["content_hash"])
                parsed = (
                    _move_record(root, reusable, relative_path)
                    if reusable is not None
                    else _parse_markdown(
                        root,
                        relative_path,
                        source["content_hash"],
                        document_cache,
                    )
                )
            documents[relative_path] = parsed
            components = _component_fingerprints(parsed)

        parent = _parent_key(relative_path)
        sources[relative_path] = SourceFingerprint(
            path=relative_path,
            content_hash=source["content_hash"],
            size=source["size"],
            modified_ns=source["modified_ns"],
            directory_inventory=inventories[parent],
            components=components,
        )

    return ParsedCatalog(sources=sources, documents=documents)


def dependency_fingerprints(
    sources: Mapping[str, SourceFingerprint],
) -> Mapping[Tuple[str, str], str]:
    """Return each dependency key that the current catalog can satisfy.

    Args:
        sources: Current source fingerprint records.

    Returns:
        Fingerprints keyed by dependency kind and key.
    """
    result: Dict[Tuple[str, str], str] = {}
    for path, source in sources.items():
        result[("source", path)] = source.content_hash
        result[("path", path)] = _hash_json(path)
        result[
            (
                "directory-inventory",
                _parent_key(path),
            )
        ] = source.directory_inventory
        for component, fingerprint in source.components.items():
            result[("component", f"{path}:{component}")] = fingerprint
    return result


def invalidation_closure(
    units: Mapping[str, ValidationUnit],
    current: Mapping[Tuple[str, str], str],
) -> InvalidationClosure:
    """Select stale validation units and their transitive dependents.

    A dependency with kind ``unit`` names another validation unit. Every
    returned path starts with the changed dependency and ends at its affected
    unit, which records why that unit must be rebuilt.

    Args:
        units: Previously stored validation units and their dependencies.
        current: Current fingerprints keyed by dependency kind and key.

    Returns:
        One deterministic changed-dependency path for every affected unit.
    """
    paths: Dict[str, Tuple[str, ...]] = {}
    dependents: Dict[str, list[str]] = {}

    for unit_key in sorted(units):
        unit = units[unit_key]
        for dependency in unit.dependencies:
            if dependency.kind == "unit":
                dependents.setdefault(dependency.key, []).append(unit_key)
                continue
            observed = current.get((dependency.kind, dependency.key))
            if observed != dependency.fingerprint and unit_key not in paths:
                paths[unit_key] = (_dependency_name(dependency), unit_key)

    pending = list(sorted(paths))
    while pending:
        changed_unit = pending.pop(0)
        for dependent in sorted(dependents.get(changed_unit, ())):
            if dependent in paths:
                continue
            paths[dependent] = paths[changed_unit] + (dependent,)
            pending.append(dependent)

    return InvalidationClosure(paths=paths)


def dependency(
    kind: str,
    key: str,
    fingerprints: Mapping[Tuple[str, str], str],
) -> DependencyKey:
    """Create a recorded dependency from a current fingerprint set.

    Args:
        kind: Dependency namespace.
        key: Name within the namespace.
        fingerprints: Current dependency fingerprints.

    Returns:
        A dependency suitable for a validation unit.

    Raises:
        KeyError: The requested current dependency does not exist.
    """
    return DependencyKey(kind, key, fingerprints[(kind, key)])


def unit_dependency(unit: ValidationUnit) -> DependencyKey:
    """Create a dependency on the complete stored value of one unit.

    Args:
        unit: Validation unit consumed by another unit.

    Returns:
        A dependency that changes with the unit's findings and dependencies.
    """
    value = {
        "dependencies": [
            {
                "fingerprint": item.fingerprint,
                "key": item.key,
                "kind": item.kind,
            }
            for item in unit.dependencies
        ],
        "findings": [
            {
                "field": item.field,
                "message": item.message,
                "severity": item.severity,
            }
            for item in unit.findings
        ],
    }
    return DependencyKey("unit", unit.key, _hash_json(value))


def _discover(root: Path) -> Tuple[Mapping[str, Mapping[str, Any]], Mapping[str, str]]:
    discovered: Dict[str, Mapping[str, Any]] = {}
    directory_entries: Dict[str, list[Tuple[str, str]]] = {}

    for directory, child_directories, filenames in os.walk(root):
        child_directories.sort()
        filenames.sort()
        directory_path = Path(directory)
        relative_directory = directory_path.relative_to(root).as_posix()
        if relative_directory == ".":
            relative_directory = ""
        entries = directory_entries.setdefault(relative_directory, [])
        entries.extend((name, "directory") for name in child_directories)

        for filename in filenames:
            path = directory_path / filename
            if path.suffix not in SOURCE_SUFFIXES:
                continue
            entries.append((filename, "source"))
            relative_path = path.relative_to(root).as_posix()
            content = path.read_bytes()
            stat = path.stat()
            discovered[relative_path] = {
                "content_hash": _hash_bytes(content),
                "modified_ns": stat.st_mtime_ns,
                "size": len(content),
                "suffix": path.suffix,
            }

    inventories = {directory: _hash_json(sorted(entries)) for directory, entries in directory_entries.items()}
    return dict(sorted(discovered.items())), inventories


def _reusable_documents(
    previous: Optional[KnowledgeIndex],
    parser_format: str,
) -> Mapping[str, ParsedDocumentRecord]:
    if previous is None or previous.formats.parser != parser_format:
        return {}
    return {record.content_hash: record for _, record in sorted(previous.parsed_documents.items())}


def is_support_document(relative_path: str) -> bool:
    """Return whether a Markdown source is filesystem infrastructure."""
    return relative_path in SUPPORT_INDEXES or Path(relative_path).name == "log.md"


def _parse_markdown(
    root: Path,
    relative_path: str,
    content_hash: str,
    document_cache: DocumentCache,
) -> ParsedDocumentRecord:
    document = document_cache.document(root / relative_path)
    metadata = _json_value(document.metadata)
    links = tuple(
        ExtractedLink(target, origin)
        for origin, text in (("body", document.body), ("contents", document.contents))
        for target in markdown_targets(
            text,
            document.body + "\n" + document.contents,
        )
    )
    structural_targets = []
    if document.path.name == "index.md":
        for target in markdown_targets(
            document.contents,
            document.body + "\n" + document.contents,
        ):
            resolved = resolve_internal(root, document.path, target)
            if resolved is not None:
                structural_targets.append(resolved.relative_to(root).as_posix())

    return ParsedDocumentRecord(
        path=relative_path,
        content_hash=content_hash,
        metadata=metadata,
        links=links,
        document_type=str(metadata.get("type", "")),
        subtype=str(
            metadata.get(
                "concept_type" if metadata.get("type") == "Concept" else "reference_type",
                "",
            )
        ),
        title=str(metadata.get("title", "")),
        tags=tuple(str(tag) for tag in metadata.get("tags", ())),
        structural_targets=tuple(sorted(structural_targets)),
        contents=document.contents if document.path.name == "index.md" else None,
    )


def _move_record(
    root: Path,
    record: ParsedDocumentRecord,
    relative_path: str,
) -> ParsedDocumentRecord:
    structural_targets = []
    if Path(relative_path).name == "index.md":
        source = root / relative_path
        for link in record.links:
            if link.origin != "contents":
                continue
            resolved = resolve_internal(root, source, link.target)
            if resolved is not None:
                structural_targets.append(resolved.relative_to(root).as_posix())
    return replace(
        record,
        path=relative_path,
        structural_targets=tuple(sorted(structural_targets)),
    )


def _component_fingerprints(
    document: ParsedDocumentRecord,
) -> Mapping[str, str]:
    metadata = dict(document.metadata)
    history = metadata.pop("history", None)
    tags = metadata.pop("tags", None)
    return {
        "history": _hash_json(history),
        "links": _hash_json([(link.origin, link.target) for link in document.links]),
        "metadata": _hash_json(metadata),
        "path": _hash_json(document.path),
        "structure": _hash_json(document.structural_targets),
        "tags": _hash_json(tags),
    }


def _json_value(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Mapping):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_value(item) for item in value]
    return value


def _parent_key(path: str) -> str:
    parent = Path(path).parent.as_posix()
    return "" if parent == "." else parent


def _hash_bytes(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def _hash_json(value: Any) -> str:
    encoded = json.dumps(
        value,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return _hash_bytes(encoded)


def _dependency_name(dependency: DependencyKey) -> str:
    return f"{dependency.kind}:{dependency.key}"
