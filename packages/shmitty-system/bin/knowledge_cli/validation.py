from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import List, Mapping, Optional
from urllib.parse import unquote, urlsplit

from .confidence import ConfidenceResult, evaluate_document_confidence
from .connections import (
    document_tags,
    implicit_index_targets,
    term_tags,
    topical_tags,
)
from .document import Document, DocumentCache, load_document
from .errors import KnowledgeError
from .investment import as_datetime, history_inputs, load_policy
from .ontology import (
    OntologyContextCache,
    OntologySnapshot,
    build_snapshot,
    tag_classification,
    term_tag_matches,
)
from .paths import (
    is_internal_markdown_path,
    link_occurrences,
    markdown_path_destinations,
    markdown_targets,
    resolve_internal,
)
from .reading import concept_indexes, reference_indexes
from .semantic_graph import SemanticGraph

SANCTIONED_EXECUTION_TYPES = {"Command", "Computation"}
SOURCE_MATCH_TYPES = SANCTIONED_EXECUTION_TYPES | {"Tool"}


@dataclass(frozen=True)
class Finding:
    field: str
    message: str
    severity: str = "error"


def confidence_required(
    root: Path,
    document_cache: Optional[DocumentCache] = None,
) -> bool:
    """Return whether validation requires nonzero Concept confidence.

    Args:
        root: Knowledge tree root.
        document_cache: Command-scoped lazy document owner.

    Returns:
        The boolean root ``confidence.required`` policy, defaulting to false.

    Raises:
        KnowledgeError: The policy is malformed or the supplied value is not boolean.
    """
    if document_cache is None:
        document_cache = DocumentCache(loader=load_document)
    index = document_cache.document(root / "index.md")
    confidence = index.metadata.get("confidence", {})
    if not isinstance(confidence, dict):
        raise KnowledgeError(f"{index.path}: invalid confidence policy")
    required = confidence.get("required", False)
    if not isinstance(required, bool):
        raise KnowledgeError(f"{index.path}: confidence.required must be a boolean")
    return required


def reference_root(root: Path, path: Path) -> Path:
    """Return the Reference collection root or raise KnowledgeError for an invalid location."""
    try:
        relative = path.resolve().relative_to(root.resolve())
    except ValueError as exc:
        raise KnowledgeError(f"{path}: document is outside the tree root") from exc
    if relative.parent == Path("user/declarations"):
        return root.resolve() / relative.parent
    if len(relative.parts) < 3 or relative.parts[0] not in {"sources", "tools"}:
        raise KnowledgeError(f"{path}: Reference is outside sources/ or tools/")
    return root.resolve() / relative.parts[0]


def _individual_tag_findings(
    root: Path,
    document: Document,
    snapshot: Optional[OntologySnapshot],
    document_cache: Optional[DocumentCache] = None,
    contexts: Optional[OntologyContextCache] = None,
) -> List[Finding]:
    if document.metadata.get("type") != "Concept":
        return []
    if document_cache is None:
        document_cache = DocumentCache(loader=load_document)
    if snapshot is None:
        current_matches = term_tag_matches(root, document, contexts)
    else:
        current_matches = tuple(item for item in snapshot.terms if item.concept == document.path.resolve())
    individual_tags = {item.term: item.tag for item in current_matches if item.kind == "individual"}
    if not individual_tags:
        return []
    concepts = {individual: [] for individual in individual_tags}
    if snapshot is not None:
        for item in snapshot.terms:
            if item.term in concepts and item.kind == "individual":
                concepts[item.term].append(item.concept)
    else:
        from .catalog import is_support_document

        for path in root.rglob("*.md"):
            if is_support_document(path.relative_to(root).as_posix()):
                continue
            try:
                candidate = document_cache.document(path)
                if candidate.metadata.get("type") != "Concept":
                    continue
                candidate_matches = term_tag_matches(root, candidate, contexts)
            except KnowledgeError:
                continue
            for item in candidate_matches:
                if item.term in concepts and item.kind == "individual":
                    concepts[item.term].append(candidate.path.resolve())
    findings = []
    for individual, paths in concepts.items():
        unique_paths = sorted(set(paths))
        if len(unique_paths) > 1 and not _shared_individual_topic(
            root,
            document_cache,
            contexts,
            unique_paths,
            individual_tags[individual],
        ):
            findings.append(
                Finding(
                    "tags",
                    f"individual tag {individual_tags[individual]} appears on "
                    "multiple Concepts: " + ", ".join(str(path) for path in unique_paths),
                )
            )
    return findings


def _shared_individual_topic(
    root: Path,
    document_cache: DocumentCache,
    contexts: Optional[OntologyContextCache],
    paths: List[Path],
    tag: str,
) -> bool:
    """Return whether every tagged Concept belongs to one individual topic.

    Multiple Concepts may share a named individual only inside that
    individual's topic: one directory whose ``index.md`` selects the same
    individual with ``topic_tag``. Concepts elsewhere keep independent
    identities and compete for the tag.
    """
    directories = {path.parent for path in paths}
    if len(directories) != 1:
        return False
    index = next(iter(directories)) / "index.md"
    if index not in paths:
        return False
    try:
        index_document = document_cache.document(index)
    except KnowledgeError:
        return False
    topic_tag = index_document.metadata.get("topic_tag")
    if not isinstance(topic_tag, str) or topic_tag not in document_tags(index_document):
        return False
    try:
        matches = term_tag_matches(root, index_document, contexts)
    except KnowledgeError:
        return False
    return any(
        item.tag == topic_tag and item.kind == "individual" for item in matches
    )


def tag_findings(
    root: Path,
    document: Document,
    snapshot: Optional[OntologySnapshot] = None,
    document_cache: Optional[DocumentCache] = None,
    contexts: Optional[OntologyContextCache] = None,
) -> List[Finding]:
    """Return tag findings for one knowledge document.

    Args:
        root: Knowledge tree root.
        document: Document whose tags are checked.
        snapshot: Complete ontology snapshot from the caller, when built.
        document_cache: Command-scoped lazy document owner.
        contexts: Optional command-scoped ontology context owner.

    Returns:
        Each tag error or warning found for the document.
    """
    if document_cache is None:
        document_cache = DocumentCache(loader=load_document)
    try:
        tags = document_tags(document)
        required = topical_tags(root, document)
        terms = term_tags(root, document)
    except KnowledgeError as exc:
        return [Finding("tags", str(exc))]
    findings = []
    if len(tags) != len(set(tags)):
        findings.append(Finding("tags", "duplicate tags are not allowed"))
    for tag in required:
        if tag not in tags:
            findings.append(Finding("tags", f"missing required topical tag: {tag}"))
    if not terms:
        findings.append(Finding("tags", "at least one term tag is required"))
    try:
        matched, _, unmatched = tag_classification(root, document, contexts)
        if document.metadata.get("type") == "Concept":
            if not set(matched).intersection(terms):
                findings.append(
                    Finding(
                        "tags",
                        "Concept requires an ontology-matched term tag",
                    )
                )
            findings.extend(
                _individual_tag_findings(
                    root,
                    document,
                    snapshot,
                    document_cache,
                    contexts,
                )
            )
        ontology_policy = document_cache.document(root / "index.md").metadata.get(
            "ontology",
            {},
        )
        if not isinstance(ontology_policy, dict):
            raise KnowledgeError("ontology policy must be a mapping")
        policy = ontology_policy.get("term_tags")
        if policy not in (None, "required", "warn"):
            raise KnowledgeError("ontology.term_tags must be required or warn")
        if policy:
            for tag in set(unmatched).intersection(terms):
                findings.append(
                    Finding("tags", f"unmatched ontology term tag: {tag}", "warning" if policy == "warn" else "error")
                )
    except KnowledgeError as exc:
        findings.append(Finding("tags", str(exc)))
    return findings


def is_resource_url(value: str) -> bool:
    if value != value.strip() or any(char.isspace() for char in value):
        return False
    try:
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return False
        parsed.port
    except ValueError:
        return False
    return True


def normalize_resource_url(value: str) -> str:
    parsed = urlsplit(value)
    return parsed._replace(
        scheme=parsed.scheme.lower(),
        netloc=parsed.netloc.lower(),
        fragment="",
    ).geturl()


def source_match_findings(
    root: Path,
    document: Document,
    document_cache: Optional[DocumentCache] = None,
) -> List[Finding]:
    """Return missing ordinary-source findings for one specialized Reference.

    Args:
        root: Knowledge tree root.
        document: Reference whose resource is checked.
        document_cache: Command-scoped lazy document owner.

    Returns:
        A resource finding when no ordinary source Reference matches.
    """
    if document.metadata.get("reference_type") not in SOURCE_MATCH_TYPES:
        return []
    if document_cache is None:
        document_cache = DocumentCache(loader=load_document)
    resource = document.metadata.get("resource")
    if not isinstance(resource, str) or not is_resource_url(resource):
        return []
    normalized = normalize_resource_url(resource)
    sources = root / "sources"
    if sources.exists():
        from .catalog import is_support_document

        for path in sources.rglob("*.md"):
            if is_support_document(path.relative_to(root).as_posix()):
                continue
            try:
                candidate = document_cache.document(path)
            except KnowledgeError:
                continue
            if candidate.metadata.get("type") != "Reference":
                continue
            if candidate.metadata.get("reference_type") is not None:
                continue
            candidate_resource = candidate.metadata.get("resource")
            if (
                isinstance(candidate_resource, str)
                and is_resource_url(candidate_resource)
                and normalize_resource_url(candidate_resource) == normalized
            ):
                return []
    return [
        Finding(
            "resource",
            f"Tool and sanctioned execution resources must match an ordinary source Reference: {resource}",
        )
    ]


def metadata_findings(document: Document) -> List[Finding]:
    findings = []
    if document.duplicate_keys:
        findings.append(
            Finding(
                "frontmatter",
                "duplicate frontmatter keys are not allowed: "
                + ", ".join(document.duplicate_keys),
            )
        )
    for field in ("title", "description"):
        value = document.metadata.get(field)
        if not isinstance(value, str) or not value.strip():
            findings.append(Finding(field, f"{field} must be a non-empty string"))
    if document.metadata.get("type") == "Reference":
        declaration = document.metadata.get("reference_type") == "Declaration"
        if declaration:
            for field in ("resource", "resource_type"):
                if field in document.metadata:
                    findings.append(Finding(field, "Declaration supplies its own evidence"))
            if not document.body.strip():
                findings.append(Finding("body", "Declaration requires the user's wording"))
        for field in (("id", "attribution") if declaration else ("resource", "resource_type")):
            value = document.metadata.get(field)
            if not isinstance(value, str) or not value.strip():
                findings.append(Finding(field, f"{field} must be a non-empty string"))
        try:
            as_datetime(document.metadata.get("timestamp"), "timestamp")
        except KnowledgeError as exc:
            findings.append(Finding("timestamp", str(exc)))
        resource = document.metadata.get("resource")
        if isinstance(resource, str) and resource.strip() and not is_resource_url(resource):
            findings.append(Finding("resource", "resource must be an HTTP or HTTPS URL"))
    return findings


def required_string(container, field: str, path: str) -> List[Finding]:
    value = container.get(field) if isinstance(container, dict) else None
    if isinstance(value, str) and value.strip():
        return []
    return [Finding(path, f"{path} must be a non-empty string")]


def receipt_findings(document: Document) -> List[Finding]:
    receipt = document.metadata.get("receipt")
    if isinstance(receipt, list):
        return []
    return [Finding("receipt", "receipt must be a list")]


def attester_findings(document: Document) -> List[Finding]:
    return required_string(
        document.metadata.get("attester"),
        "command",
        "attester.command",
    )


def subtype_findings(document: Document) -> List[Finding]:
    subtype = document.metadata.get("reference_type")
    if subtype == "Command":
        return (
            required_string(document.metadata, "runtime", "runtime")
            + required_string(document.metadata, "command", "command")
            + receipt_findings(document)
            + attester_findings(document)
        )
    if subtype != "Computation":
        return []
    findings = receipt_findings(document) + attester_findings(document)
    commands = document.metadata.get("commands")
    if not isinstance(commands, list):
        return findings + [Finding("commands", "commands must contain at least two entries")]
    if len(commands) < 2:
        findings.append(Finding("commands", "commands must contain at least two entries"))
    for index, command in enumerate(commands):
        findings.extend(
            required_string(
                command,
                "runtime",
                f"commands[{index}].runtime",
            )
        )
        findings.extend(
            required_string(
                command,
                "command",
                f"commands[{index}].command",
            )
        )
    return findings


def image_findings(
    root: Path,
    document: Document,
    destination: Optional[str],
) -> List[Finding]:
    """Return findings for one embedded image destination.

    Local images are support assets, not document links. Accept a local
    image path inside the tree root, including support subdirectories.
    Remote images and root escapes produce a finding. An unresolved
    destination supplies no evidence and is accepted.

    Args:
        root: Knowledge tree root.
        document: Document whose body embeds the image.
        destination: Resolved image destination, when one exists.

    Returns:
        Each image error found for the destination.
    """
    if destination is None:
        return []
    parsed = urlsplit(destination)
    if parsed.scheme or parsed.netloc:
        return [
            Finding(
                "body",
                f"remote image link is not allowed: {destination}",
            )
        ]
    raw = unquote(parsed.path)
    if not raw:
        return [
            Finding(
                "body",
                f"image link has no local file path: {destination}",
            )
        ]
    candidate = (
        root / raw.lstrip("/") if raw.startswith("/") else document.path.parent / raw
    ).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError:
        return [
            Finding(
                "body",
                f"image link escapes tree root: {destination}",
            )
        ]
    return []


def link_findings(
    root: Path,
    document: Document,
    references_only: bool,
    link_text: Optional[str] = None,
    definition_text: Optional[str] = None,
    forbidden_directory: Optional[Path] = None,
    document_cache: Optional[DocumentCache] = None,
) -> List[Finding]:
    """Return authored-link findings for one knowledge document.

    Check prohibited URLs and images independently of extraction. Enforce
    local Markdown file destinations and section-local definitions. An
    authored Concept link to any Concept in a strict ancestor topic is
    invalid, including links between index abstracts.

    Args:
        root: Knowledge tree root.
        document: Document whose links are checked.
        references_only: Whether links must stay in the source partition.
        link_text: Text that supplies authored links, when limited.
        definition_text: Text that supplies Reference definitions.
        forbidden_directory: Directory that abstract links must avoid.
        document_cache: Command-scoped lazy document owner.

    Returns:
        Each link error found for the document.
    """
    if document_cache is None:
        document_cache = DocumentCache(loader=load_document)
    findings = []
    if link_text is None:
        link_text = document.body + "\n" + document.contents
    # One scan supplies both prohibited-destination findings and the
    # consumable internal destinations resolved below.
    occurrences = link_occurrences(link_text, definition_text)
    for occurrence in occurrences:
        if occurrence.destination is None:
            if occurrence.explicit_reference:
                findings.append(
                    Finding(
                        "body",
                        "reference link has no definition in this section: "
                        + str(occurrence.label),
                    )
                )
            continue
        if occurrence.is_image:
            findings.extend(
                image_findings(root, document, occurrence.destination)
            )
            continue
        if not is_internal_markdown_path(occurrence.destination):
            findings.append(
                Finding(
                    "body",
                    "link destination is not an internal Markdown file "
                    "path: " + occurrence.destination,
                )
            )
    for raw in (
        occurrence.destination
        for occurrence in occurrences
        if not occurrence.is_image
        and is_internal_markdown_path(occurrence.destination)
    ):
        try:
            target = resolve_internal(root, document.path, raw)
        except KnowledgeError as exc:
            findings.append(Finding("body", str(exc)))
            continue
        if target is None:
            findings.append(
                Finding(
                    "body",
                    f"external or fragment link is not consumable: {raw}",
                )
            )
            continue
        if not target.exists():
            findings.append(Finding("body", f"link target does not exist: {target}"))
            continue
        if target.suffix != ".md":
            findings.append(
                Finding(
                    "body",
                    f"link target is not a Markdown document: {target}",
                )
            )
            continue
        if target.name == "log.md":
            findings.append(
                Finding(
                    "body",
                    f"link targets reserved infrastructure: {target}",
                )
            )
            continue
        try:
            target_document = document_cache.document(target)
        except KnowledgeError as exc:
            if target.name == "index.md":
                findings.append(
                    Finding(
                        "body",
                        f"link targets untyped navigation index: {target}",
                    )
                )
            else:
                findings.append(Finding("body", str(exc)))
            continue
        if target_document.metadata.get("type") not in {
            "Concept",
            "Reference",
        }:
            message = (
                "link targets untyped navigation index"
                if target.name == "index.md"
                else "link target is not consumable knowledge"
            )
            findings.append(Finding("body", f"{message}: {target}"))
            continue
        if (
            document.metadata.get("type") == "Concept"
            and target_document.metadata.get("type") == "Concept"
        ):
            # The root is navigation, not a topic; only topic directories
            # below the root prohibit ancestor Concept links.
            target_dir = target.resolve().parent
            try:
                nested_parts = document.path.resolve().parent.relative_to(
                    target_dir
                )
            except ValueError:
                nested_parts = None
            if (
                nested_parts is not None
                and nested_parts.parts
                and target_dir != root.resolve()
            ):
                findings.append(
                    Finding(
                        "body",
                        "Concept link targets a strict ancestor topic: "
                        + str(target),
                    )
                )
        if forbidden_directory is not None:
            try:
                target.resolve().relative_to(forbidden_directory.resolve())
            except ValueError:
                pass
            else:
                findings.append(
                    Finding(
                        "body",
                        f"index abstract link targets its own directory: {target}",
                    )
                )
        if references_only:
            try:
                source_partition = reference_root(root, document.path)
                target.relative_to(source_partition)
            except KnowledgeError:
                findings.append(
                    Finding(
                        "body",
                        f"Reference link leaves its source or tool hierarchy: {target}",
                    )
                )
            except ValueError:
                findings.append(Finding("body", "Reference link leaves its source or tool hierarchy: " + str(target)))
    return findings


def duplicate_path_findings(
    root: Path,
    document: Document,
) -> List[Finding]:
    seen = set()
    reported = set()
    findings = []
    text = document.body + "\n" + document.contents
    for raw in markdown_path_destinations(text):
        try:
            target = resolve_internal(root, document.path, raw)
        except KnowledgeError:
            continue
        if target is None:
            continue
        target = target.resolve()
        if target in seen and target not in reported:
            findings.append(
                Finding(
                    "body",
                    f"duplicate link filepath; use one reference-style definition: {target}",
                )
            )
            reported.add(target)
        seen.add(target)
    return findings


def index_contents_findings(
    root: Path,
    document: Document,
    document_cache: Optional[DocumentCache] = None,
) -> List[Finding]:
    """Return table-of-contents membership findings for one index.

    Args:
        root: Knowledge tree root.
        document: Index document whose contents are checked.
        document_cache: Command-scoped lazy document owner.

    Returns:
        Each contents error found for the index.
    """
    if document_cache is None:
        document_cache = DocumentCache(loader=load_document)
    linked = set()
    for raw in markdown_targets(document.contents):
        try:
            target = resolve_internal(root, document.path, raw)
        except KnowledgeError:
            continue
        if target is not None:
            linked.add(target.resolve())

    findings = []
    for child in sorted(document.path.parent.iterdir()):
        if child.name in {"index.md", "log.md", "ontology.ttl"}:
            continue
        target = child / "index.md" if child.is_dir() else child
        if target.suffix != ".md" or not target.exists():
            continue
        try:
            child_document = document_cache.document(target)
        except KnowledgeError as exc:
            findings.append(Finding("contents", str(exc)))
            continue
        if child_document.metadata.get("type") not in {"Concept", "Reference"}:
            findings.append(Finding("contents", f"immediate child is not consumable knowledge: {target}"))
            continue
        if target.resolve() not in linked:
            findings.append(
                Finding(
                    "contents",
                    f"index table of contents is missing a level entry: {child}",
                )
            )
    for target in linked:
        if target not in set(implicit_index_targets(document, document_cache)):
            findings.append(Finding("contents", f"index table of contents has a non-child entry: {target}"))
    return findings


def _declaration_identity(
    root: Path,
    document: Document,
    relative: Path,
    document_ids: Optional[Mapping[str, List[str]]],
) -> List[Finding]:
    identifier = document.metadata.get("id")
    if not isinstance(identifier, str) or not identifier.strip():
        return []  # Reported by metadata_findings.
    if document_ids is None:
        from .catalog import build_catalog

        owners = [
            path for path, record in build_catalog(root).documents.items()
            if record.metadata.get("id") == identifier
        ]
    else:
        owners = document_ids.get(identifier, [])
    return [
        Finding("id", f"Declaration ID already used by {other}")
        for other in sorted(owners) if other != relative.as_posix()
    ]


def verify(
    root: Path,
    document: Document,
    as_of: datetime,
    ontology_checked: bool = False,
    ontology_error: Optional[str] = None,
    ontology_snapshot: Optional[OntologySnapshot] = None,
    document_cache: Optional[DocumentCache] = None,
    contexts: Optional[OntologyContextCache] = None,
    semantic_graph: Optional[SemanticGraph] = None,
    confidence: Optional[ConfidenceResult] = None,
    document_ids: Optional[Mapping[str, List[str]]] = None,
) -> List[Finding]:
    """Return conformance findings for one knowledge document.

    Args:
        root: Knowledge tree root.
        document: Document to verify.
        as_of: Evaluation time for history and investment policies.
        ontology_checked: Whether the caller already built the tree snapshot.
        ontology_error: Snapshot error from the caller's build.
        ontology_snapshot: Snapshot from the caller's successful build.
        document_cache: Command-scoped lazy document owner.
        contexts: Command-scoped ontology context owner.
        semantic_graph: Command-scoped graph for a direct confidence call.
        document_ids: Tree-relative paths grouped by ID. Direct calls discover owners on demand.
        confidence: Command-level confidence result shared by the caller.
            A direct caller omits it so this document supplies a cold result.

    Returns:
        Each error and warning found for the document.
    """
    if document_cache is None:
        document_cache = DocumentCache(loader=load_document)
    if ontology_checked:
        if ontology_error is not None:
            snapshot_finding = Finding("ontology", ontology_error)
        else:
            snapshot_finding = None
    else:
        try:
            ontology_snapshot = build_snapshot(
                root,
                None,
                document_cache,
                contexts,
            )
            snapshot_finding = None
        except KnowledgeError as exc:
            snapshot_finding = Finding("ontology", str(exc))
    findings: List[Finding] = metadata_findings(document) + tag_findings(
        root,
        document,
        ontology_snapshot,
        document_cache,
        contexts,
    )
    if snapshot_finding is not None:
        findings.append(snapshot_finding)
    try:
        load_policy(root, document_cache)
    except KnowledgeError as exc:
        if document.metadata.get("type") == "Reference":
            findings.append(Finding("investment", str(exc)))
    findings.extend(duplicate_path_findings(root, document))
    document_type = document.metadata.get("type")
    is_index = document.path.name == "index.md"
    try:
        relative = document.path.resolve().relative_to(root.resolve())
    except ValueError:
        return findings + [Finding("body", "document is outside the tree root")]
    declaration = document_type == "Reference" and document.metadata.get("reference_type") == "Declaration"
    collection = Path("user/declarations")
    if declaration:
        if relative.parent != collection or is_index:
            return findings + [Finding("body", "Declaration belongs directly under user/declarations/")]
        findings.extend(_declaration_identity(root, document, relative, document_ids))
    elif collection in relative.parents and (relative != collection / "index.md" or document_type != "Concept"):
        return findings + [Finding("type", "Only Declarations and the topic index belong in user/declarations/")]
    if is_index:
        if not document.has_index_separator:
            findings.append(
                Finding(
                    "body",
                    "index.md requires a horizontal separator with a blank line before and after it",
                )
            )
        findings.extend(
            link_findings(
                root,
                document,
                references_only=False,
                link_text=document.body,
                definition_text=document.body,
                forbidden_directory=document.path.parent,
                document_cache=document_cache,
            )
        )
        findings.extend(index_contents_findings(root, document, document_cache))
    if document_type == "Reference" and not declaration:
        findings.extend(subtype_findings(document))
        findings.extend(source_match_findings(root, document, document_cache))
        try:
            reference_root(root, document.path)
            indexes = list(reference_indexes(root, document))
        except KnowledgeError as exc:
            return findings + [Finding("body", str(exc))]
        for index_path in indexes:
            if index_path.resolve() == document.path.resolve():
                continue
            if not index_path.exists():
                findings.append(
                    Finding(
                        "body",
                        f"missing required index.md: {index_path}",
                    )
                )
            elif document_cache.document(index_path).metadata.get("type") != "Reference":
                findings.append(
                    Finding(
                        "body",
                        f"index.md is not a Reference: {index_path}",
                    )
                )
        findings.extend(
            link_findings(
                root,
                document,
                references_only=True,
                link_text=document.contents if is_index else None,
                definition_text=document.contents if is_index else None,
                document_cache=document_cache,
            )
        )
        return findings
    if document_type != "Concept" and not declaration:
        return findings + [Finding("type", "target must be a Concept or Reference document")]
    for topic_index in concept_indexes(root, document):
        if topic_index.resolve() == document.path.resolve():
            continue
        if not topic_index.exists():
            findings.append(
                Finding(
                    "body",
                    f"missing required Concept index.md: {topic_index}",
                )
            )
            continue
        try:
            if document_cache.document(topic_index).metadata.get("type") != "Concept":
                findings.append(
                    Finding(
                        "body",
                        f"topic index.md is not a Concept: {topic_index}",
                    )
                )
        except KnowledgeError as exc:
            findings.append(Finding("body", str(exc)))
    if declaration:
        return findings + link_findings(root, document, references_only=True, document_cache=document_cache)
    findings.extend(
        link_findings(
            root,
            document,
            references_only=False,
            link_text=document.contents if is_index else None,
            definition_text=document.contents if is_index else None,
            document_cache=document_cache,
        )
    )

    for target in implicit_index_targets(document, document_cache):
        if not target.exists():
            findings.append(Finding("body", f"implicit child target does not exist: {target}"))
            continue
        try:
            if document_cache.document(target).metadata.get("type") not in {"Concept", "Reference"}:
                findings.append(
                    Finding(
                        "body",
                        f"implicit child is not consumable knowledge: {target}",
                    )
                )
        except KnowledgeError as exc:
            findings.append(Finding("body", str(exc)))

    try:
        history_inputs(document, load_policy(root, document_cache), as_of)
    except KnowledgeError as exc:
        findings.append(Finding("history", str(exc)))
    try:
        if confidence_required(root, document_cache):
            if confidence is None:
                score = evaluate_document_confidence(
                    root,
                    document,
                    document_cache,
                    semantic_graph,
                )
            else:
                failure = confidence.error(document.path)
                if failure is not None:
                    raise KnowledgeError(failure)
                score = confidence.score(document.path)
            if score == 0.0:
                findings.append(
                    Finding(
                        "confidence",
                        "Concept has zero confidence while confidence.required is true",
                    )
                )
    except KnowledgeError as exc:
        findings.append(Finding("confidence", str(exc)))
    return findings
