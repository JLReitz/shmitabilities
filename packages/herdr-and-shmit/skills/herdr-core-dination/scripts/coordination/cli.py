"""Keep preflight, creation and delivery failures distinct."""

import argparse
import re
import subprocess

RUNTIME_ERRORS = (
    OSError,
    ValueError,
    LookupError,
    TypeError,
    AttributeError,
    subprocess.SubprocessError,
)

CLIENTS = ("pi", "codex", "claude")
UUID = r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}"
INSPECT = "Inspect its terminal and do not retry your prior command."


def _parse(argv):
    """Parse one session command without accepting abbreviated options.

    Args:
        argv: Arguments after the executable name.

    Returns:
        The selected action and its options.

    Raises:
        SystemExit: The caller requested help or supplied invalid arguments.
    """
    parser = argparse.ArgumentParser(allow_abbrev=False)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("dispatch", "fork", "reopen"):
        command = commands.add_parser(action, allow_abbrev=False)
        command.add_argument("--name", required=True)
        command.add_argument("--parent")
        if action != "fork":
            command.add_argument("--client", required=True, choices=CLIENTS)
        if action == "dispatch":
            command.add_argument("--model")
        if action == "reopen":
            command.add_argument("--session-id", required=True)
    return parser.parse_args(argv)


def run(argv, stdin, runtime):
    """Launch one interactive child and optionally deliver its first prompt.

    Read redirected input to EOF before creation. Leave the stream open.
    Verify ownership before launch and check the child's identity and readiness
    before appending reporting instructions and sending a nonempty prompt.

    Args:
        argv: Dispatch, fork or reopen arguments after the executable name.
        stdin: Text stream containing the prompt. A terminal supplies no prompt.
        runtime: Fresh client adapter for this attempt.

    Returns:
        A status and diagnostic. Zero confirms readiness and any requested
        delivery. One means preflight rejected the request before launch.
        Two means a child may exist. Inspect it before taking further action.

    Raises:
        SystemExit: Help was printed successfully.
    """
    try:
        args = _parse(argv)
        if not re.fullmatch("[a-z0-9_-]{1,32}", args.name):
            raise ValueError("Invalid terminal name.")
        prompt = "" if stdin.isatty() else stdin.read()
        parent = runtime.owner(args.name)
        if not parent or args.parent is not None and args.parent != parent:
            raise ValueError("The terminal address conflicts with the calling process.")
        source = original = resume = None
        if args.action == "fork":
            active = runtime.source()
            if (
                not active
                or active[0] not in CLIENTS
                or not re.fullmatch(UUID, active[1])
            ):
                raise ValueError("Cannot identify one active source.")
            client, original, source = active
        else:
            client = args.client
        if args.action == "reopen":
            resume = args.session_id
            if not re.fullmatch(UUID, resume) or not runtime.saved(client, resume):
                raise ValueError("Cannot verify the saved session.")
    except SystemExit as error:
        if not error.code:
            raise
        return 1, "No child was created. Invalid arguments."
    except RUNTIME_ERRORS as error:
        reason = str(error) if type(error) is ValueError else "Preflight failed."
        return 1, f"No child was created. {reason}"

    try:
        address = runtime.launch(
            client=client,
            name=args.name,
            source=source,
            model=getattr(args, "model", None),
            resume=resume,
        )
        if not re.fullmatch("t[a-z0-9]+", address):
            raise ValueError
    except RUNTIME_ERRORS:
        return (
            2,
            "Child creation is uncertain. Inspect your live children and do not retry your prior command.",
        )

    label = "reopened session" if resume else args.action
    try:
        child = runtime.observe(address)
    except RUNTIME_ERRORS:
        return 2, f"Cannot confirm child state at {address}. {INSPECT}"
    sid = child.get("session_id")
    identity = address
    # Forks need a distinct UUID. Reopening must preserve the requested UUID.
    valid = (
        re.fullmatch(UUID, sid or "")
        and sid != original
        and (not resume or resume == sid)
    )
    if valid:
        identity += f" with session UUID {sid}"
    if child["status"] == "blocked":
        reason = child.get("block", "input required")
        return 2, f"Your {label} is blocked at {identity} ({reason}). {INSPECT}"
    if child["status"] == "finished":
        return 2, f"Your {label} exited at {identity}. {INSPECT}"
    prefix = f"Your {label} is active at {identity}."
    for field, expected, title in (
        ("parent", parent, "parent"),
        ("client", client, "client"),
        ("name", args.name, "terminal name"),
        ("session_id", sid if valid else False, "session UUID"),
        ("client_name", args.name, "client name"),
        ("status", "idle", "input readiness"),
    ):
        if child.get(field) != expected:
            return 2, f"{prefix} Its {title} is unconfirmed. {INSPECT}"
    if prompt:
        report = f"(Use `herdr-communication` to respond to {parent}. If the skill is unavailable or delivery fails, leave your response visible.)"
        try:
            delivered = runtime.send(address, prompt + "\n\n" + report)
        except RUNTIME_ERRORS:
            delivered = False
        if not delivered:
            return 2, f"{prefix} Prompt delivery is uncertain. {INSPECT}"
    return 0, f"{label.capitalize()} is active at {identity}."
