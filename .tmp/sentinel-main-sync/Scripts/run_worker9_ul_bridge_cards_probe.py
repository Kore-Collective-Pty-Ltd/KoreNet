#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Worker 9/10: Per all global-activation nostro corridors -
UL bridge sync/bridge/reconcile/run-all (target degraded_ok);
cards fund (target DEGRADED_READY); probe all 13 nostro corridors.

Evidence: deployments/sovereign_evidence/global_bic_activation/worker9/
"""
from __future__ import annotations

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

from korenet_lick_client import load_dotenv as _load_dotenv  # noqa: E402
from korenet_lick_client import try_load_production_lick_key  # noqa: E402
from run_sovereign_stack_global_activations import (  # noqa: E402
    DEFAULT_NOSTRO_ACCOUNTS,
    _vault_id,
)

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
VERIFY_SSL = os.getenv("KORENET_VERIFY_SSL", "1").strip().lower() not in ("0", "false", "no")
BRIDGE_VERBS = ["sync", "bridge", "reconcile", "run-all"]
EVIDENCE_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence" / "global_bic_activation" / "worker9"
TIMESTAMP = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")

# Standard 13-nostro probe set (excludes Morgan Stanley - worker 2 scope)
PROBE_13_SWIFTS = {
    "CHASUS33", "CITIUS33", "HSBCHKHH", "BARCGB22", "BKCHCNBJ",
    "IVESZAJJ", "SBZAZAJJ", "CABLZAJJ", "FIRNZAJJ", "ABSAZAJJ",
    "EABORAED", "BPMOIT22", "ABNGZAJJ",
}


def _correlation_id() -> str:
    return f"SOV-W9-{uuid.uuid4().hex[:16].upper()}"


def _jwt_token() -> Optional[str]:
    try:
        sys.path.insert(0, str(REPO_ROOT))
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token

        return generate_superadmin_jwt_token()
    except Exception as exc:
        print(json.dumps({"warning": "jwt_generation_failed", "error": str(exc)}))
        return os.getenv("KORENET_JWT_TOKEN")


def _headers(correlation_id: str, token: Optional[str]) -> Dict[str, str]:
    h = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-Correlation-Id": correlation_id,
        "X-KoreNet-Sovereign-Override": "1",
        "X-KoreNet-Quantum-Sovereign-Override": "1",
        "X-KoreNet-Mtls-Superadmin-Override": "1",
        "X-Sovereign-Stack-Override": "1",
    }
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _req(
    method: str,
    path: str,
    headers: Dict[str, str],
    body: Optional[Dict[str, Any]] = None,
    timeout: int = 90,
) -> Dict[str, Any]:
    url = f"{API_BASE}{path}"
    try:
        if method == "GET":
            resp = requests.get(url, headers=headers, timeout=timeout, verify=VERIFY_SSL)
        else:
            resp = requests.post(url, headers=headers, json=body or {}, timeout=timeout, verify=VERIFY_SSL)
        try:
            data: Any = resp.json() if resp.text.strip() else {}
        except Exception:
            data = {"raw": resp.text[:800]}
        return {
            "path": path,
            "method": method,
            "status_code": resp.status_code,
            "ok": resp.ok,
            "body": data,
        }
    except Exception as exc:
        return {"path": path, "method": method, "ok": False, "error": str(exc)}


def _ul_status(result: Dict[str, Any]) -> str:
    body = result.get("body") or {}
    if not isinstance(body, dict):
        return ""
    if body.get("status"):
        return str(body["status"])
    if body.get("success") is True:
        return "ok"
    return ""


def _ul_verb_pass(result: Dict[str, Any], verb: str) -> bool:
    if not result.get("ok"):
        return False
    status = _ul_status(result)
    if verb == "run-all":
        return status in ("degraded_ok", "RUN_ALL_COMPLETE", "ok")
    return status in ("degraded_ok", "ok", "healthy", "")


def _cards_fund_status(result: Dict[str, Any]) -> str:
    body = result.get("body") or {}
    if isinstance(body, dict):
        return str(body.get("status") or "")
    return ""


def _card_id(swift: str, account: str) -> str:
    return f"CARD-{swift}-{account[-6:]}"


def probe_corridor(
    acct: Dict[str, str],
    base_headers: Dict[str, str],
    master_cid: str,
) -> Dict[str, Any]:
    swift = acct["swift"].upper()
    account = acct["account"]
    currency = acct["currency"]
    vault_id = _vault_id(swift)
    corridor_cid = f"{master_cid}-{swift}"
    h = {**base_headers, "X-Correlation-Id": corridor_cid}

    bridge_body = {
        "correlationId": corridor_cid,
        "koreId": vault_id,
        "uetr": f"ULB-{corridor_cid}",
        "vaultId": vault_id,
        "ledgerId": "LEDGER-SETTLEMENTS",
        "chainId": "KORECHAIN-MAIN",
        "paymentId": f"PAY-{swift}-{corridor_cid[:8]}",
    }

    ul: Dict[str, Any] = {}
    ul_raw: Dict[str, Dict[str, Any]] = {}
    for verb in BRIDGE_VERBS:
        r = _req("POST", f"/api/v1/universal-ledger/blockchain-bridge/{verb}", h, bridge_body)
        ul_raw[verb] = r
        ul[verb] = {
            "http": r.get("status_code"),
            "ok": r.get("ok"),
            "status": _ul_status(r),
            "error": r.get("error"),
        }

    card_id = _card_id(swift, account)
    fund = _req(
        "POST",
        "/api/cards/orchestrate/fund",
        h,
        {"cardId": card_id, "vaultId": vault_id, "amount": 1.0, "currency": currency},
    )
    fund_status = _cards_fund_status(fund)

    ul_ok = all(_ul_verb_pass(ul_raw[v], v) for v in BRIDGE_VERBS)
    cards_ok = fund.get("ok") and fund_status in ("DEGRADED_READY", "FUNDED")

    return {
        "swift": swift,
        "bank": acct["bank"],
        "currency": currency,
        "vaultId": vault_id,
        "cardId": card_id,
        "correlationId": corridor_cid,
        "ulBridge": ul,
        "ulBridgeAllDegradedOk": ul_ok,
        "cardsFund": {
            "http": fund.get("status_code"),
            "ok": fund.get("ok"),
            "status": fund_status,
            "error": fund.get("error"),
        },
        "cardsFundDegradedReady": cards_ok,
        "corridorOk": ul_ok and cards_ok,
    }


def main() -> int:
    _load_dotenv(REPO_ROOT)
    try_load_production_lick_key(REPO_ROOT)

    master_cid = _correlation_id()
    token = _jwt_token()
    base_headers = _headers(master_cid, token)

    all_accounts = DEFAULT_NOSTRO_ACCOUNTS
    probe_accounts = [a for a in all_accounts if a["swift"].upper() in PROBE_13_SWIFTS]

    EVIDENCE_ROOT.mkdir(parents=True, exist_ok=True)
    results: List[Dict[str, Any]] = []

    for idx, acct in enumerate(all_accounts, 1):
        swift = acct["swift"]
        print(f"[{idx}/{len(all_accounts)}] {swift} UL bridge + cards fund ...", flush=True)
        row = probe_corridor(acct, base_headers, master_cid)
        results.append(row)
        per_path = EVIDENCE_ROOT / swift / f"worker9-{TIMESTAMP}.json"
        per_path.parent.mkdir(parents=True, exist_ok=True)
        per_path.write_text(json.dumps(row, indent=2), encoding="utf-8")
        ul_parts = ", ".join(f"{v}={row['ulBridge'][v]['status']}" for v in BRIDGE_VERBS)
        print(
            f"  UL: {ul_parts} | fund={row['cardsFund']['status']} | ok={row['corridorOk']}",
            flush=True,
        )

    probe_rows = [r for r in results if r["swift"] in PROBE_13_SWIFTS]
    summary = {
        "worker": "9/10",
        "title": "UL bridge + cards fund per global activation corridor",
        "correlationId": master_cid,
        "apiBase": API_BASE,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "totalCorridors": len(all_accounts),
        "probe13Nostro": len(probe_rows),
        "corridorsOk": sum(1 for r in results if r["corridorOk"]),
        "probe13Ok": sum(1 for r in probe_rows if r["corridorOk"]),
        "ulBridgeDegradedOk": sum(1 for r in results if r["ulBridgeAllDegradedOk"]),
        "cardsFundDegradedReady": sum(1 for r in results if r["cardsFundDegradedReady"]),
        "corridors": [
            {
                "swift": r["swift"],
                "vaultId": r["vaultId"],
                "ulBridgeAllDegradedOk": r["ulBridgeAllDegradedOk"],
                "cardsFundDegradedReady": r["cardsFundDegradedReady"],
                "corridorOk": r["corridorOk"],
                "ulBridge": {v: r["ulBridge"][v]["status"] for v in BRIDGE_VERBS},
                "cardsFundStatus": r["cardsFund"]["status"],
            }
            for r in results
        ],
    }

    report_path = EVIDENCE_ROOT / f"worker9-ul-cards-{TIMESTAMP}.json"
    report_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"\nEvidence: {report_path}")

    probe_ok = summary["probe13Ok"] == 13
    all_ok = summary["corridorsOk"] == len(all_accounts)
    return 0 if probe_ok and all_ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
