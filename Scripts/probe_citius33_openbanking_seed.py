#!/usr/bin/env python3
"""Probe + seed CITIUS33 open-banking accounts on production KoreNet API."""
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

from korenet_lick_client import apply_lick_headers  # noqa: E402

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
SWIFT = "CITIUS33"
VAULT_ID = "CITIUS33_CORRIDOR"
TIMESTAMP = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
EVIDENCE_DIR = REPO_ROOT / "deployments" / "sovereign_evidence" / "citi_openbanking_seed"
EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)


def _correlation_id() -> str:
    return f"SOV-CITI-OB-SEED-{uuid.uuid4().hex[:12].upper()}"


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
    timeout: int = 120,
) -> Dict[str, Any]:
    url = f"{API_BASE}{path}"
    signed = dict(headers)
    if not headers.get("Authorization"):
        if body is not None:
            body_str = json.dumps(body, separators=(",", ":"), ensure_ascii=False)
            signed = apply_lick_headers(signed, body_str)
        else:
            signed = apply_lick_headers(signed, "{}")

    try:
        if method == "GET":
            resp = requests.get(url, headers=signed, timeout=timeout)
        else:
            payload = body or {}
            if not headers.get("Authorization"):
                body_str = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
                resp = requests.post(url, headers=signed, data=body_str.encode("utf-8"), timeout=timeout)
            else:
                resp = requests.post(url, headers=signed, json=payload, timeout=timeout)
        try:
            data: Any = resp.json() if resp.text.strip() else {}
        except Exception:
            data = {"raw": resp.text[:1200]}
        accounts = []
        if isinstance(data, dict):
            accounts = data.get("accounts") or data.get("Accounts") or []
        return {
            "path": path,
            "method": method,
            "status_code": resp.status_code,
            "ok": 200 <= resp.status_code < 300,
            "account_count": len(accounts) if isinstance(accounts, list) else 0,
            "account_ids": [
                (a.get("accountId") or a.get("AccountId") or a.get("account_id"))
                for a in accounts
                if isinstance(a, dict)
            ][:30],
            "body": data,
        }
    except Exception as exc:
        return {
            "path": path,
            "method": method,
            "status_code": 0,
            "ok": False,
            "error": str(exc),
        }


def main() -> int:
    cid = _correlation_id()
    token = _jwt_token()
    h = _headers(cid, token)

    probe_paths = [
        ("GET", f"/api/v1/open-banking/{SWIFT}/accounts"),
        ("GET", f"/api/v1/open-banking/institution/{SWIFT}/accounts"),
        ("GET", f"/api/open-banking/{SWIFT}/accounts"),
        ("GET", f"/api/open-banking/institution/{SWIFT}/accounts"),
        ("GET", "/api/CoreLedger/accounts"),
    ]

    print(f"=== CITIUS33 open-banking seed probe @ {API_BASE} ===")
    print(f"correlationId={cid}")

    before: List[Dict[str, Any]] = []
    for method, path in probe_paths:
        r = _req(method, path, h)
        before.append(r)
        print(f"{method} {path} -> {r['status_code']} accounts={r.get('account_count', 0)}")

    provision_body = {
        "correlationId": cid,
        "entityId": "SOV-CITIUS33-10958274",
        "koreId": VAULT_ID,
        "uetr": f"UETR-{cid}",
        "kipSessionId": f"KIP-{SWIFT}-{cid[:8]}",
        "applicationId": f"APP-{SWIFT}",
        "bankApplicationId": f"APP-{SWIFT}",
        "swiftCode": SWIFT,
        "bic": SWIFT,
    }

    ob_sync = _req("POST", "/api/open-banking/sync/accounts", h, {"bankSwift": SWIFT})
    provision = _req("POST", "/api/v1/sovereign/stack/provision/global", h, provision_body)
    print(f"POST /api/open-banking/sync/accounts -> {ob_sync['status_code']}")
    print(f"POST /api/v1/sovereign/stack/provision/global -> {provision['status_code']}")

    after: List[Dict[str, Any]] = []
    for method, path in probe_paths:
        r = _req(method, path, h)
        after.append(r)
        print(f"[after] {method} {path} -> {r['status_code']} accounts={r.get('account_count', 0)}")

    core_ledger_citi = []
    cl = next((x for x in after if x["path"] == "/api/CoreLedger/accounts"), None)
    if cl and isinstance(cl.get("body"), dict):
        accts = cl["body"].get("accounts") or cl["body"].get("Accounts") or []
        if isinstance(accts, list):
            core_ledger_citi = [
                a.get("accountId") or a.get("AccountId")
                for a in accts
                if isinstance(a, dict)
                and str(a.get("swiftCode") or a.get("SwiftCode") or "").upper() == SWIFT
            ]

    report = {
        "swift": SWIFT,
        "correlationId": cid,
        "apiBase": API_BASE,
        "timestamp": TIMESTAMP,
        "before": before,
        "actions": {"ob_sync": ob_sync, "provision_global": provision},
        "after": after,
        "coreLedgerCitiAccountIds": core_ledger_citi,
        "expectedCoreLedgerIds": [
            "KORE-OPS-1-CITI",
            "KORE-OPS-2-CITI",
            "KORE-OPS-3-CITI",
            "KORE-OPS-4-CITI",
            "SOV-CITIUS33-10958274",
            "CITI-NOSTRO-SOVEREIGN-20260521",
            "SOV-CITIUS33-VOSTRO",
        ],
    }

    out_path = EVIDENCE_DIR / f"citi-openbanking-seed-{TIMESTAMP}.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Evidence: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
