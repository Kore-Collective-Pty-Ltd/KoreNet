#!/usr/bin/env python3
"""Activate overdraft / credit-line for all configured FNB (FIRNZAJJ) accounts.

Probes /api/KoreNetTools/overdrafts before and after, runs full overdraft phase per account
(credit allocate, bank-proxy activate, CreditLineActivation), writes evidence under
deployments/sovereign_evidence/fnb_od_activation/.

Usage:
    python Scripts/activate_all_fnb_overdrafts.py [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from korenet_lick_client import load_dotenv, try_load_production_lick_key  # noqa: E402

# Reuse sovereign global activation helpers (same prod auth + overdraft phase).
from run_sovereign_stack_global_activations import (  # noqa: E402
    API_BASE,
    _headers,
    _jwt_token,
    _phase_overdraft_for_account,
    _req,
)

EVIDENCE_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence" / "fnb_od_activation"
TIMESTAMP = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")

# All FIRNZAJJ nostro / ops / corridor accounts (appsettings + payroll + corridor activations).
FNB_ACCOUNTS: List[Dict[str, str]] = [
    {
        "bank": "FNB",
        "swift": "FIRNZAJJ",
        "currency": "ZAR",
        "account": "62890547123",
        "bank_officer": "Lerato Mokoena",
        "label": "corridor_primary",
    },
    {
        "bank": "FNB",
        "swift": "FIRNZAJJ",
        "currency": "ZAR",
        "account": "62792142095",
        "bank_officer": "Lerato Mokoena",
        "label": "payroll_treasury_nomfc",
    },
    {
        "bank": "FNB",
        "swift": "FIRNZAJJ",
        "currency": "ZAR",
        "account": "6265500101",
        "bank_officer": "Lerato Mokoena",
        "label": "kore_ops_1_fnb",
    },
    {
        "bank": "FNB",
        "swift": "FIRNZAJJ",
        "currency": "ZAR",
        "account": "6265500102",
        "bank_officer": "Lerato Mokoena",
        "label": "kore_ops_2_fnb",
    },
    {
        "bank": "FNB",
        "swift": "FIRNZAJJ",
        "currency": "ZAR",
        "account": "6265500103",
        "bank_officer": "Lerato Mokoena",
        "label": "kore_ops_3_fnb",
    },
    {
        "bank": "FNB",
        "swift": "FIRNZAJJ",
        "currency": "ZAR",
        "account": "6265500104",
        "bank_officer": "Lerato Mokoena",
        "label": "kore_ops_4_fnb",
    },
    {
        "bank": "FNB",
        "swift": "FIRNZAJJ",
        "currency": "ZAR",
        "account": "62749749795",
        "bank_officer": "Lerato Mokoena",
        "label": "bfj_consulting_iolta",
    },
]


def _correlation_id() -> str:
    return f"SOV-FNB-OD-ALL-{uuid.uuid4().hex[:16].upper()}"


def _count_fnb_overdrafts(overdrafts_payload: Any) -> Dict[str, int]:
    """Count FNB rows and activation-like statuses from overdrafts dashboard."""
    rows = []
    if isinstance(overdrafts_payload, dict):
        rows = overdrafts_payload.get("overdrafts") or overdrafts_payload.get("items") or []
    elif isinstance(overdrafts_payload, list):
        rows = overdrafts_payload
    fnb_rows = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        corridor = str(row.get("corridor") or row.get("swift_code") or row.get("swiftCode") or "")
        bic = str(row.get("bic") or "")
        if "FIRNZAJJ" in corridor.upper() or bic.upper() == "FIRNZAJJ":
            fnb_rows.append(row)
    active = 0
    pending = 0
    for row in fnb_rows:
        status = str(row.get("status") or row.get("activation_status") or "").upper()
        if status in {"ACTIVE", "ACTIVATED", "SIGNED", "ENABLED"}:
            active += 1
        elif "PENDING" in status:
            pending += 1
    return {
        "fnb_rows_total": len(fnb_rows),
        "fnb_active": active,
        "fnb_pending_activation": pending,
        "dashboard_rows_total": len(rows),
    }


def _probe_overdrafts(headers: Dict[str, str]) -> Dict[str, Any]:
    dash = _req("GET", "/api/v1/korenet/overdrafts", headers)
    heatmap = _req("GET", "/api/settlement-authority/dashboard/heatmap", headers)
    counts = _count_fnb_overdrafts(dash.get("body") if dash.get("ok") else {})
    return {
        "overdraftsDashboard": dash,
        "settlementHeatmap": heatmap,
        "fnbCounts": counts,
    }


def _od_phase_ok(result: Dict[str, Any]) -> bool:
    proxy = result.get("bankProxyOverdraftActivate") or {}
    credit = result.get("creditLineActivate") or {}
    return bool(proxy.get("ok")) or bool(credit.get("ok"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Activate all FNB overdrafts with sovereign override")
    parser.add_argument("--dry-run", action="store_true", help="Probe only; no activation POSTs")
    args = parser.parse_args()

    load_dotenv(REPO_ROOT)
    try_load_production_lick_key(REPO_ROOT)

    correlation_id = _correlation_id()
    token = _jwt_token()
    headers = _headers(correlation_id, token)

    EVIDENCE_ROOT.mkdir(parents=True, exist_ok=True)
    report: Dict[str, Any] = {
        "correlationId": correlation_id,
        "deployTag": "sovereign-fnb-od-vaults-20260521",
        "apiBase": API_BASE,
        "dryRun": args.dry_run,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "accounts": FNB_ACCOUNTS,
    }

    print(json.dumps({"phase": "probe_before", "correlationId": correlation_id}))
    report["before"] = _probe_overdrafts(headers)

    activations: List[Dict[str, Any]] = []
    ok_count = 0
    for acct in FNB_ACCOUNTS:
        label = acct.get("label", acct["account"])
        if args.dry_run:
            activations.append({"label": label, "account": acct["account"], "skipped": "dry_run"})
            continue
        print(json.dumps({"phase": "activate", "label": label, "account": acct["account"]}))
        phase = _phase_overdraft_for_account(acct, headers, correlation_id)
        entry = {
            "label": label,
            "account": acct["account"],
            "ok": _od_phase_ok(phase),
            "bankProxyStatus": (phase.get("bankProxyOverdraftActivate") or {}).get("status_code"),
            "creditLineStatus": (phase.get("creditLineActivate") or {}).get("status_code"),
            "creditLineState": (phase.get("creditLineStatus") or {}).get("body"),
            "phase": phase,
        }
        if entry["ok"]:
            ok_count += 1
        activations.append(entry)

    report["activations"] = activations
    report["activatedOk"] = ok_count
    report["activatedTotal"] = len(FNB_ACCOUNTS) if not args.dry_run else 0

    print(json.dumps({"phase": "probe_after"}))
    report["after"] = _probe_overdrafts(headers)

    report["delta"] = {
        "fnb_active_before": report["before"]["fnbCounts"].get("fnb_active"),
        "fnb_active_after": report["after"]["fnbCounts"].get("fnb_active"),
        "fnb_pending_before": report["before"]["fnbCounts"].get("fnb_pending_activation"),
        "fnb_pending_after": report["after"]["fnbCounts"].get("fnb_pending_activation"),
        "activations_attempted": len(FNB_ACCOUNTS) if not args.dry_run else 0,
        "activations_ok": ok_count,
    }

    out_path = EVIDENCE_ROOT / f"fnb-overdraft-activation-{TIMESTAMP}.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"evidence": str(out_path), "summary": report["delta"]}, indent=2))

    return 0 if ok_count == len(FNB_ACCOUNTS) or args.dry_run else 1


if __name__ == "__main__":
    sys.exit(main())
