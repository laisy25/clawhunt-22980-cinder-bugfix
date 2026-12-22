"""Command-line entry point for the Cinder interpreter."""

from __future__ import annotations

import sys
from pathlib import Path

from .compiler import compile_source
from .errors import CinderRuntimeError, CinderUncaught, CompileError
from .vm import VM

USAGE = "Usage: python -m cinder <script.cinder>"


def main(argv: list[str] | None = None) -> int:
    """Run one script file; return the process exit code."""
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        source = Path(args[0]).read_text(encoding="utf-8")
    except OSError:
        print(f"Error: cannot read file '{args[0]}'", file=sys.stderr)
        return 2
    try:
        VM().run(compile_source(source))
    except CompileError as error:
        print(str(error), file=sys.stderr)
        return 2
    except CinderRuntimeError as error:
        print(str(error), file=sys.stderr)
        return 1
    except CinderUncaught as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0
