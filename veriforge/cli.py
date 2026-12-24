"""VeriForge CLI entry point (`veriforge verify|lock|init|verify-cert|doctor`)."""

from __future__ import annotations

import argparse
import importlib.util
import shutil
from pathlib import Path

from _vericoding_core.manifest_guard import write_manifest
from _vericoding_core.proof_cert import verify_proof_certificate
from veriforge.external_audit import run_external_audit
from veriforge.runner import MANIFEST_FILENAME, run_all_gates
from veriforge.scaffold import DOMAIN_MAP, scaffold_project


def _run_doctor() -> int:
    checks: tuple[tuple[str, str], ...] = (
        ("ruff", "module"),
        ("pyright", "module"),
        ("ty", "binary"),
        ("importlinter", "module"),
        ("pytest", "module"),
        ("hypothesis", "module"),
        ("crosshair", "module"),
        ("pandera", "module"),
        ("polars", "module"),
        ("jaxtyping", "module"),
        ("beartype", "module"),
        ("mpmath", "module"),
        ("sympy", "module"),
        ("vericheck", "module"),
    )
    print("VeriForge Deterministic Toolchain Doctor:")
    for name, kind in checks:
        if kind == "binary":
            ok = shutil.which(name) is not None or importlib.util.find_spec(name) is not None
        else:
            ok = importlib.util.find_spec(name) is not None
        status = "OK" if ok else "OPTIONAL/MISSING"
        print(f"  - {name:<14} : {status}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="veriforge",
        description="VeriForge: Deterministic Vericoding engineering CLI.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_verify = sub.add_parser("verify", help="Run deterministic VeriForge gates.")
    p_verify.add_argument("--root", type=Path, default=Path.cwd())
    p_verify.add_argument("--mode", choices=("fast", "deep"), default="deep")
    p_verify.add_argument(
        "--type-checker",
        choices=("pyright", "ty", "both"),
        default="both",
        help="Static type checker backend(s) for Gate 3.",
    )
    p_verify.add_argument("--cegis-json", type=Path, default=None)
    p_verify.add_argument("--cert", type=Path, default=None)
    p_verify.add_argument("--holdout-dir", type=Path, default=None)

    p_lock = sub.add_parser("lock", help="Anchor trusted-zone SHA-256 manifest (human only).")
    p_lock.add_argument("--root", type=Path, default=Path.cwd())

    p_init = sub.add_parser("init", help="Scaffold a new VeriForge project directory.")
    p_init.add_argument("target_dir", type=Path)
    p_init.add_argument(
        "--domains",
        default="backend,dataproc,algo",
        help="Comma-separated subset of: backend,dataproc,algo",
    )

    p_cert = sub.add_parser("verify-cert", help="Verify a Proof-Carrying PR certificate JSON.")
    p_cert.add_argument("cert_path", type=Path)
    p_cert.add_argument("--manifest", type=Path, default=Path(MANIFEST_FILENAME))

    p_audit = sub.add_parser(
        "audit",
        help="Run zero-pollution read-only audit on any external Python directory.",
    )
    p_audit.add_argument("target_dir", type=Path)
    p_audit.add_argument("--include-tests", action="store_true")
    p_audit.add_argument(
        "--exclude",
        action="append",
        default=[],
        help="Relative directory under target_dir to exclude (repeatable).",
    )
    p_audit.add_argument("--json", type=Path, default=None, dest="json_out")

    sub.add_parser("doctor", help="Check installed deterministic verification engines.")

    args = parser.parse_args(argv)

    if args.command == "doctor":
        return _run_doctor()

    if args.command == "lock":
        root: Path = args.root.resolve()
        hashes = write_manifest(root, root / MANIFEST_FILENAME)
        print(f"Locked trust-root manifest with {len(hashes)} files -> {root / MANIFEST_FILENAME}")
        return 0

    if args.command == "init":
        raw_domains = [d.strip() for d in str(args.domains).split(",") if d.strip()]
        invalid = [d for d in raw_domains if d not in DOMAIN_MAP]
        if invalid:
            print(f"Unknown domain(s): {invalid}. Valid choices: {sorted(DOMAIN_MAP)}")
            return 2
        template_root = Path(__file__).resolve().parent.parent
        out_dir = scaffold_project(template_root, args.target_dir.resolve(), raw_domains)
        print(f"Scaffolded VeriForge project ({', '.join(raw_domains)}) -> {out_dir}")
        return 0

    if args.command == "verify-cert":
        manifest = args.manifest if args.manifest.exists() else None
        errors = verify_proof_certificate(args.cert_path, manifest_path=manifest)
        if errors:
            for err in errors:
                print(f"CERT ERROR: {err}")
            return 1
        print(f"PASS: Certificate verified -> {args.cert_path}")
        return 0

    if args.command == "audit":
        return run_external_audit(
            args.target_dir,
            include_tests=args.include_tests,
            extra_excludes=list(args.exclude),
            json_out=args.json_out,
        )

    if args.command == "verify":
        return run_all_gates(
            args.root.resolve(),
            mode=args.mode,
            type_checker=args.type_checker,
            cegis_json_path=args.cegis_json,
            cert_path=args.cert,
            holdout_dir=args.holdout_dir,
        )

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
