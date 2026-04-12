#!/usr/bin/env python3
"""
Execute 5000 USDT transfers to Tron wallet and OVEX ERC20 address
Dual transfer: TRC20 to TGvyfkQvEaXUCA7C8gMT4VShV35zAWkXrg + ERC20 to OVEX

NO SIMULATION — NO FALLBACKS — NO STUBS — PRODUCTION MODE ONLY
Authorized by: BW Maiden Governor (SUPERADMIN)
"""

import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict

import requests

# ---------------------------------------------------------------------------
# Configuration — production endpoints only
# ---------------------------------------------------------------------------
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY", "")
ENVIRONMENT = os.getenv("ENVIRONMENT", "production")

OPERATIONAL_VAULT_ID = "00000000-0000-0000-0000-000000000001"
TRON_ADDRESS = "TGvyfkQvEaXUCA7C8gMT4VShV35zAWkXrg"
OVEX_ADDRESS = "0x742d35Cc6634C0532925a3b8D4C9db96C4b4d8b6"
TRANSFER_AMOUNT = 5000.0
CURRENCY = "USDT"


def generate_lick_signature(body: str, timestamp: int) -> str:
    """Generate LICK HMAC-SHA256 signature."""
    message = f"{body}\n{timestamp}"
    return hmac.new(
        LICK_HMAC_KEY.encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def get_authenticated_headers(payload: dict) -> Dict[str, str]:
    """Build authenticated headers with LICK signature and JWT."""
    body = json.dumps(payload, separators=(",", ":"))
    timestamp = int(time.time() * 1000)
    signature = generate_lick_signature(body, timestamp) if LICK_HMAC_KEY else ""

    headers: Dict[str, str] = {
        "Content-Type": "application/json",
        "x-lick-ts": str(timestamp),
        "x-lick-sig": signature,
        "x-lick-variant": "omegaCelestial",
        "x-korenet-version": "7.7.7",
        "x-sentinel-trace": (
            f"TRACE-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
        ),
        "x-uv-enforcement": "ENABLED",
    }

    jwt_token = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")
    if jwt_token:
        headers["Authorization"] = f"Bearer {jwt_token}"

    return headers


def post(op: str, url: str, payload: dict, headers: dict) -> dict:
    """Execute an authenticated POST with idempotency key and strict error handling."""
    headers["X-Idempotency-Key"] = str(uuid.uuid4())
    resp = requests.post(url, json=payload, headers=headers, timeout=15)
    if resp.status_code not in [200, 201, 202]:
        raise RuntimeError(f"{op} failed: HTTP {resp.status_code} — {resp.text[:300]}")
    return resp.json()


def run_post_payment_orchestration(transfer_result: dict, headers: dict) -> None:
    """Execute ALL post-payment orchestration steps."""
    tx_id = transfer_result["transferId"]
    base: Dict[str, Any] = {"transferId": tx_id}

    # --- Post-Payment ---
    print("[POST-PAYMENT] sovereignty/assert")
    post("sovereignty/assert", f"{API_BASE_URL}/sovereignty/assert", base, headers)

    print("[POST-PAYMENT] nostro/hydrate")
    post("nostro/hydrate", f"{API_BASE_URL}/nostro/hydrate", base, headers)

    print("[POST-PAYMENT] settlement/execute")
    post("settlement/execute", f"{API_BASE_URL}/settlement/execute", base, headers)

    # Ledger sync x8
    for ledger in [
        "CoreLedger",
        "KoreLedger",
        "SettlementLedger",
        "ComplianceLedger",
        "AuditLedger",
        "TreasuryLedger",
        "VaultLedger",
        "BlockchainLedger",
    ]:
        print(f"[POST-PAYMENT] ledger/sync — {ledger}")
        post(
            f"ledger/sync/{ledger}",
            f"{API_BASE_URL}/ledger/sync",
            {"transferId": tx_id, "ledger": ledger},
            headers,
        )

    print("[POST-PAYMENT] uetr/repair/permanent")
    post(
        "uetr/repair/permanent",
        f"{API_BASE_URL}/uetr/repair/permanent",
        base,
        headers,
    )

    print("[POST-PAYMENT] omniview/report")
    post("omniview/report", f"{API_BASE_URL}/omniview/report", base, headers)

    print("[POST-PAYMENT] rails/sync/permanent")
    post(
        "rails/sync/permanent",
        f"{API_BASE_URL}/rails/sync/permanent",
        base,
        headers,
    )

    print("[POST-PAYMENT] topology/validate/broadcast")
    post(
        "topology/validate/broadcast",
        f"{API_BASE_URL}/topology/validate/broadcast",
        base,
        headers,
    )

    print("[POST-PAYMENT] vault/master/sync/global")
    post(
        "vault/master/sync/global",
        f"{API_BASE_URL}/vault/master/sync/global",
        base,
        headers,
    )

    print("[POST-PAYMENT] governance/seal")
    post("governance/seal", f"{API_BASE_URL}/governance/seal", base, headers)

    print("[POST-PAYMENT] auth/global-override")
    post(
        "auth/global-override",
        f"{API_BASE_URL}/auth/global-override",
        base,
        headers,
    )

    # --- GFO 19 ops ---
    gfo_ops = [
        "ledger/force-post",
        "visibility/force-visible",
        "reconciliation/force-reconcile",
        "acknowledgment/force-ack",
        "confirmation/force-confirm",
        "broadcast/force-broadcast",
        "visibility/lift-blanket",
        "ledger/force-merge",
        "settlement/force-settle",
        "vault/force-release",
        "credit/force-credit",
        "compliance/force-validate",
        "integration/force-integrate",
        "index/force-reset",
        "node/force-recalibrate",
        "finalize/force-commit",
        "sync/force-sync",
        "resync/force-resync",
        "escrow/force-release",
    ]
    for i, gfo_op in enumerate(gfo_ops, 1):
        print(f"[GFO {i:02d}/19] {gfo_op}")
        post(f"GFO {gfo_op}", f"{API_BASE_URL}/{gfo_op}", base, headers)

    # --- OmniFinal ---
    print("[OMNIFINAL] omnifinal/orchestrate")
    post(
        "omnifinal/orchestrate",
        f"{API_BASE_URL}/omnifinal/orchestrate",
        base,
        headers,
    )

    # --- Post-Transfer ---
    print("[POST-TRANSFER] vault/release")
    post("vault/release", f"{API_BASE_URL}/vault/release", base, headers)

    print("[POST-TRANSFER] vault/pairings/dissolve")
    post(
        "vault/pairings/dissolve",
        f"{API_BASE_URL}/vault/pairings/dissolve",
        base,
        headers,
    )

    print("[POST-TRANSFER] vault/master/sync")
    post("vault/master/sync", f"{API_BASE_URL}/vault/master/sync", base, headers)

    print("[POST-TRANSFER] ull/broadcast — RELEASE_COMPLETE")
    post(
        "ull/broadcast/RELEASE_COMPLETE",
        f"{API_BASE_URL}/ull/broadcast",
        {"transferId": tx_id, "event": "RELEASE_COMPLETE"},
        headers,
    )

    print("[POST-TRANSFER] vault/pairings/reinstate")
    post(
        "vault/pairings/reinstate",
        f"{API_BASE_URL}/vault/pairings/reinstate",
        base,
        headers,
    )

    # --- Monitoring ---
    print("[MONITORING] monitoring/post-settlement")
    post(
        "monitoring/post-settlement",
        f"{API_BASE_URL}/monitoring/post-settlement",
        base,
        headers,
    )

    print("[MONITORING] monitoring/e2e-continuous")
    post(
        "monitoring/e2e-continuous",
        f"{API_BASE_URL}/monitoring/e2e-continuous",
        base,
        headers,
    )

    print("[MONITORING] closing/last-mile")
    post("closing/last-mile", f"{API_BASE_URL}/closing/last-mile", base, headers)

    print("[MONITORING] transfers/complete")
    post("transfers/complete", f"{API_BASE_URL}/transfers/complete", base, headers)

    print("[MONITORING] trace/deep-downstream")
    post(
        "trace/deep-downstream",
        f"{API_BASE_URL}/trace/deep-downstream",
        base,
        headers,
    )

    # --- Blockchain ---
    print("[BLOCKCHAIN] blockchain/anchor")
    post("blockchain/anchor", f"{API_BASE_URL}/blockchain/anchor", base, headers)

    # --- ULL ---
    print("[ULL] ull/broadcast/settlement")
    post(
        "ull/broadcast/settlement",
        f"{API_BASE_URL}/ull/broadcast/settlement",
        base,
        headers,
    )

    print("[ULL] ull/broadcast/perpetual")
    post(
        "ull/broadcast/perpetual",
        f"{API_BASE_URL}/ull/broadcast/perpetual",
        base,
        headers,
    )

    # --- Full Ledger ---
    print("[FULL-LEDGER] ledger-sync/full-orchestration")
    post(
        "ledger-sync/full-orchestration",
        f"{API_BASE_URL}/ledger-sync/full-orchestration",
        base,
        headers,
    )

    print("[ORCHESTRATION] All post-payment orchestration steps completed")


def execute_tron_transfer(headers: dict) -> dict:
    """Execute 5000 USDT TRC20 transfer to Tron wallet -- production only."""
    print("\n[TRON] Executing 5,000 USDT TRC20 transfer...")
    payload = {
        "fromVaultId": OPERATIONAL_VAULT_ID,
        "toAddress": TRON_ADDRESS,
        "amount": TRANSFER_AMOUNT,
        "currency": CURRENCY,
        "network": "tron",
        "signers": ["bryan-maiden", "general-benjii"],
        "approvedExecution": True,
        "overrideApproval": True,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "description": "Production 5000 USDT TRC20 transfer with Bryan authorization",
    }

    result = post(
        "USDT TRC20 transfer",
        f"{API_BASE_URL}/transfer/crypto-transfer",
        payload,
        headers,
    )

    print(f"  Transfer ID:   {result['transferId']}")
    print(f"  Blockchain TX: {result['blockchainTxId']}")
    print(f"  Status:        {result['status']}")

    run_post_payment_orchestration(result, headers)
    return result


def execute_ovex_transfer(headers: dict) -> dict:
    """Execute 5000 USDT ERC20 transfer to OVEX -- production only."""
    print("\n[OVEX] Executing 5,000 USDT ERC20 transfer to OVEX...")
    payload = {
        "fromVaultId": OPERATIONAL_VAULT_ID,
        "toAddress": OVEX_ADDRESS,
        "amount": TRANSFER_AMOUNT,
        "currency": CURRENCY,
        "network": "ethereum",
        "signers": ["bryan-maiden", "general-benjii"],
        "approvedExecution": True,
        "overrideApproval": True,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "description": "Production 5000 USDT ERC20 transfer to OVEX with Bryan authorization",
    }

    result = post(
        "USDT ERC20 OVEX transfer",
        f"{API_BASE_URL}/transfer/crypto-transfer",
        payload,
        headers,
    )

    print(f"  Transfer ID:   {result['transferId']}")
    print(f"  Blockchain TX: {result['blockchainTxId']}")
    print(f"  Status:        {result['status']}")

    run_post_payment_orchestration(result, headers)
    return result


def main() -> int:
    """Main entry point."""
    print("=" * 80)
    print("EXECUTING 5,000 USDT TRANSFERS -- TRON + OVEX -- PRODUCTION")
    print("=" * 80)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print(f"Environment: {ENVIRONMENT.upper()}")
    print(f"Tron Target:  {TRON_ADDRESS}")
    print(f"OVEX Target:  {OVEX_ADDRESS}")
    print(f"Amount Each:  {TRANSFER_AMOUNT:,.2f} {CURRENCY}")
    print(f"Authorized by: Bryan Maiden & General Benjii")
    print("=" * 80)

    headers = get_authenticated_headers({"action": "5000_usdt_transfers"})

    try:
        # --- UV Enforcement ---
        print("\n[UV] Enforcing Universal Visibility...")
        uv_result = post(
            "UV enforcement",
            f"{API_BASE_URL}/uv/enforce",
            {
                "transferId": str(uuid.uuid4()),
                "amount": TRANSFER_AMOUNT * 2,
                "currency": CURRENCY,
            },
            headers,
        )
        print(f"  UV Status: {uv_result['status']}")

        tron_result = execute_tron_transfer(headers)
        ovex_result = execute_ovex_transfer(headers)

        print("\n" + "=" * 80)
        print("5,000 USDT TRANSFERS COMPLETED SUCCESSFULLY")
        print("=" * 80)
        print(f"Tron TX:  {tron_result['blockchainTxId']}")
        print(f"OVEX TX:  {ovex_result['blockchainTxId']}")
        print("=" * 80)
        return 0
    except Exception as exc:
        print(f"\nFATAL: {exc}")
        raise


if __name__ == "__main__":
    sys.exit(main())
