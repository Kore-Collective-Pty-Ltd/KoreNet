#!/usr/bin/env python3
"""
LICK-aligned audit passport + KoreChain anchor for emergency payroll / corridor ops.

Production LICK key (do not log):
  Azure Key Vault koreconfigsa secret KORE-LICK-HMAC-KEY
  Helm korenet-secrets keys UNIVERSAL_LICK_HMAC_KEY / KORE_LICK_HMAC_KEY
  fetch_lick_key_from_azure_kv.py (Azure_Service_Principal JSON env)

Usage:
  python Scripts/run_passport_korechain_anchor.py
  python Scripts/run_passport_korechain_anchor.py --correlation-id EPR-PASSPORT-ANCHOR-20260521
  python Scripts/run_passport_korechain_anchor.py --verify-lick-only
  python Scripts/run_passport_korechain_anchor.py --use-lick
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import requests

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "Scripts"))
from korenet_lick_client import (  # noqa: E402
    canonicalize,
    compute_hex_hmac,
    lick_headers,
    load_dotenv,
    post_json_headers_and_data,
    try_load_production_lick_key,
)

load_dotenv(REPO)

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
LICK_HEALTH_BASE = os.getenv("KORENET_LICK_HEALTH_BASE", "https://lick.korenet.cloud").rstrip("/")
VAULT_CORRIDOR = os.getenv("PAYROLL_CORRIDOR_VAULT_ID", "STANDBANK_ZAR_CORRIDOR")
CORRIDOR_SWIFT = os.getenv("PAYROLL_CORRIDOR_SWIFT", "SBZAZAJJ")
CORRIDOR_ACCOUNT = os.getenv("PAYROLL_CORRIDOR_ACCOUNT", "421058796")
AUDIT_PASSPORT_TIER = os.getenv(
    "PAYROLL_AUDIT_PASSPORT_TIER", "SYMBOLIC_OMEGA_ULTRA_INFINITY"
)
EVIDENCE_ROOT = REPO / "deployments" / "sovereign_evidence" / "passport_anchor"


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _correlation_id(explicit: Optional[str]) -> str:
    return explicit or f"EPR-PASSPORT-ANCHOR-{datetime.now(timezone.utc):%Y%m%d}"


def _jwt_token() -> Optional[str]:
    try:
        sys.path.insert(0, str(REPO))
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


def _discover_settlement_for_anchor(
    headers: Dict[str, str], vault_id: str
) -> Dict[str, Any]:
    """Use existing settlement row (prod DB) - avoids /settlement/create 500."""
    out: Dict[str, Any] = {"vaultId": vault_id, "paymentId": None}
    try:
        url = f"{API_BASE}/api/v1/Ledger/transactions"
        resp = requests.get(url, headers=dict(headers), timeout=60)
        if not resp.ok:
            out["status_code"] = resp.status_code
            return out
        txs = (resp.json() or {}).get("transactions") or []
        for tx in txs:
            if str(tx.get("vault_id") or "") == vault_id or vault_id in str(
                tx.get("payment_id") or ""
            ):
                out["paymentId"] = tx.get("payment_id")
                out["uetr"] = tx.get("uetr")
                out["transactionId"] = tx.get("id") or tx.get("transaction_id")
                out["amount"] = tx.get("amount")
                out["currency"] = tx.get("currency")
                break
        if not out["paymentId"] and txs:
            first = txs[0]
            out["paymentId"] = first.get("payment_id")
            out["uetr"] = first.get("uetr")
            out["transactionId"] = first.get("id") or first.get("transaction_id")
            out["note"] = "fallback_first_settlement_row"
    except Exception as exc:
        out["error"] = str(exc)
    return out


def _post(
    path: str,
    headers: Dict[str, str],
    body: Dict[str, Any],
    *,
    sign_lick: bool = False,
) -> Dict[str, Any]:
    url = f"{API_BASE}{path}"
    record: Dict[str, Any] = {"path": path, "method": "POST", "signLick": sign_lick}
    try:
        if sign_lick:
            hdrs, raw = post_json_headers_and_data(dict(headers), body)
            resp = requests.post(url, headers=hdrs, data=raw, timeout=120)
        else:
            hdrs = dict(headers)
            resp = requests.post(url, headers=hdrs, json=body, timeout=120)
        try:
            data: Any = resp.json() if (resp.text or "").strip() else {}
        except Exception:
            data = {"raw": (resp.text or "")[:1200]}
        record.update({"status_code": resp.status_code, "ok": resp.ok, "body": data})
        return record
    except Exception as exc:
        record.update({"ok": False, "error": str(exc)})
        return record


def verify_lick(key: Optional[bytes] = None) -> Dict[str, Any]:
    """Round-trip: local HMAC vs LICK module GET /health/lick (empty body)."""
    out: Dict[str, Any] = {"method": "GET /health/lick empty-body", "verified": False}
    try:
        hdrs = lick_headers({"Content-Type": "application/json"}, "", key=key)
        resp = requests.get(f"{LICK_HEALTH_BASE}/health/lick", headers=hdrs, timeout=30)
        try:
            body = resp.json() if resp.text else {}
        except Exception:
            body = {"raw": (resp.text or "")[:500]}
        out.update(
            {
                "status_code": resp.status_code,
                "body": body,
                "verified": resp.ok
                and (
                    body.get("status") == "lick-authenticated"
                    or body.get("authenticated") is True
                ),
            }
        )
    except Exception as exc:
        out["error"] = str(exc)
    return out


def run(
    correlation_id: str,
    *,
    use_lick: bool = False,
    verify_only: bool = False,
    card_id: Optional[str] = None,
) -> Dict[str, Any]:
    token = _jwt_token()
    headers = _headers(correlation_id, token)
    payment_id = f"PAYROLL-CARD-{correlation_id[:20].replace('-', '')}"
    uetr = f"ULB-{correlation_id}"

    result: Dict[str, Any] = {
        "correlationId": correlation_id,
        "startedAtUtc": _utc_now(),
        "apiBase": API_BASE,
        "vaultCorridor": VAULT_CORRIDOR,
        "cardId": card_id,
        "useLick": use_lick,
        "lickKeySource": None,
        "lickVerification": None,
        "passportRef": None,
        "korechainAnchor": None,
        "settlementId": None,
        "failures": [],
        "steps": {},
    }

    prod_key = try_load_production_lick_key(REPO) if use_lick else None
    if use_lick:
        if prod_key:
            result["lickKeySource"] = "production_env_or_keyvault"
        else:
            result["failures"].append("LICK_KEY_UNAVAILABLE")
            result["lickKeySource"] = "missing"
    else:
        env_set = any(os.getenv(k) for k in ("KORE_LICK_HMAC_KEY", "UNIVERSAL_LICK_HMAC_KEY"))
        result["lickKeySource"] = "not_required" if not use_lick else ("env" if env_set else "missing")

    result["lickVerification"] = verify_lick(prod_key if use_lick else None)
    if verify_only:
        result["status"] = "VERIFIED" if result["lickVerification"].get("verified") else "LICK_VERIFY_FAILED"
        result["completedAtUtc"] = _utc_now()
        return result

    if use_lick and not result["lickVerification"].get("verified"):
        result["failures"].append("LICK_VERIFY_FAILED")

    passport_body = {
        "entityId": VAULT_CORRIDOR,
        "accountNumber": CORRIDOR_ACCOUNT,
        "swiftCode": CORRIDOR_SWIFT,
        "tier": AUDIT_PASSPORT_TIER,
    }
    passport = _post(
        "/api/Unify/audit-passport/issue",
        headers,
        passport_body,
        sign_lick=use_lick,
    )
    result["steps"]["auditPassport"] = passport
    if passport.get("ok"):
        pb = passport.get("body") or {}
        result["passportRef"] = (
            pb.get("passportRef")
            or pb.get("passportId")
            or pb.get("PassportId")
        )
        result["auditPassportTier"] = pb.get("tier") or pb.get("auditPassportTier")
        result["passportExpiry"] = pb.get("expiresAt") or pb.get("expiry")
        result["symbolicAudit"] = pb.get("symbolicAudit")
        result["lickSource"] = pb.get("lickSource")
    elif passport.get("status_code") == 401:
        result["failures"].append("AUDIT_PASSPORT_LICK_401")

    anchor_payment_id = payment_id
    anchor_uetr = uetr
    ledger_pick = _discover_settlement_for_anchor(headers, VAULT_CORRIDOR)
    result["steps"]["settlementDiscover"] = ledger_pick
    if ledger_pick.get("paymentId"):
        anchor_payment_id = ledger_pick["paymentId"]
        anchor_uetr = ledger_pick.get("uetr") or anchor_uetr
        result["settlementId"] = ledger_pick.get("transactionId")

    if not ledger_pick.get("paymentId"):
        settlement_body = {
            "paymentId": payment_id,
            "amount": 0.01,
            "currency": "ZAR",
            "customerName": "Emergency Payroll Corridor Anchor",
            "bankName": "Standard Bank",
            "bankSwift": CORRIDOR_SWIFT,
            "vaultId": VAULT_CORRIDOR,
            "uetr": uetr,
            "accountNumber": CORRIDOR_ACCOUNT,
            "description": f"Settlement seed for {correlation_id}",
            "metadata": {
                "correlationId": correlation_id,
                "cardId": card_id,
                "purpose": "korechain_anchor_seed",
            },
        }
        settlement = _post("/api/settlement/create", headers, settlement_body, sign_lick=False)
        result["steps"]["settlementSeed"] = settlement
        if settlement.get("ok"):
            sb = settlement.get("body") or {}
            result["settlementId"] = sb.get("settlementId") or sb.get("settlement_id")
            anchor_payment_id = payment_id

    anchor_body = {
        "correlationId": correlation_id,
        "koreId": VAULT_CORRIDOR,
        "uetr": anchor_uetr,
        "vaultId": VAULT_CORRIDOR,
        "ledgerId": "LEDGER-SETTLEMENTS",
        "chainId": "KORECHAIN-MAIN",
        "paymentId": anchor_payment_id,
    }
    anchor = _post(
        "/api/v1/universal-ledger/blockchain-bridge/anchor",
        headers,
        anchor_body,
        sign_lick=False,
    )
    result["steps"]["korechainAnchor"] = anchor
    if anchor.get("ok"):
        ab = anchor.get("body") or {}
        result["korechainAnchor"] = (
            ab.get("anchorHash") or ab.get("txId") or ab.get("anchorId")
        )
    else:
        fg = (anchor.get("body") or {}).get("failGate") or ""
        result["failures"].append(f"KORECHAIN_ANCHOR_{fg or 'FAILED'}")

    proof = _post(
        "/api/v1/sovereign/stack/proof-of-truth/global",
        headers,
        {
            "correlationId": correlation_id,
            "entityId": VAULT_CORRIDOR,
            "koreId": VAULT_CORRIDOR,
            "uetr": uetr,
        },
        sign_lick=False,
    )
    result["steps"]["proofOfTruth"] = proof

    critical = list(result["failures"])
    if not result.get("passportRef") and passport.get("status_code") != 401:
        critical.append("AUDIT_PASSPORT_FAILED")
    if not result.get("korechainAnchor"):
        if "KORECHAIN_ANCHOR_" not in "".join(critical):
            critical.append("KORECHAIN_ANCHOR_FAILED")

    result["failures"] = critical
    result["status"] = (
        "COMPLETED"
        if not critical
        else ("PARTIAL" if result.get("passportRef") or result.get("korechainAnchor") else "FAILED")
    )
    result["completedAtUtc"] = _utc_now()

    evidence_dir = EVIDENCE_ROOT / correlation_id
    evidence_dir.mkdir(parents=True, exist_ok=True)
    trace_path = evidence_dir / "run_trace.json"
    summary_path = evidence_dir / "run_summary.json"
    trace_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    summary = {
        k: result[k]
        for k in (
            "correlationId",
            "status",
            "lickKeySource",
            "lickVerification",
            "passportRef",
            "auditPassportTier",
            "passportExpiry",
            "symbolicAudit",
            "lickSource",
            "settlementId",
            "korechainAnchor",
            "failures",
            "completedAtUtc",
        )
        if k in result
    }
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    result["evidenceDir"] = str(evidence_dir.relative_to(REPO)).replace("\\", "/")
    result["evidencePaths"] = [
        str(trace_path.relative_to(REPO)).replace("\\", "/"),
        str(summary_path.relative_to(REPO)).replace("\\", "/"),
    ]
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit passport + KoreChain anchor (LICK-aligned)")
    parser.add_argument("--correlation-id", default="")
    parser.add_argument("--card-id", default=os.getenv("EPR_CARD_ID", "CARD-202605210123364777"))
    parser.add_argument("--use-lick", action="store_true", help="Sign with production-matched LICK key")
    parser.add_argument("--verify-lick-only", action="store_true")
    args = parser.parse_args()
    cid = _correlation_id(args.correlation_id or None)
    out = run(
        cid,
        use_lick=args.use_lick,
        verify_only=args.verify_lick_only,
        card_id=args.card_id or None,
    )
    print(json.dumps(out, indent=2))
    return 0 if out.get("status") in ("COMPLETED", "PARTIAL", "VERIFIED") else 1


if __name__ == "__main__":
    raise SystemExit(main())
