"""Unified Deterministic Vericoding Gate Runner (Fast & Deep Modes).

TRUSTED ZONE (Read-Only for AI).
Executes deterministic, non-LLM verification gates in fail-fast order:
  Gate 0: Trust-Root SHA-256 Manifest Integrity (Immutable Oracle check)
  Gate 1: AST Restricted Python Subset & Anti-Reward-Hacking Meta-Verifier
  Gate 2: Ruff Static Lint & Security Check
  Gate 3: Pyright Strict Static Type Check (Non-Gradual Python Subset)
  Gate 4: Import-Linter Architectural Dependency Guard (All 3 Domains)
  Gate 5: Pytest + Hypothesis (State Machine, Causality/SciComp, Differential Oracle)
  Gate 6 (Deep): CrossHair Z3 SMT Symbolic Execution on Algorithm Core
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from _vericoding_core.ast_guard import check_src_trees
from _vericoding_core.manifest_guard import verify_manifest, write_manifest

ROOT = Path(__file__).resolve().parent
MANIFEST_PATH = ROOT / ".vericoding_manifest.json"
DOMAIN_SRC_DIRS = [
    ROOT / "domain_backend_fsm" / "src",
    ROOT / "domain_dataproc_scicomp" / "src",
    ROOT / "domain_algorithms" / "src",
]
ARCH_CONFIGS = [
    ROOT / "domain_backend_fsm" / "verifiers" / "arch_rules.ini",
    ROOT / "domain_dataproc_scicomp" / "verifiers" / "arch_rules.ini",
    ROOT / "domain_algorithms" / "verifiers" / "arch_rules.ini",
]


def _run_cmd(title: str, args: list[str]) -> bool:
    print(f"\n=== [{title}] ===")
    print("  $", " ".join(args))
    proc = subprocess.run(args, cwd=ROOT, check=False)
    if proc.returncode != 0:
        print(f"FAIL: {title} (exit={proc.returncode})")
        return False
    print(f"PASS: {title}")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Run deterministic Vericoding gates.")
    parser.add_argument(
        "--mode",
        choices=("fast", "deep"),
        default="deep",
        help="Verification depth: 'fast' skips SMT symbolic execution; 'deep' runs all gates.",
    )
    parser.add_argument(
        "--lock-manifest",
        action="store_true",
        help="Recompute and write .vericoding_manifest.json (human-only trust root anchor).",
    )
    args = parser.parse_args()

    if args.lock_manifest:
        hashes = write_manifest(ROOT, MANIFEST_PATH)
        print(f"Locked trust-root manifest with {len(hashes)} files -> {MANIFEST_PATH}")
        return 0

    # Gate 0: Immutable Oracle SHA-256 Manifest Check
    print("\n=== [Gate 0: Trust-Root Manifest Integrity] ===")
    manifest_errors = verify_manifest(ROOT, MANIFEST_PATH)
    if manifest_errors:
        for err in manifest_errors:
            print(f"  TAMPER ERROR: {err}")
        print("FAIL: Gate 0 (Trusted Zone modified without human re-anchoring)")
        return 1
    print("PASS: Gate 0 (All contracts, verifiers, and guards are intact)")

    # Gate 1: AST Restricted Python Subset & Anti-Reward-Hacking
    print("\n=== [Gate 1: AST Restricted Subset & Anti-Escape Guard] ===")
    violations = check_src_trees(DOMAIN_SRC_DIRS)
    if violations:
        for v in violations:
            rel = v.file.relative_to(ROOT).as_posix()
            print(f"  {rel}:{v.line} [{v.rule}] {v.message}")
        print(f"FAIL: Gate 1 ({len(violations)} AST violation(s) in src/)")
        return 1
    print("PASS: Gate 1 (Zero escape hatches or forbidden dynamic constructs)")

    # Gate 2: Ruff Static Lint & Security
    if not _run_cmd("Gate 2: Ruff Lint & Security", [sys.executable, "-m", "ruff", "check", "."]):
        return 1

    # Gate 3: Pyright Strict Static Type Checking
    if not _run_cmd("Gate 3: Pyright Strict Type Check", [sys.executable, "-m", "pyright"]):
        return 1

    # Gate 4: Import-Linter Architecture Guards
    for cfg in ARCH_CONFIGS:
        domain_name = cfg.parent.parent.name
        if not _run_cmd(
            f"Gate 4: Architecture Guard ({domain_name})",
            [sys.executable, "-m", "importlinter.cli", "--config", str(cfg)],
        ):
            return 1

    # Gate 5: Pytest + Hypothesis Deterministic Oracles
    if not _run_cmd("Gate 5: Pytest + Hypothesis Oracles", [sys.executable, "-m", "pytest"]):
        return 1

    # Gate 6 (Deep): CrossHair Z3 SMT Symbolic Execution
    if args.mode == "deep":
        target = str(ROOT / "domain_algorithms" / "verifiers" / "crosshair_targets.py")
        if not _run_cmd(
            "Gate 6: CrossHair Z3 SMT Symbolic Execution",
            [sys.executable, "-m", "crosshair", "check", target],
        ):
            return 1

    print("\nALL DETERMINISTIC VERICODING GATES PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
