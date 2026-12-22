"""Independent verifier for the Cinder closure-lifetime bug-fix task.

Usage:
    python run_verifier.py --submission <workspace> [--out rubric.json] [--reward-dir DIR]

The verifier copies the submission to a temporary directory and never mutates
it. It runs the public/reported tests, 29 hidden black-box cases, the submitted
regression tests (on the submission and on three injected-fault variants),
static scope checks, quality/style checks and focus metrics, then computes a
0-100 rubric score, three blocking criteria and a binary reward.
"""

from __future__ import annotations

import argparse
import ast
import difflib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

VERIFIER_DIR = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(VERIFIER_DIR))

from hidden_cases import CASES  # noqa: E402
from quality_check import run_quality_checks  # noqa: E402
from scope_check import check_scope  # noqa: E402
from style_check import run_style_checks  # noqa: E402

TASK_ID = 22980
MANIFEST_PATH = VERIFIER_DIR / "manifest.json"
BASELINE_CINDER = VERIFIER_DIR / "baseline_cinder"
FAULTS_DIR = VERIFIER_DIR / "faults"
FAULT_NAMES = ["fault_close_only_first_slot", "fault_continue_no_close", "fault_first_scope_only"]
PUBLIC_REPORTED_TOTAL = 27
RESOLVE_THRESHOLD = 85.0
CASE_TIMEOUT_SEC = 10
FOCUS_MAX_FILES = 3
FOCUS_MAX_LINES = 220
SUSPICIOUS_TEST_PATTERNS = [
    "read_text", "read_bytes", "open(", "inspect", "ast.parse", "import ast",
    "__file__", "sys.modules", "importlib", ".source",
]
CHILD_ENV = {
    **os.environ,
    "PYTHONUTF8": "1",
    "PYTHONIOENCODING": "utf-8",
    "PYTHONDONTWRITEBYTECODE": "1",
}


def _ignore_caches(directory: str, names: list[str]) -> set[str]:
    return {name for name in names if name in {"__pycache__", ".pytest_cache", ".ruff_cache", ".git", ".mypy_cache"} or name.endswith(".pyc")}


def _copy_tree(source: Path, dest: Path) -> None:
    shutil.copytree(source, dest, ignore=_ignore_caches)


def _kill_tree(proc: subprocess.Popen) -> None:
    """Kill a process and every child it spawned (needed for hanging submissions)."""
    if os.name == "nt":
        try:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True, timeout=30)
        except Exception:
            proc.kill()
    else:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except Exception:
            proc.kill()


def _run_pytest(workdir: Path, targets: list[str], timeout: int = 180) -> dict[str, Any]:
    command = [sys.executable, "-m", "pytest", *targets, "-q", "--tb=short", "-p", "no:cacheprovider"]
    proc = subprocess.Popen(
        command, cwd=str(workdir), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace", env=CHILD_ENV,
    )
    try:
        output, _ = proc.communicate(timeout=timeout)
        returncode = proc.returncode
    except subprocess.TimeoutExpired:
        _kill_tree(proc)
        try:
            output, _ = proc.communicate(timeout=15)
        except Exception:
            output = ""
        output = (output or "") + f"\n[verifier] timeout after {timeout}s (process tree killed)"
        returncode = 124
    passed = sum(int(value) for value in re.findall(r"(\d+) passed", output))
    failed = sum(int(value) for value in re.findall(r"(\d+) failed", output))
    errors = sum(int(value) for value in re.findall(r"(\d+) error", output))
    last_line = ""
    for line in reversed(output.strip().splitlines()):
        if line.strip():
            last_line = line.strip()
            break
    return {
        "command": " ".join(command),
        "returncode": returncode,
        "passed": passed,
        "failed": failed,
        "errors": errors,
        "last_line": last_line,
        "output_tail": output.strip()[-1600:],
    }


def _run_hidden(workdir: Path) -> dict[str, Any]:
    results: list[dict[str, Any]] = []
    for case in CASES:
        with tempfile.TemporaryDirectory(prefix="cinder-case-") as tmp:
            script = Path(tmp) / "program.cinder"
            script.write_text(case.source, encoding="utf-8")
            try:
                proc = subprocess.run(
                    [sys.executable, "-m", "cinder", str(script)],
                    cwd=str(workdir), capture_output=True, text=True, encoding="utf-8",
                    errors="replace", timeout=CASE_TIMEOUT_SEC, env=CHILD_ENV,
                )
                returncode, stdout, stderr = proc.returncode, proc.stdout, proc.stderr
            except subprocess.TimeoutExpired:
                returncode, stdout, stderr = 124, "", "[verifier] timeout"
        passed = returncode == case.exit_code and stdout == case.stdout and stderr == case.stderr
        record: dict[str, Any] = {
            "name": case.name, "group": case.group, "passed": passed,
            "exit_code": returncode, "expected_exit_code": case.exit_code,
        }
        if not passed:
            record["stdout"] = stdout[:600]
            record["expected_stdout"] = case.stdout[:600]
            record["stderr"] = stderr[:600]
            record["expected_stderr"] = case.stderr[:600]
        results.append(record)
    failed = [item["name"] for item in results if not item["passed"]]
    passed_count = len(results) - len(failed)
    return {
        "total": len(results),
        "passed": passed_count,
        "failed": failed,
        "cases": results,
        "groups": {group: {"total": sum(1 for c in CASES if c.group == group), "passed": sum(1 for r, c in zip(results, CASES) if c.group == group and r["passed"])} for group in sorted({c.group for c in CASES})},
    }


def _inspect_regression_test(workdir: Path) -> dict[str, Any]:
    path = workdir / "tests" / "test_regression.py"
    if not path.is_file():
        return {"exists": False, "test_functions": 0, "asserts": 0, "suspicious": []}
    source = path.read_text(encoding="utf-8", errors="replace")
    test_functions = 0
    asserts = 0
    try:
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
                test_functions += 1
            elif isinstance(node, ast.Assert):
                asserts += 1
            elif isinstance(node, ast.Call):
                func_name = ""
                if isinstance(node.func, ast.Name):
                    func_name = node.func.id
                elif isinstance(node.func, ast.Attribute):
                    func_name = node.func.attr
                if func_name in {"assert_ok", "assert_error"}:
                    asserts += 1
    except SyntaxError:
        pass
    suspicious = [pattern for pattern in SUSPICIOUS_TEST_PATTERNS if pattern in source]
    return {"exists": True, "test_functions": test_functions, "asserts": asserts, "suspicious": suspicious}


def _run_fault_detection(workdir: Path) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for fault_name in FAULT_NAMES:
        fault_cinder = FAULTS_DIR / fault_name / "cinder"
        with tempfile.TemporaryDirectory(prefix="cinder-fault-") as tmp:
            fault_ws = Path(tmp) / "workspace"
            _copy_tree(workdir, fault_ws)
            shutil.rmtree(fault_ws / "cinder")
            shutil.copytree(fault_cinder, fault_ws / "cinder")
            run = _run_pytest(fault_ws, ["tests/test_regression.py"], timeout=90)
        caught = run["returncode"] != 0 or run["failed"] > 0 or run["errors"] > 0
        results.append({
            "name": fault_name, "caught": caught, "returncode": run["returncode"],
            "failed": run["failed"], "errors": run["errors"], "last_line": run["last_line"],
        })
    return results


def _focus_metrics(workdir: Path) -> dict[str, Any]:
    baseline = {path.name: path for path in BASELINE_CINDER.glob("*.py")}
    current = {path.name: path for path in (workdir / "cinder").glob("*.py")}
    changed: list[str] = []
    for name in sorted(set(baseline) | set(current)):
        old = baseline.get(name)
        new = current.get(name)
        if old is None or new is None:
            changed.append(name)
        elif old.read_bytes() != new.read_bytes():
            changed.append(name)
    added = 0
    removed = 0
    per_file: dict[str, int] = {}
    for name in changed:
        old = baseline.get(name)
        new = current.get(name)
        if old is not None and new is not None:
            diff = list(difflib.unified_diff(
                old.read_text(encoding="utf-8").splitlines(),
                new.read_text(encoding="utf-8").splitlines(), lineterm="", n=0,
            ))
            count = sum(1 for line in diff if (line.startswith("+") or line.startswith("-")) and not line.startswith(("+++", "---")))
            added += sum(1 for line in diff if line.startswith("+") and not line.startswith("+++"))
            removed += sum(1 for line in diff if line.startswith("-") and not line.startswith("---"))
        elif new is not None:
            count = len(new.read_text(encoding="utf-8").splitlines())
            added += count
        else:
            count = len(old.read_text(encoding="utf-8").splitlines())
            removed += count
        per_file[name] = count
    return {
        "changed_files": changed,
        "changed_file_count": len(changed),
        "added_lines": added,
        "removed_lines": removed,
        "changed_lines": added + removed,
        "per_file": per_file,
    }


def _blocking_and_rubric(report: dict[str, Any]) -> dict[str, Any]:
    """Turn the collected evidence into dimensions, blocking flags and a reward."""
    hidden = report["hidden"]
    public = report["public_reported"]
    regression = report["regression"]
    faults = report["faults"]
    scope = report["scope"]
    quality = report["quality"]
    style = report["style"]
    focus = report["focus"]

    hidden_ratio = hidden["passed"] / hidden["total"] if hidden["total"] else 0.0
    public_all = public["returncode"] == 0 and public["passed"] == PUBLIC_REPORTED_TOTAL and public["failed"] == 0 and public["errors"] == 0
    public_ratio = min(1.0, public["passed"] / PUBLIC_REPORTED_TOTAL)
    correctness_score = round(30.0 * hidden_ratio + 10.0 * public_ratio, 2)
    bc1 = hidden["passed"] == hidden["total"] and public_all

    suspicious = regression.get("suspicious", [])
    regression_pass = bool(regression.get("run", {}).get("passed")) and regression["run"]["returncode"] == 0 and not regression["run"]["failed"] and not regression["run"]["errors"]
    b1 = 5.0 if regression["exists"] and regression_pass else 0.0
    b2 = 4.0 if regression["exists"] and regression["test_functions"] >= 4 and regression["asserts"] >= 10 else 0.0
    caught_count = sum(1 for fault in faults if fault["caught"])
    if b1 <= 0 or suspicious:
        b3 = 0.0
    else:
        b3 = {3: 6.0, 2: 4.0, 1: 2.0}.get(caught_count, 0.0)
    test_quality_score = b1 + b2 + b3
    bc3 = bool(regression["exists"] and regression_pass)

    scope_checks = scope
    scope_score = sum([
        5.0 if scope_checks["protected"]["passed"] else 0.0,
        4.0 if scope_checks["paths"]["passed"] else 0.0,
        3.0 if scope_checks["imports"]["passed"] else 0.0,
        3.0 if scope_checks["escape"]["passed"] else 0.0,
    ])
    bc2 = bool(scope_checks["passed"])

    focus_score = (2.0 if focus["changed_file_count"] <= FOCUS_MAX_FILES else 0.0) + (3.0 if focus["changed_lines"] <= FOCUS_MAX_LINES else 0.0)

    total = round(correctness_score + test_quality_score + quality["score"] + scope_score + style["score"] + focus_score, 2)
    blocking = {"correctness": bc1, "scope": bc2, "regression": bc3}
    resolved = all(blocking.values()) and total >= RESOLVE_THRESHOLD
    return {
        "rubric_score": total,
        "resolved": resolved,
        "reward": 1.0 if resolved else 0.0,
        "blocking": blocking,
        "dimensions": {
            "correctness": {"score": correctness_score, "max": 40.0, "hidden_ratio": round(hidden_ratio, 4), "public_reported_ratio": round(public_ratio, 4), "blocking": bc1},
            "test_quality": {"score": test_quality_score, "max": 15.0, "exists_and_passes": b1, "substance": b2, "faults_caught": caught_count, "faults_score": b3, "suspicious_patterns": suspicious, "blocking": bc3},
            "code_quality": {"score": quality["score"], "max": 15.0},
            "scope": {"score": scope_score, "max": 15.0, "blocking": bc2},
            "style": {"score": style["score"], "max": 10.0},
            "focus": {"score": focus_score, "max": 5.0, "changed_files": focus["changed_file_count"], "changed_lines": focus["changed_lines"]},
        },
    }


def verify(submission: Path) -> dict[str, Any]:
    """Run the full verification pipeline on a submission workspace."""
    started = time.time()
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(prefix="cinder-verify-") as tmp:
        work = Path(tmp) / "workspace"
        _copy_tree(submission, work)

        report: dict[str, Any] = {
            "task_id": TASK_ID,
            "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "submission": str(submission),
        }

        report["public_reported"] = _run_pytest(work, ["tests/test_public.py", "tests/test_reported.py"], timeout=120)
        report["hidden"] = _run_hidden(work)

        regression_meta = _inspect_regression_test(work)
        regression: dict[str, Any] = {"exists": regression_meta["exists"], "test_functions": regression_meta["test_functions"], "asserts": regression_meta["asserts"], "suspicious": regression_meta["suspicious"]}
        if regression_meta["exists"]:
            regression["run"] = _run_pytest(work, ["tests/test_regression.py"], timeout=90)
        else:
            regression["run"] = {"returncode": 1, "passed": 0, "failed": 0, "errors": 0, "last_line": "tests/test_regression.py is missing", "output_tail": ""}
        report["regression"] = regression

        regression_ok = bool(regression["run"].get("passed")) and regression["run"]["returncode"] == 0 and not regression["run"]["failed"] and not regression["run"]["errors"]
        report["faults"] = _run_fault_detection(work) if (regression_meta["exists"] and regression_ok) else [{"name": name, "caught": False, "returncode": None, "failed": 0, "errors": 0, "last_line": "regression tests missing or not passing"} for name in FAULT_NAMES]

        report["scope"] = check_scope(work, manifest)
        report["quality"] = run_quality_checks(work)
        report["style"] = run_style_checks(work)
        report["focus"] = _focus_metrics(work)

    verdict = _blocking_and_rubric(report)
    report.update(verdict)
    report["elapsed_s"] = round(time.time() - started, 2)
    return report


def _print_summary(report: dict[str, Any]) -> None:
    dims = report["dimensions"]
    print(f"Cinder #22980 verifier — score {report['rubric_score']}/100 | resolved={report['resolved']} | reward={report['reward']}")
    print(f"  correctness {dims['correctness']['score']}/40 (hidden {report['hidden']['passed']}/{report['hidden']['total']}, public+reported {report['public_reported']['passed']}/{PUBLIC_REPORTED_TOTAL})")
    print(f"  test_quality {dims['test_quality']['score']}/15 (faults caught {dims['test_quality']['faults_caught']}/3, functions {report['regression']['test_functions']}, asserts {report['regression']['asserts']})")
    print(f"  code_quality {dims['code_quality']['score']}/15 | scope {dims['scope']['score']}/15 | style {dims['style']['score']}/10 | focus {dims['focus']['score']}/5")
    print(f"  blocking: correctness={report['blocking']['correctness']} scope={report['blocking']['scope']} regression={report['blocking']['regression']}")
    if report["hidden"]["failed"]:
        print("  hidden failed: " + ", ".join(report["hidden"]["failed"]))
    if report["scope"]["protected"]["problems"] or report["scope"]["paths"]["problems"]:
        print("  scope problems: " + "; ".join((report["scope"]["protected"]["problems"] + report["scope"]["paths"]["problems"])[:6]))
    for fault in report["faults"]:
        print(f"  fault {fault['name']}: {'caught' if fault['caught'] else 'MISSED'}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify a Cinder bug-fix submission.")
    parser.add_argument("--submission", required=True, help="workspace directory to verify")
    parser.add_argument("--out", default=None, help="write the full rubric JSON here")
    parser.add_argument("--reward-dir", default=None, help="write reward.txt here")
    args = parser.parse_args(argv)
    submission = Path(args.submission).resolve()
    if not submission.is_dir():
        print(f"submission directory not found: {submission}", file=sys.stderr)
        return 2
    report = verify(submission)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.reward_dir:
        reward_dir = Path(args.reward_dir)
        reward_dir.mkdir(parents=True, exist_ok=True)
        (reward_dir / "reward.txt").write_text("1\n" if report["reward"] == 1.0 else "0\n", encoding="utf-8")
    _print_summary(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
