"""Static code-quality checks for the Cinder source tree (dimension C, 15 pts)."""

from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Any

CONTROL_NODES = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With, ast.AsyncWith)
DEBUG_CALLS = {"breakpoint", "pdb", "eval", "exec", "compile", "__import__", "input"}
FORBIDDEN_COMMENT = re.compile(r"#.*\b(TODO|FIXME|XXX|HACK)\b")
UPPER_NAME = re.compile(r"^[A-Z_][A-Z0-9_]*$")
API_REQUIRED = ("compile_program", "compile_source", "run_source", "run_proto", "main")
MAX_FUNCTION_LINES = 80
MAX_MODULE_LINES = 800
MAX_CONTROL_DEPTH = 4


def _function_depth(node: ast.AST, depth: int = 0, nested: bool = False) -> int:
    """Maximum control-flow nesting inside one function (``elif`` chains count once)."""
    best = depth
    children: list[ast.AST] = []
    if isinstance(node, ast.If):
        children.extend(node.body)
        if len(node.orelse) == 1 and isinstance(node.orelse[0], ast.If):
            best = max(best, _function_depth(node.orelse[0], depth, nested=True))
        else:
            children.extend(node.orelse)
        # body is one level deeper than the condition itself
        best = max(best, depth + 1)
        for child in node.body:
            best = max(best, _function_depth(child, depth + 1, nested))
        if not (len(node.orelse) == 1 and isinstance(node.orelse[0], ast.If)):
            for child in node.orelse:
                best = max(best, _function_depth(child, depth + 1, nested))
        return best
    if isinstance(node, (ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With, ast.AsyncWith)):
        best = max(best, depth + 1)
        body = getattr(node, "body", [])
        for child in body:
            best = max(best, _function_depth(child, depth + 1, nested))
        for attr in ("orelse", "finalbody"):
            for child in getattr(node, attr, []) or []:
                best = max(best, _function_depth(child, depth + 1, nested))
        for handler in getattr(node, "handlers", []) or []:
            for child in handler.body:
                best = max(best, _function_depth(child, depth + 1, nested))
        return best
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
        return best
    for child in ast.iter_child_nodes(node):
        best = max(best, _function_depth(child, depth, nested))
    return best


def _max_control_depth(func: ast.FunctionDef | ast.AsyncFunctionDef) -> int:
    best = 0
    for child in func.body:
        best = max(best, _function_depth(child, 0))
    # subtract the base level: top-level statements sit at depth 0
    return best


def _is_swallow_handler(handler: ast.ExceptHandler) -> bool:
    if handler.type is None:
        return True
    name = ""
    if isinstance(handler.type, ast.Name):
        name = handler.type.id
    elif isinstance(handler.type, ast.Attribute):
        name = handler.type.attr
    if name not in {"Exception", "BaseException"}:
        return False
    if len(handler.body) == 1:
        stmt = handler.body[0]
        if isinstance(stmt, ast.Pass):
            return True
        if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant):
            if stmt.value.value is Ellipsis or isinstance(stmt.value.value, str):
                return True
    return False


def _check_api_docs(trees: dict[str, ast.Module]) -> list[str]:
    problems: list[str] = []
    found: dict[str, tuple[str, ast.FunctionDef | ast.AsyncFunctionDef]] = {}
    for rel, tree in trees.items():
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and node.name == "VM":
                for item in node.body:
                    if isinstance(item, ast.FunctionDef) and item.name == "run":
                        found["VM.run"] = (rel, item)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if node.name in API_REQUIRED:
                    found.setdefault(node.name, (rel, node))
    required = list(API_REQUIRED) + ["VM.run"]
    for name in required:
        if name not in found:
            problems.append(f"missing required function {name}")
            continue
        rel, node = found[name]
        args = [arg for arg in node.args.args + node.args.kwonlyargs if arg.arg not in {"self", "cls"}]
        if not ast.get_docstring(node):
            problems.append(f"{rel}: {name} has no docstring")
        for arg in args:
            if arg.annotation is None:
                problems.append(f"{rel}: {name} parameter '{arg.arg}' is not annotated")
        if node.returns is None:
            problems.append(f"{rel}: {name} has no return annotation")
    return problems


def run_quality_checks(workspace: Path) -> dict[str, Any]:
    """Run all code-quality checks and return weighted results."""
    cinder = workspace / "cinder"
    paths = sorted(cinder.rglob("*.py"))
    texts: dict[str, str] = {}
    trees: dict[str, ast.Module] = {}
    parse_problems: list[str] = []
    for path in paths:
        rel = path.relative_to(workspace).as_posix()
        text = path.read_text(encoding="utf-8")
        texts[rel] = text
        try:
            trees[rel] = ast.parse(text)
        except SyntaxError as error:
            parse_problems.append(f"{rel}: {error}")

    checks: list[dict[str, Any]] = []

    # C1: function length <= 80 lines
    long_funcs: list[str] = []
    for rel, tree in trees.items():
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                length = (node.end_lineno or node.lineno) - node.lineno + 1
                if length > MAX_FUNCTION_LINES:
                    long_funcs.append(f"{rel}:{node.lineno} {node.name} = {length} lines")
    checks.append({"id": "C1", "name": "函数长度 ≤80 行", "weight": 3, "passed": not long_funcs and not parse_problems, "problems": long_funcs + parse_problems})

    # C2: module length <= 800 lines
    long_mods = [f"{rel}: {len(text.splitlines())} lines" for rel, text in texts.items() if len(text.splitlines()) > MAX_MODULE_LINES]
    checks.append({"id": "C2", "name": "模块长度 ≤800 行", "weight": 1, "passed": not long_mods and not parse_problems, "problems": long_mods + parse_problems})

    # C3: control-flow nesting <= 4
    deep: list[str] = []
    for rel, tree in trees.items():
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                depth = _max_control_depth(node)
                if depth > MAX_CONTROL_DEPTH:
                    deep.append(f"{rel}:{node.lineno} {node.name} = depth {depth}")
    checks.append({"id": "C3", "name": "控制流嵌套 ≤4 层", "weight": 2, "passed": not deep and not parse_problems, "problems": deep + parse_problems})

    # C4: no debug leftovers
    debug: list[str] = []
    for rel, tree in trees.items():
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                name = ""
                if isinstance(node.func, ast.Name):
                    name = node.func.id
                elif isinstance(node.func, ast.Attribute):
                    name = node.func.attr
                if name in DEBUG_CALLS:
                    debug.append(f"{rel}:{node.lineno}: call {name}()")
                elif name == "print" and rel not in {"cinder/vm.py", "cinder/cli.py"}:
                    debug.append(f"{rel}:{node.lineno}: print() outside vm.py/cli.py")
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in {"breakpoint", "pdb"}:
                debug.append(f"{rel}:{node.lineno}: debug function {node.name}")
    for rel, text in texts.items():
        for number, line in enumerate(text.splitlines(), 1):
            if FORBIDDEN_COMMENT.search(line):
                debug.append(f"{rel}:{number}: TODO/FIXME/XXX/HACK comment")
    checks.append({"id": "C4", "name": "无调试残留", "weight": 3, "passed": not debug and not parse_problems, "problems": debug + parse_problems})

    # C5: exception hygiene
    bad_except: list[str] = []
    for rel, tree in trees.items():
        for node in ast.walk(tree):
            if isinstance(node, ast.Try):
                for handler in node.handlers:
                    if _is_swallow_handler(handler):
                        bad_except.append(f"{rel}:{handler.lineno}: bare or swallowing except handler")
    checks.append({"id": "C5", "name": "异常卫生", "weight": 2, "passed": not bad_except and not parse_problems, "problems": bad_except + parse_problems})

    # C6: public API docs and annotations
    api_problems = _check_api_docs(trees) + parse_problems
    checks.append({"id": "C6", "name": "公开 API 文档与类型", "weight": 3, "passed": not api_problems, "problems": api_problems})

    # C7: no global mutable state
    global_problems: list[str] = []
    for rel, tree in trees.items():
        for node in ast.walk(tree):
            if isinstance(node, ast.Global):
                global_problems.append(f"{rel}:{node.lineno}: global statement")
        for node in tree.body:
            targets: list[ast.AST] = []
            value = None
            if isinstance(node, ast.Assign):
                targets = list(node.targets)
                value = node.value
            elif isinstance(node, ast.AnnAssign) and node.value is not None:
                targets = [node.target]
                value = node.value
            if value is None or not isinstance(value, (ast.List, ast.Dict, ast.Set, ast.ListComp, ast.SetComp, ast.DictComp)):
                continue
            for target in targets:
                if not isinstance(target, ast.Name):
                    continue
                if target.id == "__all__" or UPPER_NAME.match(target.id):
                    continue
                global_problems.append(f"{rel}:{node.lineno}: mutable module global '{target.id}'")
    checks.append({"id": "C7", "name": "无全局可变状态", "weight": 1, "passed": not global_problems and not parse_problems, "problems": global_problems})

    score = sum(item["weight"] for item in checks if item["passed"])
    return {"score": float(score), "max": 15.0, "checks": checks, "parsed": sorted(texts)}
