"""Read-Only External Project Audit Engine (`veriforge audit <target_dir>`).

TRUSTED ZONE (Read-Only for AI).
Solves real-world pitfalls encountered when auditing external Python repositories:
1. Auto-detects and excludes arbitrarily named virtualenvs (any dir containing
   `pyvenv.cfg`, e.g., `.api-venv`, `.venv`, `venv`) so third-party site-packages
   never pollute AST, Ruff, or Astral `ty` diagnostics.
2. Uses BOM-safe `ast_guard.check_file` (flags UTF-8 BOM without crashing).
3. Passes only discovered project source files to Ruff and `ty` (using the
   target project's own virtualenv via `--python` when present).
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

from _vericoding_core.ast_guard import Violation, check_file

_ALWAYS_SKIP_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        "__pycache__",
        ".pytest_cache",
        ".hypothesis",
        ".ruff_cache",
        ".mypy_cache",
        ".crosshair",
        "node_modules",
        "dist",
        "build",
    }
)


@dataclass(frozen=True)
class AuditSummary:
    target_dir: str
    detected_venvs: tuple[str, ...]
    scanned_files: int
    ast_violation_count: int
    ast_by_rule: dict[str, int]
    ruff_finding_count: int
    ty_diagnostic_count: int
    ast_samples: tuple[str, ...]
    ruff_samples: tuple[str, ...]
    ty_samples: tuple[str, ...]


def discover_virtualenvs(root: Path, max_depth: int = 2) -> list[Path]:
    """Detect virtualenvs under root by locating directories containing pyvenv.cfg."""
    venvs: list[Path] = []
    if not root.is_dir():
        return venvs

    def _walk(current: Path, depth: int) -> None:
        if depth > max_depth:
            return
        try:
            entries = sorted(current.iterdir())
        except OSError:
            return
        for child in entries:
            if not child.is_dir() or child.name in _ALWAYS_SKIP_DIRS:
                continue
            if (child / "pyvenv.cfg").is_file():
                venvs.append(child)
            else:
                _walk(child, depth + 1)

    _walk(root, 0)
    return venvs


def discover_source_files(
    root: Path,
    *,
    excluded_dirs: set[Path],
    include_tests: bool = False,
) -> list[Path]:
    """Collect Python files under root while skipping virtualenvs and caches."""
    files: list[Path] = []
    excluded_resolved = {p.resolve() for p in excluded_dirs}

    def _walk(current: Path) -> None:
        try:
            entries = sorted(current.iterdir())
        except OSError:
            return
        for child in entries:
            if child.is_dir():
                if child.name in _ALWAYS_SKIP_DIRS or child.resolve() in excluded_resolved:
                    continue
                _walk(child)
            elif child.is_file() and child.suffix == ".py":
                if not include_tests and child.name.startswith("test_"):
                    continue
                files.append(child)

    _walk(root)
    return files


def run_external_audit(
    target_dir: Path,
    *,
    include_tests: bool = False,
    extra_excludes: list[str] | None = None,
    json_out: Path | None = None,
) -> int:
    root = target_dir.resolve()
    if not root.is_dir():
        print(f"ERROR: Target directory does not exist: {root}")
        return 2

    venvs = discover_virtualenvs(root)
    excluded: set[Path] = set(venvs)
    for rel in extra_excludes or []:
        excluded.add((root / rel).resolve())

    py_files = discover_source_files(root, excluded_dirs=excluded, include_tests=include_tests)
    print(f"=== [VeriForge External Read-Only Audit: {root}] ===")
    print(
        f"  Detected virtualenvs (auto-excluded): "
        f"{[v.relative_to(root).as_posix() for v in venvs] or ['none']}"
    )
    print(f"  Python source files to scan: {len(py_files)}")

    if not py_files:
        print("No Python files found to audit.")
        return 0

    # 1. BOM-safe VeriForge AST Guard
    ast_violations: list[Violation] = []
    for py_file in py_files:
        ast_violations.extend(check_file(py_file))
    ast_by_rule = dict(Counter(v.rule for v in ast_violations).most_common())
    ast_samples = tuple(
        f"{v.file.relative_to(root).as_posix()}:{v.line} [{v.rule}] {v.message}"
        for v in ast_violations[:30]
    )
    print(f"\n[1/3 AST Guard] {len(ast_violations)} finding(s)")
    for rule, count in ast_by_rule.items():
        print(f"  - {rule}: {count}")

    # 2. Ruff Bug & Security Scan on discovered files only
    file_args = [str(f) for f in py_files]
    ruff_proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "ruff",
            "check",
            "--select",
            "F,B,S,BLE,PGH,E722",
            "--output-format",
            "concise",
            "--no-fix",
            *file_args,
        ],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    ruff_lines = [
        line
        for line in ruff_proc.stdout.splitlines()
        if line.strip() and not line.startswith(("Found ", "[*] "))
    ]
    print(f"\n[2/3 Ruff Bug & Security] {len(ruff_lines)} finding(s)")
    for line in ruff_lines[:20]:
        print(f"  {line}")
    if len(ruff_lines) > 20:
        print(f"  ... ({len(ruff_lines) - 20} more)")

    # 3. Astral `ty` Type Check on discovered files only (using target venv if found)
    ty_bin = shutil.which("ty")
    ty_cmd = [ty_bin, "check"] if ty_bin else [sys.executable, "-m", "ty", "check"]
    if venvs:
        ty_cmd.extend(["--python", str(venvs[0])])
    ty_cmd.extend(["--output-format", "concise", *file_args])
    ty_proc = subprocess.run(ty_cmd, cwd=root, capture_output=True, text=True, check=False)
    ty_lines = [
        line
        for line in (ty_proc.stdout + "\n" + ty_proc.stderr).splitlines()
        if ": error[" in line or ": warning[" in line
    ]
    print(f"\n[3/3 Astral ty Type Check] {len(ty_lines)} diagnostic(s)")
    for line in ty_lines[:20]:
        print(f"  {line}")
    if len(ty_lines) > 20:
        print(f"  ... ({len(ty_lines) - 20} more)")

    summary = AuditSummary(
        target_dir=str(root),
        detected_venvs=tuple(v.relative_to(root).as_posix() for v in venvs),
        scanned_files=len(py_files),
        ast_violation_count=len(ast_violations),
        ast_by_rule=ast_by_rule,
        ruff_finding_count=len(ruff_lines),
        ty_diagnostic_count=len(ty_lines),
        ast_samples=ast_samples,
        ruff_samples=tuple(ruff_lines[:30]),
        ty_samples=tuple(ty_lines[:30]),
    )
    if json_out is not None:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(
            json.dumps(asdict(summary), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(f"\nWrote external audit JSON -> {json_out}")

    return 0
