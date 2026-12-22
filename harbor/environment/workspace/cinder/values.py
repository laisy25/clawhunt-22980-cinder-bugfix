"""Runtime values, function objects and canonical formatting for Cinder."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Callable

if TYPE_CHECKING:
    from .bytecode import Proto


class Upvalue:
    """A captured variable: open (points at a stack slot) or closed (snapshot)."""

    __slots__ = ("index", "closed", "value")

    def __init__(self, index: int) -> None:
        self.index = index
        self.closed = False
        self.value: Any = None


class Closure:
    """A user-defined function together with its captured upvalues."""

    __slots__ = ("proto", "upvalues")

    def __init__(self, proto: "Proto", upvalues: list[Upvalue]) -> None:
        self.proto = proto
        self.upvalues = upvalues


class Native:
    """A built-in function implemented in Python (``arity`` -1 means variadic)."""

    __slots__ = ("name", "arity", "func")

    def __init__(self, name: str, arity: int, func: Callable[..., Any]) -> None:
        self.name = name
        self.arity = arity
        self.func = func


def is_truthy(value: Any) -> bool:
    """Return Cinder truthiness: only ``nil`` and ``false`` are falsey."""
    return not (value is None or value is False)


def argument_word(count: int) -> str:
    """Return the singular or plural form of "argument"."""
    return "argument" if count == 1 else "arguments"


def arity_error(expected: int, got: int) -> str:
    """Build the canonical wrong-arity error message."""
    return f"expected {expected} {argument_word(expected)}, got {got}"


def _escape_string(text: str) -> str:
    out: list[str] = []
    for char in text:
        if char == "\\":
            out.append("\\\\")
        elif char == '"':
            out.append('\\"')
        elif char == "\n":
            out.append("\\n")
        elif char == "\t":
            out.append("\\t")
        elif char == "\r":
            out.append("\\r")
        else:
            out.append(char)
    return "".join(out)


def _format_number(value: float) -> str:
    if value.is_integer() and abs(value) < 1e15:
        return str(int(value))
    return repr(value)


def _format_element(value: Any) -> str:
    if isinstance(value, str):
        return f'"{_escape_string(value)}"'
    return format_value(value)


def format_value(value: Any) -> str:
    """Format a value exactly as ``str()`` and ``print()`` do."""
    if value is None:
        return "nil"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, float):
        return _format_number(value)
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "[" + ", ".join(_format_element(item) for item in value) + "]"
    if isinstance(value, Closure):
        name = value.proto.name
        return f"<fn {name}>" if name else "<fn>"
    if isinstance(value, Native):
        return f"<native {value.name}>"
    return str(value)


def values_equal(left: Any, right: Any) -> bool:
    """Compare two Cinder values: primitives by value, others by identity."""
    if left is None or right is None:
        return left is None and right is None
    if isinstance(left, bool) or isinstance(right, bool):
        return left is right
    if isinstance(left, float) and isinstance(right, float):
        return left == right
    if isinstance(left, str) and isinstance(right, str):
        return left == right
    return left is right


def type_name(value: Any) -> str:
    """Return the name reported by the ``type()`` builtin."""
    if value is None:
        return "nil"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "list"
    if isinstance(value, (Closure, Native)):
        return "function"
    return "unknown"
