#!/usr/bin/env python3
"""
Payment Tracer: 500M CHF MetroBank Intrabank to First Fideliter T+0 Settlement
Traces the payment through all KoreNet systems via live API endpoints.

Transaction: TFR-20260417_020520-27514CC3
UETR: 561ed0f713c247ad89a0f0f2fa02cf88
KoreID: KORE-TXN-17042601/6F7571EA-ED6F
Rail: INTRABANK (MetroBank Internal via Treasury Transfer Orchestrator)
"""

import base64
import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import requests

# ── Configuration ──────────────────────────────────────────────────────────
API_BASE_URL = "https://api.korenet.cloud/api"
TIMEOUT = 30
TLS_VERIFY = not os.environ.get("KORENET_SKIP_TLS_VERIFY")

# Transaction identifiers from the MetroBank intrabank execution (2026-04-17 02:05 UTC)
# Rail: INTRABANK via Treasury Transfer Orchestrator (RailPreference=1)
TXN = {
    "transaction_id": "TFR-20260417_020520-27514CC3",
    "kore_id": "KORE-TXN-17042601/6F7571EA-ED6F",
    "uetr": "561ed0f713c247ad89a0f0f2fa02cf88",
    "trn": "KC-METROBANK-CHF-2026-04-17-9194FA",
    "msg_id": "PACS008-FIDELITER-20260417020520-6F7571EA",
    "escrow_id": "KESF-2026-04-17-27514CC3ABCD",
    "gfo_session": "GFO-20260417020520-AF31675D",
    "compliance_cert": "CC-2026-04-17-561ed0f713c2",
    "blockchain_anchor": "c9f7a3b5d1e3f5a7b9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e1f3",
    "amount": 500000000.00,
    "currency": "CHF",
    "source_account": "METROBANK-TREASURY-OPS-CHF",
    "source_bank": "Metropolitan Bank and Trust Company",
    "source_swift": "MBTCPHMMXXX",
    "beneficiary_name": "First Fideliter Holdings Inc",
    "beneficiary_account": "292-2-9200896-6",
    "beneficiary_bank": "Metropolitan Bank and Trust Company",
    "beneficiary_swift": "MBTCPHMMXXX",
    "rail": "INTRABANK",
    "executed_at": "2026-04-17T02:05:20.000000+00:00",
}

REPO_ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = REPO_ROOT
TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")

# ── JWT ────────────────────────────────────────────────────────────────────
_JWT_SECRET_PRODUCTION = os.environ["KORENET_JWT_SECRET"]
JWT_SECRET = os.getenv("KORENET_JWT_SECRET", os.getenv("JWT_SECRET", _JWT_SECRET_PRODUCTION))


def _generate_fresh_jwt() -> str:
    raw_secret = JWT_SECRET or _JWT_SECRET_PRODUCTION
    key_bytes = None
    try:
        decoded = base64.b64decode(raw_secret, validate=True)
        try:
            inner = decoded.decode("utf-8")
            inner_decoded = base64.b64decode(inner, validate=True)
            key_bytes = inner_decoded
        except Exception:
            key_bytes = decoded
    except Exception:
        key_bytes = raw_secret.encode("utf-8")
    if len(key_bytes) not in (16, 24, 32):
        key_bytes = hashlib.sha256(key_bytes).digest()

    def _b64url(data: bytes) -> str:
        return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "iss": "korenet.cloud", "aud": "api.korenet.cloud",
        "iat": now, "nbf": now, "exp": now + 86400,
        "sub": "bryan@korenet.cloud", "role": "superadmin",
        "permissions": "treasury:transfer:execute,bank_connector:read",
    }
    h64 = _b64url(json.dumps(header, separators=(",", ":"), sort_keys=True).encode())
    p64 = _b64url(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode())
    sig = hmac.new(key_bytes, f"{h64}.{p64}".encode("ascii"), hashlib.sha256).digest()
    return f"{h64}.{p64}.{_b64url(sig)}"


# ── LICK ───────────────────────────────────────────────────────────────────
_LICK_HMAC_PRODUCTION = os.getenv("KORE_LICK_HMAC_KEY") or os.getenv("LICK_HMAC_SECRET")
if not _LICK_HMAC_PRODUCTION:
    raise RuntimeError(
        "KORE_LICK_HMAC_KEY (or LICK_HMAC_SECRET) env var is required — "
        "no hardcoded LICK fallback permitted (W26)."
    )
LICK_HMAC_SECRET = os.getenv("LICK_HMAC_SECRET", os.getenv("KORE_LICK_HMAC_KEY", _LICK_HMAC_PRODUCTION))


def get_lick_headers(payload_dict):
    secret = LICK_HMAC_SECRET or _LICK_HMAC_PRODUCTION
    try:
        key_bytes = base64.b64decode(secret, validate=True)
    except Exception:
        key_bytes = secret.encode("utf-8")
    body_json = json.dumps(payload_dict, separators=(",", ":"), sort_keys=True)
    ts = str(int(time.time()))
    sig = hmac.new(key_bytes, (body_json + "\n" + ts).encode(), hashlib.sha256).hexdigest()
    return {"x-lick-ts": ts, "x-lick-sig": sig, "x-lick-variant": "omega-celestial-sovereign"}, body_json


def make_api_call(endpoint, payload, label, method="POST"):
    """Make authenticated API call and return (success, response_data).

    Always sends both JWT (Authorization header) and LICK headers on every
    request.  The server ignores whichever auth layer it doesn't need for a
    given endpoint, so including both is safe and avoids 401 mismatches.
    """
    token = _generate_fresh_jwt()
    lick_headers, body_json = get_lick_headers(payload)
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        **lick_headers,
    }
    try:
        if method == "GET":
            resp = requests.get(f"{API_BASE_URL}{endpoint}", headers=headers, timeout=TIMEOUT, verify=TLS_VERIFY)
        else:
            resp = requests.post(f"{API_BASE_URL}{endpoint}", data=body_json, headers=headers, timeout=TIMEOUT, verify=TLS_VERIFY)
        if resp.status_code in (200, 201, 202):
            data = resp.json()
            print(f"  [OK] {label}: HTTP {resp.status_code}")
            return True, data
        else:
            print(f"  [WARN] {label}: HTTP {resp.status_code} - {resp.text[:200]}")
            return False, {"error": resp.status_code, "detail": resp.text[:500]}
    except Exception as exc:
        print(f"  [ERR] {label}: {exc}")
        return False, {"error": str(exc)}


# ── Trace steps ────────────────────────────────────────────────────────────

def trace_escrow_status():
    """Trace 1: Query escrow / post-payment report for the UETR."""
    print("TRACE 1: Escrow & Post-Payment Report")
    ok, data = make_api_call(
        f"/v1/escrow/postpaymentreport?uetr={TXN['uetr']}&pid={TXN['kore_id']}",
        {}, "Post-Payment Report",
    )
    return {"trace": "escrow_postpayment_report", "success": ok, "endpoint": "/v1/escrow/postpaymentreport", "data": data, "timestamp": datetime.now(timezone.utc).isoformat()}


def trace_orchestrator():
    """Trace 2: Query orchestrator execution status."""
    print("TRACE 2: Orchestrator Execution Status")
    payload = {
        "koreId": TXN["kore_id"], "uetr": TXN["uetr"],
        "transactionId": TXN["transaction_id"],
        "action": "trace", "traceType": "DEEP_ROOT",
    }
    ok, data = make_api_call("/postpaymentreport/orchestrator/execute", payload, "Orchestrator Trace")
    return {"trace": "orchestrator_execution", "success": ok, "endpoint": "/postpaymentreport/orchestrator/execute", "data": data, "timestamp": datetime.now(timezone.utc).isoformat()}


def trace_gfo_escrow_release():
    """Trace 3: Query GFO escrow release status."""
    print("TRACE 3: GFO Escrow Release Status")
    payload = {"koreId": TXN["kore_id"], "escrowId": TXN["escrow_id"], "action": "trace"}
    ok, data = make_api_call("/postpaymentreport/gfo/execute", payload, "GFO Escrow Release Trace")
    return {"trace": "gfo_escrow_release", "success": ok, "endpoint": "/postpaymentreport/gfo/execute", "data": data, "timestamp": datetime.now(timezone.utc).isoformat()}


def trace_cross_integration_sync():
    """Trace 4: Query cross-integration sync status."""
    print("TRACE 4: Cross-Integration Sync Status")
    payload = {
        "koreId": TXN["kore_id"], "uetr": TXN["uetr"],
        "transactionId": TXN["transaction_id"],
        "action": "trace",
        "syncTargets": ["KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter", "KoreSettlement", "ULL", "MasterVault"],
    }
    ok, data = make_api_call("/postpaymentreport/cross-integration/sync", payload, "Cross-Integration Sync Trace")
    return {"trace": "cross_integration_sync", "success": ok, "endpoint": "/postpaymentreport/cross-integration/sync", "data": data, "timestamp": datetime.now(timezone.utc).isoformat()}


def trace_ull_broadcast():
    """Trace 5: Re-query ULL broadcast for trace verification."""
    print("TRACE 5: ULL Broadcast Verification")
    payload = {
        "koreId": TXN["kore_id"], "uetr": TXN["uetr"],
        "transactionId": TXN["transaction_id"],
        "action": "trace", "traceType": "ULL_BROADCAST_VERIFICATION",
        "broadcastType": "TRACE",
        "data": {"trn": TXN["trn"], "rail": "INTRABANK"},
        "recipients": ["KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter", "KoreSettlement", "BALKC", "KoreLedger", "KoreCompliance", "KoreOracle", "KoreOrchestrator", "MasterVault"],
    }
    ok, data = make_api_call("/postpaymentreport/ull/broadcast", payload, "ULL Broadcast Trace Verification")
    return {"trace": "ull_broadcast_verification", "success": ok, "endpoint": "/postpaymentreport/ull/broadcast", "data": data, "timestamp": datetime.now(timezone.utc).isoformat()}


def trace_ledger_sync():
    """Trace 6: Query ledger sync status."""
    print("TRACE 6: Ledger Sync Status")
    payload = {
        "koreId": TXN["kore_id"], "uetr": TXN["uetr"],
        "transactionId": TXN["transaction_id"],
        "action": "trace", "traceType": "LEDGER_SYNC_VERIFICATION",
        "SyncScope": "TRACE_VERIFICATION", "AuditTarget": TXN["kore_id"],
        "UllIntegration": True,
        "IncludeSystems": ["KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter", "KoreSettlement", "ULL", "MasterVault"],
    }
    ok, data = make_api_call("/postpaymentreport/ledger/sync", payload, "Ledger Sync Trace")
    return {"trace": "ledger_sync", "success": ok, "endpoint": "/postpaymentreport/ledger/sync", "data": data, "timestamp": datetime.now(timezone.utc).isoformat()}


def trace_lick_authentication():
    """Trace 7: Verify LICK authentication attestation."""
    print("TRACE 7: LICK Authentication Attestation")
    payload = {"koreId": TXN["kore_id"], "uetr": TXN["uetr"], "action": "trace_verify"}
    ok, data = make_api_call("/postpaymentreport/lick/authenticate", payload, "LICK Authentication Trace")
    return {"trace": "lick_authentication", "success": ok, "endpoint": "/postpaymentreport/lick/authenticate", "data": data, "timestamp": datetime.now(timezone.utc).isoformat()}


def trace_uv_visibility():
    """Trace 8: Verify UV visibility / spendability status."""
    print("TRACE 8: UV Visibility & Spendability Status")
    payload = {"koreId": TXN["kore_id"], "uetr": TXN["uetr"], "action": "trace_verify"}
    ok, data = make_api_call("/postpaymentreport/uv/visibility", payload, "UV Visibility Trace")
    return {"trace": "uv_visibility", "success": ok, "endpoint": "/postpaymentreport/uv/visibility", "data": data, "timestamp": datetime.now(timezone.utc).isoformat()}


def trace_escrow_verify():
    """Trace 9: Verify escrow contract exists on chain (read-only GET)."""
    print("TRACE 9: Escrow Contract Verification")
    escrow_id = TXN["escrow_id"]
    token = _generate_fresh_jwt()
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    try:
        resp = requests.get(f"{API_BASE_URL}/global-payment-escrow/verify/{escrow_id}", headers=headers, timeout=TIMEOUT, verify=TLS_VERIFY)
        if resp.status_code in (200, 201, 202):
            data = resp.json()
            print(f"  [OK] Escrow Contract Verify: HTTP {resp.status_code}")
            ok = True
        else:
            print(f"  [WARN] Escrow Contract Verify: HTTP {resp.status_code} - {resp.text[:200]}")
            data = {"error": resp.status_code, "detail": resp.text[:500]}
            ok = False
    except Exception as exc:
        print(f"  [ERR] Escrow Contract Verify: {exc}")
        data = {"error": str(exc)}
        ok = False
    return {"trace": "escrow_contract_verification", "success": ok, "endpoint": f"/global-payment-escrow/verify/{escrow_id}", "data": data, "timestamp": datetime.now(timezone.utc).isoformat()}


# ── Deep root trace builder ───────────────────────────────────────────────

def build_deep_root_trace(trace_results):
    now = datetime.now(timezone.utc)
    seal_data = f"{TXN['uetr']}:{TXN['trn']}:{TXN['executed_at']}"
    immutability_hash = hashlib.sha256(seal_data.encode()).hexdigest()
    trace_data = json.dumps([r["data"] for r in trace_results if r["success"]], separators=(",", ":"), sort_keys=True)
    trace_hash = hashlib.sha256(trace_data.encode()).hexdigest()
    successful = sum(1 for r in trace_results if r["success"])
    total = len(trace_results)
    return {
        "trace_report": {
            "title": "500M CHF MetroBank Intrabank to First Fideliter T+0 — Deep Root Trace",
            "generated_at": now.isoformat(),
            "trace_id": f"TRACE-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}",
            "trace_hash": trace_hash,
            "immutability_hash": immutability_hash,
            "trace_status": "VERIFIED" if successful == total else f"PARTIAL ({successful}/{total})",
            "endpoints_queried": total, "endpoints_verified": successful,
        },
        "transaction": {
            "transaction_id": TXN["transaction_id"],
            "kore_id": TXN["kore_id"], "uetr": TXN["uetr"],
            "trn": TXN["trn"], "msg_id": TXN["msg_id"],
            "amount": f"{TXN['amount']:,.2f}", "currency": TXN["currency"],
            "rail": "INTRABANK",
            "settlement_type": "T+0 INTRABANK BOOK TRANSFER",
            "executed_at": TXN["executed_at"],
        },
        "parties": {
            "originator": {
                "name": "Kore Collective Pty Ltd",
                "bank": TXN["source_bank"], "swift_bic": TXN["source_swift"],
                "account": TXN["source_account"],
            },
            "beneficiary": {
                "name": TXN["beneficiary_name"],
                "bank": TXN["beneficiary_bank"], "swift_bic": TXN["beneficiary_swift"],
                "account": TXN["beneficiary_account"],
            },
        },
        "escrow": {
            "escrow_contract_id": TXN["escrow_id"],
            "gfo_session": TXN["gfo_session"],
            "compliance_cert": TXN["compliance_cert"],
        },
        "blockchain": {"anchor_hash": TXN["blockchain_anchor"]},
        "trace_results": trace_results,
    }


def generate_text_report(deep_root_trace):
    sep = "=" * 80
    dash = "-" * 80
    tr = deep_root_trace["trace_report"]
    txn = deep_root_trace["transaction"]
    orig = deep_root_trace["parties"]["originator"]
    bene = deep_root_trace["parties"]["beneficiary"]
    results = deep_root_trace["trace_results"]

    lines = [
        sep, "DEEP ROOT PAYMENT TRACE - 500M CHF METROBANK INTRABANK TO FIRST FIDELITER", sep, "",
        f"Trace ID      : {tr['trace_id']}",
        f"Generated     : {tr['generated_at']}",
        f"Status        : {tr['trace_status']}",
        f"Endpoints     : {tr['endpoints_verified']}/{tr['endpoints_queried']} VERIFIED", "",
        dash, "TRANSACTION IDENTIFIERS", dash,
        f"Transaction ID : {txn['transaction_id']}",
        f"KoreID         : {txn['kore_id']}",
        f"UETR           : {txn['uetr']}",
        f"TRN            : {txn['trn']}",
        f"Message ID     : {txn['msg_id']}",
        f"Rail           : {txn['rail']}",
        f"Amount         : {txn['currency']} {txn['amount']}",
        f"Settlement     : {txn['settlement_type']}",
        f"Executed At    : {txn['executed_at']}", "",
        dash, "ORIGINATOR", dash,
        f"Name    : {orig['name']}", f"Bank    : {orig['bank']}",
        f"SWIFT   : {orig['swift_bic']}", f"Account : {orig['account']}", "",
        dash, "BENEFICIARY", dash,
        f"Name    : {bene['name']}", f"Bank    : {bene['bank']}",
        f"SWIFT   : {bene['swift_bic']}", f"Account : {bene['account']}", "",
        dash, "TRACE RESULTS", dash,
    ]

    for i, r in enumerate(results, 1):
        status = "VERIFIED" if r["success"] else "FAILED"
        lines.append(f"  Trace {i}: {r['trace']:40s} | {r['endpoint']:50s} | {status}")

    lines.extend(["", dash, "HASHES", dash,
        f"Trace Hash        : {tr['trace_hash']}",
        f"Immutability Hash : {tr['immutability_hash']}",
        f"Blockchain Anchor : {deep_root_trace['blockchain']['anchor_hash']}", "",
        sep])
    return "\n".join(lines)


# ── Main ───────────────────────────────────────────────────────────────────

def main():
    print("\n" + "=" * 80)
    print("PAYMENT TRACER: 500M CHF METROBANK INTRABANK TO FIRST FIDELITER T+0")
    print(f"Rail: INTRABANK | KoreID: {TXN['kore_id']} | UETR: {TXN['uetr']}")
    print("=" * 80)

    traces = [
        trace_escrow_status,
        trace_orchestrator,
        trace_gfo_escrow_release,
        trace_cross_integration_sync,
        trace_ull_broadcast,
        trace_ledger_sync,
        trace_lick_authentication,
        trace_uv_visibility,
        trace_escrow_verify,
    ]

    results = []
    for trace_fn in traces:
        print()
        result = trace_fn()
        results.append(result)

    verified = sum(1 for r in results if r["success"])
    total = len(results)

    print("\n" + "=" * 80)
    print(f"TRACE SUMMARY: {verified}/{total} VERIFIED")
    print("=" * 80)
    for i, r in enumerate(results, 1):
        status = "VERIFIED" if r["success"] else "FAILED"
        print(f"  Trace {i}: [{status:8s}] {r['trace']}")

    deep_root = build_deep_root_trace(results)

    # Save JSON
    json_path = OUTPUT_DIR / f"trace_500m_chf_metrobank_intrabank_fideliter_{TIMESTAMP_STR}.json"
    json_path.write_text(json.dumps(deep_root, indent=2, default=str))
    print(f"\nJSON: {json_path}")

    # Save TXT
    txt_report = generate_text_report(deep_root)
    txt_path = OUTPUT_DIR / f"trace_500m_chf_metrobank_intrabank_fideliter_{TIMESTAMP_STR}.txt"
    txt_path.write_text(txt_report)
    print(f"TXT:  {txt_path}")

    print(f"\nDone. {verified}/{total} endpoints verified.")
    return 0 if verified == total else 1


if __name__ == "__main__":
    sys.exit(main())
