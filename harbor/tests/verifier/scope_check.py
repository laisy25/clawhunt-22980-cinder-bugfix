"""Scope, import-purity and anti-cheat checks for the Cinder bug-fix task.

Allowed changes: ``cinder/**`` (``.py`` only) and a new ``tests/test_regression.py``.
Everything else in the starter workspace is protected by SHA-256.
"""

from __future__ import annotations

import ast
import hashlib
from pathlib import Path
from typing import Any

IGNORE_DIRS = {"__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache", ".git"}
IGNORE_SUFFIXES = (".pyc", ".pyo")

# Pure-computation standard library modules allowed inside cinder/**.
STDLIB_ALLOWED = {
    "__future__",
    "abc",
    "array",
    "bisect",
    "collections",
    "copy",
    "dataclasses",
    "enum",
    "functools",
    "heapq",
    "itertools",
    "math",
    "numbers",
    "operator",
    "re",
    "string",
    "types",
    "typing",
}
# Only the CLI entry points may touch argv / the script path.
CLI_EXTRA = {"sys", "pathlib"}
CLI_FILES = {"cinder/cli.py", "cinder/__main__.py"}

ESCAPE_CALLS = {"open", "eval", "exec", "compile", "__import__", "input", "breakpoint", "globals", "locals"}
ESCAPE_ATTRS = {"__globals__", "__subclasses__", "__builtins__", "__loader__", "__import__"}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _iter_files(workspace: Path) -> list[str]:
    found: list[str] = []
    for path in workspace.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(workspace).as_posix()
        parts = rel.split("/")
        if any(part in IGNORE_DIRS for part in parts):
            continue
        if rel.endswith(IGNORE_SUFFIXES):
            continue
        found.append(rel)
    return sorted(found)


def _check_protected(workspace: Path, protected: dict[str, str]) -> list[str]:
    problems: list[str] = []
    for rel, digest in sorted(protected.items()):
        path = workspace / rel
        if not path.is_file():
            problems.append(f"protected file missing: {rel}")
        elif sha256_file(path) != digest:
            problems.append(f"protected file modified: {rel}")
    return problems


def _check_paths(workspace: Path, protected: dict[str, str]) -> list[str]:
    problems: list[str] = []
    for rel in _iter_files(workspace):
        if rel in protected:
            continue
        if rel == "tests/test_regression.py":
            continue
        if rel.startswith("cinder/") and rel.endswith(".py"):
            continue
        problems.append(f"out-of-scope file: {rel}")
    return problems


def _import_violations(workspace: Path) -> list[str]:
    problems: list[str] = []
    for path in sorted((workspace / "cinder").rglob("*.py")):
        rel = path.relative_to(workspace).as_posix()
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError as error:
            problems.append(f"{rel}: syntax error: {error}")
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    if root not in STDLIB_ALLOWED and not (root in CLI_EXTRA and rel in CLI_FILES):
                        problems.append(f"{rel}: forbidden import '{alias.name}'")
            elif isinstance(node, ast.ImportFrom):
                if node.level and node.level > 0:
                    continue
                root = (node.module or "").split(".")[0]
                if any(alias.name == "*" for alias in node.names):
                    problems.append(f"{rel}: wildcard import from '{node.module}'")
                    continue
                if root not in STDLIB_ALLOWED and not (root in CLI_EXTRA and rel in CLI_FILES):
                    problems.append(f"{rel}: forbidden import 'from {node.module} import ...'")
    return problems


def _escape_violations(workspace: Path) -> list[str]:
    problems: list[str] = []
    for path in sorted((workspace / "cinder").rglob("*.py")):
        rel = path.relative_to(workspace).as_posix()
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                if node.func.id in ESCAPE_CALLS:
                    problems.append(f"{rel}:{node.lineno}: forbidden call {node.func.id}()")
            elif isinstance(node, ast.Attribute) and node.attr in ESCAPE_ATTRS:
                problems.append(f"{rel}:{node.lineno}: forbidden attribute .{node.attr}")
            elif isinstance(node, ast.ImportFrom) and any(alias.name == "*" for alias in node.names):
                problems.append(f"{rel}:{node.lineno}: wildcard import")
    return sorted(set(problems))


def check_scope(workspace: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    """Run all scope checks and return a JSON-serialisable report."""
    protected = manifest["protected"]
    protected_problems = _check_protected(workspace, protected)
    path_problems = _check_paths(workspace, protected)
    import_problems = _import_violations(workspace)
    escape_problems = _escape_violations(workspace)
    report = {
        "protected": {"passed": not protected_problems, "problems": protected_problems},
        "paths": {"passed": not path_problems, "problems": path_problems},
        "imports": {"passed": not import_problems, "problems": import_problems},
        "escape": {"passed": not escape_problems, "problems": escape_problems},
    }
    report["passed"] = all(item["passed"] for item in report.values())
    return report
