"""Error types for the Cinder language implementation."""

from __future__ import annotations

from typing import Any

from .values import format_value


class CinderError(Exception):
    """Base class for all Cinder errors."""


class CompileError(CinderError):
    """A syntax or static-scope error detected before execution."""

    def __init__(self, message: str, line: int | None = None) -> None:
        self.message = message
        self.line = line
        super().__init__(self.format())

    def format(self) -> str:
        """Render the compiler-facing error message."""
        if self.line is None:
            return f"Compile error: {self.message}"
        return f"Compile error: line {self.line}: {self.message}"


class CinderRuntimeError(CinderError):
    """An uncatchable runtime error (type error, arity error, ...)."""

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(self.format())

    def format(self) -> str:
        """Render the runtime error message."""
        return f"Runtime error: {self.message}"


class CinderUncaught(CinderError):
    """A thrown value that no ``try``/``catch`` handled."""

    def __init__(self, value: Any) -> None:
        self.value = value
        super().__init__(self.format())

    def format(self) -> str:
        """Render the uncaught error message."""
        return f"Uncaught error: {format_value(self.value)}"
