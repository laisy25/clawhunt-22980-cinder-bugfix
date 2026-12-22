"""One-step local reproduction for the Cinder task package.

Runs, on this machine (no Docker required):
  * reference solution: public + reported + regression pytest, then the verifier
  * unmodified baseline: verifier (expected to fail BC-1/BC-3, reward 0)
  * three injected-fault variants: public+reported pass, regression tests catch them,
    hidden suite fails at least one case (calibration for test quality)

Usage:
    python scripts/run_local_check.py                    # run and print, temp dirs
    python scripts/run_local_check.py --write-evidence   # also refresh evidence/
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[1]
STARTER = ROOT / "harbor" / "environment" / "workspace"
SOLUTION = ROOT / "harbor" / "solution"
VERIFIER = ROOT / "harbor" / "tests" / "verifier" / "run_verifier.py"
EVIDENCE = ROOT / "evidence"
FAULT_NAMES = ["fault_close_only_first_slot", "fault_continue_no_close", "fault_first_scope_only"]
CHILD_ENV = {
    **os.environ,
    "PYTHONUTF8": "1",
    "PYTHONIOENCODING": "utf-8",
    "PYTHONDONTWRITEBYTECODE": "1",
}
IGNORE = shutil.ignore_patterns("__pycache__", ".pytest_cache", ".ruff_cache", "*.pyc")


def _run(command: list[str], cwd: Path, timeout: int = 300) -> tuple[int, str]:
    proc = subprocess.run(
        command, cwd=str(cwd), capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=timeout, env=CHILD_ENV,
    )
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def _copy_starter(dest: Path) -> None:
    shutil.copytree(STARTER, dest, ignore=IGNORE)


def _apply_solution(ws: Path) -> None:
    for name in ("compiler.py", "vm.py"):
        shutil.copy2(SOLUTION / "cinder" / name, ws / "cinder" / name)
    shutil.copy2(SOLUTION / "tests" / "test_regression.py", ws / "tests" / "test_regression.py")


def _apply_fault(ws: Path, fault_name: str) -> None:
    fault_cinder = ROOT / "harbor" / "tests" / "verifier" / "faults" / fault_name / "cinder"
    shutil.rmtree(ws / "cinder")
    shutil.copytree(fault_cinder, ws / "cinder")


def _pytest_counts(output: str) -> tuple[int, int, int]:
    passed = sum(int(v) for v in re.findall(r"(\d+) passed", output))
    failed = sum(int(v) for v in re.findall(r"(\d+) failed", output))
    errors = sum(int(v) for v in re.findall(r"(\d+) error", output))
    return passed, failed, errors


def _hidden_counts(ws: Path) -> tuple[int, int, list[str]]:
    sys.path.insert(0, str(ROOT / "harbor" / "tests" / "verifier"))
    from hidden_cases import CASES  # noqa: PLC0415

    failed: list[str] = []
    for case in CASES:
        with tempfile.TemporaryDirectory(prefix="cinder-hidden-") as tmp:
            script = Path(tmp) / "program.cinder"
            script.write_text(case.source, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-m", "cinder", str(script)],
                cwd=str(ws), capture_output=True, text=True, encoding="utf-8",
                errors="replace", timeout=30, env=CHILD_ENV,
            )
        ok = proc.returncode == case.exit_code and proc.stdout == case.stdout and proc.stderr == case.stderr
        if not ok:
            failed.append(case.name)
    return len(CASES) - len(failed), len(CASES), failed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Local reproduction for the Cinder task package")
    parser.add_argument("--write-evidence", action="store_true", help="refresh evidence/ with the runs")
    parser.add_argument("--workdir", default=None, help="keep work directories under this path")
    args = parser.parse_args(argv)

    started = time.time()
    if args.workdir:
        work = Path(args.workdir).resolve()
        if work.exists():
            shutil.rmtree(work)
        work.mkdir(parents=True)
    else:
        work = Path(tempfile.mkdtemp(prefix="cinder-local-"))

    baseline_ws = work / "baseline"
    reference_ws = work / "reference"
    _copy_starter(baseline_ws)
    _copy_starter(reference_ws)
    _apply_solution(reference_ws)

    log: list[str] = []
    log.append(f"Cinder #22980 local reproduction — {time.strftime('%Y-%m-%d %H:%M:%S')}")
    log.append(f"python: {sys.version.split()[0]} | workspace: {work}")
    log.append("")

    # 1) reference pytest
    ref_rc, ref_pytest_out = _run([sys.executable, "-m", "pytest", "tests/test_public.py", "tests/test_reported.py", "tests/test_regression.py", "-q"], reference_ws)
    log.append("=== reference: pytest public + reported + regression ===")
    log.append(ref_pytest_out.strip())
    log.append(f"exit={ref_rc}")
    log.append("")

    # 2) verifier on reference and baseline
    def verify(ws: Path, tag: str) -> tuple[dict, str]:
        out_json = work / f"verifier_{tag}.json"
        reward_dir = work / f"reward_{tag}"
        code, text = _run([sys.executable, str(VERIFIER), "--submission", str(ws), "--out", str(out_json), "--reward-dir", str(reward_dir)], ROOT)
        payload = json.loads(out_json.read_text(encoding="utf-8"))
        if args.write_evidence:
            EVIDENCE.mkdir(exist_ok=True)
            shutil.copy2(out_json, EVIDENCE / f"verifier_{tag}.json")
            (EVIDENCE / f"verifier_{tag}.txt").write_text(text.strip() + "\n", encoding="utf-8")
            reward_out = EVIDENCE / f"reward_{tag}"
            reward_out.mkdir(exist_ok=True)
            (reward_out / "reward.txt").write_text("1\n" if payload["reward"] == 1.0 else "0\n", encoding="utf-8")
        return payload, text

    reference, ref_text = verify(reference_ws, "reference")
    baseline, base_text = verify(baseline_ws, "baseline")

    log.append("=== verifier: reference ===")
    log.append(ref_text.strip())
    log.append("")
    log.append("=== verifier: baseline ===")
    log.append(base_text.strip())
    log.append("")

    # 3) injected faults
    fault_lines: list[str] = []
    fault_lines.append(f"{'fault':<28} {'public+reported':<18} {'regression':<26} {'hidden':<10} caught")
    table: list[dict[str, object]] = []
    for fault_name in FAULT_NAMES:
        fault_ws = work / "faults" / fault_name
        shutil.copytree(reference_ws, fault_ws, ignore=IGNORE)
        _apply_fault(fault_ws, fault_name)
        pr_rc, pr_out = _run([sys.executable, "-m", "pytest", "tests/test_public.py", "tests/test_reported.py", "-q"], fault_ws)
        pr_passed, pr_failed, _ = _pytest_counts(pr_out)
        rr_rc, rr_out = _run([sys.executable, "-m", "pytest", "tests/test_regression.py", "-q", "--tb=no"], fault_ws)
        rr_passed, rr_failed, rr_errors = _pytest_counts(rr_out)
        hidden_passed, hidden_total, hidden_failed = _hidden_counts(fault_ws)
        caught = rr_rc != 0 or rr_failed > 0 or rr_errors > 0
        fault_lines.append(
            f"{fault_name:<28} {f'{pr_passed} passed/{pr_failed} failed':<18} "
            f"{f'{rr_passed} passed/{rr_failed} failed':<26} {f'{hidden_passed}/{hidden_total}':<10} {'YES' if caught else 'NO'}"
        )
        table.append({
            "fault": fault_name, "public_reported_passed": pr_passed, "public_reported_failed": pr_failed,
            "regression_passed": rr_passed, "regression_failed": rr_failed, "regression_errors": rr_errors,
            "hidden_passed": hidden_passed, "hidden_total": hidden_total, "hidden_failed": hidden_failed,
            "caught": caught,
        })
    log.append("=== injected faults (calibration for test quality) ===")
    log.extend(fault_lines)
    log.append("")

    if args.write_evidence:
        EVIDENCE.mkdir(exist_ok=True)
        (EVIDENCE / "mutants.txt").write_text("\n".join(fault_lines) + "\n", encoding="utf-8")
        (EVIDENCE / "mutants.json").write_text(json.dumps(table, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        tests_txt = [
            "Cinder #22980 — evidence/tests.txt",
            f"generated: {time.strftime('%Y-%m-%d %H:%M:%S')} | Python {sys.version.split()[0]} | Windows x64",
            "note: no Docker on this machine; run_verifier.py is the same entry point harbor/tests/test.sh calls.",
            "",
            "## 1) reference solution: pytest public + reported + regression",
            ref_pytest_out.strip(),
            "",
            "## 2) verifier: reference (expect 100.00, resolved=true, reward=1)",
            ref_text.strip(),
            "",
            "## 3) verifier: unmodified baseline (expect 67.34, resolved=false, reward=0)",
            base_text.strip(),
            "",
            "## 4) injected faults: public+reported still pass, regression tests catch them, hidden fails",
            *fault_lines,
            "",
            "## 5) package-level self tests (run separately): python -m pytest -q  -> see the tail appended by scripts/make_evidence_tail.py",
            "",
        ]
        (EVIDENCE / "tests.txt").write_text("\n".join(tests_txt), encoding="utf-8")

    summary = {
        "reference": {"rubric_score": reference["rubric_score"], "resolved": reference["resolved"], "reward": reference["reward"], "hidden": f"{reference['hidden']['passed']}/{reference['hidden']['total']}"},
        "baseline": {"rubric_score": baseline["rubric_score"], "resolved": baseline["resolved"], "reward": baseline["reward"], "hidden": f"{baseline['hidden']['passed']}/{baseline['hidden']['total']}"},
        "faults": table,
        "elapsed_s": round(time.time() - started, 1),
    }
    print("\n".join(log))
    print("SUMMARY:", json.dumps(summary, ensure_ascii=False))
    if args.write_evidence:
        print("evidence written to", EVIDENCE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
