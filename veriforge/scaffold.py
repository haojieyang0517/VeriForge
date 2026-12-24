"""Scaffolding generator for `veriforge init`."""

from __future__ import annotations

import shutil
from pathlib import Path

from _vericoding_core.manifest_guard import write_manifest

DOMAIN_MAP: dict[str, str] = {
    "backend": "domain_backend_fsm",
    "dataproc": "domain_dataproc_scicomp",
    "algo": "domain_algorithms",
}

_IGNORE = shutil.ignore_patterns(
    ".venv",
    ".git",
    "__pycache__",
    ".pytest_cache",
    ".hypothesis",
    ".ruff_cache",
    "*.pdf",
)


def scaffold_project(template_root: Path, target_dir: Path, domains: list[str]) -> Path:
    """Copy the VeriForge trusted base and selected domain blueprints into target_dir."""
    target_dir.mkdir(parents=True, exist_ok=True)

    for rel_file in ("pyproject.toml", "verify_all.py", ".gitignore", "README.md"):
        src = template_root / rel_file
        if src.exists():
            shutil.copy2(src, target_dir / rel_file)

    for core_dir in ("_vericoding_core", "veriforge", "sandbox"):
        src_dir = template_root / core_dir
        if src_dir.exists():
            shutil.copytree(src_dir, target_dir / core_dir, ignore=_IGNORE, dirs_exist_ok=True)

    for short_name in domains:
        folder = DOMAIN_MAP[short_name]
        src_domain = template_root / folder
        if src_domain.exists():
            shutil.copytree(src_domain, target_dir / folder, ignore=_IGNORE, dirs_exist_ok=True)

    write_manifest(target_dir, target_dir / ".vericoding_manifest.json")
    return target_dir
