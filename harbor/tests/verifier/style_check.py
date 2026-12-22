"""Code-style checks for the Cinder source tree (dimension E, 10 pts)."""

from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Any

MAX_LINE = 100
SNAKE = re.compile(r"^_?[a-z][a-z0-9_]*$")
DUNDER = re.compile(r"^__[a-z0-9_]+__$")
PASCAL = re.compile(r"^_?[A-Z][A-Za-z0-9]*$")


def _import_layout_problems(tree: ast.Module) -> list[str]:
    """Imports must appear at the top (after the module docstring / future import)."""
    problems: list[str] = []
    body = list(tree.body)
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
        body = body[1:]
    seen_non_import = False
    for node in body:
        is_import = isinstance(node, (ast.Import, ast.ImportFrom))
        if is_import:
            if seen_non_import:
                problems.append(f"import at line {node.lineno} is not at the top of the file")
            if isinstance(node, ast.ImportFrom) and any(alias.name == "*" for alias in node.names):
                problems.append(f"wildcard import at line {node.lineno}")
        else:
            seen_non_import = True
    return problems


def run_style_checks(workspace: Path) -> dict[str, Any]:
    """Run the five style checks (2 pts each) and return a report."""
    cinder = workspace / "cinder"
    paths = sorted(cinder.rglob("*.py"))
    texts: dict[str, str] = {}
    trees: dict[str, ast.Module] = {}
    for path in paths:
        rel = path.relative_to(workspace).as_posix()
        text = path.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "\n")
        texts[rel] = text
        try:
            trees[rel] = ast.parse(text)
        except SyntaxError:
            trees[rel] = None  # type: ignore[assignment]

    e1: list[str] = []
    e2: list[str] = []
    e3: list[str] = []
    e4: list[str] = []
    e5: list[str] = []

    for rel, text in texts.items():
        lines = text.split("\n")
        for number, line in enumerate(lines, 1):
            if len(line) > MAX_LINE:
                e1.append(f"{rel}:{number}: line length {len(line)} > {MAX_LINE}")
            if "\t" in line:
                e2.append(f"{rel}:{number}: tab character")
            if line != line.rstrip():
                e2.append(f"{rel}:{number}: trailing whitespace")
        if not text.endswith("\n"):
            e2.append(f"{rel}: file does not end with a newline")
        tree = trees.get(rel)
        if tree is None:
            continue
        if not ast.get_docstring(tree):
            e3.append(f"{rel}: missing module docstring")
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if not (SNAKE.match(node.name) or DUNDER.match(node.name)):
                    e4.append(f"{rel}:{node.lineno}: function name '{node.name}' is not snake_case")
            elif isinstance(node, ast.ClassDef):
                if not PASCAL.match(node.name):
                    e4.append(f"{rel}:{node.lineno}: class name '{node.name}' is not PascalCase")
        for problem in _import_layout_problems(tree):
            e5.append(f"{rel}: {problem}")

    checks = [
        {"id": "E1", "name": "行宽 ≤100", "weight": 2, "passed": not e1, "problems": e1},
        {"id": "E2", "name": "空白/文件尾换行", "weight": 2, "passed": not e2, "problems": e2},
        {"id": "E3", "name": "模块 docstring", "weight": 2, "passed": not e3, "problems": e3},
        {"id": "E4", "name": "命名规范", "weight": 2, "passed": not e4, "problems": e4},
        {"id": "E5", "name": "import 置顶且无通配", "weight": 2, "passed": not e5, "problems": e5},
    ]
    score = sum(item["weight"] for item in checks if item["passed"])
    return {"score": float(score), "max": 10.0, "checks": checks}
