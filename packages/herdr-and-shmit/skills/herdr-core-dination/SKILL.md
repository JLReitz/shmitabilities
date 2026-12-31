---
name: herdr-core-dination
description: Dispatch or fork interactive hc sessions, inspect launch failures, steer active turns, and close or reopen sessions.
allowed-tools: Bash(python3:*), Bash(hc:*)
compatibility: Requires herdr-communication, Linux with readable /proc ancestry, Python 3.9+, a connected herdr-core terminal with HC_TERMINAL_ID set, and hc on PATH.
---

# Manage interactive sessions

Use `hc` for all session management. Do not invoke native subagent tools. Use `herdr-communication` for messages, progress checks, waits and missing reports.

Resolve `scripts/session` relative to the skill root before running each command. Keep the intended child directory as the working directory.

## Dispatch or fork

1. Set `NAME` to a unique live name of 1–32 lowercase ASCII letters, digits, underscores or hyphens.
2. Follow the requested strategy. For a fresh session, set `CLIENT` to `codex`, `claude` or `pi` and use `dispatch` with an optional `--model`. To continue from the active client's saved history, use `fork`. From DSH, use `dispatch` only.
3. Run only the selected command. Keep `</dev/null` for an empty editor or replace it with `< "$TASK_FILE"` to submit one task. Supply `--parent` only to assert the current terminal address.

```bash
python3 scripts/session dispatch --client "$CLIENT" --name "$NAME" </dev/null
python3 scripts/session fork --name "$NAME" </dev/null
```

## Act on the session result

| Result | Action |
|---|---|
| Confirmed success (`0`) | Save the terminal address as `CHILD` and the full session UUID as `SESSION_UUID`. Retain the client, working directory and name with them. |
| Rejected before launch (`1`) | Correct the reported cause before retrying. |
| Blocked, exited or uncertain (`2`) | Set `CHILD` to the reported address. If the address is missing, inspect `hc ls --all`. Check `hc get "$CHILD"` and `hc read "$CHILD"` only after identifying the terminal. Report the diagnostic and stop. Do not launch a replacement or resend the task. |

Treat an active session with an unconfirmed name, UUID or delivery as uncertain. Report blockers and diagnostics to the parent immediately. For trust, permission, sign-in or selection prompts, await guidance before proceeding. Do not retry a blocker.

After a successful launch, continue independent work immediately. The session command appends return instructions to supplied tasks. Omit that suffix from follow-up messages. Compare the response with the requested outcome before declaring completion.

## Verify a target before sending input, interrupting or closing

1. Set `CHILD` to the recorded address. Check the current address with `hc get "$HC_TERMINAL_ID"`.
2. Run `hc get "$CHILD"`. Match the live address and name to the record and the parent address to the current terminal. Stop on any conflict.

## Steer an active turn

1. Inspect progress with `hc read "$CHILD"`. If the session is idle, send the next requested task to the recorded address and stop here.
2. For a working turn, run `hc send --if working "$CHILD" "$REVISION"`. Check `hc read "$CHILD"` for evidence that the revision took effect.
3. If steering fails or stays queued, check that the turn is still working. Run `hc interrupt "$CHILD"` and confirm the turn stopped with `hc get "$CHILD"`. Check pending input before sending a revision. Do not duplicate queued input.

## Recover an interrupted turn

Leave completed or intentionally stopped sessions idle until new input is requested. Resume automatically only after an unexpected interruption of an established turn.

1. Inspect `hc read "$CHILD"` for the latest confirmed result.
2. Notify the parent of the interruption. If delivery is uncertain, report the uncertainty and stop. Otherwise, attempt one continuation from the confirmed result. Do not replay the original task.
3. Report the outcome to the parent even on success. Escalate failed recovery to the user.

## Close a session

1. Save the client, working directory, name and full UUID before closing.
2. Run `hc ls --all` and identify all live children of the current terminal, including earlier sessions.
3. Verify each requested target and close it with `hc kill "$CHILD"`.
4. Run `hc ls --all` again. Confirm each requested target has finished. A finished record can remain visible.

## Reopen a session

1. Confirm the previous terminal exited with `hc ls --all`. Return to the original working directory.
2. Restore `CLIENT`, `NAME` and `SESSION_UUID` from the saved record. If the full UUID or history is missing, report the missing record and stop. A fresh unsaved editor may have no recoverable history.
3. Run the command below. Replace `</dev/null` with `< "$TASK_FILE"` only for a requested continuation when prior delivery is clear.
4. Check the session result. On success, verify the returned UUID against the saved UUID before using the new terminal address. Stop and report any mismatch.

```bash
python3 scripts/session reopen --client "$CLIENT" --name "$NAME" \
  --session-id "$SESSION_UUID" </dev/null
```
