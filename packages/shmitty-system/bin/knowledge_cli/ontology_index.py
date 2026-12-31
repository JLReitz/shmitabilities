"""Evaluate, reuse, and persist component-scoped ontology results."""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

from . import ontology_modules
from .catalog import ParsedCatalog
from .document import DocumentCache, load_document
from .errors import KnowledgeError
from .index_format import (
    EVALUATOR_FORMAT,
    DependencyKey,
    OntologyFactRecord,
    OntologyRequirementRecord,
    OntologyScopeSnapshot,
    OntologyTerm,
    QualifyingLinkRecord,
)
from .measurements import count
from .ontology import (
    OntologyContextCache,
    OntologyFact,
    OntologySnapshot,
    Requirement,
    TermMatch,
    _build_snapshot_scoped,
    _match,
    _rdf_modules,
)
from .paths import resolve_internal


@dataclass(frozen=True)
class OntologyEvaluation:
    """Contain one merged runtime snapshot and its persistent scope values."""

    snapshot: OntologySnapshot
    snapshots: Mapping[str, OntologyScopeSnapshot]
    rebuilt: Tuple[str, ...]
    reused: Tuple[str, ...]


@dataclass(frozen=True)
class _Scope:
    """Identify one ontology evaluation scope and its merge role."""

    kind: str
    key: str
    endpoints: Tuple[str, ...]
    structural_source: Optional[str] = None
    upstream: Tuple[str, ...] = ()


def evaluate_ontology(
    root: Path,
    catalog: ParsedCatalog,
    previous: Optional[Mapping[str, OntologyScopeSnapshot]] = None,
    document_cache: Optional[DocumentCache] = None,
    contexts: Optional[OntologyContextCache] = None,
) -> OntologyEvaluation:
    """Evaluate current ontology scopes and reuse compatible stored values.

    Reuse every valid result unaffected by the change. Equivalent Turtle,
    comments and independent links leave existing results reusable. Include
    generated topic relationships and cross-file individual evidence when
    determining whether a result is affected. Each dependency names one
    determining input: the evaluator identifier, per-tag ontology term
    matches, the endpoint link evidence a scope consumes, individual-topic
    membership, and upstream scope values. Scopes stored under a different
    evaluator identifier are never reused. Equivalent results have
    identical representations. Rebuilt scopes evaluate through the command-scoped ontology
    context cache. Reused and rebuilt scopes merge into one runtime snapshot
    with the same values as a cold evaluation. Reused scopes never construct a
    live reasoner context.

    Args:
        root: Knowledge tree root.
        catalog: Current source and parsed-document records.
        previous: Previously persisted ontology scope values.
        document_cache: Command-scoped lazy document owner.
        contexts: Optional command-scoped ontology context owner.

    Returns:
        The merged runtime snapshot, persistent scope values, and the keys
        rebuilt and reused in this evaluation.

    Raises:
        KnowledgeError: Topic validation or any scope evaluation fails.
    """
    root = root.resolve()
    owned = contexts is None
    active = contexts or OntologyContextCache(root)
    try:
        return _evaluate(
            root,
            catalog,
            previous or {},
            document_cache,
            active,
        )
    finally:
        if owned:
            active.close()


def _individual_groups(
    root: Path,
    catalog: ParsedCatalog,
    contexts: OntologyContextCache,
) -> Dict[Path, Tuple[Path, ...]]:
    """Map each individual topic's authoritative index to its Concept documents.

    An individual topic is a directory whose ``index.md`` selects a named
    individual with ``topic_tag``. Every Concept document in that directory
    describes the same individual, so the index is the authoritative
    classification and the supporting documents are evidence locations for
    that individual.

    Args:
        root: Knowledge tree root.
        catalog: Current source and parsed-document records.
        contexts: Command-scoped ontology context cache.

    Returns:
        Each individual topic index mapped to the sorted Concept documents
        in its directory, including the index itself.
    """
    members_by_directory: Dict[str, List[str]] = {}
    for path, record in catalog.documents.items():
        if record.document_type != "Concept":
            continue
        members_by_directory.setdefault(PurePosixPath(path).parent.as_posix(), []).append(path)
    groups: Dict[Path, Tuple[Path, ...]] = {}
    for path in sorted(catalog.documents):
        record = catalog.documents[path]
        if record.document_type != "Concept" or PurePosixPath(path).name != "index.md" or path == "index.md":
            continue
        parts = PurePosixPath(path).parts[:-1]
        if any(part in ("sources", "tools") for part in parts):
            continue
        tags = record.metadata.get("tags", [])
        if not isinstance(tags, list) or any(not isinstance(tag, str) for tag in tags):
            raise KnowledgeError(f"{root / path}: tags must be a list of strings")
        tag = record.metadata.get("topic_tag")
        if not isinstance(tag, str) or tag not in tags:
            continue
        terms = contexts.local_term_index(root / path)
        iri, _ = _match(tag, terms.kinds, terms.labels, root / path)
        if iri is None or "individual" not in terms.kinds[iri]:
            continue
        directory = PurePosixPath(path).parent.as_posix()
        groups[(root / path).resolve()] = tuple(
            sorted((root / member).resolve() for member in members_by_directory.get(directory, ()))
        )
    return groups


def _evaluate(
    root: Path,
    catalog: ParsedCatalog,
    previous: Mapping[str, OntologyScopeSnapshot],
    document_cache: Optional[DocumentCache],
    contexts: OntologyContextCache,
) -> OntologyEvaluation:
    if document_cache is None:
        document_cache = DocumentCache(loader=load_document)
    ontology_modules.validate_topics(root, document_cache)
    individual_topics = _individual_groups(root, catalog, contexts)
    authority_of = {
        member: authority
        for authority, members in individual_topics.items()
        for member in members
    }
    scopes = _discover_scopes(root, catalog, individual_topics)
    if not scopes:
        return OntologyEvaluation(
            snapshot=_build_snapshot_scoped(
                root,
                (root / "index.md",),
                document_cache=document_cache,
                contexts=contexts,
            ),
            snapshots={},
            rebuilt=(),
            reused=(),
        )
    records: Dict[str, OntologyScopeSnapshot] = {}
    rebuilt = []
    reused = []
    term_cache: Dict[str, Tuple[DependencyKey, ...]] = {}
    group_of: Dict[str, DependencyKey] = {}
    for authority, members in individual_topics.items():
        authority_path = authority.relative_to(root).as_posix()
        member_paths = tuple(sorted(member.relative_to(root).as_posix() for member in members))
        matches = _term_dependencies(catalog, root, authority_path, contexts, term_cache)
        fingerprint = _hash_json({
            "authority": authority_path,
            "members": member_paths,
            "terms": [(match.key, match.fingerprint) for match in matches],
        })
        for member_path in member_paths:
            group_of[member_path] = DependencyKey("individual-topic", member_path, fingerprint)
    fingerprint_cache: Dict[Tuple[Path, ...], str] = {}
    runtime_cache: Dict[Tuple[Tuple[str, ...], Optional[str]], OntologySnapshot] = {}

    for scope in scopes:
        module_paths = _module_paths(root, scope, contexts)
        reasoning = _module_reasoning(module_paths, contexts, fingerprint_cache)
        dependencies = _dependencies(
            root,
            catalog,
            scope,
            module_paths,
            reasoning,
            records,
            contexts,
            group_of,
            term_cache,
        )
        stored = previous.get(scope.key)
        if _reusable(stored, scope, dependencies):
            count("ontology_scope_reused", scope.key)
            records[scope.key] = stored
            reused.append(scope.key)
            continue
        reason = _rebuild_reason(stored, scope, dependencies)
        count("ontology_scope_rebuilt", scope.kind)
        count("ontology_scope_rebuild_reason", f"{scope.key} || {reason}")
        for changed in _changed_dependencies(stored, dependencies):
            count("ontology_dependency_changed", f"{scope.key} || {changed}")
        if scope.kind == "reachable-chain":
            record = _chain_record(root, scope, dependencies, records, contexts)
        else:
            snapshot = _runtime_snapshot(
                root,
                scope,
                document_cache,
                contexts,
                runtime_cache,
                individual_topics,
            )
            record = _scope_record(root, scope, dependencies, snapshot, authority_of)
        records[scope.key] = record
        rebuilt.append(scope.key)

    return OntologyEvaluation(
        snapshot=_merge(root, records),
        snapshots=dict(sorted(records.items())),
        rebuilt=tuple(sorted(rebuilt)),
        reused=tuple(sorted(reused)),
    )


def _discover_scopes(
    root: Path,
    catalog: ParsedCatalog,
    individual_topics: Mapping[Path, Tuple[Path, ...]],
) -> Tuple[_Scope, ...]:
    concepts = sorted(path for path, record in catalog.documents.items() if record.document_type == "Concept")
    concept_set = set(concepts)
    adjacency: Dict[str, Set[str]] = {path: set() for path in concepts}
    for path in concepts:
        for link in catalog.documents[path].links:
            if link.origin != "body":
                continue
            target = resolve_internal(root, root / path, link.target)
            if target is None:
                continue
            relative = target.relative_to(root).as_posix()
            if relative in concept_set:
                adjacency[path].add(relative)

    scopes = []
    for path in concepts:
        scopes.append(_Scope("concept", _prefix_key("concept", path), (path,)))
        scopes.append(
            _Scope(
                "intrinsic-context",
                _prefix_key("intrinsic-context", path),
                (path,),
            )
        )
    for source in concepts:
        for target in sorted(adjacency[source]):
            scopes.append(
                _Scope(
                    "authored-link",
                    _prefix_key("authored-link", source, target),
                    (source, target),
                )
            )
    for parent, child in _structural_edges(concepts):
        scopes.append(
            _Scope(
                "structural-link",
                _prefix_key("structural-link", parent, child),
                (parent, child),
                parent,
            )
        )
    # One individual documented across files acts as a single subject: the
    # files of an individual topic connect through their authoritative index.
    # Scopes keep the actual documents as endpoints.
    representative = {path: path for path in concepts}
    for authority, members in individual_topics.items():
        authority_path = authority.relative_to(root).as_posix()
        if authority_path not in representative:
            continue
        for member in members:
            member_path = member.relative_to(root).as_posix()
            if member_path in representative:
                representative[member_path] = authority_path
    subject_adjacency: Dict[str, Set[str]] = {path: set() for path in concepts}
    for path in concepts:
        for target in adjacency[path]:
            start = representative[path]
            end = representative[target]
            if start != end:
                subject_adjacency[start].add(end)

    reverse: Dict[str, Set[str]] = {}
    for start, ends in subject_adjacency.items():
        for end in ends:
            reverse.setdefault(end, set()).add(start)
    predecessors: Dict[str, Set[str]] = {}
    for source in concepts:
        origin = representative[source]
        reachable = _reachable(origin, subject_adjacency)
        direct = {representative[target] for target in adjacency[source]}
        for target in sorted(reachable - {origin} - direct):
            # An edge contributes only when its tail is reachable from the
            # origin and its head can reach this particular target.
            if target not in predecessors:
                predecessors[target] = _reachable(target, reverse)
            upstream = tuple(
                sorted(
                    _prefix_key("authored-link", start, end)
                    for start in concepts
                    if representative[start] in reachable
                    for end in adjacency[start]
                    if representative[end] in predecessors[target]
                )
            )
            scopes.append(
                _Scope(
                    "reachable-chain",
                    _prefix_key("reachable-chain", source, target),
                    (source, target),
                    upstream=upstream,
                )
            )
    for scope in scopes:
        count("ontology_scope_discovered", scope.kind)
    return tuple(scopes)


def _rebuild_reason(
    stored: Optional[OntologyScopeSnapshot],
    scope: _Scope,
    dependencies: Tuple[DependencyKey, ...],
) -> str:
    if stored is None:
        return "absent"
    if stored.key != scope.key:
        return "key-changed"
    if stored.kind != scope.kind:
        return "kind-changed"
    if stored.endpoints != scope.endpoints:
        return "endpoints-changed"
    if stored.structural_source != scope.structural_source:
        return "structural-source-changed"
    if stored.dependencies != dependencies:
        return "dependencies-changed"
    return "unknown"


def _changed_dependencies(
    stored: Optional[OntologyScopeSnapshot],
    dependencies: Tuple[DependencyKey, ...],
) -> Tuple[str, ...]:
    if stored is None:
        return ()
    before = {(item.kind, item.key): item.fingerprint for item in stored.dependencies}
    after = {(item.kind, item.key): item.fingerprint for item in dependencies}
    return tuple(
        sorted(
            f"{kind}:{key}"
            for kind, key in set(before) | set(after)
            if before.get((kind, key)) != after.get((kind, key))
        )
    )


def _structural_edges(concepts: Sequence[str]) -> Tuple[Tuple[str, str], ...]:
    edges = set()
    for parent in concepts:
        parent_path = Path(parent)
        if parent_path.name != "index.md":
            continue
        directory = parent_path.parent
        for child in concepts:
            if child == parent:
                continue
            child_path = Path(child)
            if child_path.name == "index.md":
                if child_path.parent.parent == directory:
                    edges.add((parent, child))
            elif child_path.parent == directory and child_path.name != "log.md":
                edges.add((parent, child))
    return tuple(sorted(edges))


def _reachable(source: str, adjacency: Mapping[str, Set[str]]) -> Set[str]:
    reachable = {source}
    pending = [source]
    while pending:
        current = pending.pop()
        for target in adjacency.get(current, ()):
            if target not in reachable:
                reachable.add(target)
                pending.append(target)
    return reachable


def _module_paths(
    root: Path,
    scope: _Scope,
    contexts: OntologyContextCache,
) -> Tuple[Path, ...]:
    endpoints = tuple(root / path for path in scope.endpoints)
    if scope.kind in {"concept", "intrinsic-context"}:
        return contexts.local_paths(endpoints[0])
    return contexts.union_paths(endpoints)


def _module_reasoning(
    module_paths: Tuple[Path, ...],
    contexts: OntologyContextCache,
    cache: Dict[Tuple[Path, ...], str],
) -> str:
    stored = cache.get(module_paths)
    if stored is not None:
        return stored
    _shared, el_graph, rl_graph = contexts.views(module_paths)
    stored = _hash_json(
        [
            _canonical_hash(el_graph),
            _canonical_hash(rl_graph),
        ]
    )
    cache[module_paths] = stored
    return stored


def _dependencies(
    root: Path,
    catalog: ParsedCatalog,
    scope: _Scope,
    module_paths: Tuple[Path, ...],
    reasoning: str,
    records: Mapping[str, OntologyScopeSnapshot],
    contexts: OntologyContextCache,
    group_of: Mapping[str, DependencyKey],
    term_cache: Dict[str, Tuple[DependencyKey, ...]],
) -> Tuple[DependencyKey, ...]:
    union_key = "|".join(_relative(root, path) for path in module_paths)
    items = [DependencyKey("evaluator", "", EVALUATOR_FORMAT)]
    if scope.kind in {"intrinsic-context", "authored-link", "structural-link"}:
        items.extend(group_of[path] for path in scope.endpoints if path in group_of)
    if scope.kind == "concept":
        items.append(_component(catalog, scope.endpoints[0], "tags"))
        items.extend(_term_dependencies(catalog, root, scope.endpoints[0], contexts, term_cache))
    elif scope.kind == "intrinsic-context":
        endpoint = scope.endpoints[0]
        items.append(_component(catalog, endpoint, "tags"))
        items.append(DependencyKey("ontology-reasoning", union_key, reasoning))
        items.append(_upstream(records, _prefix_key("concept", endpoint)))
        # A single-endpoint scope restricts explicit links to its endpoint,
        # so only a self link can change this result.
        items.append(_self_links(catalog, root, endpoint))
    elif scope.kind == "authored-link":
        source, target = scope.endpoints
        items.extend(
            (
                _component(catalog, source, "tags"),
                _component(catalog, target, "tags"),
                _pair_links(catalog, root, source, target),
                _pair_links(catalog, root, target, source),
            )
        )
        items.append(DependencyKey("ontology-reasoning", union_key, reasoning))
        for endpoint in scope.endpoints:
            items.append(_upstream(records, _prefix_key("intrinsic-context", endpoint)))
    elif scope.kind == "structural-link":
        parent, child = scope.endpoints
        items.extend(
            (
                _component(catalog, parent, "tags"),
                _component(catalog, child, "tags"),
                _pair_links(catalog, root, parent, child),
                _pair_links(catalog, root, child, parent),
            )
        )
        items.append(DependencyKey("ontology-reasoning", union_key, reasoning))
        for endpoint in scope.endpoints:
            items.append(_upstream(records, _prefix_key("intrinsic-context", endpoint)))
    else:
        source, target = scope.endpoints
        items.append(DependencyKey("ontology-reasoning", union_key, reasoning))
        for endpoint in (source, target):
            items.append(_upstream(records, _prefix_key("concept", endpoint)))
            items.append(
                _upstream(
                    records,
                    _prefix_key("intrinsic-context", endpoint),
                )
            )
        for key in scope.upstream:
            items.append(_upstream(records, key))
    return tuple(sorted(items, key=lambda item: (item.kind, item.key)))


def _component(
    catalog: ParsedCatalog,
    path: str,
    name: str,
) -> DependencyKey:
    source = catalog.sources.get(path)
    if source is None:
        raise KnowledgeError(f"{path}: ontology scope dependency has no source fingerprint")
    return DependencyKey(
        "component",
        f"{path}:{name}",
        source.components.get(name, ""),
    )


def _self_links(
    catalog: ParsedCatalog,
    root: Path,
    path: str,
) -> DependencyKey:
    """Name the fingerprint of the body links from one document to itself."""
    _require_source(catalog, path)
    return DependencyKey(
        "component",
        f"{path}:self-links",
        _hash_json(_body_links_to(catalog, root, path, path)),
    )


def _pair_links(
    catalog: ParsedCatalog,
    root: Path,
    source: str,
    target: str,
) -> DependencyKey:
    """Name the fingerprint of the body links from one endpoint to another."""
    _require_source(catalog, source)
    return DependencyKey(
        "component",
        f"{source} -> {target}:links",
        _hash_json(_body_links_to(catalog, root, source, target)),
    )


def _body_links_to(
    catalog: ParsedCatalog,
    root: Path,
    source: str,
    target: str,
) -> Tuple[Tuple[str, str], ...]:
    return tuple(
        sorted(
            (link.origin, link.target)
            for link in catalog.documents[source].links
            if link.origin == "body"
            and resolve_internal(root, root / source, link.target) == root / target
        )
    )


def _require_source(catalog: ParsedCatalog, path: str) -> None:
    if path not in catalog.sources:
        raise KnowledgeError(f"{path}: ontology scope dependency has no source fingerprint")


def _term_dependencies(
    catalog: ParsedCatalog,
    root: Path,
    path: str,
    contexts: OntologyContextCache,
    cache: Dict[str, Tuple[DependencyKey, ...]],
) -> Tuple[DependencyKey, ...]:
    """Name one fingerprint per tag through the endpoint's local term view."""
    stored = cache.get(path)
    if stored is not None:
        return stored
    terms = contexts.local_term_index(root / path)
    items = tuple(
        sorted(
            (
                _term_match_dependency(catalog, root, path, tag, terms)
                for tag in catalog.documents[path].tags
            ),
            key=lambda item: item.key,
        )
    )
    cache[path] = items
    return items


def _term_match_dependency(
    catalog: ParsedCatalog,
    root: Path,
    path: str,
    tag: str,
    terms,
) -> DependencyKey:
    iri, tier = _match(tag, terms.kinds, terms.labels, root / path)
    kind = ", ".join(sorted(terms.kinds[iri])) if iri is not None else ""
    return DependencyKey(
        "ontology-term",
        f"{path}:{tag}",
        _hash_json([iri, tier, kind]),
    )


def _upstream(
    records: Mapping[str, OntologyScopeSnapshot],
    key: str,
) -> DependencyKey:
    record = records.get(key)
    if record is None:
        raise KnowledgeError(f"ontology scope dependency {key}: upstream scope is absent")
    return DependencyKey("scope", key, _record_fingerprint(record))


def _reusable(
    stored: Optional[OntologyScopeSnapshot],
    scope: _Scope,
    dependencies: Tuple[DependencyKey, ...],
) -> bool:
    return (
        stored is not None
        and stored.key == scope.key
        and stored.kind == scope.kind
        and stored.endpoints == scope.endpoints
        and stored.structural_source == scope.structural_source
        and stored.dependencies == dependencies
    )


def _runtime_snapshot(
    root: Path,
    scope: _Scope,
    document_cache: DocumentCache,
    contexts: OntologyContextCache,
    cache: Dict[Tuple[Tuple[str, ...], Optional[str]], OntologySnapshot],
    individual_topics: Mapping[Path, Tuple[Path, ...]],
) -> OntologySnapshot:
    key = (scope.endpoints, scope.structural_source)
    stored = cache.get(key)
    if stored is not None:
        return stored
    stored = _build_snapshot_scoped(
        root,
        tuple(root / path for path in scope.endpoints),
        root / scope.structural_source if scope.structural_source else None,
        document_cache=document_cache,
        contexts=contexts,
        individual_topics=individual_topics,
    )
    cache[key] = stored
    return stored


def _scope_record(
    root: Path,
    scope: _Scope,
    dependencies: Tuple[DependencyKey, ...],
    snapshot: OntologySnapshot,
    authority_of: Mapping[Path, Path],
) -> OntologyScopeSnapshot:
    # Reports read the persisted scopes directly. Keep directional
    # owners as the merged validation snapshot, including supporting files.
    source = (root / scope.endpoints[0]).resolve()
    owners = {source, authority_of.get(source, source)}
    target = (root / scope.endpoints[-1]).resolve()
    inbound_owners = {target, authority_of.get(target, target)}
    include_terms = scope.kind in {"concept", "authored-link", "structural-link"}
    include_facts = scope.kind in {
        "intrinsic-context",
        "authored-link",
        "structural-link",
    }
    include_requirements = scope.kind in {
        "intrinsic-context",
        "authored-link",
        "structural-link",
    }
    include_links = scope.kind in {"authored-link", "structural-link"}
    return _record(
        scope,
        dependencies,
        terms=(
            tuple(
                OntologyTerm(
                    _relative(root, item.concept),
                    item.tag,
                    item.term,
                    item.kind,
                    item.match,
                )
                for item in snapshot.terms
            )
            if include_terms
            else ()
        ),
        facts=(
            tuple(
                OntologyFactRecord(
                    item.subject,
                    item.predicate,
                    item.object,
                    item.derived,
                    item.links,
                )
                for item in snapshot.facts
            )
            if include_facts
            else ()
        ),
        requirements=(
            tuple(
                OntologyRequirementRecord(
                    _relative(root, item.concept),
                    item.source_class,
                    item.property,
                    item.target_class,
                    item.direction,
                    item.question,
                    tuple(_relative(root, path) for path in item.links),
                )
                for item in snapshot.requirements
                if item.concept in (inbound_owners if item.direction == "inbound" else owners)
            )
            if include_requirements
            else ()
        ),
        qualifying_links=(
            tuple(
                QualifyingLinkRecord(
                    _relative(root, concept),
                    tuple(
                        (
                            _relative(root, source),
                            _relative(root, target),
                        )
                        for source, target in sorted(links)
                    ),
                )
                for concept, links in sorted(snapshot.qualifying_links.items())
            )
            if include_links
            else ()
        ),
    )


def _chain_record(
    root: Path,
    scope: _Scope,
    dependencies: Tuple[DependencyKey, ...],
    records: Mapping[str, OntologyScopeSnapshot],
    contexts: OntologyContextCache,
) -> OntologyScopeSnapshot:
    rdf, _ = _rdf_modules()
    source, target = scope.endpoints
    authored = rdf.Graph()
    for key in scope.upstream:
        for fact in records[key].facts:
            if fact.derived or not fact.links:
                continue
            authored.add(
                (
                    rdf.URIRef(fact.subject),
                    rdf.URIRef(fact.predicate),
                    rdf.URIRef(fact.object),
                )
            )
    context = contexts.union_context((root / source, root / target))
    closure = context.closure((), authored)
    source_terms = {term.term for term in records[_prefix_key("concept", source)].terms}
    target_terms = {term.term for term in records[_prefix_key("concept", target)].terms}
    facts = tuple(
        sorted(
            (
                OntologyFactRecord(
                    str(subject),
                    str(predicate),
                    str(object_),
                    True,
                    (),
                )
                for subject, predicate, object_ in closure.derived
                if str(subject) in source_terms and str(object_) in target_terms
            ),
            key=lambda item: (item.subject, item.predicate, item.object),
        )
    )
    return _record(scope, dependencies, facts=facts)


def _record(
    scope: _Scope,
    dependencies: Tuple[DependencyKey, ...],
    terms: Tuple[OntologyTerm, ...] = (),
    facts: Tuple[OntologyFactRecord, ...] = (),
    requirements: Tuple[OntologyRequirementRecord, ...] = (),
    qualifying_links: Tuple[QualifyingLinkRecord, ...] = (),
) -> OntologyScopeSnapshot:
    return OntologyScopeSnapshot(
        key=scope.key,
        kind=scope.kind,
        endpoints=scope.endpoints,
        structural_source=scope.structural_source,
        terms=terms,
        facts=facts,
        requirements=requirements,
        qualifying_links=qualifying_links,
        dependencies=dependencies,
    )


def _merge(
    root: Path,
    records: Mapping[str, OntologyScopeSnapshot],
) -> OntologySnapshot:
    terms = set()
    fact_support: Dict[Tuple[str, str, str], Tuple[bool, Set[Tuple[str, str]]]] = {}
    requirements: Dict[Tuple[Path, str, str, str, str, str], Set[Path]] = {}
    qualifying: Dict[Path, Set[Tuple[Path, Path]]] = {}
    for record in records.values():
        if record.kind == "concept":
            for item in record.terms:
                terms.add(
                    TermMatch(
                        (root / item.concept).resolve(),
                        item.tag,
                        item.term,
                        item.kind,
                        item.match,
                    )
                )
            continue
        if record.kind == "reachable-chain":
            _merge_facts(fact_support, record.facts)
            continue
        _merge_facts(fact_support, record.facts)
        for item in record.requirements:
            _merge_requirement(root, requirements, item)
        if record.kind in {"authored-link", "structural-link"}:
            for item in record.qualifying_links:
                concept = (root / item.concept).resolve()
                edges = qualifying.setdefault(concept, set())
                edges.update(
                    (
                        (root / source_path).resolve(),
                        (root / target_path).resolve(),
                    )
                    for source_path, target_path in item.links
                )
    return OntologySnapshot(
        tuple(
            sorted(
                terms,
                key=lambda item: (item.concept, item.tag, item.term),
            )
        ),
        tuple(
            OntologyFact(key[0], key[1], key[2], not asserted, tuple(sorted(links)))
            for key, (asserted, links) in sorted(fact_support.items())
        ),
        tuple(Requirement(*key, tuple(sorted(links))) for key, links in sorted(requirements.items())),
        {path: set(edges) for path, edges in sorted(qualifying.items())},
    )


def _merge_facts(
    fact_support: Dict[Tuple[str, str, str], Tuple[bool, Set[Tuple[str, str]]]],
    facts: Iterable[OntologyFactRecord],
) -> None:
    """Merge scope facts into one entry per subject-predicate-object triple.

    The triple is the whole identity: ``derived`` is not part of it. Any
    authored attribution makes the merged triple asserted and collects every
    structural originating link; only inference leaves an empty link set.
    """
    for item in facts:
        key = (item.subject, item.predicate, item.object)
        asserted, links = fact_support.get(key, (False, set()))
        if not item.derived:
            asserted = True
            links = links | set(item.links)
        fact_support[key] = (asserted, links)


def _merge_requirement(
    root: Path,
    requirements: Dict[Tuple[Path, str, str, str, str, str], Set[Path]],
    item: OntologyRequirementRecord,
) -> None:
    key = (
        (root / item.concept).resolve(),
        item.source_class,
        item.property,
        item.target_class,
        item.direction,
        item.question,
    )
    requirements.setdefault(key, set()).update((root / path).resolve() for path in item.links)


def _record_fingerprint(record: OntologyScopeSnapshot) -> str:
    return _hash_json(
        {
            "terms": [[item.concept, item.tag, item.term, item.kind, item.match] for item in record.terms],
            "facts": [
                [
                    item.subject,
                    item.predicate,
                    item.object,
                    item.derived,
                    [list(pair) for pair in item.links],
                ]
                for item in record.facts
            ],
            "requirements": [
                [
                    item.concept,
                    item.source_class,
                    item.property,
                    item.target_class,
                    item.direction,
                    item.question,
                    list(item.links),
                ]
                for item in record.requirements
            ],
            "qualifying_links": [
                [item.concept, [list(pair) for pair in item.links]] for item in record.qualifying_links
            ],
        }
    )


def _prefix_key(kind: str, *parts: str) -> str:
    return kind + ":" + " -> ".join(parts)


def _relative(root: Path, path: Path) -> str:
    return Path(path).resolve().relative_to(root).as_posix()


def _canonical_hash(graph: object) -> str:
    try:
        from rdflib.compare import to_isomorphic
    except ImportError as exc:
        raise KnowledgeError("ontology reasoning fingerprints require rdflib") from exc
    return str(to_isomorphic(graph).internal_hash())


def _hash_json(value: object) -> str:
    encoded = json.dumps(
        value,
        separators=(",", ":"),
        sort_keys=True,
    ).encode()
    return "sha256:" + hashlib.sha256(encoded).hexdigest()
