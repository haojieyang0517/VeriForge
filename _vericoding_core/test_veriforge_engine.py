"""Regression Verifiers for VeriForge Engine Fixes (BOM, B019, B905, Venv Discovery)."""

from __future__ import annotations

from pathlib import Path

from _vericoding_core.ast_guard import check_file
from veriforge.external_audit import discover_source_files, discover_virtualenvs


def test_ast_guard_handles_utf8_bom_without_crashing(tmp_path: Path) -> None:
    target = tmp_path / "bom_script.py"
    content = (
        "#!/usr/bin/env python3\n"
        "def f(a: list[int], b: list[int]) -> list[tuple[int, int]]:\n"
        "    return list(zip(a, b))\n"
    )
    target.write_bytes(b"\xef\xbb\xbf" + content.encode("utf-8"))

    viols = check_file(target)
    rules = {v.rule for v in viols}
    assert "no-utf8-bom" in rules
    assert "no-zip-without-strict" in rules


def test_ast_guard_flags_lru_cache_on_instance_method_only(tmp_path: Path) -> None:
    target = tmp_path / "cache_check.py"
    target.write_text(
        "from functools import lru_cache\n"
        "class Indexer:\n"
        "    @lru_cache(maxsize=64)\n"
        "    def bad_method(self, x: str) -> str:\n"
        "        return x\n"
        "    @staticmethod\n"
        "    @lru_cache(maxsize=64)\n"
        "    def good_static(x: str) -> str:\n"
        "        return x\n",
        encoding="utf-8",
    )
    viols = check_file(target)
    cache_viols = [v for v in viols if v.rule == "no-lru-cache-on-method"]
    assert len(cache_viols) == 1
    assert "bad_method" in cache_viols[0].message


def test_ast_guard_allows_zip_with_strict(tmp_path: Path) -> None:
    target = tmp_path / "good_zip.py"
    target.write_text(
        "def pair(a: list[int], b: list[int]) -> list[tuple[int, int]]:\n"
        "    return list(zip(a, b, strict=True))\n",
        encoding="utf-8",
    )
    assert check_file(target) == []


def test_external_audit_auto_excludes_custom_virtualenv(tmp_path: Path) -> None:
    custom_venv = tmp_path / ".api-venv"
    (custom_venv / "Lib" / "site-packages").mkdir(parents=True)
    (custom_venv / "pyvenv.cfg").write_text("home = /usr/bin\n", encoding="utf-8")
    third_party = custom_venv / "Lib" / "site-packages" / "third_party.py"
    third_party.write_text("x = 1\n", encoding="utf-8")

    app_file = tmp_path / "app.py"
    app_file.write_text("def ok() -> int:\n    return 1\n", encoding="utf-8")

    venvs = discover_virtualenvs(tmp_path)
    assert venvs == [custom_venv]

    sources = discover_source_files(tmp_path, excluded_dirs=set(venvs))
    assert sources == [app_file]
