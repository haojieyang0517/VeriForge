"""Backwards-compatible entry script delegating to `veriforge` CLI."""

from __future__ import annotations

import argparse
from pathlib import Path

from _vericoding_core.manifest_guard import write_manifest
from veriforge.runner import MANIFEST_FILENAME, run_all_gates

ROOT = Path(__file__).resolve().parent


def main() -> int:
    parser = argparse.ArgumentParser(description="Run deterministic VeriForge gates.")
    parser.add_argument("--mode", choices=("fast", "deep"), default="deep")
    parser.add_argument("--type-checker", choices=("pyright", "ty", "both"), default="both")
    parser.add_argument("--lock-manifest", action="store_true")
    parser.add_argument("--cegis-json", type=Path, default=None)
    parser.add_argument("--cert", type=Path, default=None)
    parser.add_argument("--holdout-dir", type=Path, default=None)
    args = parser.parse_args()

    if args.lock_manifest:
        hashes = write_manifest(ROOT, ROOT / MANIFEST_FILENAME)
        print(f"Locked trust-root manifest with {len(hashes)} files -> {ROOT / MANIFEST_FILENAME}")
        return 0

    return run_all_gates(
        ROOT,
        mode=args.mode,
        type_checker=args.type_checker,
        cegis_json_path=args.cegis_json,
        cert_path=args.cert,
        holdout_dir=args.holdout_dir,
    )


if __name__ == "__main__":
    raise SystemExit(main())
