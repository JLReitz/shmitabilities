"""Exercise launch rejection from herdr-core-dination, Launch."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SESSION = (
    Path(__file__).resolve().parents[1] / "skills/herdr-core-dination/scripts/session"
)


class InitializationTests(unittest.TestCase):
    """Check failures before any terminal can be created."""

    def test_rejects_launch_without_valid_request_or_owner(self):
        """Reject invalid requests without contacting a real hc server."""
        cases = {
            "missing owner": ["dispatch", "--client", "pi", "--name", "review"],
            "missing fork owner": ["fork", "--name", "review"],
            "unsupported target": ["dispatch", "--client", "dsh", "--name", "review"],
            "empty name": ["dispatch", "--client", "pi", "--name", ""],
            "explicit fork source": ["fork", "--name", "review", "--source", "other"],
        }
        with tempfile.TemporaryDirectory() as directory:
            marker = Path(directory) / "called"
            command = Path(directory) / "hc"
            command.write_text('#!/bin/sh\n: > "$MARKER"\nexit 1\n')
            command.chmod(0o700)
            env = dict(os.environ, PATH=directory, MARKER=str(marker))
            env.pop("HC_TERMINAL_ID", None)

            for case, arguments in cases.items():
                with self.subTest(case=case):
                    self.assertFalse(marker.exists())

                    environment = env.copy()
                    if not case.startswith("missing"):
                        environment["HC_TERMINAL_ID"] = "t1"

                    result = subprocess.run(
                        [sys.executable, str(SESSION), *arguments],
                        cwd=directory,
                        check=False,
                        env=environment,
                        input="Review this.",
                        capture_output=True,
                        text=True,
                        timeout=5,
                    )

                    self.assertNotEqual(result.returncode, 0)
                    self.assertTrue(result.stdout, result.stderr)
                    self.assertTrue(result.stdout.startswith("No child was created."))
                    self.assertFalse(marker.exists())
