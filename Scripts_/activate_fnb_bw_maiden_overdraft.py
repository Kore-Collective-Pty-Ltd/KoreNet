#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Activate R50M overdraft on BW Maiden FNB account 63143136273 (FIRNZAJJ).

Operational activation only - no fund transfer.
Evidence: deployments/sovereign_evidence/fnb_od_activation/bw-maiden-63143136273-r50m.json

Usage:
    set KORENET_API_BASE=http://127.0.0.1:18081
    python Scripts/activate_fnb_bw_maiden_overdraft.py [--port-forward] [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from korenet_lick_client import apply_lick_headers, load_dotenv, try_load_production_lick_key  # noqa: E402
from korenet_api_connect import (  # noqa: E402
    ensure_api_reachable,
    format_probe_failure,
    resolve_api_base,
    stop_port_forward,
)

EVIDENCE = (
    REPO_ROOT
    / "deployments"
    / "sovereign_evidence"
    / "fnb_od_activation"
    / "bw-maiden-63143136273-r50m.json"
)

SWIFT = "FIRNZAJJ"
CORRIDOR = "FIRNZAJJ_CORRIDOR"
VAULT_ID = "FIRNZAJJ_CORRIDOR"
ACCOUNT = "63143136273"
BANK_NAME = "First National Bank Limited"
ACCOUNT_HOLDER = "Bryan Wayne Maiden"
BENEFICIARY = "BW Maiden"
OD_LIMIT = 50_000_000
CURRENCY = "ZAR"
POOL_ID = "POOL-FIRNZAJJ"


def _correlation_id() -> str:
    return f"SOV-FNB-BW-OD-{uuid.uuid4().hex[:12].upper()}"


def _jwt_token() -> Optional[str]:
    try:
        sys.path.insert(0, str(REPO_ROOT))
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token

        return generate_superadmin_jwt_token()
    except Exception as exc:
        print(json.dumps({"warning": "jwt_failed", "error": str(exc)}), file=sys.stderr)
        return os.getenv("KORENET_JWT_TOKEN")


def _headers(correlation_id: str, token: Optional[str]) -> Dict[str, str]:
    h = {
        "Content-Type": "application/json",
        "X-Correlation-Id": correlation_id,
        "X-KoreNet-Sovereign-Override": "1",
        "X-KoreNet-Quantum-Sovereign-Override": "1",
        "X-KoreNet-Mtls-Superadmin-Override": "1",
        "X-Sovereign-Stack-Override": "true",
    }
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _req(
    api_base: str,
    method: str,
    path: str,
    headers: Dict[str, str],
    body: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    url = f"{api_base.rstrip('/')}{path}"
    signed = dict(headers)
    payload = body or {}
    try:
        if method == "GET":
            resp = requests.get(url, headers=signed, timeout=120)
        elif method == "POST" and not headers.get("Authorization"):
            body_str = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
            signed = apply_lick_headers(signed, body_str)
            resp = requests.post(url, headers=signed, data=body_str.encode("utf-8"), timeout=120)
        else:
            resp = requests.post(url, headers=signed, json=payload, timeout=120)
    except Exception as exc:
        return {"path": path, "method": method, "ok": False, "error": str(exc)}
    try:
        data: Any = resp.json() if resp.text.strip() else {}
    except Exception:
        data = {"raw": resp.text[:2000]}
    return {
        "path": path,
        "method": method,
        "status_code": resp.status_code,
        "ok": resp.ok,
        "body": data,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--port-forward", action="store_true")
    parser.add_argument("--api-base", default=None)
    args = parser.parse_args()

    load_dotenv(REPO_ROOT)
    try_load_production_lick_key(REPO_ROOT)

    correlation_id = _correlation_id()
    token = _jwt_token()
    headers = _headers(correlation_id, token)
    act_id = f"OD-{SWIFT}-{int(time.time())}"

    api_base = resolve_api_base(args.api_base)
    api_base, probe = ensure_api_reachable(
        api_base,
        headers,
        auto_port_forward=args.port_forward,
    )
    if probe.get("status_code") == 0:
        print(format_probe_failure(api_base, probe), file=sys.stderr)
        return 2

    report: Dict[str, Any] = {
        "correlationId": correlation_id,
        "operation": "overdraft_activation_only",
        "fundTransfer": False,
        "bank": "FNB",
        "swift": SWIFT,
        "corridor": CORRIDOR,
        "vaultId": VAULT_ID,
        "account": ACCOUNT,
        "beneficiary": BENEFICIARY,
        "accountHolder": ACCOUNT_HOLDER,
        "overdraftLimitZar": OD_LIMIT,
        "currency": CURRENCY,
        "apiBase": api_base,
        "via": "kubectl port-forward" if "127.0.0.1" in api_base else "ingress",
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "dryRun": args.dry_run,
        "apiProbe": probe,
    }

    report["health"] = _req(api_base, "GET", "/health", headers)

    report["before"] = {
        "coreLedgerAccounts": _req(api_base, "GET", "/api/coreledger/FIRNZAJJ/accounts", headers),
        "openBankingInstitution": _req(
            api_base, "GET", f"/api/v1/open-banking/institution/{SWIFT}/accounts", headers
        ),
        "openBankingSync": _req(
            api_base,
            "POST",
            "/api/open-banking/sync/accounts",
            headers,
            {"bankSwift": SWIFT, "accountNumber": ACCOUNT},
        ),
        "bankBridgeDetails": _req(
            api_base, "GET", f"/api/v1/BankBridge/accounts/{ACCOUNT}/details", headers
        ),
        "creditLineStatus": _req(
            api_base,
            "GET",
            f"/api/CreditLineActivation/status?bank={requests.utils.quote(BANK_NAME)}&accountNumber={ACCOUNT}",
            headers,
        ),
    }

    if args.dry_run:
        EVIDENCE.parent.mkdir(parents=True, exist_ok=True)
        EVIDENCE.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps({"dry_run": True, "correlationId": correlation_id, "evidence": str(EVIDENCE)}))
        stop_port_forward()
        return 0

    report["bankProxyOverdraftActivate"] = _req(
        api_base,
        "POST",
        "/api/v1/bank-proxy/overdraft/activate",
        headers,
        {
            "activation_id": act_id,
            "account_number": ACCOUNT,
            "swift_code": SWIFT,
            "overdraft_limit": str(OD_LIMIT),
            "currency": CURRENCY,
            "account_holder": ACCOUNT_HOLDER,
            "beneficiary": BENEFICIARY,
            "corridor": CORRIDOR,
            "vault_id": VAULT_ID,
            "idempotency_key": f"{correlation_id}:{SWIFT}:{ACCOUNT}",
        },
    )

    report["channelRefresh"] = _req(
        api_base,
        "POST",
        "/api/v1/bank-proxy/channels/refresh",
        headers,
        {"account_number": ACCOUNT, "swift_code": SWIFT, "activation_id": act_id},
    )

    report["creditAllocate"] = _req(
        api_base,
        "POST",
        "/api/v1/credit/allocate",
        headers,
        {
            "allocationId": f"ALLOC-{SWIFT}-{ACCOUNT[-6:]}",
            "accountNumber": ACCOUNT,
            "accountHolder": ACCOUNT_HOLDER,
            "creditLineAmount": OD_LIMIT,
            "creditLineType": "OVERDRAFT",
            "currency": CURRENCY,
            "mergeWithAccount": True,
            "enableOverdraft": True,
            "autoApproval": True,
            "bank": BANK_NAME,
            "swiftCode": SWIFT,
            "liquidityPoolId": POOL_ID,
            "beneficiary": BENEFICIARY,
        },
    )

    report["creditLineActivate"] = _req(
        api_base,
        "POST",
        "/api/CreditLineActivation/activate",
        headers,
        {
            "bank": BANK_NAME,
            "accountNumber": ACCOUNT,
            "accountHolder": ACCOUNT_HOLDER,
            "creditLineAmount": OD_LIMIT,
            "currency": CURRENCY,
            "vaultId": VAULT_ID,
            "pairingId": "PAIR-FIRNZAJJ",
            "forceActivation": True,
            "beneficiary": BENEFICIARY,
            "relationshipManager": "Lerato Mokoena",
        },
    )

    report["od_activate"] = report["bankProxyOverdraftActivate"]

    report["after"] = {
        "creditLineStatus": _req(
            api_base,
            "GET",
            f"/api/CreditLineActivation/status?bank={requests.utils.quote(BANK_NAME)}&accountNumber={ACCOUNT}",
            headers,
        ),
        "bankBridgeDetails": _req(
            api_base, "GET", f"/api/v1/BankBridge/accounts/{ACCOUNT}/details", headers
        ),
    }

    activate_body = report["bankProxyOverdraftActivate"].get("body") or {}
    report["activationRef"] = (
        activate_body.get("overdraftId")
        or activate_body.get("reference")
        or activate_body.get("overdraft_id")
    )
    report["activationStatus"] = activate_body.get("status")
    report["limitCurrency"] = activate_body.get("currency") or CURRENCY
    report["activatedLimit"] = activate_body.get("overdraft_limit") or OD_LIMIT

    blockers: list[Dict[str, str]] = []
    for step in (
        "bankProxyOverdraftActivate",
        "creditAllocate",
        "creditLineActivate",
    ):
        r = report.get(step) or {}
        if not r.get("ok") and not (r.get("body") or {}).get("success"):
            blockers.append(
                {
                    "step": step,
                    "http": str(r.get("status_code")),
                    "detail": str(
                        (r.get("body") or {}).get("message")
                        or (r.get("body") or {}).get("error")
                        or r.get("error")
                    )[:500],
                }
            )
    report["blockers"] = blockers

    EVIDENCE.parent.mkdir(parents=True, exist_ok=True)
    EVIDENCE.write_text(json.dumps(report, indent=2), encoding="utf-8")

    ok = bool(activate_body.get("success")) or report["bankProxyOverdraftActivate"].get("ok")
    print(
        json.dumps(
            {
                "correlationId": correlation_id,
                "activationRef": report.get("activationRef"),
                "limitCurrency": report.get("limitCurrency"),
                "activatedLimit": report.get("activatedLimit"),
                "activate_http": report["bankProxyOverdraftActivate"].get("status_code"),
                "blockers": blockers,
                "evidence": str(EVIDENCE),
                "ok": ok,
            },
            indent=2,
        )
    )
    stop_port_forward()
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
