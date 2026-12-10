"""Complete validated-index freshness behavior."""

import os

import pytest

from knowledge_cli.errors import KnowledgeError
from knowledge_cli.index_access import require_fresh_index
from knowledge_cli.index_validation import validate_and_publish


def test_modified_time_only_change_rejects_complete_source_record(tmp_path):
    root = tmp_path / "knowledge"
    root.mkdir()
    source = root / "index.md"
    source.write_text("---\nknowledge_format_version: '1.0'\n---\n", encoding="utf-8")
    (root / "ontology.ttl").write_text(
        "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n",
        encoding="utf-8",
    )
    outcome = validate_and_publish(root)
    assert outcome.published
    stat = source.stat()
    os.utime(source, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000))

    with pytest.raises(KnowledgeError) as error:
        require_fresh_index(root)

    message = str(error.value)
    assert "source:index.md:modified_ns" in message
    assert "expected" in message
    assert "observed" in message
