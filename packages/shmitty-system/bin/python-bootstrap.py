#!/usr/bin/env python3
"""Start packaged Shmitty Python commands with package-owned dependencies."""

import importlib
import os
import platform
import sys
import sysconfig
from collections.abc import Callable, Sequence
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parent.parent
RUNTIME_NAME = "cp312-linux-x86_64"
RUNTIME_ROOT = PACKAGE_ROOT / "runtime" / "python" / RUNTIME_NAME
SITE_PACKAGES = RUNTIME_ROOT / "site-packages"
OWL_JAR = PACKAGE_ROOT / "runtime" / "ontology" / "hermit-packaged.jar"
EXPECTED_PYTHON = (3, 12)
EXPECTED_PLATFORM = "linux"
EXPECTED_MACHINE = "x86_64"
EXPECTED_SOABI = "cpython-312-x86_64-linux-gnu"
COMMANDS: dict[str, tuple[str, str]] = {
    "knowledge-cli": ("knowledge_cli.commands", "main"),
}


def _actual_runtime() -> tuple[tuple[int, int], str, str, str]:
    """Return the Python version, platform, machine, and ABI tag."""
    return (
        (sys.version_info.major, sys.version_info.minor),
        sys.platform,
        platform.machine(),
        str(sysconfig.get_config_var("SOABI")),
    )


def _validate_runtime() -> None:
    """Reject a host that cannot load the packaged Python extensions."""
    actual = _actual_runtime()
    expected = (
        EXPECTED_PYTHON,
        EXPECTED_PLATFORM,
        EXPECTED_MACHINE,
        EXPECTED_SOABI,
    )
    if actual != expected:
        actual_python = ".".join(str(part) for part in actual[0])
        expected_python = ".".join(str(part) for part in expected[0])
        raise RuntimeError(
            "packaged Python runtime requires "
            f"Python {expected_python}, platform {expected[1]}, "
            f"machine {expected[2]}, and SOABI {expected[3]}; got "
            f"Python {actual_python}, platform {actual[1]}, "
            f"machine {actual[2]}, and SOABI {actual[3]}"
        )


def _is_package_path(value: str) -> bool:
    """Return whether a search path names an external package directory."""
    return Path(value).name in {"site-packages", "dist-packages"}


def _configure_runtime() -> None:
    """Select package-owned Python and ontology dependencies."""
    _validate_runtime()
    if not SITE_PACKAGES.is_dir():
        raise RuntimeError(f"packaged Python dependencies are missing: {SITE_PACKAGES}")
    if not OWL_JAR.is_file():
        raise RuntimeError(f"packaged ontology runtime is missing: {OWL_JAR}")

    sys.path[:] = [path for path in sys.path if not _is_package_path(path)]
    sys.path.insert(0, str(PACKAGE_ROOT / "bin"))
    sys.path.insert(0, str(SITE_PACKAGES))
    os.environ["SHMIT_OWL_JAR"] = str(OWL_JAR)


def _isolated_arguments(arguments: Sequence[str]) -> list[str]:
    """Build the isolated interpreter arguments for this bootstrap."""
    return [sys.executable, "-I", str(Path(__file__).resolve()), *arguments]


def main(arguments: Sequence[str]) -> int:
    """Run one packaged command and return its process status."""
    if not sys.flags.isolated:
        os.execv(sys.executable, _isolated_arguments(arguments))

    try:
        if not arguments or arguments[0] not in COMMANDS:
            names = ", ".join(sorted(COMMANDS))
            raise RuntimeError(f"command must be one of: {names}")

        _configure_runtime()
    except RuntimeError as error:
        print(f"python-bootstrap: {error}", file=sys.stderr)
        return 1

    module_name, operation_name = COMMANDS[arguments[0]]
    module = importlib.import_module(module_name)
    operation: Callable[[Sequence[str]], int] = getattr(module, operation_name)

    return operation(arguments[1:])


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
