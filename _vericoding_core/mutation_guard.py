"""Gate 7: Cross-Platform AST Mutation Testing & Trivial-Stub Vacuity Verifier.

TRUSTED ZONE (Read-Only for AI).
Meta-verifies the verifiers themselves:
1. Trivial-Stub Vacuity Check: replaces the target function body with a trivial
   return stub and asserts that the verifier suite MUST FAIL (proving contracts
   and property tests are non-vacuous).
2. Deterministic AST Mutation Testing: systematically mutates comparison and
   arithmetic operators (<= <-> <, > <-> >=, + <-> -) in isolated temp copies
   and runs pytest in subprocesses to enforce a minimum mutation kill rate.
"""

from __future__ import annotations

import ast
import copy
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class MutationReport:
    target_file: str
    total_mutants: int
    killed_mutants: int
    vacuity_stub_killed: bool
    survived_descriptions: tuple[str, ...]

    @property
    def kill_rate(self) -> float:
        if self.total_mutants == 0:
            return 1.0
        return self.killed_mutants / self.total_mutants


_CMP_SWAPS: dict[type[ast.cmpop], type[ast.cmpop]] = {
    ast.LtE: ast.Lt,
    ast.Lt: ast.LtE,
    ast.Gt: ast.GtE,
    ast.GtE: ast.Gt,
}

_BINOP_SWAPS: dict[type[ast.operator], type[ast.operator]] = {
    ast.Add: ast.Sub,
    ast.Sub: ast.Add,
}


def _iter_public_mutable_nodes(tree: ast.AST) -> list[ast.Compare | ast.BinOp]:
    """Collect swappable Compare & BinOp nodes inside public implementation functions only."""
    nodes: list[ast.Compare | ast.BinOp] = []
    for top in getattr(tree, "body", []):
        if isinstance(top, ast.FunctionDef) and not top.name.startswith("_"):
            for node in ast.walk(top):
                if (
                    isinstance(node, ast.Compare)
                    and len(node.ops) == 1
                    and type(node.ops[0]) in _CMP_SWAPS
                ) or (isinstance(node, ast.BinOp) and type(node.op) in _BINOP_SWAPS):
                    nodes.append(node)
    return nodes


def _collect_comparison_sites(tree: ast.AST) -> list[tuple[int, int, str]]:
    """Return (lineno, site_index, description) for swappable AST nodes."""
    sites: list[tuple[int, int, str]] = []
    for idx, node in enumerate(_iter_public_mutable_nodes(tree)):
        lineno = getattr(node, "lineno", 0)
        if isinstance(node, ast.Compare):
            op_type = type(node.ops[0])
            desc = f"line {lineno}: {op_type.__name__} -> {_CMP_SWAPS[op_type].__name__}"
        else:
            op_type = type(node.op)
            desc = f"line {lineno}: {op_type.__name__} -> {_BINOP_SWAPS[op_type].__name__}"
        sites.append((lineno, idx, desc))
    return sites


def _apply_comparison_mutation(tree: ast.AST, target_idx: int) -> ast.AST:
    mutated = copy.deepcopy(tree)
    nodes = _iter_public_mutable_nodes(mutated)
    target = nodes[target_idx]
    if isinstance(target, ast.Compare):
        target.ops[0] = _CMP_SWAPS[type(target.ops[0])]()
    else:
        target.op = _BINOP_SWAPS[type(target.op)]()
    return mutated


def _apply_trivial_stub(tree: ast.AST, func_name: str, stub_expr: str) -> ast.AST:
    mutated = copy.deepcopy(tree)
    stub_stmt = ast.parse(f"return {stub_expr}").body[0]
    for node in ast.walk(mutated):
        if isinstance(node, ast.FunctionDef) and node.name == func_name:
            node.body = [stub_stmt]
            return mutated
    return mutated


def _run_pytest_on_temp_root(temp_root: Path, test_rel_path: str) -> bool:
    """Return True if pytest FAILS or times out (meaning the mutant/stub was KILLED)."""
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", test_rel_path, "-x", "-q"],
            cwd=temp_root,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=15,
        )
    except subprocess.TimeoutExpired:
        return True
    return proc.returncode != 0


def run_meta_verification(
    repo_root: Path,
    target_rel_path: str,
    test_rel_path: str,
    vacuity_func: str,
    vacuity_stub_expr: str,
    max_mutants: int = 12,
) -> MutationReport:
    """Run vacuity stub check + deterministic AST mutation testing in an isolated copy."""
    src_file = repo_root / target_rel_path
    original_source = src_file.read_text(encoding="utf-8")
    tree = ast.parse(original_source)
    sites = _collect_comparison_sites(tree)[:max_mutants]

    with tempfile.TemporaryDirectory(prefix="veriforge_mut_") as tmp_dir:
        temp_root = Path(tmp_dir) / "repo"
        shutil.copytree(
            repo_root,
            temp_root,
            ignore=shutil.ignore_patterns(
                ".venv",
                ".git",
                "__pycache__",
                ".pytest_cache",
                ".hypothesis",
                ".ruff_cache",
                "*.pdf",
            ),
        )
        temp_target = temp_root / target_rel_path

        # 1. Trivial-stub vacuity check
        stub_tree = _apply_trivial_stub(tree, vacuity_func, vacuity_stub_expr)
        temp_target.write_text(ast.unparse(stub_tree) + "\n", encoding="utf-8")
        vacuity_killed = _run_pytest_on_temp_root(temp_root, test_rel_path)

        # 2. Comparison operator mutations
        killed = 0
        survived: list[str] = []
        for _lineno, site_idx, desc in sites:
            mut_tree = _apply_comparison_mutation(tree, site_idx)
            temp_target.write_text(ast.unparse(mut_tree) + "\n", encoding="utf-8")
            if _run_pytest_on_temp_root(temp_root, test_rel_path):
                killed += 1
            else:
                survived.append(desc)

    return MutationReport(
        target_file=target_rel_path,
        total_mutants=len(sites),
        killed_mutants=killed,
        vacuity_stub_killed=vacuity_killed,
        survived_descriptions=tuple(survived),
    )
