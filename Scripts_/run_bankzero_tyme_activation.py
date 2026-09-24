#!/usr/bin/env python3
"""Activate Bank Zero (ZERMZAJJ) and TymeBank (CBZAZAJJ) on sovereign stack.

Per bank: provision/global, open-banking sync, bank-registration register/pair,
signoff-batch 8/8, orchestrate-all 10/10, od_activate where applicable.
Evidence: deployments/sovereign_evidence/global_bic_activation/{SWIFT}/
           deployments/sovereign_evidence/signoff_overrides/{SWIFT}/
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

import run_global_bic_worker1_activation as w1  # noqa: E402
import run_sovereign_stack_global_activations as sga  # noqa: E402
from korenet_lick_client import load_dotenv, try_load_production_lick_key  # noqa: E402
from run_sovereign_stack_global_activations import _phase_overdraft_for_account  # noqa: E402

EVIDENCE_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence" / "global_bic_activation"
SIGNOFF_OVERRIDE_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence" / "signoff_overrides"

BANKS: List[Dict[str, str]] = [
    {
        "bank": "Bank Zero Mutual Bank",
        "swift": "ZERMZAJJ",
        "corridor": "ZERMZAJJ_CORRIDOR",
        "account": "8880001001",
        "currency": "ZAR",
        "jurisdiction": "SARB",
        "slug": "bank-zero",
        "nostroId": "ZERMZAJJ_CORRIDOR",
    },
    {
        "bank": "TymeBank Limited",
        "swift": "CBZAZAJJ",
        "corridor": "CBZAZAJJ_CORRIDOR",
        "account": "6789101001",
        "currency": "ZAR",
        "jurisdiction": "SARB",
        "slug": "tyme-bank",
        "nostroId": "CBZAZAJJ_CORRIDOR",
    },
]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _mirror_signoff_override(swift: str) -> None:
    src = EVIDENCE_ROOT / swift / "signoff_batch_summary.json"
    if not src.exists():
        return
    dest_dir = SIGNOFF_OVERRIDE_ROOT / swift
    dest_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest_dir / "signoff_batch_summary.json")


def process_bank_with_od(bank: Dict[str, str], token: str | None) -> Dict[str, Any]:
    entry = w1.process_bank(bank, token)
    entry["worker"] = "bankzero-tyme"
    correlation_id = entry["correlationId"]
    headers = w1._headers(correlation_id, token)
    od = _phase_overdraft_for_account(
        {
            "account": bank["account"],
            "swift": bank["swift"],
            "currency": bank["currency"],
            "bank": bank["bank"],
        },
        headers,
        correlation_id,
    )
    entry["odActivate"] = od
    credit_alloc = od.get("creditAllocate") or {}
    od_ok = credit_alloc.get("ok") or (credit_alloc.get("status_code") == 200)
    entry["httpMatrix"]["od_activate"] = 200 if od_ok else credit_alloc.get("status_code", 500)
    if not od_ok:
        entry["blockers"].append({"step": "od_activate", "detail": od})
    w1._write_evidence(bank["swift"], "signoff_batch_summary.json", entry)
    _mirror_signoff_override(bank["swift"])
    return entry


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--correlation-prefix", default="SOV-BANKZERO-TYME-20260521")
    parser.add_argument("--skip-deploy", action="store_true", default=True)
    parser.add_argument("--deploy-tag", default="sovereign-bankzero-tyme-20260521")
    parser.add_argument("--swift", default="", help="Single SWIFT only")
    parser.add_argument("--no-parallel", action="store_true")
    parser.add_argument("--api-base", default=os.getenv("KORENET_API_BASE", "https://api.korenet.cloud"))
    args = parser.parse_args()

    api_base = args.api_base.rstrip("/")
    w1.API_BASE = api_base
    sga.API_BASE = api_base
    w1.BANKS = BANKS

    load_dotenv(REPO_ROOT)
    try_load_production_lick_key(REPO_ROOT)
    token = w1._jwt_token()
    if not token:
        print("[AUTH] WARNING: No JWT", file=sys.stderr)

    banks = BANKS
    if args.swift:
        banks = [b for b in BANKS if b["swift"].upper() == args.swift.upper()]
        if not banks:
            print(f"Unknown swift: {args.swift}", file=sys.stderr)
            return 1

    if banks and not args.skip_deploy:
        h = w1._headers(f"{args.correlation_prefix}-probe", token)
        batch_probe = w1._req(
            "POST",
            f"/api/v1/sovereign/emergency-payroll/integration/{banks[0]['swift']}/signoff-batch",
            h,
            {"correlationId": f"{args.correlation_prefix}-probe", "attestedBy": "probe"},
        )
        if batch_probe.get("status_code") == 500:
            deploy_script = REPO_ROOT / "Scripts" / "deploy_sovereign_global_stack.ps1"
            if deploy_script.exists():
                print(f"[DEPLOY] batch 500 - deploying tag {args.deploy_tag}", file=sys.stderr)
                subprocess.call(
                    [
                        "powershell",
                        "-NoProfile",
                        "-ExecutionPolicy",
                        "Bypass",
                        "-File",
                        str(deploy_script),
                        "-Tag",
                        args.deploy_tag,
                    ],
                    cwd=str(REPO_ROOT),
                )

    results: List[Dict[str, Any]] = []
    if args.no_parallel:
        for bank in banks:
            results.append(process_bank_with_od(bank, token))
    else:
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = {pool.submit(process_bank_with_od, bank, token): bank for bank in banks}
            for fut in as_completed(futures):
                results.append(fut.result())

    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    master = {
        "title": "Bank Zero + TymeBank sovereign activation",
        "deployTag": args.deploy_tag,
        "generatedAt": _utc_now(),
        "apiBase": w1.API_BASE,
        "correlationPrefix": args.correlation_prefix,
        "swiftCodes": [b["swift"] for b in banks],
        "banks": results,
        "matrix": {
            r["swift"]: {
                "signoffGates": f"{r.get('signoffCount')}/8",
                "gateMatrix": r.get("gateMatrix"),
                "orchestrate": f"{r.get('orchestratePhasesOk')}/{r.get('orchestratePhasesTotal')}",
                "allHumanSigned": r.get("allHumanSigned"),
                "blockers": r.get("blockers") or [],
            }
            for r in results
        },
    }
    master_path = EVIDENCE_ROOT / f"bankzero_tyme_activation_{ts}.json"
    master_path.parent.mkdir(parents=True, exist_ok=True)
    master_path.write_text(json.dumps(master, indent=2), encoding="utf-8")

    print(json.dumps(master["matrix"], indent=2))
    print(f"\nMaster: {master_path}", file=sys.stderr)

    failed = any(r.get("blockers") for r in results)
    return 0 if not failed else 2


if __name__ == "__main__":
    raise SystemExit(main())
