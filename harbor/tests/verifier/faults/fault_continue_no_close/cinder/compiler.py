"""Single-pass bytecode compiler for Cinder.

The compiler walks the parsed AST and emits instructions into :class:`Proto`
objects. Lexical scopes are tracked with a stack of locals; locals captured by
nested functions become upvalues. ``try`` statements register a static handler
range on the enclosing function.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from . import nodes
from .parser import parse
from .bytecode import (
    OP_ADD,
    OP_BUILD_LIST,
    OP_CALL,
    OP_CLOSE_UPVALUE,
    OP_CLOSURE,
    OP_CONST,
    OP_DEFINE_GLOBAL,
    OP_DIV,
    OP_EQ,
    OP_FALSE,
    OP_GE,
    OP_GET_GLOBAL,
    OP_GET_LOCAL,
    OP_GET_UPVALUE,
    OP_GT,
    OP_JUMP,
    OP_JUMP_IF_FALSE,
    OP_JUMP_IF_TRUE,
    OP_LE,
    OP_LT,
    OP_MOD,
    OP_MUL,
    OP_NEQ,
    OP_NEG,
    OP_NIL,
    OP_NOT,
    OP_POP,
    OP_RETURN,
    OP_SET_GLOBAL,
    OP_SET_LOCAL,
    OP_SET_UPVALUE,
    OP_SUB,
    OP_THROW,
    OP_TRUE,
    Handler,
    Proto,
)
from .errors import CompileError

_BINARY_OPS: dict[str, str] = {
    "+": OP_ADD,
    "-": OP_SUB,
    "*": OP_MUL,
    "/": OP_DIV,
    "%": OP_MOD,
    "==": OP_EQ,
    "!=": OP_NEQ,
    "<": OP_LT,
    "<=": OP_LE,
    ">": OP_GT,
    ">=": OP_GE,
}


@dataclass
class _Local:
    """A local variable: name, lexical depth and whether it was captured."""

    name: str
    depth: int
    is_captured: bool = False


@dataclass
class _Loop:
    """Bookkeeping for the innermost ``while`` loop while compiling its body."""

    start: int
    scope_depth: int
    break_jumps: list[int] = field(default_factory=list)


class Compiler:
    """Compile a module or a function body into a :class:`Proto`."""

    def __init__(
        self,
        name: str,
        arity: int,
        *,
        is_script: bool = False,
        enclosing: "Compiler | None" = None,
    ) -> None:
        self.proto = Proto(name=name, arity=arity, is_script=is_script)
        self.enclosing = enclosing
        self.locals: list[_Local] = [_Local("<script>" if is_script else "<fn>", 0)]
        self.scope_depth = 0
        self.loops: list[_Loop] = []

    # -- public entry point ------------------------------------------------

    def compile_program(self, program: nodes.Program) -> Proto:
        """Compile a whole program and return the top-level proto."""
        self._compile_statements(program.statements)
        self._emit(OP_NIL, None, 0)
        self._emit(OP_RETURN, None, 0)
        return self.proto

    # -- low-level emit helpers -------------------------------------------

    def _emit(self, op: str, arg: object, line: int) -> int:
        self.proto.code.append((op, arg))
        self.proto.lines.append(line)
        return len(self.proto.code) - 1

    def _emit_jump(self, op: str, line: int) -> int:
        return self._emit(op, None, line)

    def _patch_to(self, index: int, target: int) -> None:
        op, _ = self.proto.code[index]
        self.proto.code[index] = (op, target)

    def _add_constant(self, value: object) -> int:
        if isinstance(value, (str, float, bool)):
            for index, existing in enumerate(self.proto.constants):
                if type(existing) is type(value) and existing == value:
                    return index
        self.proto.constants.append(value)
        return len(self.proto.constants) - 1

    def _identifier_constant(self, name: str) -> int:
        return self._add_constant(name)

    def _add_upvalue(self, index: int, is_local: bool) -> int:
        entry = (is_local, index)
        if entry in self.proto.upvalues:
            return self.proto.upvalues.index(entry)
        self.proto.upvalues.append(entry)
        return len(self.proto.upvalues) - 1

    # -- scope helpers -----------------------------------------------------

    def _begin_scope(self) -> None:
        self.scope_depth += 1

    def _end_scope(self, line: int) -> None:
        self.scope_depth -= 1
        while self.locals and self.locals[-1].depth > self.scope_depth:
            local = self.locals.pop()
            op = OP_CLOSE_UPVALUE if local.is_captured else OP_POP
            self._emit(op, None, line)

    def _declare_local(self, name: str, line: int) -> int:
        for local in reversed(self.locals):
            if local.depth < self.scope_depth:
                break
            if local.name == name:
                raise CompileError(f"variable '{name}' is already declared in this scope", line)
        self.locals.append(_Local(name, self.scope_depth))
        return len(self.locals) - 1

    def _resolve_local(self, name: str) -> int | None:
        for index in range(len(self.locals) - 1, -1, -1):
            if self.locals[index].name == name:
                return index
        return None

    def _resolve_upvalue(self, name: str) -> int | None:
        if self.enclosing is None:
            return None
        slot = self.enclosing._resolve_local(name)
        if slot is not None:
            self.enclosing.locals[slot].is_captured = True
            return self._add_upvalue(slot, True)
        upvalue = self.enclosing._resolve_upvalue(name)
        if upvalue is not None:
            return self._add_upvalue(upvalue, False)
        return None

    def _emit_variable_get(self, name: str, line: int) -> None:
        slot = self._resolve_local(name)
        if slot is not None:
            self._emit(OP_GET_LOCAL, slot, line)
            return
        upvalue = self._resolve_upvalue(name)
        if upvalue is not None:
            self._emit(OP_GET_UPVALUE, upvalue, line)
            return
        self._emit(OP_GET_GLOBAL, self._identifier_constant(name), line)

    def _is_global_scope(self) -> bool:
        return self.enclosing is None and self.scope_depth == 0

    # -- statements --------------------------------------------------------

    def _compile_statements(self, statements: list[nodes.Stmt]) -> None:
        for statement in statements:
            self._compile_statement(statement)

    def _compile_statement(self, statement: nodes.Stmt) -> None:
        if isinstance(statement, nodes.Let):
            self._let(statement)
        elif isinstance(statement, nodes.Assign):
            self._assign(statement)
        elif isinstance(statement, nodes.FnDecl):
            self._fn_decl(statement)
        elif isinstance(statement, nodes.Return):
            self._return(statement)
        elif isinstance(statement, nodes.If):
            self._if(statement)
        elif isinstance(statement, nodes.While):
            self._while(statement)
        elif isinstance(statement, nodes.Break):
            self._break(statement)
        elif isinstance(statement, nodes.Continue):
            self._continue(statement)
        elif isinstance(statement, nodes.Throw):
            self._throw(statement)
        elif isinstance(statement, nodes.Try):
            self._try(statement)
        elif isinstance(statement, nodes.Block):
            self._block(statement)
        elif isinstance(statement, nodes.ExprStmt):
            self._compile_expr(statement.expr)
            self._emit(OP_POP, None, statement.line)
        else:
            raise CompileError("unsupported statement", getattr(statement, "line", None))

    def _let(self, statement: nodes.Let) -> None:
        self._compile_expr(statement.expr)
        if self._is_global_scope():
            index = self._identifier_constant(statement.name)
            self._emit(OP_DEFINE_GLOBAL, index, statement.line)
        else:
            self._declare_local(statement.name, statement.line)

    def _assign(self, statement: nodes.Assign) -> None:
        self._compile_expr(statement.expr)
        slot = self._resolve_local(statement.name)
        if slot is not None:
            self._emit(OP_SET_LOCAL, slot, statement.line)
            return
        upvalue = self._resolve_upvalue(statement.name)
        if upvalue is not None:
            self._emit(OP_SET_UPVALUE, upvalue, statement.line)
            return
        self._emit(OP_SET_GLOBAL, self._identifier_constant(statement.name), statement.line)

    def _fn_decl(self, statement: nodes.FnDecl) -> None:
        if self._is_global_scope():
            index = self._compile_function(statement)
            self._emit(OP_CLOSURE, index, statement.line)
            self._emit(OP_DEFINE_GLOBAL, self._identifier_constant(statement.name), statement.line)
            return
        self._declare_local(statement.name, statement.line)
        index = self._compile_function(statement)
        self._emit(OP_CLOSURE, index, statement.line)

    def _return(self, statement: nodes.Return) -> None:
        if self.proto.is_script:
            raise CompileError("cannot return from top-level code", statement.line)
        if statement.value is None:
            self._emit(OP_NIL, None, statement.line)
        else:
            self._compile_expr(statement.value)
        self._emit(OP_RETURN, None, statement.line)

    def _if(self, statement: nodes.If) -> None:
        self._compile_expr(statement.cond)
        else_jump = self._emit_jump(OP_JUMP_IF_FALSE, statement.line)
        self._emit(OP_POP, None, statement.line)
        self._compile_statement(statement.then_branch)
        end_jump = self._emit_jump(OP_JUMP, statement.line)
        self._patch_to(else_jump, len(self.proto.code))
        self._emit(OP_POP, None, statement.line)
        if statement.else_branch is not None:
            self._compile_statement(statement.else_branch)
        self._patch_to(end_jump, len(self.proto.code))

    def _while(self, statement: nodes.While) -> None:
        start = len(self.proto.code)
        self._compile_expr(statement.cond)
        exit_jump = self._emit_jump(OP_JUMP_IF_FALSE, statement.line)
        self._emit(OP_POP, None, statement.line)
        loop = _Loop(start=start, scope_depth=self.scope_depth)
        self.loops.append(loop)
        self._compile_statement(statement.body)
        self.loops.pop()
        self._emit(OP_JUMP, start, statement.line)
        self._patch_to(exit_jump, len(self.proto.code))
        self._emit(OP_POP, None, statement.line)
        for jump in loop.break_jumps:
            self._patch_to(jump, len(self.proto.code))

    def _break(self, statement: nodes.Break) -> None:
        if not self.loops:
            raise CompileError("'break' outside of a loop", statement.line)
        loop = self.loops[-1]
        self._exit_scopes_to(loop.scope_depth, statement.line)
        loop.break_jumps.append(self._emit_jump(OP_JUMP, statement.line))

    def _continue(self, statement: nodes.Continue) -> None:
        if not self.loops:
            raise CompileError("'continue' outside of a loop", statement.line)
        loop = self.loops[-1]
        for local in reversed(self.locals):
            if local.depth <= loop.scope_depth:
                break
            self._emit(OP_POP, None, statement.line)
        self._emit(OP_JUMP, loop.start, statement.line)

    def _exit_scopes_to(self, depth: int, line: int) -> None:
        for local in reversed(self.locals):
            if local.depth <= depth:
                break
            op = OP_CLOSE_UPVALUE if local.is_captured else OP_POP
            self._emit(op, None, line)

    def _throw(self, statement: nodes.Throw) -> None:
        self._compile_expr(statement.value)
        self._emit(OP_THROW, None, statement.line)

    def _try(self, statement: nodes.Try) -> None:
        stack_height = len(self.locals)
        start = len(self.proto.code)
        self._compile_block(statement.body)
        end = len(self.proto.code)
        jump_over = self._emit_jump(OP_JUMP, statement.line)
        target = len(self.proto.code)
        self.proto.handlers.append(Handler(start, end, target, stack_height))
        self._begin_scope()
        self.locals.append(_Local(statement.catch_name, self.scope_depth))
        self._compile_statements(statement.catch_body.statements)
        self._end_scope(statement.line)
        self._patch_to(jump_over, len(self.proto.code))

    def _block(self, statement: nodes.Block) -> None:
        self._begin_scope()
        self._compile_statements(statement.statements)
        self._end_scope(statement.line)

    def _compile_block(self, block: nodes.Block) -> None:
        self._begin_scope()
        self._compile_statements(block.statements)
        self._end_scope(block.line)

    # -- expressions -------------------------------------------------------

    def _compile_expr(self, expr: nodes.Expr) -> None:
        if isinstance(expr, nodes.Literal):
            self._literal(expr)
        elif isinstance(expr, nodes.Variable):
            self._emit_variable_get(expr.name, expr.line)
        elif isinstance(expr, nodes.Unary):
            self._compile_expr(expr.operand)
            self._emit(OP_NOT if expr.op == "!" else OP_NEG, None, expr.line)
        elif isinstance(expr, nodes.Binary):
            self._compile_expr(expr.left)
            self._compile_expr(expr.right)
            self._emit(_BINARY_OPS[expr.op], None, expr.line)
        elif isinstance(expr, nodes.Logical):
            self._logical(expr)
        elif isinstance(expr, nodes.Call):
            self._call(expr)
        elif isinstance(expr, nodes.FnExpr):
            index = self._compile_function(expr, name="")
            self._emit(OP_CLOSURE, index, expr.line)
        elif isinstance(expr, nodes.ListLiteral):
            for item in expr.items:
                self._compile_expr(item)
            self._emit(OP_BUILD_LIST, len(expr.items), expr.line)
        else:
            raise CompileError("unsupported expression", getattr(expr, "line", None))

    def _literal(self, expr: nodes.Literal) -> None:
        if expr.value is None:
            self._emit(OP_NIL, None, expr.line)
        elif expr.value is True:
            self._emit(OP_TRUE, None, expr.line)
        elif expr.value is False:
            self._emit(OP_FALSE, None, expr.line)
        else:
            self._emit(OP_CONST, self._add_constant(expr.value), expr.line)

    def _logical(self, expr: nodes.Logical) -> None:
        self._compile_expr(expr.left)
        jump = self._emit_jump(OP_JUMP_IF_FALSE if expr.op == "&&" else OP_JUMP_IF_TRUE, expr.line)
        self._emit(OP_POP, None, expr.line)
        self._compile_expr(expr.right)
        self._patch_to(jump, len(self.proto.code))

    def _call(self, expr: nodes.Call) -> None:
        self._compile_expr(expr.callee)
        for arg in expr.args:
            self._compile_expr(arg)
        self._emit(OP_CALL, len(expr.args), expr.line)

    def _compile_function(
        self,
        node: nodes.FnDecl | nodes.FnExpr,
        name: str | None = None,
    ) -> int:
        function_name = name if name is not None else getattr(node, "name", "")
        child = Compiler(function_name, len(node.params), enclosing=self)
        for param in node.params:
            child._declare_local(param, node.line)
        child._compile_statements(node.body)
        child._emit(OP_NIL, None, node.line)
        child._emit(OP_RETURN, None, node.line)
        self.proto.constants.append(child.proto)
        return len(self.proto.constants) - 1


def compile_program(program: nodes.Program) -> Proto:
    """Compile a parsed program into its top-level :class:`Proto`."""
    return Compiler("<script>", 0, is_script=True).compile_program(program)


def compile_source(source: str) -> Proto:
    """Parse and compile Cinder source text in one step."""
    return compile_program(parse(source))
