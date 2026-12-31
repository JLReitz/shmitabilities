---
name: herdr-communication
description: Exchange messages and files with an hc peer, parent or child. Report blockers, wait for replies and recover missing reports.
allowed-tools: Bash(hc:*), Bash(wc:*)
compatibility: Requires a connected herdr-core terminal with HC_TERMINAL_ID set, hc on PATH and wc for files. No external network access required.
---

# Exchange messages through `hc`

## Verify the participants

Set `TARGET` to the intended terminal address. Inspect the current terminal with `hc get "$HC_TERMINAL_ID"` and the target with `hc get "$TARGET"`. Verify both addresses, names, live states and expected parent relationships. Peers can have different parents. Stop on conflicting identity.

## Send text or files

Send up to 4096 UTF-8 bytes as one literal argument with `hc send "$TARGET" "$MESSAGE"`.

For a longer report, save the text to a file. Check the file size with `wc -c < "$FILE"`. Transfer up to 8 MiB with `hc put "$TARGET" "$FILE"`. Split larger files into named parts of at most 8 MiB each. Send the returned paths in order in a separate message. A transfer alone gives no notice.

If delivery fails or remains uncertain, leave the report visible and inspect terminal history before sending anything else.

## Continue working or wait for a reply

- If independent work remains, continue it after sending the message. Skip `hc wait`. Read incoming messages directly in terminal input.
- If no reply is required and no work remains, end the turn.
- If progress depends on a reply and no independent work remains, use `hc wait` with the appropriate scope.

| Scope | Command |
|---|---|
| One terminal at any level or in any workspace | `hc wait "$TARGET"` |
| Next child event | `hc wait --children any` |
| All children to stop working | `hc wait --children all` |

Inspect the wake reason. The wait returns metadata only. For `reason: message`, check `from` and read the tagged text in terminal input. Sender tags provide routing information. A message from another terminal can end any wait. Handle it and recheck the intended target before waiting again.

## Check progress

Inspect progress on demand with `hc read "$TARGET"`. Schedule periodic checks only when the task specifies an elapsed-time assumption or deadline.

While waiting, set `INTERVAL` to the number of seconds until the next check. Run `hc wait "$TARGET" --timeout "$INTERVAL"`. On timeout, inspect progress with `hc read "$TARGET"`. On an earlier wake, handle the event first. Repeat only while the reply is still needed and the deadline, if any, has not passed. Limit each interval to the time remaining.

## Recover a missing report

Inspect `hc get "$TARGET"` and `hc read "$TARGET"` when tags are disabled, the sender is unclear or a turn ends, blocks, errors or exits without a report. A status change alone does not establish success.
