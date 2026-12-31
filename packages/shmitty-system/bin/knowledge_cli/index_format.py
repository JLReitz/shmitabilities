"""Persistent value representation for a validated knowledge index."""

import json
import math
from dataclasses import asdict, dataclass
from typing import Any, Dict, Mapping, Optional, Tuple

INDEX_FORMAT = "shmitty-knowledge-index/1"
PARSER_FORMAT = "knowledge-markdown/2"
EVALUATOR_FORMAT = "knowledge-evaluator/5"
# The stored fact record replaced the joined ``link`` display string with
# ``links`` root-relative source/target pairs. Records carrying the former
# field name are incompatible and must be rebuilt through validate.
LEGACY_FACT_LINK_FIELD = "link"
ONTOLOGY_SCOPE_KINDS = frozenset(
    {
        "concept",
        "authored-link",
        "structural-link",
        "intrinsic-context",
        "reachable-chain",
    }
)


class IndexFormatError(ValueError):
    """Report a malformed or unsupported persistent index value."""


@dataclass(frozen=True)
class FormatIdentifiers:
    """Identify the contracts that determine reusable index values."""

    index: str
    parser: str
    evaluator: str
    root_policy: str


@dataclass(frozen=True)
class SourceFingerprint:
    """Identify one authoritative source and its containing inventory."""

    path: str
    content_hash: str
    size: int
    modified_ns: int
    directory_inventory: str
    components: Mapping[str, str]


@dataclass(frozen=True)
class ExtractedLink:
    """Store one parsed Markdown link before semantic evaluation."""

    target: str
    origin: str


@dataclass(frozen=True)
class ParsedDocumentRecord:
    """Store normalized reusable values parsed from one Markdown source."""

    path: str
    content_hash: str
    metadata: Mapping[str, Any]
    links: Tuple[ExtractedLink, ...]
    document_type: str
    subtype: str
    title: str
    tags: Tuple[str, ...]
    structural_targets: Tuple[str, ...]
    contents: Optional[str] = None


@dataclass(frozen=True)
class SemanticLink:
    """Store one semantic document relationship."""

    file: str
    origin: str
    predicate: str
    basis: str


@dataclass(frozen=True)
class DocumentRecord:
    """Store graph and score values for one knowledge document."""

    path: str
    document_type: str
    subtype: str
    title: str
    inbound: Tuple[SemanticLink, ...]
    outbound: Tuple[SemanticLink, ...]
    connection: float
    confidence: float


@dataclass(frozen=True)
class DependencyKey:
    """Name one fingerprint consumed by a reusable derived value."""

    kind: str
    key: str
    fingerprint: str


@dataclass(frozen=True)
class StoredFinding:
    """Store one validation result."""

    field: str
    message: str
    severity: str


@dataclass(frozen=True)
class ValidationUnit:
    """Store one evaluator result and every input that determines it."""

    key: str
    dependencies: Tuple[DependencyKey, ...]
    findings: Tuple[StoredFinding, ...]


@dataclass(frozen=True)
class OntologyTerm:
    """Store one scope ontology term match."""

    concept: str
    tag: str
    term: str
    kind: str
    match: str


@dataclass(frozen=True)
class OntologyFactRecord:
    """Store one scope ontology fact.

    ``links`` pairs each originating source document with its target using
    root-relative paths, the same shape as :class:`QualifyingLinkRecord`.
    Renderers join the pairs into the display string; stored values never
    encode a joined string.
    """

    subject: str
    predicate: str
    object: str
    derived: bool
    links: Tuple[Tuple[str, str], ...] = ()


@dataclass(frozen=True)
class OntologyRequirementRecord:
    """Store one scope ontology requirement."""

    concept: str
    source_class: str
    property: str
    target_class: str
    direction: str
    question: str
    links: Tuple[str, ...]


@dataclass(frozen=True)
class QualifyingLinkRecord:
    """Store relationships that contribute to one Concept's score."""

    concept: str
    links: Tuple[Tuple[str, str], ...]


@dataclass(frozen=True)
class OntologyScopeSnapshot:
    """Store one reusable ontology evaluation scope and its dependencies.

    The ``kind`` selects the scope inputs and merge role: ``concept``,
    ``authored-link``, ``structural-link``, ``intrinsic-context``, or
    ``reachable-chain``. ``key`` starts with the kind and a colon.
    """

    key: str
    kind: str
    endpoints: Tuple[str, ...]
    structural_source: Optional[str]
    terms: Tuple[OntologyTerm, ...]
    facts: Tuple[OntologyFactRecord, ...]
    requirements: Tuple[OntologyRequirementRecord, ...]
    qualifying_links: Tuple[QualifyingLinkRecord, ...]
    dependencies: Tuple[DependencyKey, ...]


@dataclass(frozen=True)
class KnowledgeIndex:
    """Contain every value in one published validated knowledge index."""

    formats: FormatIdentifiers
    sources: Mapping[str, SourceFingerprint]
    parsed_documents: Mapping[str, ParsedDocumentRecord]
    documents: Mapping[str, DocumentRecord]
    tag_to_files: Mapping[str, Tuple[str, ...]]
    validation_units: Mapping[str, ValidationUnit]
    ontology_snapshots: Mapping[str, OntologyScopeSnapshot]


def encode_index(index: KnowledgeIndex) -> bytes:
    """Encode an index as canonical UTF-8 JSON.

    Args:
        index: Complete persistent index value.

    Returns:
        Identical UTF-8 bytes for semantically identical complete values.

    Raises:
        IndexFormatError: A value cannot be represented by the index format.
    """
    value = _index_to_value(index)
    _require_json_value(value, "index")
    try:
        text = json.dumps(
            value,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
            sort_keys=True,
        )
    except (TypeError, ValueError) as exc:
        raise IndexFormatError(f"index: cannot encode JSON: {exc}") from exc
    return (text + "\n").encode("utf-8")


def decode_index(encoded: bytes) -> KnowledgeIndex:
    """Decode and validate a persistent index artifact.

    Args:
        encoded: UTF-8 JSON bytes from an index artifact.

    Returns:
        The decoded index value. Accept unknown fields at every record
        level in supported formats. Their retention is unspecified. Required
        fields, identifiers and known value types remain checked.

    Raises:
        IndexFormatError: The bytes are not UTF-8, the JSON is malformed, the
            format identifier is unsupported, or a stored value is invalid.
    """
    try:
        text = encoded.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise IndexFormatError("index: artifact is not UTF-8") from exc
    try:
        value = json.loads(text, parse_constant=_reject_json_constant)
    except (json.JSONDecodeError, IndexFormatError) as exc:
        raise IndexFormatError(f"index: malformed JSON: {exc}") from exc
    return _index_from_value(_object(value, "index"))


def _index_to_value(index: KnowledgeIndex) -> Dict[str, Any]:
    return {
        "formats": asdict(index.formats),
        "sources": _record_map(index.sources),
        "parsed_documents": _record_map(index.parsed_documents),
        "documents": _record_map(index.documents),
        "tag_to_files": {tag: sorted(files) for tag, files in index.tag_to_files.items()},
        "validation_units": _record_map(index.validation_units),
        "ontology_snapshots": _record_map(index.ontology_snapshots),
    }


def _record_map(records: Mapping[str, Any]) -> Dict[str, Any]:
    return {key: asdict(records[key]) for key in sorted(records)}


def _index_from_value(value: Dict[str, Any]) -> KnowledgeIndex:
    _fields(
        value,
        {
            "formats",
            "sources",
            "parsed_documents",
            "documents",
            "tag_to_files",
            "validation_units",
            "ontology_snapshots",
        },
        "index",
    )
    formats = _decode_record(value["formats"], FormatIdentifiers, "index.formats")
    if formats.index != INDEX_FORMAT:
        raise IndexFormatError(
            f"index.formats.index: unsupported format identifier {formats.index!r}; expected {INDEX_FORMAT!r}"
        )
    return KnowledgeIndex(
        formats=formats,
        sources=_decode_map(value["sources"], SourceFingerprint, "index.sources"),
        parsed_documents=_decode_map(
            value["parsed_documents"],
            ParsedDocumentRecord,
            "index.parsed_documents",
            nested={"links": ExtractedLink},
        ),
        documents=_decode_map(
            value["documents"],
            DocumentRecord,
            "index.documents",
            nested={"inbound": SemanticLink, "outbound": SemanticLink},
        ),
        tag_to_files=_string_tuple_map(value["tag_to_files"], "index.tag_to_files"),
        validation_units=_decode_map(
            value["validation_units"],
            ValidationUnit,
            "index.validation_units",
            nested={
                "dependencies": DependencyKey,
                "findings": StoredFinding,
            },
        ),
        ontology_snapshots=_decode_snapshots(value["ontology_snapshots"]),
    )


def _decode_snapshots(value: Any) -> Dict[str, OntologyScopeSnapshot]:
    records = _object(value, "index.ontology_snapshots")
    result = {}
    for key, raw in records.items():
        path = f"index.ontology_snapshots.{key}"
        item = _object(raw, path)
        _fields(item, set(OntologyScopeSnapshot.__annotations__), path)
        kind = _string(item["kind"], f"{path}.kind")
        if kind not in ONTOLOGY_SCOPE_KINDS:
            raise IndexFormatError(f"{path}.kind: unsupported ontology scope kind {kind!r}")
        stored_key = _string(item["key"], f"{path}.key")
        if not stored_key.startswith(kind + ":"):
            raise IndexFormatError(f"{path}.key: scope key must start with {kind + ':'!r}")
        if stored_key != key:
            raise IndexFormatError(f"{path}.key: scope key must match its map key {key!r}")
        result[key] = OntologyScopeSnapshot(
            key=stored_key,
            kind=kind,
            endpoints=_string_tuple(item["endpoints"], f"{path}.endpoints"),
            structural_source=_optional_string(item["structural_source"], f"{path}.structural_source"),
            terms=_record_tuple(item["terms"], OntologyTerm, f"{path}.terms"),
            facts=_fact_records(item["facts"], f"{path}.facts"),
            requirements=_record_tuple(
                item["requirements"],
                OntologyRequirementRecord,
                f"{path}.requirements",
                nested_string_tuples={"links"},
            ),
            qualifying_links=_qualifying_links(item["qualifying_links"], f"{path}.qualifying_links"),
            dependencies=_record_tuple(
                item["dependencies"],
                DependencyKey,
                f"{path}.dependencies",
            ),
        )
    return result


def _decode_map(
    value: Any,
    record_type: type,
    path: str,
    nested: Optional[Mapping[str, type]] = None,
) -> Dict[str, Any]:
    records = _object(value, path)
    return {key: _decode_record(raw, record_type, f"{path}.{key}", nested) for key, raw in records.items()}


def _decode_record(
    value: Any,
    record_type: type,
    path: str,
    nested: Optional[Mapping[str, type]] = None,
) -> Any:
    item = _object(value, path)
    expected = set(record_type.__annotations__)
    _fields(item, expected, path)
    decoded = {}
    for field, annotation in record_type.__annotations__.items():
        field_path = f"{path}.{field}"
        raw = item[field]
        if nested and field in nested:
            decoded[field] = _record_tuple(raw, nested[field], field_path)
        elif field in {"tags", "structural_targets", "links"}:
            decoded[field] = _string_tuple(raw, field_path)
        elif field == "metadata":
            decoded[field] = _object(raw, field_path)
            _require_json_value(decoded[field], field_path)
        elif field == "components":
            decoded[field] = _string_map(raw, field_path)
        elif annotation in {str, "str"}:
            decoded[field] = _string(raw, field_path)
        elif annotation in {int, "int"}:
            decoded[field] = _integer(raw, field_path)
        elif annotation in {float, "float"}:
            decoded[field] = _number(raw, field_path)
        elif annotation in {bool, "bool"}:
            decoded[field] = _boolean(raw, field_path)
        elif field == "contents":
            decoded[field] = _optional_string(raw, field_path)
        else:
            raise IndexFormatError(f"{field_path}: unsupported field type")
    return record_type(**decoded)


def _record_tuple(
    value: Any,
    record_type: type,
    path: str,
    nested_string_tuples: Optional[set] = None,
) -> Tuple[Any, ...]:
    items = _array(value, path)
    result = []
    for index, raw in enumerate(items):
        item_path = f"{path}[{index}]"
        if nested_string_tuples:
            item = _object(raw, item_path)
            _fields(item, set(record_type.__annotations__), item_path)
            decoded = dict(item)
            for field in nested_string_tuples:
                decoded[field] = _string_tuple(item[field], f"{item_path}.{field}")
            result.append(_decode_record(decoded, record_type, item_path))
        else:
            result.append(_decode_record(raw, record_type, item_path))
    return tuple(result)


def _fact_records(value: Any, path: str) -> Tuple[OntologyFactRecord, ...]:
    result = []
    for index, raw in enumerate(_array(value, path)):
        item_path = f"{path}[{index}]"
        item = _object(raw, item_path)
        if LEGACY_FACT_LINK_FIELD in item:
            raise IndexFormatError(
                f"{item_path}: incompatible stored ontology fact record: "
                f"{LEGACY_FACT_LINK_FIELD!r} was replaced by 'links' source/target pairs; "
                "run knowledge-cli validate to rebuild the index"
            )
        _fields(item, set(OntologyFactRecord.__annotations__), item_path)
        links = []
        for pair_index, pair in enumerate(_array(item["links"], f"{item_path}.links")):
            pair_path = f"{item_path}.links[{pair_index}]"
            values = _array(pair, pair_path)
            if len(values) != 2:
                raise IndexFormatError(f"{pair_path}: expected two paths")
            links.append((_string(values[0], pair_path), _string(values[1], pair_path)))
        result.append(
            OntologyFactRecord(
                subject=_string(item["subject"], f"{item_path}.subject"),
                predicate=_string(item["predicate"], f"{item_path}.predicate"),
                object=_string(item["object"], f"{item_path}.object"),
                derived=_boolean(item["derived"], f"{item_path}.derived"),
                links=tuple(links),
            )
        )
    return tuple(result)


def _qualifying_links(value: Any, path: str) -> Tuple[QualifyingLinkRecord, ...]:
    result = []
    for index, raw in enumerate(_array(value, path)):
        item_path = f"{path}[{index}]"
        item = _object(raw, item_path)
        _fields(item, {"concept", "links"}, item_path)
        pairs = []
        for pair_index, pair in enumerate(_array(item["links"], f"{item_path}.links")):
            pair_path = f"{item_path}.links[{pair_index}]"
            values = _array(pair, pair_path)
            if len(values) != 2:
                raise IndexFormatError(f"{pair_path}: expected two paths")
            pairs.append((_string(values[0], pair_path), _string(values[1], pair_path)))
        result.append(
            QualifyingLinkRecord(
                concept=_string(item["concept"], f"{item_path}.concept"),
                links=tuple(pairs),
            )
        )
    return tuple(result)


def _string_tuple_map(value: Any, path: str) -> Dict[str, Tuple[str, ...]]:
    return {key: _string_tuple(raw, f"{path}.{key}") for key, raw in _object(value, path).items()}


def _string_map(value: Any, path: str) -> Dict[str, str]:
    return {key: _string(raw, f"{path}.{key}") for key, raw in _object(value, path).items()}


def _fields(value: Mapping[str, Any], expected: set, path: str) -> None:
    actual = set(value)
    missing = sorted(expected - actual)
    if missing:
        raise IndexFormatError(f"{path}: invalid fields: missing " + ", ".join(missing))


def _object(value: Any, path: str) -> Dict[str, Any]:
    if not isinstance(value, dict) or any(not isinstance(key, str) for key in value):
        raise IndexFormatError(f"{path}: expected an object")
    return value


def _array(value: Any, path: str) -> list:
    if not isinstance(value, (list, tuple)):
        raise IndexFormatError(f"{path}: expected an array")
    return value


def _string(value: Any, path: str) -> str:
    if not isinstance(value, str):
        raise IndexFormatError(f"{path}: expected a string")
    return value


def _optional_string(value: Any, path: str) -> Optional[str]:
    if value is None:
        return None
    return _string(value, path)


def _string_tuple(value: Any, path: str) -> Tuple[str, ...]:
    return tuple(_string(item, f"{path}[{index}]") for index, item in enumerate(_array(value, path)))


def _integer(value: Any, path: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise IndexFormatError(f"{path}: expected an integer")
    return value


def _number(value: Any, path: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise IndexFormatError(f"{path}: expected a number")
    result = float(value)
    if not math.isfinite(result):
        raise IndexFormatError(f"{path}: expected a finite number")
    return result


def _boolean(value: Any, path: str) -> bool:
    if not isinstance(value, bool):
        raise IndexFormatError(f"{path}: expected a boolean")
    return value


def _require_json_value(value: Any, path: str) -> None:
    if value is None or isinstance(value, (str, bool, int)):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise IndexFormatError(f"{path}: expected a finite number")
        return
    if isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            _require_json_value(item, f"{path}[{index}]")
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise IndexFormatError(f"{path}: expected string object keys")
            _require_json_value(item, f"{path}.{key}")
        return
    raise IndexFormatError(f"{path}: value is not JSON compatible")


def _reject_json_constant(value: str) -> None:
    raise IndexFormatError(f"invalid numeric constant {value}")
