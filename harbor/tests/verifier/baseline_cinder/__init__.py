"""Cinder: a small language with closures, exceptions and a bytecode VM."""

from __future__ import annotations

from .compiler import compile_program, compile_source
from .errors import CinderError, CinderRuntimeError, CinderUncaught, CompileError
from .parser import parse
from .values import Closure, Native
from .vm import VM, run_proto

__version__ = "1.0.0"

__all__ = [
    "CinderError",
    "CinderRuntimeError",
    "CinderUncaught",
    "Closure",
    "CompileError",
    "Native",
    "VM",
    "compile_program",
    "compile_source",
    "parse",
    "run_proto",
    "run_source",
]


def run_source(source: str) -> None:
    """Parse, compile and execute Cinder source text in a fresh VM."""
    VM().run(compile_program(parse(source)))
