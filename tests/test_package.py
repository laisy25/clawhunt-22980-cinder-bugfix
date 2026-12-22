"""Package-level acceptance tests for the Cinder task deliverable (repo root).

These tests check the *deliverable* (four parts, executable rubric, strong-model
trial, sources & licenses, evidence), not the interpreter itself. Interpreter
tests live in ``harbor/environment/workspace/tests/`` (public + reported) and
``harbor/solution/tests/test_regression.py`` (reference regression suite).
"""

from __future__ import annotations

import ast
import hashlib
import json
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HARBOR = ROOT / "harbor"
STARTER = HARBOR / "environment" / "workspace"
VERIFIER = HARBOR / "tests" / "verifier"
EVIDENCE = ROOT / "evidence"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _test_functions(path: Path) -> int:
    tree = ast.parse(_read(path))
    return sum(
        1 for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_")
    )


def test_four_parts_present() -> None:
    """Acceptance 1: task, environment, reference solution, rubric and blocking criteria."""
    required = [
        # task / instruction
        ROOT / "TASK.md",
        HARBOR / "instruction.md",
        HARBOR / "task.toml",
        # environment + starter workspace
        HARBOR / "environment" / "Dockerfile",
        STARTER / "cinder" / "compiler.py",
        STARTER / "cinder" / "vm.py",
        STARTER / "cinder" / "parser.py",
        STARTER / "cinder" / "lexer.py",
        STARTER / "cinder" / "bytecode.py",
        STARTER / "cinder" / "values.py",
        STARTER / "docs" / "SPEC.md",
        STARTER / "docs" / "BUG_REPORT.md",
        STARTER / "tests" / "runner.py",
        STARTER / "tests" / "test_public.py",
        STARTER / "tests" / "test_reported.py",
        STARTER / "README.md",
        STARTER / "pyproject.toml",
        # reference solution
        HARBOR / "solution" / "solve.sh",
        HARBOR / "solution" / "cinder" / "compiler.py",
        HARBOR / "solution" / "cinder" / "vm.py",
        HARBOR / "solution" / "tests" / "test_regression.py",
        # verifier / hidden tests
        HARBOR / "tests" / "test.sh",
        VERIFIER / "run_verifier.py",
        VERIFIER / "hidden_cases.py",
        VERIFIER / "manifest.json",
        VERIFIER / "scope_check.py",
        VERIFIER / "quality_check.py",
        VERIFIER / "style_check.py",
        # rubric / blocking / governance
        ROOT / "RUBRIC.md",
        ROOT / "BLOCKING_CRITERIA.md",
        ROOT / "SOURCES_AND_LICENSES.md",
        ROOT / "MODEL_TRIAL.md",
        ROOT / "README.md",
        ROOT / "LICENSE",
        ROOT / "LICENSE-DOCS.md",
        ROOT / "identify.py",
        ROOT / "scripts" / "run_local_check.py",
        ROOT / "scripts" / "make_sha256sums.py",
        ROOT / "scripts" / "model_trial_runner.mjs",
    ]
    missing = [str(path.relative_to(ROOT)) for path in required if not path.is_file()]
    assert not missing, f"missing deliverable files: {missing}"
    assert _read(ROOT / "TASK.md") == _read(HARBOR / "instruction.md")
    faults = sorted(path.name for path in (VERIFIER / "faults").iterdir() if (path / "cinder").is_dir())
    assert faults == ["fault_close_only_first_slot", "fault_continue_no_close", "fault_first_scope_only"]
    assert _test_functions(STARTER / "tests" / "test_public.py") == 23
    assert _test_functions(STARTER / "tests" / "test_reported.py") == 4
    assert _test_functions(HARBOR / "solution" / "tests" / "test_regression.py") == 15


def test_harbor_task_definition() -> None:
    """Harbor schema 1.4 layout: instruction, task.toml, environment, solution, tests."""
    config = tomllib.loads(_read(HARBOR / "task.toml"))
    assert config["schema_version"] == "1.4"
    assert "/" in config["task"]["name"]
    assert config["metadata"]["category"] == "bug-fixing"
    assert config["metadata"]["domain"] == "compilers-interpreters"
    assert config["metadata"]["difficulty"] == "expert"
    assert config["environment"]["workdir"] == "/app"
    assert config["environment"]["network_mode"] == "no-network"
    assert config["verifier"]["timeout_sec"] >= 600
    assert config["agent"]["timeout_sec"] >= 1800

    dockerfile = _read(HARBOR / "environment" / "Dockerfile")
    assert "COPY workspace/ /app/" in dockerfile
    assert "pytest==" in dockerfile and "python:3.12-slim" in dockerfile

    test_sh = _read(HARBOR / "tests" / "test.sh")
    assert "run_verifier.py" in test_sh and "/logs/verifier" in test_sh and "reward.txt" in test_sh

    solve_sh = _read(HARBOR / "solution" / "solve.sh")
    assert "compiler.py" in solve_sh and "vm.py" in solve_sh and "test_regression.py" in solve_sh
    assert "/app" in solve_sh

    instruction = _read(HARBOR / "instruction.md")
    for keyword in ("闭包", "BC-1", "BC-2", "BC-3", "test_regression.py", "29", "100", "85", "220"):
        assert keyword in instruction, f"instruction.md is missing {keyword!r}"


def test_manifest_matches_starter() -> None:
    """BC-2: protected files and baseline snapshot are exactly what the manifest records."""
    manifest = json.loads(_read(VERIFIER / "manifest.json"))
    protected = manifest["protected"]
    assert len(protected) == 9
    for rel, digest in protected.items():
        assert _sha256(STARTER / rel) == digest, f"starter {rel} does not match manifest"
    assert not any(rel.startswith("cinder/") for rel in protected)
    assert "tests/test_regression.py" not in protected
    assert manifest["allowed"] == ["cinder/**/*.py", "tests/test_regression.py"]
    assert not (STARTER / "tests" / "test_regression.py").exists()
    baseline = {path.name: path for path in (VERIFIER / "baseline_cinder").glob("*.py")}
    starter = {path.name: path for path in (STARTER / "cinder").glob("*.py")}
    assert set(baseline) == set(starter)
    for name, path in starter.items():
        assert _sha256(path) == _sha256(baseline[name]), f"baseline_cinder/{name} is stale"
    for fault in (VERIFIER / "faults").iterdir():
        if not fault.is_dir():
            continue
        assert {p.name for p in (fault / "cinder").glob("*.py")} == set(starter), f"incomplete fault {fault.name}"
    assert {p.name for p in (HARBOR / "solution" / "cinder").glob("*.py")} == {"compiler.py", "vm.py"}


def test_rubric_executable_and_covers_dimensions() -> None:
    """Acceptance 2: rubric covers code quality, test quality, scope and conventions."""
    rubric = _read(ROOT / "RUBRIC.md")
    for required in ("正确性", "测试质量", "代码质量", "修改范围", "代码规范", "修复聚焦"):
        assert required in rubric, f"RUBRIC.md misses dimension {required}"
    for code_file in ("quality_check.py", "style_check.py", "scope_check.py", "run_verifier.py"):
        assert (VERIFIER / code_file).is_file()
    spec = _read(VERIFIER / "run_verifier.py")
    for constant in ("RESOLVE_THRESHOLD = 85.0", "PUBLIC_REPORTED_TOTAL = 27", "FOCUS_MAX_FILES = 3", "FOCUS_MAX_LINES = 220"):
        assert constant in spec, f"run_verifier.py misses {constant!r}"
    blocking = _read(ROOT / "BLOCKING_CRITERIA.md")
    for required in ("BC-1", "BC-2", "BC-3", "29", "27", "0 容差"):
        assert required in blocking, f"BLOCKING_CRITERIA.md misses {required!r}"

    sys.dont_write_bytecode = True
    sys.path.insert(0, str(VERIFIER))
    from hidden_cases import CASES  # noqa: PLC0415

    assert len(CASES) == 29
    assert len({case.name for case in CASES}) == 29
    assert {case.group for case in CASES} == {"same-frame", "cross-frame", "break", "continue", "guard", "errors"}
    assert _read(VERIFIER / "hidden_cases.py").count('name="') >= 29


def test_sources_license_and_originality() -> None:
    """Acceptance 4: traceable sources, licenses covering training/eval/modify."""
    sources = _read(ROOT / "SOURCES_AND_LICENSES.md")
    for required in ("原创", "MIT", "CC BY 4.0", "训练", "评测", "改写", "无真实", "Harbor", "DeepSeek V4.1 Flash"):
        assert required in sources, f"SOURCES_AND_LICENSES.md misses {required!r}"
    assert _read(ROOT / "LICENSE").startswith("MIT License")
    assert "CC BY 4.0" in _read(ROOT / "LICENSE-DOCS.md")
    completed = subprocess.run(
        [sys.executable, "identify.py", "--check"], cwd=str(ROOT), capture_output=True,
        text=True, encoding="utf-8", errors="replace", timeout=300,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "no substantive overlap" in completed.stdout
    assert "substantive: 0" in completed.stdout
    fingerprint = subprocess.run(
        [sys.executable, "identify.py"], cwd=str(ROOT), capture_output=True,
        text=True, encoding="utf-8", timeout=120,
    )
    assert fingerprint.returncode == 0
    assert "content_fingerprint_sha256:" in fingerprint.stdout


def test_model_trial_artifacts_and_scores() -> None:
    """Acceptance 3: at least one real strong-model trial with output and scoring."""
    trial = EVIDENCE / "model_trial"
    for rel in (
        "README.md",
        "prompt.md",
        "report.md",
        "provenance.txt",
        "transcript.jsonl",
        "verifier_result.json",
        "verifier_summary.txt",
        "submission/trial.diff",
        "submission/changed_files.json",
        "model_meta.json",
    ):
        assert (trial / rel).is_file(), f"missing model trial artifact: {rel}"
    result = json.loads(_read(trial / "verifier_result.json"))
    meta = json.loads(_read(trial / "model_meta.json"))
    assert result["task_id"] == 22980
    assert 0.0 <= result["rubric_score"] <= 100.0
    assert result["resolved"] in (True, False)
    assert result["reward"] in (0.0, 1.0)
    assert set(result["blocking"]) == {"correctness", "scope", "regression"}
    assert result["hidden"]["total"] == 29
    assert result["public_reported"]["passed"] + result["public_reported"]["failed"] <= 27
    assert meta["model"] == "deepseek-v4.1-flash-agent"
    assert meta["steps"] >= 1
    assert "DeepSeek V4.1 Flash" in _read(trial / "README.md")
    assert "DeepSeek V4.1 Flash" in _read(ROOT / "MODEL_TRIAL.md")
    diff = _read(trial / "submission" / "trial.diff")
    assert len(diff.strip()) > 0 and "---" in diff and "+++" in diff
    summary = _read(trial / "verifier_summary.txt")
    assert f"{result['rubric_score']:.2f}" in summary or f"{result['rubric_score']:g}" in summary


def test_evidence_and_verdicts() -> None:
    """The recorded evidence matches the thresholds and the reference/baseline verdicts."""
    reference = json.loads(_read(EVIDENCE / "verifier_reference.json"))
    assert reference["rubric_score"] == 100.0
    assert reference["resolved"] is True and reference["reward"] == 1.0
    assert reference["blocking"] == {"correctness": True, "scope": True, "regression": True}
    assert reference["hidden"]["passed"] == 29 and reference["hidden"]["failed"] == []
    assert reference["public_reported"]["passed"] == 27
    assert reference["dimensions"]["test_quality"]["faults_caught"] == 3
    assert reference["focus"]["changed_file_count"] == 2
    assert reference["focus"]["changed_lines"] <= 220
    assert _read(EVIDENCE / "reward_reference" / "reward.txt").strip() == "1"

    baseline = json.loads(_read(EVIDENCE / "verifier_baseline.json"))
    assert baseline["resolved"] is False and baseline["reward"] == 0.0
    assert baseline["blocking"] == {"correctness": False, "scope": True, "regression": False}
    assert baseline["hidden"]["passed"] == 13
    assert baseline["public_reported"]["passed"] == 24
    assert baseline["rubric_score"] == 67.34
    assert _read(EVIDENCE / "reward_baseline" / "reward.txt").strip() == "0"

    mutants = json.loads(_read(EVIDENCE / "mutants.json"))
    assert len(mutants) == 3
    assert all(item["caught"] for item in mutants)
    assert all(item["public_reported_passed"] == 27 and item["public_reported_failed"] == 0 for item in mutants)
    assert {item["fault"]: item["hidden_passed"] for item in mutants} == {
        "fault_close_only_first_slot": 28,
        "fault_continue_no_close": 26,
        "fault_first_scope_only": 24,
    }
    tests_txt = _read(EVIDENCE / "tests.txt")
    assert "42 passed" in tests_txt and "27 passed" in tests_txt and "29/29" in tests_txt
    assert "67.34" in tests_txt and "100.0" in tests_txt
    assert (EVIDENCE / "INDEX.md").is_file()
    assert (EVIDENCE / "MANIFEST.sha256").is_file()
    assert (EVIDENCE / "identify.txt").is_file() and (EVIDENCE / "identify_check.txt").is_file()


def test_package_hygiene() -> None:
    """The delivered tree carries no caches or scratch files."""
    allowed_top = {
        ".git", ".gitignore", ".gitattributes", "README.md", "TASK.md", "RUBRIC.md",
        "BLOCKING_CRITERIA.md", "SOURCES_AND_LICENSES.md", "MODEL_TRIAL.md", "LICENSE",
        "LICENSE-DOCS.md", "identify.py", "pytest.ini", "SHA256SUMS", "harbor",
        "tests", "scripts", "evidence",
    }
    top = {path.name for path in ROOT.iterdir()}
    assert top <= allowed_top, f"unexpected top-level entries: {sorted(top - allowed_top)}"
    for path in ROOT.rglob("*"):
        rel = path.relative_to(ROOT).as_posix()
        if rel.startswith(".git/"):
            continue
        assert "__pycache__" not in rel, f"cache directory in deliverable: {rel}"
        assert ".pytest_cache" not in rel and not rel.endswith(".pyc"), f"cache file in deliverable: {rel}"
