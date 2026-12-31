"""Check real adapter decisions against captured hc response shapes."""

import json
import os
import sys
import unittest
from io import StringIO
from pathlib import Path
from unittest.mock import patch

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "skills/herdr-core-dination/scripts")
)
from coordination.cli import run
from coordination.runtime import Runtime


class Ownership(unittest.TestCase):
    def test_rejects_ambiguous_conflicting_or_missing_ancestry(self):
        current = {"pid": os.getpid(), "address": "t1", "state": "live"}
        for rows in (
            [],
            [dict(current, address="t2")],
            [current, dict(current, pid=os.getppid(), address="t2")],
        ):
            with (
                self.subTest(rows=rows),
                patch.dict(os.environ, HC_TERMINAL_ID="t1"),
                patch("coordination.runtime._call") as call,
            ):
                call.return_value = json.dumps({"result": {"terminals": rows}})

                code, message = run(
                    ["dispatch", "--client", "pi", "--name", "trial"],
                    StringIO("withhold"),
                    Runtime(),
                )

                self.assertEqual(code, 1)
                self.assertIn("No child was created.", message)
                call.assert_called_once()
                self.assertEqual(call.call_args.args, ("hc", "connect"))

    def test_reports_block_without_interacting_with_dialog(self):
        owner = {"pid": os.getpid(), "address": "t1", "state": "live"}
        for status, screen, reason in [
            (
                {"state": "blocked", "kind": "permission", "msg": "trust this folder"},
                None,
                "folder trust",
            ),
            (
                None,
                "Working directory · fork\nAlways use session directory",
                "working directory selection",
            ),
        ]:
            with (
                self.subTest(reason=reason),
                patch.dict(os.environ, HC_TERMINAL_ID="t1"),
                patch("coordination.runtime._call") as call,
            ):
                replies = [
                    {"result": {"terminals": [owner]}},
                    {"address": "t2"},
                    {
                        "parent": "t1",
                        "state": "live",
                        "status": status,
                        "name": "trial",
                    },
                ]
                if screen:
                    replies.append({"text": screen})
                call.side_effect = [json.dumps(r) for r in replies]

                code, line = run(
                    [
                        "dispatch",
                        "--client",
                        "codex" if screen else "claude",
                        "--name",
                        "trial",
                    ],
                    StringIO("withhold"),
                    Runtime(),
                )

                self.assertEqual(code, 2)
                self.assertIn(f"blocked at t2 ({reason})", line)
                self.assertEqual(
                    [c.args[1] for c in call.call_args_list],
                    ["connect", "run", "get"] + (["read"] if screen else []),
                )

    def test_rejects_missing_record_before_launch_for_each_client(self):
        from tempfile import TemporaryDirectory

        for client in ("claude", "codex", "pi"):
            with (
                self.subTest(client=client),
                TemporaryDirectory() as directory,
                patch.dict(
                    os.environ,
                    CLAUDE_CONFIG_DIR=directory,
                    CODEX_HOME=directory,
                    PI_CODING_AGENT_SESSION_DIR=directory,
                ),
                patch.object(Runtime, "owner", return_value="t1"),
                patch("coordination.runtime._call") as call,
            ):
                code, message = run(
                    [
                        "reopen",
                        "--client",
                        client,
                        "--name",
                        "same",
                        "--session-id",
                        "01a28834-9b1e-7296-b0c3-6b1d465af9aa",
                    ],
                    StringIO("withhold"),
                    Runtime(),
                )

                self.assertEqual(code, 1)
                self.assertIn("No child was created.", message)
                call.assert_not_called()

    def test_refuses_source_from_an_unsupported_coordinator(self):
        runtime = Runtime()
        runtime.app = "dsh"

        source = runtime.source()

        self.assertIsNone(source)
