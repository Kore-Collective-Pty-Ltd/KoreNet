#!/usr/bin/env python3
"""Seed open-banking accounts for corridor banks on production.

Per SWIFT: GET institution accounts (before), POST open-banking/sync/accounts,
GET institution accounts (after). Evidence under deployments/sovereign_evidence/openbanking_seed/.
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
from korenet_lick_client import apply_lick_headers, load_dotenv, try_load_production_lick_key  # noqa: E402

DEFAULT_SWIFTS = [
    "SBZAZAJJ",
    "FIRNZAJJ",
    "ABSAZAJJ",
    "CITIUS33",
    "IVESZAJJ",
    "CHASUS33",
    "MSNYUS33",
]

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
EVIDENCE_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence" / "openbanking_seed"
VERIFY_SSL = os.getenv("KORENET_VERIFY_SSL", "1").strip().lower() not in ("0", "false", "no")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _headers(correlation_id: str) -> Dict[str, str]:
    return {
        "Content-Type": "application/json",
        "X-Correlation-Id": correlation_id,
        "X-KoreNet-Sovereign-Override": "1",
        "X-KoreNet-Quantum-Sovereign-Override": "1",
        "X-KoreNet-Mtls-Superadmin-Override": "1",
        "X-Sovereign-Stack-Override": "1",
    }


def _account_count(body: Any) -> int:
    if not isinstance(body, dict):
        return 0
    accounts = body.get("accounts") or body.get("Accounts") or body.get("data") or []
    if isinstance(accounts, dict):
        accounts = list(accounts.values())
    return len(accounts) if isinstance(accounts, list) else int(body.get("totalAccounts") or 0)


def _get(path: str, headers: Dict[str, str]) -> Dict[str, Any]:
    url = f"{API_BASE}{path}"
    signed = apply_lick_headers(dict(headers), "{}")
    try:
        resp = requests.get(url, headers=signed, timeout=180, verify=VERIFY_SSL)
        try:
            data: Any = resp.json() if resp.text.strip() else {}
        except Exception:
            data = {"raw": resp.text[:1200]}
        return {
            "path": path,
            "status_code": resp.status_code,
            "ok": resp.ok,
            "account_count": _account_count(data),
            "body": data,
        }
    except Exception as exc:
        return {"path": path, "ok": False, "error": str(exc), "account_count": 0}


def _sync(swift: str, headers: Dict[str, str]) -> Dict[str, Any]:
    path = "/api/open-banking/sync/accounts"
    url = f"{API_BASE}{path}"
    body = {"bankSwift": swift}
    body_str = json.dumps(body, separators=(",", ":"), ensure_ascii=False)
    signed = apply_lick_headers(dict(headers), body_str)
    try:
        resp = requests.post(
            url, headers=signed, data=body_str.encode("utf-8"), timeout=180, verify=VERIFY_SSL
        )
        try:
            data: Any = resp.json() if resp.text.strip() else {}
        except Exception:
            data = {"raw": resp.text[:1200]}
        sync_accounts = data.get("accounts") if isinstance(data, dict) else []
        sync_count = len(sync_accounts) if isinstance(sync_accounts, list) else 0
        return {
            "path": path,
            "status_code": resp.status_code,
            "ok": resp.ok,
            "sync_account_count": sync_count,
            "body": data,
        }
    except Exception as exc:
        return {"path": path, "ok": False, "error": str(exc)}


def seed_swift(swift: str, correlation_id: str) -> Dict[str, Any]:
    headers = _headers(correlation_id)
    inst_path = f"/api/v1/open-banking/institution/{swift}/accounts"
    entry: Dict[str, Any] = {
        "swift": swift,
        "correlationId": correlation_id,
        "timestamp": _utc_now(),
    }
    entry["accountsBefore"] = _get(inst_path, headers)
    entry["openBankingSync"] = _sync(swift, headers)
    entry["accountsAfter"] = _get(inst_path, headers)
    entry["accountCountBefore"] = entry["accountsBefore"].get("account_count", 0)
    entry["accountCountAfter"] = entry["accountsAfter"].get("account_count", 0)
    entry["institutionStatusAfter"] = entry["accountsAfter"].get("status_code")
    entry["success"] = (
        entry["accountsAfter"].get("status_code") == 200
        and entry["accountCountAfter"] > 0
        and entry["openBankingSync"].get("ok", False)
    )
    return entry


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed corridor open-banking accounts on prod")
    parser.add_argument("--swift", action="append", help="Limit to specific SWIFT(s)")
    parser.add_argument(
        "--include-ms",
        action="store_true",
        default=True,
        help="Include MSNYUS33 when configured (default: true)",
    )
    parser.add_argument("--skip-ms", action="store_true", help="Skip MSNYUS33")
    args = parser.parse_args()

    load_dotenv(REPO_ROOT)
    if not try_load_production_lick_key(REPO_ROOT):
        print(json.dumps({"error": "lick_key_unavailable"}), file=sys.stderr)
        return 2

    swifts = args.swift or list(DEFAULT_SWIFTS)
    if args.skip_ms:
        swifts = [s for s in swifts if s != "MSNYUS33"]

    master_cid = f"SOV-OB-SEED-ALL-{uuid.uuid4().hex[:12].upper()}"
    results: List[Dict[str, Any]] = []
    summary: Dict[str, int] = {}

    for swift in swifts:
        cid = f"{master_cid}-{swift}"
        entry = seed_swift(swift, cid)
        results.append(entry)
        summary[swift] = entry["accountCountAfter"]
        print(
            json.dumps(
                {
                    "swift": swift,
                    "before": entry["accountCountBefore"],
                    "after": entry["accountCountAfter"],
                    "status": entry["institutionStatusAfter"],
                    "sync_ok": entry["openBankingSync"].get("ok"),
                    "success": entry["success"],
                }
            )
        )

    EVIDENCE_ROOT.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    out_path = EVIDENCE_ROOT / f"corridor-openbanking-seed-{ts}.json"
    payload = {
        "correlationId": master_cid,
        "apiBase": API_BASE,
        "timestamp": _utc_now(),
        "accountCountBySwift": summary,
        "results": results,
    }
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps({"evidence": str(out_path), "accountCountBySwift": summary}, indent=2))

    failed = [r["swift"] for r in results if not r.get("success")]
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
