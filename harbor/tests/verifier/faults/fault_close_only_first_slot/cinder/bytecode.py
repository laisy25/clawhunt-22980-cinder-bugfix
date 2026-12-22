"""Bytecode containers and opcode names for Cinder."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# Instructions without an argument use ``None`` as their operand.
OP_CONST = "CONST"
OP_NIL = "NIL"
OP_TRUE = "TRUE"
OP_FALSE = "FALSE"
OP_POP = "POP"
OP_GET_LOCAL = "GET_LOCAL"
OP_SET_LOCAL = "SET_LOCAL"
OP_GET_UPVALUE = "GET_UPVALUE"
OP_SET_UPVALUE = "SET_UPVALUE"
OP_GET_GLOBAL = "GET_GLOBAL"
OP_DEFINE_GLOBAL = "DEFINE_GLOBAL"
OP_SET_GLOBAL = "SET_GLOBAL"
OP_ADD = "ADD"
OP_SUB = "SUB"
OP_MUL = "MUL"
OP_DIV = "DIV"
OP_MOD = "MOD"
OP_NEG = "NEG"
OP_NOT = "NOT"
OP_EQ = "EQ"
OP_NEQ = "NEQ"
OP_LT = "LT"
OP_LE = "LE"
OP_GT = "GT"
OP_GE = "GE"
OP_JUMP = "JUMP"
OP_JUMP_IF_FALSE = "JUMP_IF_FALSE"
OP_JUMP_IF_TRUE = "JUMP_IF_TRUE"
OP_CALL = "CALL"
OP_CLOSURE = "CLOSURE"
OP_CLOSE_UPVALUE = "CLOSE_UPVALUE"
OP_RETURN = "RETURN"
OP_BUILD_LIST = "BUILD_LIST"
OP_THROW = "THROW"


@dataclass
class Handler:
    """A static ``try``/``catch`` range inside one function.

    ``start``/``end`` delimit the protected instruction range (``end`` is
    exclusive), ``target`` is the first instruction of the catch body and
    ``stack_height`` is the stack depth (relative to the frame base) to
    restore before pushing the thrown value.
    """

    start: int
    end: int
    target: int
    stack_height: int


@dataclass
class Proto:
    """A compiled function (or the top-level script)."""

    name: str
    arity: int
    is_script: bool
    code: list[tuple[str, Any]] = field(default_factory=list)
    constants: list[Any] = field(default_factory=list)
    lines: list[int] = field(default_factory=list)
    upvalues: list[tuple[bool, int]] = field(default_factory=list)
    handlers: list[Handler] = field(default_factory=list)
