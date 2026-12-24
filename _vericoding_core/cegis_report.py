"""Structured CEGIS (Counterexample-Guided Inductive Synthesis) Report Protocol.

TRUSTED ZONE (Read-Only for AI).
Produces deterministic, machine-readable JSON feedback for Coding Agents
(Claude Code, Cursor, Antigravity), explicitly specifying:
- Which deterministic gate failed and why (stdout/stderr excerpt).
- Writable scope whitelist (only domain_*/src/).
- Immutable trusted scope (forbidden to modify).
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path


@dataclass(frozen=True)
class GateResult:
    gate_id: str
    name: str
    passed: bool
    duration_sec: float
    command: str = ""
    details: str = ""


@dataclass(frozen=True)
class CegisReport:
    schema_version: str = "veriforge.cegis/v1"
    timestamp_utc: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    mode: str = "deep"
    overall_passed: bool = False
    writable_scope: tuple[str, ...] = (
        "domain_backend_fsm/src/**",
        "domain_dataproc_scicomp/src/**",
        "domain_algorithms/src/**",
    )
    immutable_scope: tuple[str, ...] = (
        "pyproject.toml",
        "verify_all.py",
        ".vericoding_manifest.json",
        "_vericoding_core/**",
        "veriforge/**",
        "domain_*/contracts/**",
        "domain_*/verifiers/**",
    )
    gates: tuple[GateResult, ...] = ()

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2, ensure_ascii=False) + "\n"

    def write(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.to_json(), encoding="utf-8")
