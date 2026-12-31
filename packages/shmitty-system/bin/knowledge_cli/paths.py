import re
from pathlib import Path
from typing import Dict, Iterable, List, NamedTuple, Optional, Tuple
from urllib.parse import unquote, urlsplit

from .errors import KnowledgeError


INLINE_LINK_PATTERN = re.compile(r"(?<!!)\[[^\]\n]*\]\(([^)\n]*)\)")
INLINE_IMAGE_PATTERN = re.compile(r"!\[[^\]\n]*\]\(([^)\n]*)\)")
REFERENCE_LINK_PATTERN = re.compile(
    r"(?<!!)\[([^\]\n]+)\]\[([^\]\n]*)\]"
)
REFERENCE_IMAGE_PATTERN = re.compile(
    r"!\[([^\]\n]+)\]\[([^\]\n]*)\]"
)
SHORTCUT_LINK_PATTERN = re.compile(r"(?<!!)\[([^\]\n]+)\](?![\[(])")
SHORTCUT_IMAGE_PATTERN = re.compile(r"!\[([^\]\n]+)\](?![\[(])")
REFERENCE_DEFINITION_PATTERN = re.compile(
    r"^[ ]{0,3}\[([^\]\n]+)\]:[ \t]*(?:<([^>\n]+)>|(\S+))"
    r"(?:[ \t]+.*)?$",
    re.MULTILINE,
)
AUTOLINK_PATTERN = re.compile(
    r"<([A-Za-z][A-Za-z0-9+.-]{1,31}:[^<>\s]*|"
    r"[^<>\s@]+@[^<>\s@]+)>"
)
FENCE_OPEN_PATTERN = re.compile(r"^[ ]{0,3}(`{3,}|~{3,})(.*)$")


def without_fenced_code(text: str) -> str:
    output = []
    fence_character = None
    fence_length = 0
    for line in text.splitlines(keepends=True):
        content = line.rstrip("\r\n")
        ending = line[len(content):]
        if fence_character is None:
            opening = FENCE_OPEN_PATTERN.match(content)
            if opening is None:
                output.append(line)
                continue
            fence = opening.group(1)
            if fence[0] == "`" and "`" in opening.group(2):
                output.append(line)
                continue
            fence_character = fence[0]
            fence_length = len(fence)
        elif re.fullmatch(
            r"[ ]{0,3}"
            + re.escape(fence_character)
            + r"{" + str(fence_length) + r",}[ \t]*",
            content,
        ):
            fence_character = None
            fence_length = 0
        output.append(" " * len(content) + ending)
    return "".join(output)


def normalize_reference_label(value: str) -> str:
    return " ".join(value.split()).casefold()


def link_destination(value: str) -> str:
    """Return the destination before an inline title, including an empty target.

    Remove surrounding angle brackets when present.
    """
    value = value.strip()
    if not value:
        return ""
    if value.startswith("<") and ">" in value:
        return value[1:value.index(">")]
    return value.split(maxsplit=1)[0]


def overlaps(span: Tuple[int, int], occupied: List[Tuple[int, int]]) -> bool:
    return any(span[0] < end and start < span[1] for start, end in occupied)


def image_spans(
    text: str,
    definitions: Dict[str, str],
) -> List[Tuple[int, int]]:
    spans = [match.span() for match in INLINE_IMAGE_PATTERN.finditer(text)]
    spans.extend(
        match.span() for match in REFERENCE_IMAGE_PATTERN.finditer(text)
    )
    spans.extend(
        match.span()
        for match in SHORTCUT_IMAGE_PATTERN.finditer(text)
        if normalize_reference_label(match.group(1)) in definitions
    )
    return spans


class LinkOccurrence(NamedTuple):
    """One authored link or image usage in section text.

    Attributes:
        start: Offset of the usage within the scanned text.
        label: Reference label as written, when the usage resolves
            through a reference definition.
        destination: Resolved destination, or ``None`` when no definition
            in the section supplies one.
        is_image: Whether the usage embeds an image.
        explicit_reference: Whether a full or collapsed reference form
            or an autolink marks the usage as a link even when the
            destination is external or unresolved.
    """

    start: int
    label: Optional[str]
    destination: Optional[str]
    is_image: bool
    explicit_reference: bool


def is_internal_markdown_path(destination: Optional[str]) -> bool:
    """Return whether a destination is a local Markdown file path.

    Args:
        destination: Raw link destination text.

    Returns:
        True only for local paths without a scheme, network location,
        fragment or query whose path ends in ``.md``.
    """
    if not destination:
        return False
    parsed = urlsplit(destination)
    if parsed.scheme or parsed.netloc or parsed.fragment or parsed.query:
        return False
    return unquote(parsed.path).endswith(".md")


def link_occurrences(
    body: str,
    definition_text: Optional[str] = None,
) -> List[LinkOccurrence]:
    """Return authored link and image usages in occurrence order.

    Args:
        body: Section text to scan. Fenced code and reference
            definition lines supply no usages.
        definition_text: Text that supplies reference definitions.
            The scanned text supplies them when omitted.

    Returns:
        Every inline, full, collapsed, shortcut and autolink usage plus
        every image usage, ordered by position. Autolink destinations
        are always external addresses. An unresolved shortcut usage is
        prose, not a link, and is omitted.
    """
    text = without_fenced_code(body)
    definition_source = without_fenced_code(
        body if definition_text is None else definition_text
    )
    definitions = reference_definitions(definition_source)

    visible = list(text)
    for start, end in (
        match.span() for match in REFERENCE_DEFINITION_PATTERN.finditer(text)
    ):
        for index in range(start, end):
            if visible[index] not in "\r\n":
                visible[index] = " "
    text = "".join(visible)

    occurrences: List[LinkOccurrence] = []
    occupied: List[Tuple[int, int]] = []

    for match in INLINE_IMAGE_PATTERN.finditer(text):
        occurrences.append(
            LinkOccurrence(
                match.start(),
                None,
                link_destination(match.group(1)),
                True,
                False,
            )
        )
        occupied.append(match.span())
    for match in REFERENCE_IMAGE_PATTERN.finditer(text):
        label = match.group(2) or match.group(1)
        occurrences.append(
            LinkOccurrence(
                match.start(),
                label,
                definitions.get(normalize_reference_label(label)),
                True,
                True,
            )
        )
        occupied.append(match.span())
    for match in SHORTCUT_IMAGE_PATTERN.finditer(text):
        label = match.group(1)
        destination = definitions.get(normalize_reference_label(label))
        if destination is not None:
            occurrences.append(
                LinkOccurrence(match.start(), label, destination, True, False)
            )
            occupied.append(match.span())
    for match in INLINE_LINK_PATTERN.finditer(text):
        if overlaps(match.span(), occupied):
            continue
        occurrences.append(
            LinkOccurrence(
                match.start(),
                None,
                link_destination(match.group(1)),
                False,
                False,
            )
        )
        occupied.append(match.span())
    for match in REFERENCE_LINK_PATTERN.finditer(text):
        if overlaps(match.span(), occupied):
            continue
        label = match.group(2) or match.group(1)
        occurrences.append(
            LinkOccurrence(
                match.start(),
                label,
                definitions.get(normalize_reference_label(label)),
                False,
                True,
            )
        )
        occupied.append(match.span())
    for match in AUTOLINK_PATTERN.finditer(text):
        if overlaps(match.span(), occupied):
            continue
        occurrences.append(
            LinkOccurrence(match.start(), None, match.group(1), False, True)
        )
        occupied.append(match.span())
    for match in SHORTCUT_LINK_PATTERN.finditer(text):
        if overlaps(match.span(), occupied):
            continue
        label = match.group(1)
        destination = definitions.get(normalize_reference_label(label))
        if destination is not None:
            occurrences.append(
                LinkOccurrence(match.start(), label, destination, False, False)
            )
            occupied.append(match.span())
    return sorted(occurrences, key=lambda item: item.start)


def reference_definitions(text: str) -> Dict[str, str]:
    definitions: Dict[str, str] = {}
    for match in REFERENCE_DEFINITION_PATTERN.finditer(text):
        label = normalize_reference_label(match.group(1))
        destination = match.group(2) or match.group(3)
        definitions.setdefault(label, destination)
    return definitions


def markdown_targets(
    body: str,
    definition_text: Optional[str] = None,
) -> Iterable[str]:
    """Yield internal Markdown file destinations in occurrence order.

    Resolve reference labels using definitions from ``definition_text``
    (the scanned text when omitted). Yield only local file destinations
    ending in ``.md``. Omit images, fenced code, autolinks and external,
    fragment or non-Markdown destinations. Validation reports prohibited
    and unresolved destinations independently of extraction.
    """
    for occurrence in link_occurrences(body, definition_text):
        if occurrence.is_image:
            continue
        if is_internal_markdown_path(occurrence.destination):
            yield occurrence.destination


def markdown_path_destinations(body: str) -> Iterable[str]:
    text = without_fenced_code(body)
    definitions = reference_definitions(text)
    occupied = image_spans(text, definitions)
    declared: List[Tuple[int, str]] = []
    for match in REFERENCE_DEFINITION_PATTERN.finditer(text):
        declared.append((match.start(), match.group(2) or match.group(3)))
    for match in INLINE_LINK_PATTERN.finditer(text):
        if overlaps(match.span(), occupied):
            continue
        destination = link_destination(match.group(1))
        if destination:
            declared.append((match.start(), destination))
    for _, destination in sorted(declared):
        yield destination


def resolve_internal(root: Path, source: Path, target: str) -> Optional[Path]:
    parsed = urlsplit(target)
    if parsed.scheme or parsed.netloc or parsed.fragment:
        return None
    raw = unquote(parsed.path)
    if not raw:
        return None
    candidate = (
        root / raw.lstrip("/") if raw.startswith("/") else source.parent / raw
    )
    candidate = candidate.resolve()
    resolved_root = root.resolve()
    try:
        candidate.relative_to(resolved_root)
    except ValueError as exc:
        raise KnowledgeError(
            f"{source}: link escapes tree root: {target}"
        ) from exc
    if candidate.is_dir():
        candidate = candidate / "index.md"
    return candidate


def resolve_document_path(root: Path, raw: Path) -> Path:
    candidate = raw if raw.is_absolute() else root / raw
    candidate = candidate.resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError as exc:
        raise KnowledgeError(
            f"{candidate}: document is outside the tree root"
        ) from exc
    return candidate / "index.md" if candidate.is_dir() else candidate
