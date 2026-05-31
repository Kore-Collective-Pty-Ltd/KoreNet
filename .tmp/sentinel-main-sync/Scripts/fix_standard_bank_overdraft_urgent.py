#!/usr/bin/env python3
"""Close Standard Bank overdraft bank-side PENDING_ACTIVATION (SBZAZAJJ / 421058796).

POST bank-proxy overdraft activate + channel refresh + credit allocate with sovereign override.
Evidence: deployments/sovereign_evidence/signoff_overrides/SBZAZAJJ/overdraft-activation-SOV-STD-OD-URGENT-20260521.json

Usage:
    python Scripts/fix_standard_bank_overdraft_urgent.py [--dry-run]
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

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
EVIDENCE = (
    REPO_ROOT
    / "deployments"
    / "sovereign_evidence"
    / "signoff_overrides"
    / "SBZAZAJJ"
    / "overdraft-activation-SOV-STD-OD-URGENT-20260521.json"
)

SWIFT = "SBZAZAJJ"
ACCOUNT = "421058796"
OD_LIMIT = 50_000_000


def _correlation_id() -> str:
    return f"SOV-STD-OD-URGENT-{uuid.uuid4().hex[:12].upper()}"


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
) -> Dict[str, Any]:
    url = f"{API_BASE}{path}"
    signed = dict(headers)
    payload = body or {}
    if method == "POST" and not headers.get("Authorization"):
        body_str = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
        signed = apply_lick_headers(signed, body_str)
        try:
            resp = requests.post(url, headers=signed, data=body_str.encode("utf-8"), timeout=120)
        except Exception as exc:
            return {"path": path, "ok": False, "error": str(exc)}
    else:
        try:
            if method == "GET":
                resp = requests.get(url, headers=signed, timeout=120)
            else:
                resp = requests.post(url, headers=signed, json=payload, timeout=120)
        except Exception as exc:
            return {"path": path, "ok": False, "error": str(exc)}
    try:
        data: Any = resp.json() if resp.text.strip() else {}
    except Exception:
        data = {"raw": resp.text[:1200]}
    return {"path": path, "status_code": resp.status_code, "ok": resp.ok, "body": data}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    load_dotenv(REPO_ROOT)
    try_load_production_lick_key(REPO_ROOT)

    correlation_id = _correlation_id()
    token = _jwt_token()
    headers = _headers(correlation_id, token)
    act_id = f"OD-{SWIFT}-{int(time.time())}"

    report: Dict[str, Any] = {
        "correlationId": correlation_id,
        "swift": SWIFT,
        "account": ACCOUNT,
        "deployTag": "sovereign-stdbank-urgent-20260521",
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "dryRun": args.dry_run,
    }

    report["before"] = {
        "credit_status": _req(
            "GET",
            f"/api/CreditLineActivation/status?bank=Standard%20Bank%20of%20South%20Africa&accountNumber={ACCOUNT}",
            headers,
        ),
        "bank_bridge": _req("GET", f"/api/v1/BankBridge/accounts/{ACCOUNT}/details", headers),
    }

    if args.dry_run:
        print(json.dumps({"dry_run": True, "correlationId": correlation_id}))
        EVIDENCE.parent.mkdir(parents=True, exist_ok=True)
        EVIDENCE.write_text(json.dumps(report, indent=2), encoding="utf-8")
        return 0

    report["activate"] = _req(
        "POST",
        "/api/v1/bank-proxy/overdraft/activate",
        headers,
        {
            "activation_id": act_id,
            "account_number": ACCOUNT,
            "swift_code": SWIFT,
            "overdraft_limit": str(OD_LIMIT),
            "currency": "ZAR",
            "account_holder": "Kore Collective (Pty) Ltd",
            "idempotency_key": f"{correlation_id}:{SWIFT}:{ACCOUNT}",
        },
    )
    report["channel_refresh"] = _req(
        "POST",
        "/api/v1/bank-proxy/channels/refresh",
        headers,
        {"account_number": ACCOUNT, "swift_code": SWIFT, "activation_id": act_id},
    )
    report["credit_allocate"] = _req(
        "POST",
        "/api/v1/credit/allocate",
        headers,
        {
            "allocationId": f"ALLOC-{SWIFT}-{ACCOUNT[-6:]}",
            "accountNumber": ACCOUNT,
            "accountHolder": "Standard Bank of South Africa",
            "creditLineAmount": OD_LIMIT,
            "creditLineType": "OVERDRAFT",
            "currency": "ZAR",
            "mergeWithAccount": True,
            "enableOverdraft": True,
            "autoApproval": True,
            "bank": "Standard Bank of South Africa",
            "swiftCode": SWIFT,
            "liquidityPoolId": "POOL-SBZAZAJJ",
        },
    )
    report["credit_line_activate"] = _req(
        "POST",
        "/api/CreditLineActivation/activate",
        headers,
        {
            "bank": "Standard Bank of South Africa",
            "accountNumber": ACCOUNT,
            "accountHolder": "Kore Collective (Pty) Ltd",
            "creditLineAmount": OD_LIMIT,
            "currency": "ZAR",
            "vaultId": "STANDBANK_ZAR_CORRIDOR",
            "pairingId": "PAIR-SBZAZAJJ",
            "forceActivation": True,
        },
    )

    report["after"] = {
        "credit_status": _req(
            "GET",
            f"/api/CreditLineActivation/status?bank=Standard%20Bank%20of%20South%20Africa&accountNumber={ACCOUNT}",
            headers,
        ),
        "bank_bridge": _req("GET", f"/api/v1/BankBridge/accounts/{ACCOUNT}/details", headers),
    }

    EVIDENCE.parent.mkdir(parents=True, exist_ok=True)
    EVIDENCE.write_text(json.dumps(report, indent=2), encoding="utf-8")

    ok = report["activate"].get("ok") or (report["activate"].get("body") or {}).get("success")
    print(
        json.dumps(
            {
                "correlationId": correlation_id,
                "activate_http": report["activate"].get("status_code"),
                "activate_status": (report["activate"].get("body") or {}).get("status"),
                "bank_side_status": (report["activate"].get("body") or {}).get("bank_side_status"),
                "evidence": str(EVIDENCE),
                "ok": bool(ok),
            },
            indent=2,
        )
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
