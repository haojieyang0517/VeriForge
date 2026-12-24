"""Proof-Carrying PR Certificate Generator & Verifier (in-toto Statement v1 compatible).

TRUSTED ZONE (Read-Only for AI).
Binds:
- Current git HEAD commit SHA (if inside a git repo).
- SHA-256 digest of .vericoding_manifest.json (the immutable trust root).
- All deterministic gate outcomes, durations, and environment Python version.
- Self-consistent SHA-256 predicate digest so tampering with the certificate is detected.
"""

from __future__ import annotations

import hashlib
import json
import platform
import shutil
import subprocess
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from _vericoding_core.cegis_report import GateResult


def _git_head_sha(root: Path) -> str:
    git_bin = shutil.which("git")
    if git_bin is None:
        return "UNCOMMITTED"
    proc = subprocess.run(
        [git_bin, "rev-parse", "HEAD"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode == 0:
        return proc.stdout.strip()
    return "UNCOMMITTED"


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_proof_certificate(
    root: Path,
    manifest_path: Path,
    mode: str,
    gates: tuple[GateResult, ...],
) -> dict[str, object]:
    manifest_bytes = (
        manifest_path.read_bytes().replace(b"\r\n", b"\n") if manifest_path.exists() else b""
    )
    manifest_sha256 = _sha256_bytes(manifest_bytes)
    commit_sha = _git_head_sha(root)

    predicate: dict[str, object] = {
        "veriforgeVersion": "0.2.0",
        "mode": mode,
        "timestampUtc": datetime.now(UTC).isoformat(),
        "pythonVersion": platform.python_version(),
        "trustRootManifestSha256": manifest_sha256,
        "overallPassed": all(g.passed for g in gates),
        "gates": [asdict(g) for g in gates],
    }
    canonical_predicate = json.dumps(predicate, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    certificate_digest = _sha256_bytes(canonical_predicate)

    return {
        "_type": "https://in-toto.io/Statement/v1",
        "subject": [
            {
                "name": "veriforge-workspace",
                "digest": {
                    "gitCommit": commit_sha,
                    "trustRootSha256": manifest_sha256,
                },
            }
        ],
        "predicateType": "https://veriforge.dev/attestation/deterministic-gates/v1",
        "predicate": predicate,
        "certificateSha256": certificate_digest,
    }


def write_proof_certificate(
    root: Path,
    manifest_path: Path,
    mode: str,
    gates: tuple[GateResult, ...],
    out_path: Path,
) -> dict[str, object]:
    cert = build_proof_certificate(root, manifest_path, mode, gates)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(cert, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return cert


def verify_proof_certificate(cert_path: Path, manifest_path: Path | None = None) -> list[str]:
    errors: list[str] = []
    if not cert_path.exists():
        return [f"Certificate not found: {cert_path}"]

    raw = json.loads(cert_path.read_text(encoding="utf-8"))
    if raw.get("_type") != "https://in-toto.io/Statement/v1":
        errors.append("Invalid statement _type; expected in-toto Statement v1.")

    predicate = raw.get("predicate")
    if not isinstance(predicate, dict):
        return [*errors, "Missing predicate object in certificate."]

    canonical = json.dumps(predicate, sort_keys=True, separators=(",", ":")).encode("utf-8")
    expected_digest = _sha256_bytes(canonical)
    if raw.get("certificateSha256") != expected_digest:
        errors.append("Certificate digest mismatch: certificate was tampered with.")

    if predicate.get("overallPassed") is not True:
        errors.append("Certificate records overallPassed != True.")

    if manifest_path is not None and manifest_path.exists():
        current_manifest_sha = _sha256_bytes(manifest_path.read_bytes().replace(b"\r\n", b"\n"))
        if predicate.get("trustRootManifestSha256") != current_manifest_sha:
            errors.append(
                "Trust-root manifest SHA-256 does not match current .vericoding_manifest.json."
            )

    return errors
