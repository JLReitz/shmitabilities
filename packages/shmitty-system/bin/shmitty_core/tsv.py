"""Render tab-separated command output."""

import re
from collections.abc import Iterable

_LOGICAL_SEPARATOR = re.compile(r"\r\n|\r|\n|\t")


def cell(value: object) -> str:
    """Preserve literal backticks and flatten each tab or logical newline.

    Each tab, LF, CR or CRLF sequence becomes exactly one space, so a CRLF
    pair counts as one logical newline.
    """
    return _LOGICAL_SEPARATOR.sub(" ", str(value))


def row(values: Iterable[object]) -> str:
    """Return one TSV row."""
    return "\t".join(cell(value) for value in values)
