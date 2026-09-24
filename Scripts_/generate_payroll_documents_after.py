#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate payroll PayPack documents AFTER the live disbursement has paid.

The live disbursement run (execute_payroll_quorum_live_disbursement_v1.py) when
invoked with ``PAYROLL_DEFER_DOCUMENTS=1`` dispatches every payment WITHOUT
rendering the heavy per-payment documents (ReportLab PDFs, black-screen PNGs,
live BankBridge MT910/MT950 fetches, KoreOne card provisioning). It instead
writes a ``deferred_documents.json`` manifest into the evidence pack directory.

This script reads that manifest and renders the per-payment document folders in
a separate, controlled pass — so document generation never competes for memory
with payment dispatch and never causes the container cgroup OOM.

Usage:
    python Scripts/generate_payroll_documents_after.py [--pack <evidence_pack_dir>]
                                                       [--manifest <path>]
                                                       [--workers N]

If neither --pack nor --manifest is given, the newest deferred_documents.json
under the evidence roots is used.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import types  # noqa: E402

_infra = types.ModuleType("korenet_infrastructure")
_infra.__path__ = [str(REPO / "korenet_infrastructure")]
_sovereign = types.ModuleType("korenet_infrastructure.sovereign")
_sovereign.__path__ = [str(REPO / "korenet_infrastructure" / "sovereign")]
sys.modules.setdefault("korenet_infrastructure", _infra)
sys.modules["korenet_infrastructure.sovereign"] = _sovereign

from korenet_infrastructure.sovereign.emergency_payroll_paypack import (  # noqa: E402
    generate_per_payment_paypacks,
)


def _evidence_roots() -> list[Path]:
    roots: list[Path] = []
    env_dir = os.environ.get("KORENET_SOVEREIGN_EVIDENCE_DIR")
    if env_dir:
        roots.append(Path(env_dir))
    roots.append(REPO / "evidence")
    roots.append(Path("/app/evidence"))
    seen: set[str] = set()
    out: list[Path] = []
    for r in roots:
        key = str(r)
        if key not in seen and r.exists():
            seen.add(key)
            out.append(r)
    return out


def _find_latest_manifest() -> Path | None:
    candidates: list[tuple[float, Path]] = []
    for root in _evidence_roots():
        for m in root.rglob("deferred_documents.json"):
            try:
                candidates.append((m.stat().st_mtime, m))
            except OSError:
                continue
    if not candidates:
        return None
    candidates.sort(reverse=True)
    return candidates[0][1]


def _rehydrate(manifest: dict) -> tuple[object, dict, dict]:
    """Rebuild the (result, pay_by_id, roster) inputs from a manifest dict."""
    result_dict = dict(manifest["result"])
    employee_payments = [SimpleNamespace(**p) for p in result_dict.get("employee_payments", [])]
    result_dict["employee_payments"] = employee_payments
    result = SimpleNamespace(**result_dict)
    pay_by_id = {str(p.beneficiary_id): p for p in employee_payments}
    roster = manifest["roster"]
    return result, pay_by_id, roster


def generate_from_manifest(manifest_path: Path, *, workers: int | None = None) -> dict:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema") != "payroll-deferred-documents/v1":
        raise ValueError(f"Unexpected manifest schema: {manifest.get('schema')!r}")

    pack = Path(manifest.get("evidence_pack_dir") or manifest_path.parent)
    if not pack.exists():
        pack = manifest_path.parent

    result, pay_by_id, roster = _rehydrate(manifest)
    kwargs = manifest.get("paypack_kwargs", {})

    env = dict(os.environ)
    if workers and workers > 0:
        env["PAYROLL_PAYPACK_WORKERS"] = str(workers)

    payments_index = generate_per_payment_paypacks(
        pack,
        roster,
        result,
        pay_by_id,
        primary_entity=kwargs.get("primary_entity", "Kore Collective (Pty) Ltd"),
        primary_account=kwargs.get("primary_account", ""),
        primary_vault=kwargs.get("primary_vault", ""),
        corridor_vault=kwargs.get("corridor_vault", ""),
        env=env,
    )
    (pack / "payments_index.json").write_text(
        json.dumps(payments_index, indent=2), encoding="utf-8"
    )
    return {
        "ok": True,
        "manifest": str(manifest_path),
        "evidencePackDir": str(pack),
        "paymentsRoot": payments_index.get("paymentsRoot"),
        "paymentCount": payments_index.get("paymentCount"),
        "runbookId": manifest.get("runbook_id"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="generate-payroll-documents-after")
    parser.add_argument("--pack", default="", help="evidence pack directory containing deferred_documents.json")
    parser.add_argument("--manifest", default="", help="explicit path to deferred_documents.json")
    parser.add_argument("--workers", type=int, default=0, help="PayPack render concurrency (overrides PAYROLL_PAYPACK_WORKERS)")
    args = parser.parse_args()

    if args.manifest:
        manifest_path = Path(args.manifest)
    elif args.pack:
        manifest_path = Path(args.pack) / "deferred_documents.json"
    else:
        found = _find_latest_manifest()
        if not found:
            print(json.dumps({"ok": False, "error": "no deferred_documents.json manifest found"}, indent=2))
            return 2
        manifest_path = found

    if not manifest_path.is_file():
        print(json.dumps({"ok": False, "error": f"manifest not found: {manifest_path}"}, indent=2))
        return 2

    report = generate_from_manifest(manifest_path, workers=args.workers or None)
    print(json.dumps(report, indent=2))
    return 0 if report.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
