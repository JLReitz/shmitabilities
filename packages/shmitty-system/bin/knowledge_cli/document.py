import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple

from shmitty_core.frontmatter import (
    load_frontmatter,
)
from shmitty_core.frontmatter import (
    split_frontmatter as split_shared_frontmatter,
)

from .errors import KnowledgeError
from .measurements import count, measure

INDEX_SEPARATOR_PATTERN = re.compile(r"(?:^|\n)[ \t]*\n---[ \t]*\n[ \t]*\n")


@dataclass(frozen=True)
class Document:
    path: Path
    metadata: dict[str, Any]
    body: str
    contents: str = ""
    has_index_separator: bool = False
    duplicate_keys: Tuple[str, ...] = ()

    @property
    def concept_body(self) -> str:
        """Include both authored sections of a topic Concept."""
        if self.path.name == "index.md" and self.metadata.get("type") == "Concept":
            return self.body + "\n" + self.contents
        return self.body


def split_frontmatter(text: str, path: Path) -> tuple[dict[str, Any], str]:
    parsed = split_shared_frontmatter(text, path, KnowledgeError)
    return parsed.metadata, parsed.body


def load_document(path: Path) -> Document:
    with measure("markdown_parsing", str(path)):
        parsed = load_frontmatter(path, KnowledgeError)
    metadata = parsed.metadata
    body = parsed.body
    contents = ""
    has_index_separator = False
    if path.name == "index.md" and metadata.get("type") in {"Concept", "Reference"}:
        separator = INDEX_SEPARATOR_PATTERN.search(body)
        if separator:
            contents = body[separator.end() :]
            body = body[: separator.start()]
            has_index_separator = True
    return Document(
        path=path,
        metadata=metadata,
        body=body,
        contents=contents,
        has_index_separator=has_index_separator,
        duplicate_keys=parsed.duplicate_keys,
    )


class DocumentCache:
    """Own lazily parsed Markdown documents for one command.

    The cache resolves each path once and returns the same successfully
    parsed document for later requests. It owns parsed content only; source
    fingerprints remain owned by the catalog.
    """

    def __init__(
        self,
        loader: Optional[Callable[[Path], Document]] = None,
    ) -> None:
        self._loader = loader
        self._documents: Dict[Path, Document] = {}

    def document(self, path: Path) -> Document:
        """Return the parsed document for one path.

        Args:
            path: Markdown document path inside the command's knowledge tree.

        Returns:
            The first successfully parsed document for the resolved path.

        Raises:
            KnowledgeError: The document cannot be read or parsed.
        """
        resolved = Path(path).resolve()
        document = self._documents.get(resolved)
        if document is not None:
            count("document_cache_hit", str(resolved))
            return document
        loader = self._loader or load_document
        count("document_cache_miss", str(resolved))
        document = loader(resolved)
        self._documents[resolved] = document
        return document


def load_index_for_read(path: Path) -> Document:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise KnowledgeError(f"{path}: cannot read document: {exc}") from exc
    lines = text.splitlines()
    if path.name == "index.md" and (not lines or lines[0].strip() != "---"):
        return Document(path=path, metadata={}, body="", contents=text)
    return load_document(path)
