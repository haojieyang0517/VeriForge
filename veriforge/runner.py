"""Core Deterministic Gate Runner for VeriForge (Gate 0 through Gate 7).

TRUSTED ZONE (Read-Only for AI).
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import time
from pathlib import Path

from _vericoding_core.ast_guard import check_src_trees
from _vericoding_core.cegis_report import CegisReport, GateResult
from _vericoding_core.manifest_guard import verify_manifest
from _vericoding_core.mutation_guard import run_meta_verification
from _vericoding_core.proof_cert import write_proof_certificate

MANIFEST_FILENAME = ".vericoding_manifest.json"


def _discover_domain_src_dirs(root: Path) -> list[Path]:
    return sorted(p / "src" for p in root.glob("domain_*") if (p / "src").is_dir())


def _discover_arch_configs(root: Path) -> list[Path]:
    return sorted(root.glob("domain_*/verifiers/arch_rules.ini"))


def _run_subprocess_gate(
    gate_id: str,
    title: str,
    args: list[str],
    cwd: Path,
) -> GateResult:
    cmd_str = " ".join(args)
    print(f"\n=== [{gate_id}: {title}] ===")
    print(f"  $ {cmd_str}")
    t0 = time.perf_counter()
    proc = subprocess.run(args, cwd=cwd, capture_output=True, text=True, check=False)
    elapsed = round(time.perf_counter() - t0, 3)

    combined = (proc.stdout + "\n" + proc.stderr).strip()
    if combined:
        lines = combined.splitlines()
        preview = "\n".join(lines[-40:]) if len(lines) > 40 else combined
        print(preview)

    passed = proc.returncode == 0
    print(f"{'PASS' if passed else 'FAIL'}: {gate_id}: {title} ({elapsed:.2f}s)")
    return GateResult(
        gate_id=gate_id,
        name=title,
        passed=passed,
        duration_sec=elapsed,
        command=cmd_str,
        details="" if passed else combined[-2000:],
    )


def run_all_gates(
    root: Path,
    *,
    mode: str = "deep",
    type_checker: str = "pyright",
    cegis_json_path: Path | None = None,
    cert_path: Path | None = None,
    holdout_dir: Path | None = None,
) -> int:
    manifest_path = root / MANIFEST_FILENAME
    results: list[GateResult] = []

    def _finalize(overall_passed: bool) -> int:
        report = CegisReport(
            mode=mode,
            overall_passed=overall_passed,
            gates=tuple(results),
        )
        if cegis_json_path is not None:
            report.write(cegis_json_path)
            print(f"\nWrote CEGIS report -> {cegis_json_path}")
        if overall_passed and cert_path is not None:
            write_proof_certificate(root, manifest_path, mode, tuple(results), cert_path)
            print(f"Wrote Proof-Carrying Certificate -> {cert_path}")
        return 0 if overall_passed else 1

    # Gate 0: Immutable Oracle SHA-256 Manifest Check
    print("\n=== [Gate 0: Trust-Root Manifest Integrity] ===")
    t0 = time.perf_counter()
    manifest_errors = verify_manifest(root, manifest_path)
    elapsed = round(time.perf_counter() - t0, 3)
    if manifest_errors:
        for err in manifest_errors:
            print(f"  TAMPER ERROR: {err}")
        results.append(
            GateResult(
                "gate-0",
                "Trust-Root Manifest",
                False,
                elapsed,
                "",
                "\n".join(manifest_errors),
            )
        )
        return _finalize(False)
    print(f"PASS: Gate 0 (All contracts, verifiers, and guards intact, {elapsed:.2f}s)")
    results.append(GateResult("gate-0", "Trust-Root Manifest", True, elapsed))

    # Gate 1: AST Restricted Python Subset & Anti-Reward-Hacking
    print("\n=== [Gate 1: AST Restricted Subset & Anti-Escape Guard] ===")
    t0 = time.perf_counter()
    violations = check_src_trees(_discover_domain_src_dirs(root))
    elapsed = round(time.perf_counter() - t0, 3)
    if violations:
        lines = [
            f"{v.file.relative_to(root).as_posix()}:{v.line} [{v.rule}] {v.message}"
            for v in violations
        ]
        for line in lines:
            print(f"  {line}")
        results.append(
            GateResult("gate-1", "AST Restricted Subset", False, elapsed, "", "\n".join(lines))
        )
        return _finalize(False)
    print(f"PASS: Gate 1 (Zero escape hatches in src/, {elapsed:.2f}s)")
    results.append(GateResult("gate-1", "AST Restricted Subset", True, elapsed))

    # Gate 2: Ruff Static Lint & Security
    g2 = _run_subprocess_gate(
        "gate-2",
        "Ruff Lint & Security",
        [sys.executable, "-m", "ruff", "check", "."],
        root,
    )
    results.append(g2)
    if not g2.passed:
        return _finalize(False)

    # Gate 3: Strict Static Type Checking (Pyright and/or Astral ty)
    if type_checker in {"pyright", "both"}:
        g3a = _run_subprocess_gate(
            "gate-3-pyright",
            "Pyright Strict Type Check",
            [sys.executable, "-m", "pyright"],
            root,
        )
        results.append(g3a)
        if not g3a.passed:
            return _finalize(False)

    if type_checker in {"ty", "both"}:
        ty_bin = shutil.which("ty")
        ty_cmd = [ty_bin, "check", "."] if ty_bin else [sys.executable, "-m", "ty", "check", "."]
        g3b = _run_subprocess_gate(
            "gate-3-ty",
            "Astral ty Rust Type Check",
            ty_cmd,
            root,
        )
        results.append(g3b)
        if not g3b.passed:
            return _finalize(False)

    # Gate 4: Import-Linter Architecture Guards
    for cfg in _discover_arch_configs(root):
        domain_name = cfg.parent.parent.name
        g4 = _run_subprocess_gate(
            f"gate-4-{domain_name}",
            f"Architecture Guard ({domain_name})",
            [sys.executable, "-m", "importlinter.cli", "--config", str(cfg)],
            root,
        )
        results.append(g4)
        if not g4.passed:
            return _finalize(False)

    # Gate 5: Pytest + Hypothesis Deterministic Oracles (+ Optional Holdout Suite)
    pytest_args = [sys.executable, "-m", "pytest"]
    if holdout_dir is not None and holdout_dir.exists():
        pytest_args.append(str(holdout_dir))
    g5 = _run_subprocess_gate("gate-5", "Pytest + Hypothesis Oracles", pytest_args, root)
    results.append(g5)
    if not g5.passed:
        return _finalize(False)

    if mode == "deep":
        # Gate 6: CrossHair Z3 SMT Symbolic Execution
        target = root / "domain_algorithms" / "verifiers" / "crosshair_targets.py"
        if target.exists():
            g6 = _run_subprocess_gate(
                "gate-6",
                "CrossHair Z3 SMT Symbolic Execution",
                [sys.executable, "-m", "crosshair", "check", str(target)],
                root,
            )
            results.append(g6)
            if not g6.passed:
                return _finalize(False)

        # Gate 7: Meta-Verification (Trivial-Stub Vacuity + AST Mutation Kill Rate)
        algo_src = "domain_algorithms/src/core/weighted_interval.py"
        algo_test = "domain_algorithms/verifiers/test_interval_oracle.py"
        if (root / algo_src).exists() and (root / algo_test).exists():
            print("\n=== [gate-7: Meta-Verification (Vacuity Stub + AST Mutation Testing)] ===")
            t0 = time.perf_counter()
            mut = run_meta_verification(
                repo_root=root,
                target_rel_path=algo_src,
                test_rel_path=algo_test,
                vacuity_func="solve_weighted_interval_scheduling",
                vacuity_stub_expr="ScheduleResult(selected=(), total_weight=0)",
            )
            elapsed = round(time.perf_counter() - t0, 3)
            min_kill_rate = 0.80
            passed_g7 = mut.vacuity_stub_killed and mut.kill_rate >= min_kill_rate
            summary = (
                f"vacuity_stub_killed={mut.vacuity_stub_killed}, "
                f"killed={mut.killed_mutants}/{mut.total_mutants} ({mut.kill_rate:.0%})"
            )
            print(f"  {summary}")
            if mut.survived_descriptions:
                print("  Survived mutants:", ", ".join(mut.survived_descriptions))
            print(f"{'PASS' if passed_g7 else 'FAIL'}: gate-7 ({elapsed:.2f}s)")
            results.append(
                GateResult(
                    "gate-7",
                    "Meta-Verification (Vacuity + Mutation)",
                    passed_g7,
                    elapsed,
                    details="" if passed_g7 else summary,
                )
            )
            if not passed_g7:
                return _finalize(False)

    print("\nALL DETERMINISTIC VERIFORGE GATES PASSED.")
    return _finalize(True)
