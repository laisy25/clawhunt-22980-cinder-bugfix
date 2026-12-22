"""Write root SHA256SUMS and evidence/MANIFEST.sha256 for the deliverable."""

from __future__ import annotations

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence"
IGNORE_DIRS = {".git", "__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache", ".venv"}
IGNORE_NAMES = {"SHA256SUMS", "MANIFEST.sha256"}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def files_under(root: Path, *, skip_evidence: bool) -> list[Path]:
    found: list[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if any(part in IGNORE_DIRS for part in rel.parts):
            continue
        if path.name in IGNORE_NAMES:
            continue
        if skip_evidence and rel.parts and rel.parts[0] == "evidence":
            continue
        found.append(path)
    return found


def write_sums(root: Path, files: list[Path], out: Path) -> int:
    lines = []
    for path in files:
        rel = path.relative_to(root).as_posix()
        lines.append(f"{sha256_file(path)}  {rel}")
    with out.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(lines) + "\n")
    return len(lines)


def main() -> int:
    root_count = write_sums(ROOT, files_under(ROOT, skip_evidence=True), ROOT / "SHA256SUMS")
    ev_count = write_sums(EVIDENCE, files_under(EVIDENCE, skip_evidence=False), EVIDENCE / "MANIFEST.sha256")
    print(f"SHA256SUMS: {root_count} files | evidence/MANIFEST.sha256: {ev_count} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
