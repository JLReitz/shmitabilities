# herdr-core-dination

The skill guides a parent through the life of an interactive child. Its Python CLI handles the
three events that need client-specific identity and naming checks. The parent uses hc directly
once the child is running.

## Contents

- [Launch](#launch)
  - [Successful launch](#successful-launch)
  - [Failed launch](#failed-launch)
    - [Before creation](#before-creation)
    - [After creation](#after-creation)
  - [Child prompt](#child-prompt)
- [Clients](#clients)
- [Launch blocks](#launch-blocks)
- [Active turn](#active-turn)
- [Interruption](#interruption)
- [Close](#close)
- [Reopen](#reopen)
- [Session data](#session-data)
  - [Identity](#identity)
  - [Lifetime](#lifetime)
  - [Lost responses](#lost-responses)

## Launch

Run from the child's working directory inside a standalone hc terminal. Set SKILL to the installed
herdr-core-dination directory. See [Runtime](dependencies.md#runtime).

```bash
printf '%s' 'Review the parser changes and list any regressions.' |
  python3 "$SKILL/scripts/session" dispatch --client pi --name review
python3 "$SKILL/scripts/session" fork --name continuation </dev/null
```

**Dispatch** starts a fresh conversation. An optional `--model` selects its model.
**Fork** copies the caller's recorded history into a distinct conversation of the same client.
The CLI resolves the active source before creation. Selecting the newest file could copy another
session in the same directory.

All three commands accept an optional prompt on stdin. An empty stream or interactive stdin
leaves the child ready for later input. The CLI returns after setup and any requested submission.
The child's answer arrives separately through [herdr-communication](herdr-communication.md).

Creation changes the parent's recovery options. A lost launch response also requires inspection.

```text
  Dispatch ──► Fresh context ───┐
  Fork ──────► Active source ───┼──► Validate owner and request
  Reopen ────► Saved UUID ──────┘                │
                                     hc run --bg │
                                                 ▼
                               Verify parent, UUID, names and editor
                                                 │
                              ┌──────────────────┴──────────────────┐
                              ▼                                     ▼
                         Ready for input                    Failed or uncertain
                              │                                     │
                     Prompt supplied? ── yes ──► Submit once ── failure
                              │                       │             │
                              no                   success          ▼
                              │                       │       Stop and inspect
                              ▼                       ▼
                        Return address and session UUID
```

The CLI matches HC_TERMINAL_ID to a unique terminal root PID in its process ancestry using
terminal.list over hc connect. An optional `--parent` checks the same address. A shared daemon
can inherit a stale address. Missing or conflicting ownership, unsupported clients, empty or
conflicting names and ambiguous sources stop the request before launch.

hc assigns the parent implicitly. The CLI checks that relationship again before sending input.
An unconfirmed check leaves the child available for inspection.

The CLI prints plain text for the parent. The optional prompt travels separately to the child.

### Successful launch

A successful invocation exits zero and prints one line. Each line below represents a separate
example. Reopening preserves the saved conversation UUID.

```text
Dispatch is active at t14 with session UUID 01a28834-9b1e-7296-b0c3-6b1d465af9aa.
Fork is active at t15 with session UUID 01a28835-1b08-7062-8fb5-828d684af6f6.
Reopened session is active at t21 with session UUID 01a28834-9b1e-7296-b0c3-6b1d465af9aa.
```

Successful prompt delivery adds no output. The parent can start other work immediately.
Only [Launch hooks](hooks.md) add a reminder to activate the skill.

### Failed launch

#### Before creation

A rejected request exits nonzero. For example, conflicting parent evidence produces this line.

```text
No child was created. The terminal address conflicts with the calling process.
```

#### After creation

Failure exits nonzero. The parent stops and inspects the existing terminal before choosing to
repair it, continue manually or close it. The following examples show separate failure outcomes.

**Unconfirmed name**

```text
Your fork is active at t14 with session UUID 01a28834-9b1e-7296-b0c3-6b1d465af9aa. Its client name is unconfirmed. Inspect its terminal and do not retry your prior command.
```

**Unconfirmed UUID**

```text
Your dispatch is active at t14. Its session UUID is unconfirmed. Inspect its terminal and do not retry your prior command.
```

**Uncertain delivery**

```text
Your dispatch is active at t14 with session UUID 01a28834-9b1e-7296-b0c3-6b1d465af9aa. Prompt delivery is uncertain. Inspect its terminal and do not retry your prior command.
```

**Lost creation response**

```text
Child creation is uncertain. Inspect your live children and do not retry your prior command.
```

An exited child gets an exit diagnostic with its last known address and any verified UUID.
Only a confirmed live child gets the active wording. See [Session data](#session-data).

### Child prompt

For dispatch, fork and reopen, the CLI preserves the supplied text, appends two newline characters
and adds the parent address from the live ownership check. Direct and redirected launches send
the same text. The example shows the entire message before hc adds its sender tag.

```text
Review the parser changes and list any regressions.

(Use `herdr-communication` to respond to t2. If the skill is unavailable or delivery fails, leave your response visible.)
```

A nested launch substitutes its immediate parent's address. An empty prompt sends nothing.
Subsequent messages travel directly through hc.

## Clients

All four coordinators enter the same CLI. Only a client with a managed launch path can be a fork
source. The bottom row shows when the client name becomes observable.

```text
    Codex          Claude Code           Pi            DSH
      │                 │                │              │
      └─────────────────┴────────┬───────┴──────────────┘
                                 ▼
                           Session CLI
                                 │
                     hc run with terminal name
                                 │
           ┌─────────────────────┼─────────────────────┐
           ▼                     ▼                     ▼
    Codex --no-daemon     Claude --name           Pi --name
           │                     │                     │
    Check chat editor     Check interactive       Check UI title
           │              UUID and name           before first save
    /rename via keys             │                     │
           │                     │                     │
    Check chat index             │                     │
           └─────────────────────┼─────────────────────┘
                                 ▼
                   Recheck child and both names
                                 │
                      Ready or stop for inspection
```

| Target | Fresh | Fork source | Reopen saved conversation |
|---|---|---|---|
| Codex | `codex --no-daemon` | `codex fork --no-daemon <uuid>` | `codex resume --no-daemon <uuid>` |
| Claude Code | `claude --name review` | `claude --resume <uuid> --fork-session --name review` | `claude --resume <uuid>` |
| Pi | `pi --name review` | `pi --fork <file> --name review` | `pi --session <uuid>` |
| DSH | Coordinates through its registered profile | Unavailable | Coordinates reopening of supported targets |

**Codex** A fork can inherit the source name. In a confirmed editor the CLI enters /rename through
hc keys and checks the child's UUID and saved name. A tagged hc send can submit a slash command as
ordinary task text. A trust dialog or sign-in prompt prevents safe renaming.

**Claude Code** A fork can also inherit the source name when --name is omitted. The CLI checks the
interactive entry using claude agents --json. Opening the picker can move the conversation to the
background and invalidate the observation.

**Pi** A fresh editor can show its assigned name before its session file exists. A file-based fork
waits for a readable source with the active UUID in its header. If the pair cannot be established
the request fails before launch. The title alone cannot select a source.

**DSH** The profile exposes the same commands. It can dispatch any supported target. A fork from DSH
fails because there is no corresponding interactive child adapter. See [Routing](hooks.md#routing).

## Active turn

Use `hc get t14` to check the child and `hc read t14` to inspect progress. Recheck ownership
before steering. A mismatch stops input. Send changes with `hc send --if working t14 "…"` and
check whether the client applied them. A queued message can arrive after the current turn.

The parent can continue other work or wait for a reply. See
[Receiving](herdr-communication.md#receiving).
A periodic check needs an explicit time assumption or deadline. Completion leaves the session
idle and available for another task.

## Interruption

When steering fails, `hc interrupt t14` requests a stop. Confirm the turn stopped before sending
revised instructions. An intentional stop leaves the session idle. A permission request or blocker
pauses work until the parent supplies guidance.

After an unexpected interruption the parent checks history for the last confirmed result and
allows one automatic continuation. The parent receives notice even after successful recovery.
A failed continuation goes to the user. This recovery applies only to an established turn.
An uncertain launch or submission always stops for inspection.

## Close

Record the client, original directory, name and full UUID before ending a session you may need
again. Check the target and parent with `hc get t14`, end the program with `hc kill t14` and
confirm exit with `hc ls --all`. A finished terminal can remain listed. See
[Session data](#session-data) for what survives.

## Reopen

```bash
printf '%s' 'Check the revised parser.' |
  python3 "$SKILL/scripts/session" reopen --client pi --name review \
    --session-id 01a28834-9b1e-7296-b0c3-6b1d465af9aa
```

From the original directory, the CLI resolves the saved conversation by full UUID. A missing
record stops the request. The client resumes its history in a new terminal. The CLI restores the
label and verifies the same UUID before submitting any prompt. Use the new address for replies.
See [Verify](../README.md#verify).

## Session data

The plugin keeps **no persistent session data**. Each invocation reads live terminal information
from hc. Each client owns its conversation history. See [Runtime](dependencies.md#runtime).

### Identity

A terminal address routes input to a running program. A session UUID identifies a conversation.
A name helps a person find either one. Two saved conversations can share a name.

```text
  Parent t2 ── dispatch ──► t14 ── close ──► Program exits
                              │
                              ▼
                         Client history
                         UUID 01a28834… ── reopen ──► t21
```

The parent retains the full UUID, client, working directory and name in its own task context.
The shortened UUID above illustrates continuity. Reopening requires the complete value.
A fork gets a new UUID even though it inherits history.

### Lifetime

| Event | Owner | Available data |
|---|---|---|
| Invocation | CLI or hook | Request, stdin, observed owner and launch outcome live only for this call. |
| Running child | hc | Terminal address, parent, label, process state and visible output. |
| Active conversation | Client | Session UUID and name. A fresh Pi session may still lack a saved file. |
| Close | hc | A finished terminal may remain visible until removed. |
| Reopen | Client | Saved history under the original UUID, subject to client retention. |

The CLI checks live ownership on every launch. A title or a reserved Pi file path cannot prove
the UUID. A client can expose a live UUID before it saves history. If the CLI cannot verify it,
launch stops before prompt delivery. See [Clients](#clients).

There is no plugin directory to clean up at session end. Client transcripts and hc history can
contain prompts and replies. Their retention settings remain independent of plugin installation.

### Lost responses

The [Creation boundary](hooks.md#creation-boundary) prevents a second native launch within a
handled call. Separate calls are independent. Repeating a request can create a second child.

After a lost response, list children with `hc ls --all`. Check parentage and status with
`hc get` and inspect each plausible terminal with `hc read`. Check conversation history for
prior delivery. If ownership or delivery remains unclear, leave the terminals untouched and
report the uncertainty. The plugin neither replays requests nor matches prompts across calls.

## Launch blocks

When hc reports a block, the CLI returns status 2 and tells the calling parent the address
and block category. It leaves the dialog and any pending task untouched. A Codex working
directory picker can appear before hc reports a client state. The CLI recognizes that picker
from the screen. An unrecognized startup screen times out after about 20 seconds plus any
pending hc request. Inspect the child with `hc read` before deciding how to proceed.

```text
Your dispatch is blocked at t14 (folder trust). Inspect its terminal and do not retry your prior command.
```

Pi and Claude Code start through an interactive Bash login shell so the client receives the host's configured
provider credentials. The CLI passes client arguments separately from the fixed shell command.
