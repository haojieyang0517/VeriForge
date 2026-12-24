"""AST-based Restricted Python Subset & Anti-Reward-Hacking Meta-Verifier.

Inspired by CAV 2018 "Nagini: A Static Verifier for Python" (Eilers & Muller),
deterministic verification requires restricting implementation code to a sound,
statically analyzable Python subset and rejecting escape hatches before running
any type checker or test suite.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from pathlib import Path

FORBIDDEN_COMMENT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("type-ignore", re.compile(r"#\s*type\s*:\s*ignore\b")),
    ("noqa", re.compile(r"#\s*noqa\b")),
    ("pyright-ignore", re.compile(r"#\s*pyright\s*:\s*ignore\b")),
    ("pragma-no-cover", re.compile(r"#\s*pragma\s*:\s*no\s+cover\b")),
)

FORBIDDEN_CALL_NAMES: frozenset[str] = frozenset(
    {
        "eval",
        "exec",
        "compile",
        "__import__",
        "globals",
        "locals",
        "vars",
        "setattr",
        "delattr",
        "cast",
    }
)

FORBIDDEN_ATTR_CALLS: frozenset[tuple[str, str]] = frozenset(
    {
        ("warnings", "filterwarnings"),
        ("np", "seterr"),
        ("numpy", "seterr"),
    }
)

FORBIDDEN_IMPORT_ROOTS: frozenset[str] = frozenset(
    {
        "pytest",
        "hypothesis",
        "unittest",
        "crosshair",
    }
)

_CACHE_DECORATOR_NAMES: frozenset[str] = frozenset({"lru_cache", "cache"})


@dataclass(frozen=True)
class Violation:
    file: Path
    line: int
    rule: str
    message: str


def _decorator_name(dec: ast.expr) -> str | None:
    target = dec.func if isinstance(dec, ast.Call) else dec
    if isinstance(target, ast.Name):
        return target.id
    if isinstance(target, ast.Attribute):
        return target.attr
    return None


class _SrcAstVisitor(ast.NodeVisitor):
    def __init__(self, file_path: Path) -> None:
        self._file = file_path
        self.violations: list[Violation] = []

    def _add(self, node: ast.AST, rule: str, message: str) -> None:
        line = getattr(node, "lineno", 1)
        self.violations.append(Violation(self._file, line, rule, message))

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        for item in node.body:
            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                dec_names = {_decorator_name(d) for d in item.decorator_list}
                is_static_or_cls = bool(dec_names & {"staticmethod", "classmethod"})
                if not is_static_or_cls and bool(dec_names & _CACHE_DECORATOR_NAMES):
                    self._add(
                        item,
                        "no-lru-cache-on-method",
                        (
                            f"Using @lru_cache/@cache on instance method '{item.name}' "
                            "retains strong references to 'self' and leaks memory."
                        ),
                    )
        self.generic_visit(node)

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            root = alias.name.split(".")[0]
            if root in FORBIDDEN_IMPORT_ROOTS:
                self._add(
                    node,
                    "no-test-import",
                    f"Implementation code must not import verifier library '{alias.name}'.",
                )
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if node.module:
            root = node.module.split(".")[0]
            if root in FORBIDDEN_IMPORT_ROOTS:
                self._add(
                    node,
                    "no-test-import",
                    f"Implementation code must not import verifier library '{node.module}'.",
                )
        for alias in node.names:
            if node.module == "typing" and alias.name in {"Any", "cast"}:
                self._add(
                    node,
                    "no-typing-escape",
                    f"Forbidden typing escape hatch 'typing.{alias.name}' in src/.",
                )
        self.generic_visit(node)

    def visit_Name(self, node: ast.Name) -> None:
        if node.id == "Any":
            self._add(node, "no-any", "Use of 'Any' is forbidden in Vericoding src/.")
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, ast.Name):
            if node.func.id in FORBIDDEN_CALL_NAMES:
                self._add(
                    node,
                    "no-dynamic-escape",
                    f"Dynamic/reflection call '{node.func.id}()' violates restricted subset.",
                )
            elif node.func.id == "zip":
                has_strict = any(kw.arg == "strict" for kw in node.keywords)
                if not has_strict:
                    self._add(
                        node,
                        "no-zip-without-strict",
                        "zip() without explicit strict=True/False can silently truncate data.",
                    )
        elif isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
            pair = (node.func.value.id, node.func.attr)
            if pair in FORBIDDEN_ATTR_CALLS:
                self._add(
                    node,
                    "no-warning-suppression",
                    f"Suppressing warnings via '{pair[0]}.{pair[1]}()' is forbidden.",
                )
        self.generic_visit(node)

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        if node.type is None:
            self._add(node, "no-bare-except", "Bare 'except:' is forbidden.")
        elif isinstance(node.type, ast.Name) and node.type.id in {"Exception", "BaseException"}:
            self._add(
                node,
                "no-broad-except",
                f"Broad catch 'except {node.type.id}:' violates explicit exception contracts.",
            )
        if len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
            self._add(node, "no-swallow-except", "Swallowing exceptions with 'pass' is forbidden.")
        self.generic_visit(node)


def check_file(file_path: Path) -> list[Violation]:
    raw_bytes = file_path.read_bytes()
    violations: list[Violation] = []

    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        violations.append(
            Violation(
                file=file_path,
                line=1,
                rule="no-utf8-bom",
                message="UTF-8 BOM (U+FEFF) breaks Linux shebangs and strict UTF-8 AST parsers.",
            )
        )

    source = raw_bytes.decode("utf-8-sig", errors="replace")

    for lineno, line in enumerate(source.splitlines(), start=1):
        for rule_name, pattern in FORBIDDEN_COMMENT_PATTERNS:
            if pattern.search(line):
                violations.append(
                    Violation(
                        file=file_path,
                        line=lineno,
                        rule=f"no-{rule_name}",
                        message=f"Escape-hatch comment '{rule_name}' is forbidden in src/.",
                    )
                )

    try:
        tree = ast.parse(source, filename=str(file_path))
    except SyntaxError as exc:
        violations.append(
            Violation(
                file=file_path,
                line=exc.lineno or 1,
                rule="syntax-error",
                message=f"SyntaxError during AST parse: {exc.msg}",
            )
        )
        return violations

    visitor = _SrcAstVisitor(file_path)
    visitor.visit(tree)
    violations.extend(visitor.violations)
    return violations


def check_src_trees(src_dirs: list[Path]) -> list[Violation]:
    all_violations: list[Violation] = []
    for src_dir in src_dirs:
        if not src_dir.exists():
            continue
        for py_file in sorted(src_dir.rglob("*.py")):
            all_violations.extend(check_file(py_file))
    return all_violations
