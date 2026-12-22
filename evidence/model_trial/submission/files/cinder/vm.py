"""Stack-based bytecode virtual machine for Cinder.

Values live on a single value stack. Every call owns a contiguous stack window
(``Frame.base`` is the slot holding the callee). Locals occupy slots above the
callee; closures capture locals through :class:`values.Upvalue` objects that
start open (pointing at a stack slot) and are closed (copied out) when their
scope ends.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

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
from .errors import CinderRuntimeError, CinderUncaught
from .values import (
    Closure,
    Native,
    Upvalue,
    arity_error,
    format_value,
    is_truthy,
    type_name,
    values_equal,
)


@dataclass
class Frame:
    """One active call: its closure, instruction pointer and base slot."""

    closure: Closure
    ip: int
    base: int


# ---------------------------------------------------------------------------
# Built-in functions
# ---------------------------------------------------------------------------


def _native_print(vm: "VM", args: list[Any]) -> None:
    print(" ".join(format_value(arg) for arg in args))
    return None


def _native_str(vm: "VM", args: list[Any]) -> str:
    return format_value(args[0])


def _native_type(vm: "VM", args: list[Any]) -> str:
    return type_name(args[0])


def _native_len(vm: "VM", args: list[Any]) -> float:
    value = args[0]
    if isinstance(value, (list, str)):
        return float(len(value))
    raise CinderRuntimeError("len() expects a list or a string")


def _native_push(vm: "VM", args: list[Any]) -> None:
    target = args[0]
    if not isinstance(target, list):
        raise CinderRuntimeError("push() expects a list as its first argument")
    target.append(args[1])
    return None


def _list_target(args: list[Any], function: str) -> list[Any]:
    target = args[0]
    if not isinstance(target, list):
        raise CinderRuntimeError(f"{function}() expects a list as its first argument")
    return target


def _list_index(args: list[Any], function: str) -> tuple[list[Any], int]:
    target = _list_target(args, function)
    index = args[1]
    if not isinstance(index, float) or not index.is_integer():
        raise CinderRuntimeError(f"{function}() expects an integer index")
    position = int(index)
    if position < 0 or position >= len(target):
        raise CinderRuntimeError("list index out of range")
    return target, position


def _native_get(vm: "VM", args: list[Any]) -> Any:
    target, position = _list_index(args, "get")
    return target[position]


def _native_set(vm: "VM", args: list[Any]) -> Any:
    target, position = _list_index(args, "set")
    target[position] = args[2]
    return args[2]


def _make_globals() -> dict[str, Any]:
    """Create the built-in global functions."""
    return {
        "print": Native("print", -1, _native_print),
        "str": Native("str", 1, _native_str),
        "type": Native("type", 1, _native_type),
        "len": Native("len", 1, _native_len),
        "push": Native("push", 2, _native_push),
        "get": Native("get", 2, _native_get),
        "set": Native("set", 3, _native_set),
    }


_DISPATCH: dict[str, str] = {
    OP_CONST: "_op_const",
    OP_NIL: "_op_nil",
    OP_TRUE: "_op_true",
    OP_FALSE: "_op_false",
    OP_POP: "_op_pop",
    OP_GET_LOCAL: "_op_get_local",
    OP_SET_LOCAL: "_op_set_local",
    OP_GET_UPVALUE: "_op_get_upvalue",
    OP_SET_UPVALUE: "_op_set_upvalue",
    OP_GET_GLOBAL: "_op_get_global",
    OP_DEFINE_GLOBAL: "_op_define_global",
    OP_SET_GLOBAL: "_op_set_global",
    OP_ADD: "_op_add",
    OP_SUB: "_op_sub",
    OP_MUL: "_op_mul",
    OP_DIV: "_op_div",
    OP_MOD: "_op_mod",
    OP_NEG: "_op_neg",
    OP_NOT: "_op_not",
    OP_EQ: "_op_eq",
    OP_NEQ: "_op_neq",
    OP_LT: "_op_lt",
    OP_LE: "_op_le",
    OP_GT: "_op_gt",
    OP_GE: "_op_ge",
    OP_JUMP: "_op_jump",
    OP_JUMP_IF_FALSE: "_op_jump_if_false",
    OP_JUMP_IF_TRUE: "_op_jump_if_true",
    OP_CALL: "_op_call",
    OP_CLOSURE: "_op_closure",
    OP_CLOSE_UPVALUE: "_op_close_upvalue",
    OP_RETURN: "_op_return",
    OP_BUILD_LIST: "_op_build_list",
    OP_THROW: "_op_throw",
}


class VM:
    """Execute compiled Cinder protos."""

    def __init__(self) -> None:
        self.stack: list[Any] = []
        self.frames: list[Frame] = []
        self.globals: dict[str, Any] = _make_globals()
        self.open_upvalues: dict[int, Upvalue] = {}

    # -- public entry point ------------------------------------------------

    def run(self, proto: Proto) -> None:
        """Run a compiled top-level proto until the script returns."""
        script = Closure(proto, [])
        self.stack = [script]
        self.frames = [Frame(script, 0, 0)]
        self.open_upvalues = {}
        while self.frames:
            self._step()

    def _step(self) -> None:
        frame = self.frames[-1]
        proto = frame.closure.proto
        ip = frame.ip
        op, arg = proto.code[ip]
        frame.ip = ip + 1
        method = getattr(self, _DISPATCH[op])
        method(frame, ip, arg)

    # -- stack and upvalue helpers ----------------------------------------

    def _pop(self) -> Any:
        return self.stack.pop()

    def _pop_pair(self) -> tuple[Any, Any]:
        right = self.stack.pop()
        left = self.stack.pop()
        return left, right

    def _require_number(self, value: Any, message: str) -> float:
        if not isinstance(value, float):
            raise CinderRuntimeError(message)
        return value

    def _capture_upvalue(self, index: int) -> Upvalue:
        existing = self.open_upvalues.get(index)
        if existing is not None:
            return existing
        upvalue = Upvalue(index)
        self.open_upvalues[index] = upvalue
        return upvalue

    def _close_upvalues_from(self, from_index: int) -> None:
        for index in [slot for slot in self.open_upvalues if slot >= from_index]:
            upvalue = self.open_upvalues.pop(index)
            upvalue.value = self.stack[index] if index < len(self.stack) else None
            upvalue.closed = True

    def _read_upvalue(self, upvalue: Upvalue) -> Any:
        if upvalue.closed:
            return upvalue.value
        return self.stack[upvalue.index]

    def _write_upvalue(self, upvalue: Upvalue, value: Any) -> None:
        if upvalue.closed:
            upvalue.value = value
        else:
            self.stack[upvalue.index] = value

    # -- simple loads and stores ------------------------------------------

    def _op_const(self, frame: Frame, ip: int, arg: int) -> None:
        self.stack.append(frame.closure.proto.constants[arg])

    def _op_nil(self, frame: Frame, ip: int, arg: Any) -> None:
        self.stack.append(None)

    def _op_true(self, frame: Frame, ip: int, arg: Any) -> None:
        self.stack.append(True)

    def _op_false(self, frame: Frame, ip: int, arg: Any) -> None:
        self.stack.append(False)

    def _op_pop(self, frame: Frame, ip: int, arg: Any) -> None:
        self.stack.pop()

    def _op_get_local(self, frame: Frame, ip: int, arg: int) -> None:
        self.stack.append(self.stack[frame.base + arg])

    def _op_set_local(self, frame: Frame, ip: int, arg: int) -> None:
        self.stack[frame.base + arg] = self.stack.pop()

    def _op_get_upvalue(self, frame: Frame, ip: int, arg: int) -> None:
        self.stack.append(self._read_upvalue(frame.closure.upvalues[arg]))

    def _op_set_upvalue(self, frame: Frame, ip: int, arg: int) -> None:
        self._write_upvalue(frame.closure.upvalues[arg], self.stack.pop())

    def _global_name(self, frame: Frame, arg: int) -> str:
        name = frame.closure.proto.constants[arg]
        return str(name)

    def _op_get_global(self, frame: Frame, ip: int, arg: int) -> None:
        name = self._global_name(frame, arg)
        if name not in self.globals:
            raise CinderRuntimeError(f"undefined variable '{name}'")
        self.stack.append(self.globals[name])

    def _op_define_global(self, frame: Frame, ip: int, arg: int) -> None:
        self.globals[self._global_name(frame, arg)] = self.stack.pop()

    def _op_set_global(self, frame: Frame, ip: int, arg: int) -> None:
        name = self._global_name(frame, arg)
        if name not in self.globals:
            raise CinderRuntimeError(f"undefined variable '{name}'")
        self.globals[name] = self.stack.pop()

    # -- arithmetic and comparisons ---------------------------------------

    def _numeric(self) -> tuple[float, float]:
        left, right = self._pop_pair()
        message = "operands must be numbers"
        return self._require_number(left, message), self._require_number(right, message)

    def _op_add(self, frame: Frame, ip: int, arg: Any) -> None:
        left, right = self._pop_pair()
        if isinstance(left, float) and isinstance(right, float):
            self.stack.append(left + right)
            return
        if isinstance(left, str) and isinstance(right, str):
            self.stack.append(left + right)
            return
        raise CinderRuntimeError("operands must be two numbers or two strings")

    def _op_sub(self, frame: Frame, ip: int, arg: Any) -> None:
        left, right = self._numeric()
        self.stack.append(left - right)

    def _op_mul(self, frame: Frame, ip: int, arg: Any) -> None:
        left, right = self._numeric()
        self.stack.append(left * right)

    def _op_div(self, frame: Frame, ip: int, arg: Any) -> None:
        left, right = self._numeric()
        if right == 0.0:
            raise CinderRuntimeError("division by zero")
        self.stack.append(left / right)

    def _op_mod(self, frame: Frame, ip: int, arg: Any) -> None:
        left, right = self._numeric()
        if right == 0.0:
            raise CinderRuntimeError("division by zero")
        self.stack.append(left % right)

    def _op_neg(self, frame: Frame, ip: int, arg: Any) -> None:
        value = self._pop()
        self.stack.append(-self._require_number(value, "operand must be a number"))

    def _op_not(self, frame: Frame, ip: int, arg: Any) -> None:
        self.stack.append(not is_truthy(self._pop()))

    def _op_eq(self, frame: Frame, ip: int, arg: Any) -> None:
        left, right = self._pop_pair()
        self.stack.append(values_equal(left, right))

    def _op_neq(self, frame: Frame, ip: int, arg: Any) -> None:
        left, right = self._pop_pair()
        self.stack.append(not values_equal(left, right))

    def _ordered(self) -> tuple[Any, Any]:
        left, right = self._pop_pair()
        if isinstance(left, float) and isinstance(right, float):
            return left, right
        if isinstance(left, str) and isinstance(right, str):
            return left, right
        raise CinderRuntimeError("operands must be two numbers or two strings")

    def _op_lt(self, frame: Frame, ip: int, arg: Any) -> None:
        left, right = self._ordered()
        self.stack.append(left < right)

    def _op_le(self, frame: Frame, ip: int, arg: Any) -> None:
        left, right = self._ordered()
        self.stack.append(left <= right)

    def _op_gt(self, frame: Frame, ip: int, arg: Any) -> None:
        left, right = self._ordered()
        self.stack.append(left > right)

    def _op_ge(self, frame: Frame, ip: int, arg: Any) -> None:
        left, right = self._ordered()
        self.stack.append(left >= right)

    # -- control flow ------------------------------------------------------

    def _op_jump(self, frame: Frame, ip: int, arg: int) -> None:
        frame.ip = arg

    def _op_jump_if_false(self, frame: Frame, ip: int, arg: int) -> None:
        if not is_truthy(self.stack[-1]):
            frame.ip = arg

    def _op_jump_if_true(self, frame: Frame, ip: int, arg: int) -> None:
        if is_truthy(self.stack[-1]):
            frame.ip = arg

    # -- functions ---------------------------------------------------------

    def _op_call(self, frame: Frame, ip: int, arg: int) -> None:
        argc = arg or 0
        args = self.stack[-argc:] if argc else []
        callee_index = len(self.stack) - argc - 1
        callee = self.stack[callee_index]
        if isinstance(callee, Native):
            if callee.arity >= 0 and len(args) != callee.arity:
                raise CinderRuntimeError(arity_error(callee.arity, len(args)))
            result = callee.func(self, args)
            del self.stack[callee_index:]
            self.stack.append(result)
            return
        if isinstance(callee, Closure):
            if len(args) != callee.proto.arity:
                raise CinderRuntimeError(arity_error(callee.proto.arity, len(args)))
            self.frames.append(Frame(callee, 0, callee_index))
            return
        raise CinderRuntimeError("can only call functions")

    def _op_closure(self, frame: Frame, ip: int, arg: int) -> None:
        proto = frame.closure.proto.constants[arg]
        upvalues: list[Upvalue] = []
        for is_local, index in proto.upvalues:
            if is_local:
                upvalues.append(self._capture_upvalue(frame.base + index))
            else:
                upvalues.append(frame.closure.upvalues[index])
        self.stack.append(Closure(proto, upvalues))

    def _op_close_upvalue(self, frame: Frame, ip: int, arg: Any) -> None:
        self._close_upvalues_from(len(self.stack) - 1)
        self.stack.pop()

    def _op_return(self, frame: Frame, ip: int, arg: Any) -> None:
        result = self.stack.pop()
        self._close_upvalues_from(frame.base)
        self.frames.pop()
        del self.stack[frame.base:]
        self.stack.append(result)

    def _op_build_list(self, frame: Frame, ip: int, arg: int) -> None:
        count = arg or 0
        items = self.stack[-count:] if count else []
        if count:
            del self.stack[-count:]
        self.stack.append(items)

    # -- exceptions --------------------------------------------------------

    def _op_throw(self, frame: Frame, ip: int, arg: Any) -> None:
        value = self.stack.pop()
        self._raise(value, ip)

    def _find_handler(self, proto: Proto, site_ip: int) -> Handler | None:
        best: Handler | None = None
        for handler in proto.handlers:
            if handler.start <= site_ip < handler.end:
                if best is None or handler.start > best.start:
                    best = handler
        return best

    def _raise(self, value: Any, site_ip: int) -> None:
        frame = self.frames[-1]
        while True:
            handler = self._find_handler(frame.closure.proto, site_ip)
            if handler is not None:
                height = frame.base + handler.stack_height
                # Only the captures living above the handler height die here;
                # the ones still in scope above the try stay open.
                self._close_upvalues_from(height)
                # Rewind past the dead locals, then resume in the handler.
                del self.stack[height:]
                self.stack.append(value)
                frame.ip = handler.target
                return
            # The frame is gone: close every capture it still owns, then drop
            # its stack window and keep unwinding.
            self._close_upvalues_from(frame.base)
            self.frames.pop()
            del self.stack[frame.base:]
            if not self.frames:
                raise CinderUncaught(value)
            frame = self.frames[-1]
            site_ip = frame.ip - 1


def run_proto(proto: Proto) -> None:
    """Run a compiled proto in a fresh VM."""
    VM().run(proto)
