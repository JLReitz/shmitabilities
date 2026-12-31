"""Check the planned session command boundary described in the package README."""

import sys
import unittest
from io import StringIO
from pathlib import Path
from unittest.mock import Mock

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/herdr-core-dination/scripts"
sys.path.insert(0, str(SCRIPTS))
UUID = "01a28834-9b1e-7296-b0c3-6b1d465af9aa"
OTHER = "01a28835-1b08-7062-8fb5-828d684af6f6"
TASK = "Check 'a b', $HOME and $(date).\nKeep this line.\n"
REPORT = "(Use `herdr-communication` to respond to t2. If the skill is unavailable or delivery fails, leave your response visible.)"
DISPATCH = ["dispatch", "--client", "pi", "--name", "review"]
FORK = ["fork", "--name", "review"]
REOPEN = ["reopen", "--client", "pi", "--name", "review", "--session-id", UUID]
INSPECT = "Inspect its terminal and do not retry your prior command."


class SessionCommands(unittest.TestCase):
    """Exercise command decisions with isolated terminal and client observations."""

    def setUp(self):
        """Provide a standalone owner and a live child without starting a client."""
        from coordination.cli import run

        self.run_command = run
        self.runtime = Mock(
            spec_set=[
                "owner",
                "source",
                "saved",
                "launch",
                "observe",
                "send",
            ]
        )
        self.runtime.owner.return_value = "t2"
        self.runtime.source.return_value = ("pi", OTHER, "/source.jsonl")
        self.runtime.saved.return_value = True
        self.runtime.launch.return_value = "t14"
        self.child = {
            "parent": "t2",
            "client": "pi",
            "name": "review",
            "client_name": "review",
            "session_id": UUID,
            "status": "idle",
        }
        self.runtime.observe.return_value = self.child
        self.runtime.send.return_value = True

    def invoke(self, *args, text=""):
        """Call the Python command interface and return its status and result."""
        return self.run_command(list(args), StringIO(text), self.runtime)

    def test_reports_verified_identity_with_or_without_prompt(self):
        cases = [
            (DISPATCH + ["--model", "example"], "dispatch", None, "example", None),
            (FORK, "fork", "/source.jsonl", None, None),
            (REOPEN, "reopened session", None, None, UUID),
        ]
        for args, label, source, model, resume in cases:
            for prompt in ("", TASK):
                with self.subTest(args=args, prompt=prompt):
                    self.runtime.reset_mock()

                    code, line = self.invoke(*args, text=prompt)

                    self.assertEqual(code, 0)
                    self.assertEqual(
                        line,
                        f"{label.capitalize()} is active at t14 with session UUID {UUID}.",
                    )
                    self.runtime.launch.assert_called_once_with(
                        client="pi",
                        name="review",
                        source=source,
                        model=model,
                        resume=resume,
                    )
                    if prompt:
                        self.runtime.send.assert_called_once_with(
                            "t14", TASK + "\n\n" + REPORT
                        )
                    else:
                        self.runtime.send.assert_not_called()

    def test_routes_nested_prompt_to_immediate_parent(self):
        self.runtime.owner.return_value = self.child["parent"] = "t19"

        code, _ = self.invoke(*DISPATCH, text=TASK)

        self.assertEqual(code, 0)
        self.runtime.send.assert_called_once_with(
            "t14", TASK + "\n\n" + REPORT.replace("t2.", "t19.")
        )

    def test_rejects_fork_without_unique_source(self):
        self.runtime.source.return_value = None

        code, line = self.invoke(*FORK, text=TASK)

        self.assertNotEqual(code, 0)
        self.assertIn("No child was created.", line)
        self.runtime.launch.assert_not_called()

    def test_stops_after_creation_when_identity_cannot_be_verified(self):
        for args, field, value in [
            (FORK, "client_name", "other"),
            (DISPATCH, "session_id", None),
            (REOPEN, "session_id", OTHER),
            (FORK, "session_id", OTHER),
            (DISPATCH, "parent", "t19"),
        ]:
            with self.subTest(args=args, field=field):
                self.runtime.reset_mock()
                self.runtime.observe.return_value = dict(self.child, **{field: value})

                code, line = self.invoke(*args, text=TASK)

                self.assertNotEqual(code, 0)
                self.assertIn("t14", line)
                self.assertIn(INSPECT, line)
                if field == "client_name":
                    self.assertEqual(
                        line,
                        f"Your fork is active at t14 with session UUID {UUID}. Its client name is unconfirmed. {INSPECT}",
                    )
                if value is None:
                    self.assertEqual(
                        line,
                        f"Your dispatch is active at t14. Its session UUID is unconfirmed. {INSPECT}",
                    )
                self.runtime.launch.assert_called_once()
                self.runtime.send.assert_not_called()

    def test_stops_after_lost_creation_response(self):
        self.runtime.launch.side_effect = TimeoutError()

        code, line = self.invoke(*DISPATCH, text=TASK)

        self.assertNotEqual(code, 0)
        self.assertEqual(
            line,
            "Child creation is uncertain. Inspect your live children and do not retry your prior command.",
        )
        self.runtime.launch.assert_called_once()
        self.runtime.send.assert_not_called()

    def test_stops_after_uncertain_delivery(self):
        self.runtime.send.return_value = None

        code, line = self.invoke(*DISPATCH, text=TASK)

        self.assertNotEqual(code, 0)
        self.assertEqual(
            line,
            f"Your dispatch is active at t14 with session UUID {UUID}. Prompt delivery is uncertain. {INSPECT}",
        )
        self.runtime.launch.assert_called_once()
        self.runtime.send.assert_called_once()

    def test_refuses_reopen_when_selector_invalid_or_save_missing(self):
        for selector in ("review", "/file.jsonl", UUID[:8], UUID):
            with self.subTest(selector=selector):
                self.runtime.reset_mock()
                self.runtime.saved.return_value = selector != UUID

                code, result = self.invoke(
                    "reopen",
                    "--client",
                    "pi",
                    "--name",
                    "review",
                    "--session-id",
                    selector,
                )

                self.assertNotEqual(code, 0)
                self.assertIn("No child was created.", result)
                self.runtime.launch.assert_not_called()

    def test_reports_launch_block_without_answering_or_delivering(self):
        for reason in ("folder trust", "working directory selection", "permission"):
            with self.subTest(reason=reason):
                self.runtime.reset_mock()
                self.runtime.observe.return_value = dict(
                    self.child, status="blocked", block=reason, session_id=None
                )

                code, line = self.invoke(*DISPATCH, text=TASK)

                self.assertEqual(code, 2)
                self.assertEqual(
                    line, f"Your dispatch is blocked at t14 ({reason}). {INSPECT}"
                )
                self.runtime.launch.assert_called_once()
                self.runtime.send.assert_not_called()

    def test_reports_exit_without_delivery(self):
        self.runtime.observe.return_value = dict(self.child, status="finished")

        code, line = self.invoke(*DISPATCH, text=TASK)

        self.assertEqual(code, 2)
        self.assertIn(f"exited at t14 with session UUID {UUID}", line)
        self.runtime.send.assert_not_called()
