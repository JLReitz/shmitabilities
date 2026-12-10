"""Black-box tests for the packaged Python runtime boundary."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

PACKAGE_ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("command", ["knowledge-cli"])
def test_launcher_uses_isolated_packaged_dependencies(command, tmp_path):
    poison = tmp_path / "yaml"
    poison.mkdir()
    (poison / "__init__.py").write_text(
        "raise RuntimeError('PYTHONPATH supplied packaged dependency')\n",
        encoding="utf-8",
    )
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(tmp_path)
    control = subprocess.run(
        [sys.executable, "-c", "import yaml"],
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )

    result = subprocess.run(
        [sys.executable, str(PACKAGE_ROOT / "bin" / command), "--help"],
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )

    assert "PYTHONPATH supplied packaged dependency" in control.stderr
    assert result.returncode == 0, result.stderr
    assert "PYTHONPATH supplied packaged dependency" not in result.stderr
    assert result.stdout.startswith(f"usage: {command}")
