"""Durable knowledge evaluation measurement behavior."""

import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from knowledge_cli.measurements import count, measure


class MeasurementTests(unittest.TestCase):
    def test_events_are_appended_when_timing_log_is_selected(self):
        with TemporaryDirectory() as directory:
            log = Path(directory) / "timing.jsonl"
            environment = {"SHMIT_KNOWLEDGE_TIMING_LOG": str(log)}

            with patch.dict(os.environ, environment, clear=False):
                with patch(
                    "knowledge_cli.measurements.perf_counter",
                    side_effect=(10.0, 10.25),
                ):
                    with measure("ontology_view_loading", scope="a.md -> b.md"):
                        pass
                count("scope_cache_miss", scope="a.md -> b.md")

            records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]

            self.assertEqual(
                records,
                [
                    {
                        "measurement": "ontology_view_loading",
                        "scope": "a.md -> b.md",
                        "unit": "seconds",
                        "value": 0.25,
                    },
                    {
                        "measurement": "scope_cache_miss",
                        "scope": "a.md -> b.md",
                        "unit": "count",
                        "value": 1,
                    },
                ],
            )

    def test_events_are_not_written_without_timing_log(self):
        with TemporaryDirectory() as directory:
            log = Path(directory) / "timing.jsonl"

            with patch.dict(os.environ, {}, clear=True):
                with measure("markdown_parsing"):
                    pass
                count("scope_cache_miss")

            self.assertFalse(log.exists())


if __name__ == "__main__":
    unittest.main()
