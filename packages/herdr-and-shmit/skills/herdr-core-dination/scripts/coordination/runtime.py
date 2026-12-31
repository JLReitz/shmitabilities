"""Linux process ownership and interactive client adapters."""

import json
import os
import re
import subprocess
import time
from pathlib import Path

from .cli import UUID


def _call(*args, data=None):
    """Run one command with an eight-second timeout.

    Args:
        *args: Executable and literal arguments.
        data: Text for stdin, or None to send EOF immediately.

    Returns:
        Captured standard output as text.

    Raises:
        OSError: The command could not start.
        subprocess.CalledProcessError: The command exited unsuccessfully.
        subprocess.TimeoutExpired: The command exceeded the timeout.
    """
    return subprocess.run(
        args, input=data or "", text=True, capture_output=True, check=True, timeout=8
    ).stdout


def _hc(*args):
    """Read a structured hc response.

    Args:
        *args: Subcommand and arguments without the JSON flag.

    Returns:
        The decoded JSON value.

    Raises:
        OSError: hc could not start.
        subprocess.SubprocessError: hc failed or timed out.
        ValueError: Output could not be decoded.
    """
    return json.loads(_call("hc", *args, "--json"))


def _ancestors():
    """Walk the Linux process tree from this process toward the root.

    Yields:
        Each process ID, starting with the caller and excluding PID zero.

    Raises:
        OSError: A process exited or its metadata was inaccessible.
        ValueError: The parent PID was malformed.
    """
    pid = os.getpid()
    while pid:
        yield pid
        # A process name can contain spaces and closing parentheses.
        pid = int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[1])


def _pi_header(path, sid):
    """Check the identity recorded in a Pi session file.

    Args:
        path: Path to the session log.
        sid: Expected UUID.

    Returns:
        True if the first record identifies the expected session, otherwise False.

    Raises:
        OSError: The file could not be read.
        ValueError: The header could not be decoded.
        AttributeError: The header was not a JSON object.
    """
    with path.open() as stream:
        header = json.loads(stream.readline())
    return header.get("type") == "session" and header.get("id") == sid


def _codex_home():
    """Locate Codex session storage.

    Returns:
        The configured home path or the user's default .codex directory.
    """
    return Path(os.getenv("CODEX_HOME", Path.home() / ".codex"))


def _claude(pid):
    """Find an interactive Claude session by process identity.

    Args:
        pid: Process ID reported by hc.

    Returns:
        The unique matching agent record or an empty mapping.

    Raises:
        OSError: Claude could not start.
        subprocess.SubprocessError: The query failed or timed out.
        ValueError: The response could not be decoded.
    """
    rows = [
        row
        for row in json.loads(_call("claude", "agents", "--json"))
        if row.get("kind") == "interactive" and row.get("pid") == pid
    ]
    return rows[0] if len(rows) == 1 else {}


def _keys(address, command):
    """Submit a client command through the terminal editor.

    Args:
        address: Verified idle child terminal.
        command: Single line of literal text without the final Enter key.

    Raises:
        OSError: hc could not start.
        subprocess.SubprocessError: Delivery failed or timed out.
    """
    _call(
        "hc", "keys", address, *("space" if c == " " else c for c in command), "enter"
    )


class Runtime:
    """One invocation owns one launch attempt and retains no plugin state."""

    def owner(self, name):
        """Verify the calling terminal and remember its address and app.

        Call before source or launch. The live name check reserves no terminal.

        Args:
            name: Proposed child terminal name.

        Returns:
            The inherited address of the unique live terminal in the process chain.

        Raises:
            ValueError: Ownership is missing or ambiguous, the name is taken,
                or process or terminal data could not be decoded.
            OSError: Process metadata or hc was inaccessible.
            subprocess.SubprocessError: The terminal query failed or timed out.
            KeyError: The terminal response lacks a required field.
        """
        expected = os.getenv("HC_TERMINAL_ID")
        if not expected:
            raise ValueError("Missing terminal address.")
        request = '{"id":1,"method":"terminal.list","params":{}}\n'
        response = json.loads(_call("hc", "connect", data=request))
        live = [t for t in response["result"]["terminals"] if t["state"] == "live"]
        chain = set(_ancestors())
        matches = [t for t in live if t.get("pid") in chain]
        if len(matches) != 1 or matches[0]["address"] != expected:
            raise ValueError("The terminal address conflicts with the calling process.")
        if any(t.get("name") == name for t in live):
            raise ValueError("Terminal name already in use.")
        self.parent = expected
        self.app = (matches[0].get("status") or {}).get("app")
        return expected

    def source(self):
        """Identify the active session after owner records the calling app.

        Returns:
            The client, UUID and fork argument for a verified session. Pi uses an
            absolute session path. Codex and Claude use the UUID. Return None for
            an unknown app, invalid UUID or unverified session.

        Raises:
            KeyError: Pi supplied a UUID without a session file variable.
            OSError: Session storage could not be read.
            ValueError: The Pi header could not be decoded.
            AttributeError: The Pi header was not an object.
        """
        client = {"claude-code": "claude", "pi": "pi", "codex": "codex"}.get(self.app)
        if not client:
            return None
        key = {
            "pi": "PI_SESSION_ID",
            "codex": "CODEX_THREAD_ID",
            "claude": "CLAUDE_CODE_SESSION_ID",
        }[client]
        sid = os.getenv(key, "")
        if not re.fullmatch(UUID, sid):
            return None
        if client == "pi":
            path = Path(os.environ["PI_SESSION_FILE"])
            if path.is_absolute() and _pi_header(path, sid):
                return client, sid, str(path)
        elif self.saved(client, sid):
            return client, sid, sid
        return None

    def saved(self, client, sid):
        """Check saved session identity in the client's configured storage.

        Args:
            client: One of "pi", "codex" or "claude".
            sid: Validated session UUID.

        Returns:
            True for one matching regular file with a matching header for Pi.
            Return False for missing, ambiguous or mismatched records.

        Raises:
            KeyError: The client has no storage pattern.
            OSError: Session storage could not be read.
            ValueError: The Pi header could not be decoded.
            AttributeError: The Pi header was not an object.
        """
        roots = {
            "pi": Path(
                os.getenv(
                    "PI_CODING_AGENT_SESSION_DIR", Path.home() / ".pi/agent/sessions"
                )
            ),
            "codex": _codex_home() / "sessions",
            "claude": Path(os.getenv("CLAUDE_CONFIG_DIR", Path.home() / ".claude"))
            / "projects",
        }
        pattern = {
            "pi": f"*/*_{sid}.jsonl",
            "codex": f"*/*/*/rollout-*-{sid}.jsonl",
            "claude": f"*/{sid}.jsonl",
        }[client]
        paths = list(roots[client].glob(pattern))
        return (
            len(paths) == 1
            and paths[0].is_file()
            and (client != "pi" or _pi_header(paths[0], sid))
        )

    def launch(self, *, client, name, source, model, resume):
        """Start one background terminal under the verified caller.

        Call once after owner. The adapter retains the requested client and name
        for observation. A failure can occur after hc creates the child.

        Args:
            client: Executable name "pi", "claude" or "codex".
            name: Terminal name checked by owner.
            source: Fork argument from source, or None for dispatch or reopen.
            model: Optional model override for a fresh dispatch.
            resume: Verified UUID to reopen, or None for dispatch or fork.

        Returns:
            The terminal address reported by hc. Readiness remains unconfirmed.

        Raises:
            OSError: hc could not start.
            subprocess.SubprocessError: Launch failed or timed out.
            ValueError: Arguments or the response could not be decoded.
            KeyError: The response omitted the address.
        """
        self.client, self.name = client, name
        args = [client]
        if client == "codex":
            if source or resume:
                args.append("fork" if source else "resume")
            args.append("--no-daemon")
            if source or resume:
                args.append(source or resume)
        else:
            if source or resume:
                if client == "pi":
                    args.extend(["--fork" if source else "--session", source or resume])
                else:
                    args.extend(["--resume", source or resume])
                    if source:
                        args.append("--fork-session")
            args.extend(["--name", name])
        if model:
            args.extend(["--model", model])
        if client in ("pi", "claude"):
            args = ["bash", "-lic", 'exec "$@"', "bash", *args]
        return json.loads(
            _call("hc", "run", "--json", "--bg", "--name", name, "--", *args)
        )["address"]

    def observe(self, address):
        """Poll a launched terminal for client identity and input readiness.

        Allow twenty seconds for polling plus outstanding command time. Query Pi
        session information or rename a Codex thread at most once. Leave prompts
        that require user input untouched.

        Args:
            address: Address returned by launch on this adapter.

        Returns:
            A snapshot of parent, name, client, status, session_id and client_name.
            An exit, block, ownership mismatch or deadline can leave identity fields
            unset. A blocked snapshot can include a block reason.

        Raises:
            OSError: A command or session file was inaccessible.
            subprocess.SubprocessError: A client or terminal command failed or timed out.
            ValueError: A response or session record could not be decoded.
            KeyError: A required terminal or session field was missing.
        """
        deadline = time.monotonic() + 20
        issued = False
        sid = label = None
        while True:
            t = _hc("get", address)
            status = t.get("status") or {}
            app = status.get("app")
            state = status.get("state")
            child = {
                "parent": t["parent"],
                "name": t["name"],
                "client": "claude" if app == "claude-code" else app,
                "status": state,
                "session_id": sid,
                "client_name": label,
            }
            if t["state"] != "live":
                child["status"] = "finished"
                return child
            if (
                t["parent"] != self.parent
                or t["name"] != self.name
                or time.monotonic() > deadline
            ):
                return child
            if state == "blocked":
                reason = status.get("kind", "input required")
                if status.get("msg") == "trust this folder":
                    reason = "folder trust"
                child["block"] = (
                    reason
                    if re.fullmatch("[a-z -]{1,48}", reason or "")
                    else "input required"
                )
                return child
            screen = _hc("read", address)["text"]
            if (
                self.client == "codex"
                and "Working directory ·" in screen
                and "Always use session directory" in screen
            ):
                child.update(status="blocked", block="working directory selection")
                return child
            if state == "idle" and child["client"] == self.client:
                if self.client == "claude":
                    row = _claude(t["pid"])
                    if row.get("status") == "idle" and "❯" in screen:
                        sid, label = row["sessionId"], row.get("name")
                elif self.client == "pi":
                    if (t.get("title") or "").startswith(f"π - {self.name} - "):
                        label = self.name
                        if not issued:
                            _keys(address, "/session")
                            issued = True
                        elif "Session Info" in screen:
                            ids = re.findall(
                                rf"(?m)^\s*ID: ({UUID})\s*$",
                                screen.rsplit("Session Info", 1)[1],
                            )
                            if len(ids) == 1:
                                sid = ids[0]
                elif re.search(r"(?m)^› ", screen):
                    index = _codex_home() / "session_index.jsonl"
                    if not issued:
                        # A previous session may already have used this name.
                        offset = index.stat().st_size if index.exists() else 0
                        _keys(address, "/rename " + self.name)
                        issued = True
                    elif index.exists():
                        with index.open("rb") as stream:
                            stream.seek(offset)
                            rows = [json.loads(line) for line in stream]
                        ids = {
                            r["id"] for r in rows if r.get("thread_name") == self.name
                        }
                        if len(ids) == 1:
                            sid, label = ids.pop(), self.name
                if sid and label == self.name:
                    child.update(session_id=sid, client_name=label)
                    return child
            time.sleep(0.25)

    def send(self, address, text):
        """Submit one prompt to an observed child if it remains live and idle.

        Args:
            address: Child address whose identity the caller verified.
            text: Complete prompt including any reporting instructions.

        Returns:
            True when hc confirms a started turn. Return False if the live terminal
            check fails or hc does not confirm a start. Delivery may be uncertain.

        Raises:
            OSError: hc could not start.
            subprocess.SubprocessError: Inspection or submission failed or timed out.
            ValueError: The response could not be decoded.
            KeyError: A required terminal field was missing.
        """
        t = _hc("get", address)
        if t["parent"] != self.parent or t["name"] != self.name or t["state"] != "live":
            return False
        return (
            json.loads(
                _call("hc", "send", "--json", "--if", "idle", address, "--", text)
            ).get("started")
            is True
        )
