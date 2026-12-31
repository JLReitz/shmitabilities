# Launch hooks

Codex and Claude Code can redirect an accidental native agent launch to herdr-core-dination.
The hook tells the parent to activate the skill because a redirected child has no native handle.

## Contents

- [Routing](#routing)
- [Creation boundary](#creation-boundary)
- [Returned instructions](#returned-instructions)
- [Follow-up](#follow-up)

## Routing

A synchronous PreToolUse handler reads the client supplied on its command line, the tool name
and the input fields required for translation. It passes the translated request and prompt to the
same launch routine as the CLI. See [Client registration](dependencies.md#client-registration).

| Native request | How the handler selects the CLI operation |
|---|---|
| Codex V1 spawn_agent | Use fork for fork_context true and dispatch for a fresh context. Preserve the message or ordered text items. |
| Codex V2 spawn_agent | Redirect only when the message is plaintext by construction: a Code Mode nested call (`tool_use_id` begins `exec-`), or a transcript `function_call` record for that call with an explicit empty `encrypted_function_args` list. Use the requested history mode and preserve the task message. Otherwise deny without launching and instruct direct herdr-core-dination use. |
| Claude Code Agent | Dispatch a fresh Claude Code session with the supplied prompt, or fork when `subagent_type` is `fork`. |
| Claude Code Fork | Fork the calling Claude Code session and deliver the supplied task. |
| Pi or DSH | The coordinator invokes the CLI directly. Neither registers this hook. |

Each client declares its own hook file in its plugin manifest. Codex registers
`hooks/codex.json` with a token-order- and separator-tolerant matcher for spawn/agent tool names.
Claude Code registers `hooks/claude.json` with the `Agent` and `Fork` matchers. Both commands run
`hooks/redirect.py --client codex` or `--client claude` from the installed plugin with Python
isolated mode and a 90-second timeout.

The hook requires the same [runtime](dependencies.md#runtime) as direct launch. Its JSON input
uses `hook_event_name`, `tool_name`, `tool_input` and, for forks, `session_id`. Codex checks use
`tool_use_id` and `transcript_path` when needed to establish plaintext delivery. A fork checks
that the callback matches the live client and any exported session ID before selecting a saved
conversation. The hook returns native handling on conflicting ownership. The hook never answers a
launch dialog.

V1 defaults to a fresh conversation. Text items retain their order with a newline between
items. V2 identifies a task by `task_name` and uses `fork_turns` values `all` (default)
or `none`. Claude Code reads `prompt`. Unexpected extra fields are ignored; only fields needed
for translation and launch strategy affect the outcome. Without a supplied name the hook generates
a new terminal label on each call. Dispatch forwards an explicit model. Fork inherits client
settings. Explicit overrides that cannot be carried into a fork use native handling.

The adapter leaves requests it cannot represent intact for native handling before creation.
Examples include unsupported non-text items or invalid strategy values. A Codex V2 request whose
plaintext state is not established is denied instead of falling back to native launch. Hook
registration in a managed Codex or Claude Code child enables nested redirection.

## Creation boundary

Only a confirmed absence of creation allows native fallback. The handler uses the launch
outcome directly. A nonzero exit alone cannot distinguish rejection from a partial launch.

```text
  Native call ──► Supported? ─── no ────────────────► Native handling
                       │                                    ▲
                      yes                                   │
                       ▼                                    │
                 Launch attempt ── confirmed no creation ───┘
                       │
              ┌────────┴─────────┐
              ▼                  ▼
         Child created      Creation uncertain
              │                  │
       ┌──────┴──────┐           │
       ▼             ▼           ▼
    Success       Failure ──► Stop for inspection
       │                         │
       └───────────┬─────────────┘
                   ▼
         Deny the native call
```

Native handling receives empty stdout and exit zero. The client's usual permissions still apply.
An unsupported request, such as a non-text item the adapter cannot preserve, takes this route.
An unverified Codex V2 plaintext state bypasses this fallback and returns a denial directly.

## Returned instructions

Both clients receive the same JSON envelope. The hook prepends the following sentence and one
space to the CLI line in [Launch](herdr-core-dination.md#launch). The direct CLI omits this prefix.

```text
Native agent tooling is blocked, use the `herdr-core-dination` skill instead.
```

**Successful dispatch** suppresses the native launch and gives the parent the live address.

```json
{
  "hookSpecificOutput": {
    "hookEventName": "PreToolUse",
    "permissionDecision": "deny",
    "permissionDecisionReason": "Native agent tooling is blocked, use the `herdr-core-dination` skill instead. Dispatch is active at t14 with session UUID 01a28834-9b1e-7296-b0c3-6b1d465af9aa."
  }
}
```

Uncertain creation or delivery uses the same denial with the corresponding
[After creation](herdr-core-dination.md#after-creation) line. An unverified Codex V2 plaintext
state returns only the activation prefix.

## Follow-up

Codex V1 send_input, V2 send_message and followup_task, native waits and Claude Code SendMessage
or TaskStop retain their native targets. Use [herdr-communication](herdr-communication.md) for
the external terminal. Managed Codex and Claude Code children can intercept nested launches.

If the host kills the handler before receiving its decision, the hook cannot enforce denial.
See [Lost responses](herdr-core-dination.md#lost-responses) and [Verify](../README.md#verify).
