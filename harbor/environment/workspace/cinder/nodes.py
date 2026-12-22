"""Abstract syntax tree node definitions for Cinder."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Union


@dataclass
class Program:
    """A whole source file: a list of statements."""

    statements: list["Stmt"]


# ---------------------------------------------------------------------------
# Statements
# ---------------------------------------------------------------------------


@dataclass
class Let:
    """``let name = expr;``"""

    name: str
    expr: "Expr"
    line: int


@dataclass
class Assign:
    """``name = expr;``"""

    name: str
    expr: "Expr"
    line: int


@dataclass
class FnDecl:
    """``fn name(params) { body }``"""

    name: str
    params: list[str]
    body: list["Stmt"]
    line: int


@dataclass
class Return:
    """``return;`` or ``return expr;``"""

    value: "Expr | None"
    line: int


@dataclass
class If:
    """``if (cond) then_branch else else_branch``"""

    cond: "Expr"
    then_branch: "Stmt"
    else_branch: "Stmt | None"
    line: int


@dataclass
class While:
    """``while (cond) body``"""

    cond: "Expr"
    body: "Stmt"
    line: int


@dataclass
class Break:
    """``break;``"""

    line: int


@dataclass
class Continue:
    """``continue;``"""

    line: int


@dataclass
class Throw:
    """``throw expr;``"""

    value: "Expr"
    line: int


@dataclass
class Block:
    """``{ statements }``"""

    statements: list["Stmt"]
    line: int


@dataclass
class Try:
    """``try { body } catch (name) { catch_body }``"""

    body: Block
    catch_name: str
    catch_body: Block
    line: int


@dataclass
class ExprStmt:
    """``expr;``"""

    expr: "Expr"
    line: int


# ---------------------------------------------------------------------------
# Expressions
# ---------------------------------------------------------------------------


@dataclass
class Literal:
    """A literal ``nil``/``true``/``false``/number/string value."""

    value: Any
    line: int


@dataclass
class Variable:
    """A variable reference."""

    name: str
    line: int


@dataclass
class Unary:
    """``!operand`` or ``-operand``"""

    op: str
    operand: "Expr"
    line: int


@dataclass
class Binary:
    """A binary arithmetic/comparison operation."""

    op: str
    left: "Expr"
    right: "Expr"
    line: int


@dataclass
class Logical:
    """A short-circuiting ``&&`` or ``||`` operation."""

    op: str
    left: "Expr"
    right: "Expr"
    line: int


@dataclass
class Call:
    """``callee(args...)``"""

    callee: "Expr"
    args: list["Expr"]
    line: int


@dataclass
class FnExpr:
    """An anonymous ``fn(params) { body }`` closure."""

    params: list[str]
    body: list["Stmt"]
    line: int


@dataclass
class ListLiteral:
    """``[item, ...]``"""

    items: list["Expr"] = field(default_factory=list)
    line: int = 0


Stmt = Union[Let, Assign, FnDecl, Return, If, While, Break, Continue, Throw, Block, Try, ExprStmt]
Expr = Union[Literal, Variable, Unary, Binary, Logical, Call, FnExpr, ListLiteral]
