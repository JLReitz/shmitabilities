"""Load a validated knowledge index through its complete freshness gate."""

import hashlib
import os
from pathlib import Path
from typing import Any, Dict, Mapping

from .catalog import build_catalog
from .errors import KnowledgeError
from .index_format import KnowledgeIndex, decode_index


SOURCE_SUFFIXES = frozenset({".md", ".ttl"})
PARSER_FORMAT = "knowledge-markdown/1"
EVALUATOR_FORMAT = "knowledge-evaluator/1"


def require_fresh_index(root: Path) -> KnowledgeIndex:
    """Return the published index when every authoritative source is fresh.

    Args:
        root: Knowledge tree root.

    Returns:
        The decoded complete index.

    Raises:
        KnowledgeError: The index is missing, malformed, unsupported, or stale.
    """
    index_path = root / "index.json"
    if not index_path.is_file():
        raise KnowledgeError(f"{index_path}: validated index is missing; run knowledge-cli validate")
    try:
        index = decode_index(index_path.read_bytes())
    except (OSError, ValueError) as exc:
        raise KnowledgeError(f"{index_path}: validated index is invalid; run knowledge-cli validate: {exc}") from exc
    if index.formats.parser != PARSER_FORMAT:
        raise KnowledgeError(
            f"{index_path}: stale fingerprint format:parser; "
            f"expected {PARSER_FORMAT}; observed {index.formats.parser}; "
            "run knowledge-cli validate"
        )
    if index.formats.evaluator != EVALUATOR_FORMAT:
        raise KnowledgeError(
            f"{index_path}: stale fingerprint format:evaluator; "
            f"expected {EVALUATOR_FORMAT}; observed {index.formats.evaluator}; "
            "run knowledge-cli validate"
        )
    current = _source_hashes(root)
    stored = {path: source.content_hash for path, source in index.sources.items()}
    for path in sorted(set(stored) | set(current)):
        expected = stored.get(path, "absent")
        observed = current.get(path, "absent")
        if expected != observed:
            raise KnowledgeError(
                f"{index_path}: stale fingerprint source:{path}; "
                f"expected {expected}; observed {observed}; "
                "run knowledge-cli validate"
            )
    current_sources = build_catalog(root, index).sources
    for path in sorted(index.sources):
        expected = index.sources[path]
        observed = current_sources[path]
        _require_equal(index_path, f"source:{path}:path", expected.path, observed.path)
        _require_equal(index_path, f"source:{path}:size", expected.size, observed.size)
        _require_equal(
            index_path,
            f"source:{path}:modified_ns",
            expected.modified_ns,
            observed.modified_ns,
        )
        _require_equal(
            index_path,
            f"source:{path}:directory_inventory",
            expected.directory_inventory,
            observed.directory_inventory,
        )
        for component in sorted(set(expected.components) | set(observed.components)):
            _require_equal(
                index_path,
                f"component:{path}:{component}",
                expected.components.get(component, "absent"),
                observed.components.get(component, "absent"),
            )
    return index


def _require_equal(index_path: Path, key: str, expected: Any, observed: Any) -> None:
    if expected != observed:
        raise KnowledgeError(
            f"{index_path}: stale fingerprint {key}; expected {expected}; "
            f"observed {observed}; run knowledge-cli validate"
        )


def _source_hashes(root: Path) -> Mapping[str, str]:
    if not root.is_dir():
        raise KnowledgeError(f"{root}: knowledge tree root is not a directory")
    result: Dict[str, str] = {}
    for directory, child_directories, filenames in os.walk(root):
        child_directories.sort()
        for filename in sorted(filenames):
            path = Path(directory) / filename
            if path.suffix not in SOURCE_SUFFIXES:
                continue
            try:
                content = path.read_bytes()
            except OSError as exc:
                raise KnowledgeError(f"{path}: cannot read source fingerprint: {exc}") from exc
            result[path.relative_to(root).as_posix()] = "sha256:" + hashlib.sha256(content).hexdigest()
    return result
