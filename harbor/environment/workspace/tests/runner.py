"""Helpers for running Cinder programs through the public CLI in tests."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHILD_ENV = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}


@dataclass
class RunResult:
    """Captured stdout, stderr and exit code of one interpreter run."""

    stdout: str
    stderr: str
    returncode: int


def run_source(source: str, *, timeout: float = 30.0) -> RunResult:
    """Write ``source`` to a temporary ``.cinder`` file and run the CLI on it."""
    with tempfile.TemporaryDirectory(prefix="cinder-test-") as tmp:
        script = Path(tmp) / "program.cinder"
        script.write_text(source, encoding="utf-8")
        completed = subprocess.run(
            [sys.executable, "-m", "cinder", str(script)],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=CHILD_ENV,
        )
    return RunResult(completed.stdout, completed.stderr, completed.returncode)


def assert_ok(source: str, expected_stdout: str) -> None:
    """Assert that ``source`` exits 0, prints exactly ``expected_stdout`` and no stderr."""
    result = run_source(source)
    assert result.returncode == 0, f"exit={result.returncode} stderr={result.stderr!r}"
    assert result.stderr == "", f"unexpected stderr: {result.stderr!r}"
    assert result.stdout == expected_stdout, (
        f"stdout mismatch:\n--- expected ---\n{expected_stdout!r}\n--- actual ---\n{result.stdout!r}"
    )


def assert_error(source: str, *, code: int, stderr: str) -> None:
    """Assert that ``source`` fails with ``code`` and exactly ``stderr``."""
    result = run_source(source)
    assert result.returncode == code, f"exit={result.returncode} stderr={result.stderr!r}"
    assert result.stderr == stderr, f"stderr mismatch: {result.stderr!r} != {stderr!r}"
    assert result.stdout == "", f"unexpected stdout: {result.stdout!r}"
