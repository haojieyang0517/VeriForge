"""Trust-Root Manifest Guard (Immutable Oracle Integrity).

Computes and verifies SHA-256 hashes of all files in the Trusted Zone
(contracts/, verifiers/, _vericoding_core/, pyproject.toml). If an AI agent
or untrusted process modifies any specification or verifier, the hash check
deterministically rejects the run before any test is trusted.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

TRUSTED_GLOBS: tuple[str, ...] = (
    "pyproject.toml",
    "verify_all.py",
    "_vericoding_core/**/*.py",
    "veriforge/**/*.py",
    "domain_*/contracts/**/*.py",
    "domain_*/verifiers/**/*.py",
    "domain_*/verifiers/**/*.ini",
    "domain_*/proofs/**/*.*",
)


def _sha256_file(path: Path) -> str:
    # Normalize CRLF -> LF so manifest hashes stay stable across OSes
    data = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def collect_trusted_hashes(root: Path) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for pattern in TRUSTED_GLOBS:
        for file_path in sorted(root.glob(pattern)):
            if file_path.is_file() and "__pycache__" not in file_path.parts:
                rel = file_path.relative_to(root).as_posix()
                hashes[rel] = _sha256_file(file_path)
    return dict(sorted(hashes.items()))


def write_manifest(root: Path, manifest_path: Path) -> dict[str, str]:
    hashes = collect_trusted_hashes(root)
    manifest_path.write_text(
        json.dumps(hashes, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return hashes


def verify_manifest(root: Path, manifest_path: Path) -> list[str]:
    if not manifest_path.exists():
        return [f"Missing trust-root manifest: {manifest_path}"]
    expected: dict[str, str] = json.loads(manifest_path.read_text(encoding="utf-8"))
    actual = collect_trusted_hashes(root)
    errors: list[str] = []

    for path, exp_hash in expected.items():
        if path not in actual:
            errors.append(f"DELETED trusted file: {path}")
        elif actual[path] != exp_hash:
            errors.append(f"TAMPERED trusted file: {path}")

    for path in actual:
        if path not in expected:
            errors.append(f"UNANCHORED new trusted file: {path}")

    return errors
