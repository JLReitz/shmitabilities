"""Exercise native protocol inputs and the launch boundary without client calls."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hooks"))
from redirect import PREFIX, redirect

SID = "01a28834-9b1e-7296-b0c3-6b1d465af9aa"
CHILD = "01a28835-1b08-7062-8fb5-828d684af6f6"


def event(tool, **data):
    return {
        "hook_event_name": "PreToolUse",
        "tool_name": tool,
        "tool_input": data,
        "session_id": SID,
    }


def transcript(path, call_id, marker):
    record = {
        "type": "response_item",
        "payload": {
            "type": "function_call",
            "call_id": call_id,
            "encrypted_function_args": marker,
        },
    }
    path.write_text(json.dumps(record) + "\n", encoding="utf-8")
    return str(path)


class RedirectTests(unittest.TestCase):
    def test_preserves_launch_strategy_and_task(self):
        with tempfile.TemporaryDirectory() as tmp:
            marker_path = transcript(Path(tmp) / "empty.jsonl", "call-empty", [])
            cases = [
                (
                    event(
                        "spawn_agent",
                        items=[
                            {"type": "text", "text": "a"},
                            {"type": "text", "text": "b"},
                        ],
                    ),
                    "codex",
                    False,
                ),
                (
                    event("spawn_agent", message="a\nb", fork_context=True),
                    "codex",
                    True,
                ),
                (
                    {
                        **event(
                            "collaborationspawn_agent",
                            task_name="check",
                            message="a\nb",
                        ),
                        "tool_use_id": "exec-123",
                    },
                    "codex",
                    True,
                ),
                (
                    {
                        **event(
                            "agent_spawn",
                            task_name="check",
                            message="a\nb",
                            fork_turns="none",
                        ),
                        "tool_use_id": "call-empty",
                        "transcript_path": marker_path,
                    },
                    "codex",
                    False,
                ),
                (
                    event(
                        "Agent",
                        prompt="a\nb",
                        description="review",
                        run_in_background=False,
                        subagent_type="general-purpose",
                    ),
                    "claude",
                    False,
                ),
                (
                    event("Agent", prompt="a\nb", subagent_type="fork"),
                    "claude",
                    True,
                ),
                (event("Fork", prompt="a\nb"), "claude", True),
            ]
            for request, client, fork in cases:
                with (
                    self.subTest(request=request),
                    patch("redirect.HookRuntime") as factory,
                ):
                    runtime = factory.return_value
                    runtime.owner.return_value = "t2"
                    runtime.source.return_value = (client, SID, SID)
                    runtime.launch.return_value = "t3"
                    runtime.observe.side_effect = (
                        lambda _, client=client, runtime=runtime: {
                            "parent": "t2",
                            "client": client,
                            "name": runtime.launch.call_args.kwargs["name"],
                            "client_name": runtime.launch.call_args.kwargs["name"],
                            "session_id": CHILD,
                            "status": "idle",
                        }
                    )
                    runtime.send.return_value = True

                    result = redirect(request, client)

                    runtime.launch.assert_called_once()
                    self.assertEqual(
                        runtime.launch.call_args.kwargs["source"], SID if fork else None
                    )
                    self.assertEqual(runtime.launch.call_args.kwargs["client"], client)
                    runtime.send.assert_called_once_with(
                        "t3",
                        "a\nb\n\n(Use `herdr-communication` to respond to t2. If the skill is unavailable or delivery fails, leave your response visible.)",
                    )
                    label = "Fork" if fork else "Dispatch"
                    self.assertEqual(
                        result,
                        {
                            "hookSpecificOutput": {
                                "hookEventName": "PreToolUse",
                                "permissionDecision": "deny",
                                "permissionDecisionReason": PREFIX
                                + f"{label} is active at t3 with session UUID {CHILD}.",
                            }
                        },
                    )

    def test_denies_unverified_v2_codex_calls(self):
        with tempfile.TemporaryDirectory() as tmp:
            encrypted_path = transcript(
                Path(tmp) / "encrypted.jsonl", "call-encrypted", ["message"]
            )
            missing_marker_path = transcript(
                Path(tmp) / "missing.jsonl", "call-missing", None
            )
            requests = [
                event(
                    "collaborationspawn_agent",
                    task_name="probe",
                    message="gAAAAABrNrF9",
                ),
                {
                    **event(
                        "collaborationspawn_agent",
                        task_name="probe",
                        message="gAAAAABrNrF9",
                    ),
                    "tool_use_id": "call-encrypted",
                    "transcript_path": encrypted_path,
                },
                {
                    **event(
                        "collaborationspawn_agent",
                        task_name="probe",
                        message="work",
                    ),
                    "tool_use_id": "call-missing",
                    "transcript_path": missing_marker_path,
                },
                {
                    **event(
                        "collaborationspawn_agent",
                        task_name="probe",
                        message="work",
                    ),
                    "tool_use_id": "call-absent",
                    "transcript_path": str(Path(tmp) / "absent.jsonl"),
                },
            ]
            for request in requests:
                with self.subTest(request=request), patch("redirect.run") as run:
                    result = redirect(request, "codex")
                    run.assert_not_called()
                    self.assertEqual(
                        result["hookSpecificOutput"]["permissionDecisionReason"],
                        PREFIX,
                    )

    def test_ignores_unexpected_fields_and_client_mismatches(self):
        with tempfile.TemporaryDirectory() as tmp:
            marker_path = transcript(Path(tmp) / "empty.jsonl", "call-1", [])
            requests = [
                (
                    {
                        **event(
                            "collaborationspawn_agent",
                            task_name="check",
                            message="work",
                            agent_type="worker",
                            reasoning_effort="low",
                            service_tier="default",
                            environment_ids=["local"],
                        ),
                        "tool_use_id": "call-1",
                        "transcript_path": marker_path,
                    },
                    "codex",
                ),
                (
                    event(
                        "spawn_agent",
                        message="work",
                        reasoning_effort="low",
                        service_tier="default",
                    ),
                    "codex",
                ),
                (
                    event(
                        "Agent",
                        prompt="work",
                        description="review",
                        run_in_background=True,
                        isolation="worktree",
                    ),
                    "claude",
                ),
            ]
            for request, client in requests:
                with (
                    self.subTest(request=request),
                    patch(
                        "redirect.run", return_value=(1, "No child was created.")
                    ) as run,
                ):
                    self.assertIsNone(redirect(request, client))
                    run.assert_called_once()
        with patch("redirect.run") as run:
            self.assertIsNone(redirect(event("Agent", prompt="work"), "codex"))
            self.assertIsNone(redirect(event("spawn_agent", message="work"), "claude"))
            run.assert_not_called()

    def test_leaves_unrepresentable_and_followup_calls_native(self):
        for request in [
            event("spawn_agent", items=[{"type": "image"}]),
            event("spawn_agent", message="work", fork_context="yes"),
            event(
                "collaborationspawn_agent",
                task_name="check",
                message="work",
                fork_turns="some",
            )
            | {"tool_use_id": "exec-123"},
            *(
                event(tool, prompt="work")
                for tool in (
                    "send_input",
                    "send_message",
                    "followup_task",
                    "wait_agent",
                    "SendMessage",
                    "TaskStop",
                )
            ),
        ]:
            with self.subTest(request=request), patch("redirect.run") as run:
                self.assertIsNone(redirect(request, "claude"))
                self.assertIsNone(redirect(request, "codex"))
                run.assert_not_called()

    def test_denies_after_possible_creation_on_each_independent_call(self):
        for status, line in [
            (1, "No child was created."),
            (2, "Child creation is uncertain."),
            (2, "Its client name is unconfirmed."),
            (2, "Prompt delivery is uncertain."),
            (2, "Your dispatch is blocked at t4 (folder trust)."),
        ]:
            with (
                self.subTest(line=line),
                patch("redirect.run", return_value=(status, line)) as run,
            ):
                request = event("Agent", prompt="work")

                decisions = [redirect(request, "claude"), redirect(request, "claude")]

                self.assertEqual(run.call_count, 2)
                for decision in decisions:
                    if status == 1:
                        self.assertIsNone(decision)
                    else:
                        self.assertEqual(
                            decision["hookSpecificOutput"]["permissionDecisionReason"],
                            PREFIX + line,
                        )

    def test_withholds_native_fallback_on_runtime_failures(self):
        for failure in ("launch", "observe", "name", "send"):
            with (
                self.subTest(failure=failure),
                patch("redirect.HookRuntime") as factory,
            ):
                runtime = factory.return_value
                runtime.owner.return_value = "t2"
                runtime.launch.return_value = "t3"
                runtime.observe.return_value = {
                    "name": "review",
                    "client": "claude",
                    "parent": "t2",
                    "status": "idle",
                    "client_name": "wrong" if failure == "name" else "review",
                    "session_id": CHILD,
                }
                if failure != "name":
                    getattr(runtime, failure).side_effect = TimeoutError()

                result = redirect(
                    event("Agent", name="review", prompt="check"), "claude"
                )

                runtime.launch.assert_called_once()
                decision = result["hookSpecificOutput"]
                self.assertEqual(decision["permissionDecision"], "deny")
                self.assertTrue(decision["permissionDecisionReason"].startswith(PREFIX))
                self.assertIn("do not retry", decision["permissionDecisionReason"])
                self.assertEqual(runtime.send.call_count, int(failure == "send"))

    def test_client_hook_configs_and_manifest_paths(self):
        root = Path(__file__).resolve().parents[1]
        for manifest, path in [
            (".codex-plugin/plugin.json", "./hooks/codex.json"),
            (".claude-plugin/plugin.json", "./hooks/claude.json"),
        ]:
            data = json.loads((root / manifest).read_text(encoding="utf-8"))
            self.assertEqual(data["hooks"], path)
        for filename, client in [("codex.json", "codex"), ("claude.json", "claude")]:
            data = json.loads((root / "hooks" / filename).read_text(encoding="utf-8"))
            command = data["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
            self.assertTrue(command.endswith("--client " + client))


if __name__ == "__main__":
    unittest.main()
