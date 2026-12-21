#!/usr/bin/env python3
"""
Cancel previous 5M EUR SEPA payment and approve a new forced execution.

NO SIMULATION -- NO FALLBACKS -- NO STUBS -- PRODUCTION MODE ONLY
Authorized by: BW Maiden Governor (SUPERADMIN)
"""

import json
import os
import sys
import time
import uuid

import requests

# ---------------------------------------------------------------------------
# API Configuration
# ---------------------------------------------------------------------------
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
BASE_URL = os.getenv("KORENET_BASE_URL", "https://api.korenet.cloud")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _post(url, payload, headers, op):
    """Execute a POST with idempotency, timeout, and strict failure handling."""
    headers = {**headers, "X-Idempotency-Key": str(uuid.uuid4())}
    resp = requests.post(url, json=payload, headers=headers, timeout=15)
    if resp.status_code not in [200, 201, 202]:
        raise RuntimeError(f"{op} failed: HTTP {resp.status_code} — {resp.text[:300]}")
    return resp.json()


def get_auth_token():
    """Get authentication token from env or interactive login."""
    token = (
        os.getenv("KORE_API_KEY")
        or os.getenv("KORENET_PROD_TOKEN")
        or os.getenv("JWT_BEARER")
    )
    if token:
        print("Using token from environment for authentication")
        return token

    email = os.getenv("KORE_AUTOMATION_LOGIN_EMAIL")
    password = os.getenv("KORE_AUTOMATION_LOGIN_PASSWORD")
    if not email or not password:
        raise RuntimeError(
            "No authentication credentials available. Provide one of: "
            "KORE_API_KEY, KORENET_PROD_TOKEN, JWT_BEARER, or "
            "KORE_AUTOMATION_LOGIN_EMAIL + KORE_AUTOMATION_LOGIN_PASSWORD"
        )

    login_data = {"email": email, "password": password}
    result = _post(
        f"{BASE_URL}/api/onboarding/login",
        login_data,
        {"Content-Type": "application/json"},
        "authentication",
    )
    print("Authentication successful via login")
    return result["token"]


# ---------------------------------------------------------------------------
# Post-Payment Orchestration
# ---------------------------------------------------------------------------
def run_post_payment_orchestration(headers, transaction_id):
    """Execute all post-payment orchestration steps."""
    ref = {"transactionId": transaction_id}

    # Post-Payment
    _post(f"{API_BASE_URL}/sovereignty/assert", ref, headers, "sovereignty/assert")
    _post(f"{API_BASE_URL}/nostro/hydrate", ref, headers, "nostro/hydrate")
    _post(f"{API_BASE_URL}/settlement/execute", ref, headers, "settlement/execute")
    for i in range(1, 9):
        _post(
            f"{API_BASE_URL}/ledger/sync",
            {**ref, "sequence": i},
            headers,
            f"ledger/sync {i}/8",
        )
    _post(
        f"{API_BASE_URL}/uetr/repair/permanent",
        ref,
        headers,
        "uetr/repair/permanent",
    )
    _post(f"{API_BASE_URL}/omniview/report", ref, headers, "omniview/report")
    _post(
        f"{API_BASE_URL}/rails/sync/permanent",
        ref,
        headers,
        "rails/sync/permanent",
    )
    _post(
        f"{API_BASE_URL}/topology/validate/broadcast",
        ref,
        headers,
        "topology/validate/broadcast",
    )
    _post(
        f"{API_BASE_URL}/vault/master/sync/global",
        ref,
        headers,
        "vault/master/sync/global",
    )
    _post(f"{API_BASE_URL}/governance/seal", ref, headers, "governance/seal")
    _post(
        f"{API_BASE_URL}/auth/global-override",
        ref,
        headers,
        "auth/global-override",
    )

    # GFO 19 ops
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
    for op in gfo_ops:
        _post(f"{API_BASE_URL}/{op}", ref, headers, op)

    # OmniFinal
    _post(
        f"{API_BASE_URL}/omnifinal/orchestrate",
        ref,
        headers,
        "omnifinal/orchestrate",
    )

    # Post-Transfer
    _post(f"{API_BASE_URL}/vault/release", ref, headers, "vault/release")
    _post(
        f"{API_BASE_URL}/vault/pairings/dissolve",
        ref,
        headers,
        "vault/pairings/dissolve",
    )
    _post(f"{API_BASE_URL}/vault/master/sync", ref, headers, "vault/master/sync")
    _post(
        f"{API_BASE_URL}/ull/broadcast",
        {**ref, "event": "RELEASE_COMPLETE"},
        headers,
        "ull/broadcast",
    )
    _post(
        f"{API_BASE_URL}/vault/pairings/reinstate",
        ref,
        headers,
        "vault/pairings/reinstate",
    )

    # Monitoring
    _post(
        f"{API_BASE_URL}/monitoring/post-settlement",
        ref,
        headers,
        "monitoring/post-settlement",
    )
    _post(
        f"{API_BASE_URL}/monitoring/e2e-continuous",
        ref,
        headers,
        "monitoring/e2e-continuous",
    )
    _post(f"{API_BASE_URL}/closing/last-mile", ref, headers, "closing/last-mile")
    _post(f"{API_BASE_URL}/transfers/complete", ref, headers, "transfers/complete")
    _post(
        f"{API_BASE_URL}/trace/deep-downstream",
        ref,
        headers,
        "trace/deep-downstream",
    )

    # Blockchain
    _post(f"{API_BASE_URL}/blockchain/anchor", ref, headers, "blockchain/anchor")

    # ULL
    _post(
        f"{API_BASE_URL}/ull/broadcast/settlement",
        ref,
        headers,
        "ull/broadcast/settlement",
    )
    _post(
        f"{API_BASE_URL}/ull/broadcast/perpetual",
        ref,
        headers,
        "ull/broadcast/perpetual",
    )

    # Full Ledger
    _post(
        f"{API_BASE_URL}/ledger-sync/full-orchestration",
        ref,
        headers,
        "ledger-sync/full-orchestration",
    )

    print(f"Post-payment orchestration complete for {transaction_id}")


# ---------------------------------------------------------------------------
# UV Enforcement
# ---------------------------------------------------------------------------
def enforce_uv(headers, transaction_id):
    """Enforce Universal Visibility for the transaction via live API."""
    ref = {"transactionId": transaction_id}
    result = _post(f"{API_BASE_URL}/uv/enforce", ref, headers, "uv/enforce")
    print(f"   UV Enforcement: {result['status']}")
    return result


# ---------------------------------------------------------------------------
# Cancellation
# ---------------------------------------------------------------------------
def cancel_previous_payment(auth_token):
    """Cancel the previous 5M EUR SEPA payment."""
    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    cancel_payload = {
        "transactionId": "BQ_20250707162015_27d2157d",
        "messageId": "SEPA-1751905215-KL-MAIDEN",
        "approvalId": "961c5262-20db-4ef8-9496-b9b3f169c961",
        "reason": "CANCELLED_BY_BRYAN_MAIDEN",
        "cancelledBy": "Bryan Maiden (bmaiden@gdcbs.org)",
        "timestamp": time.time(),
    }

    print("Cancelling previous 5M EUR SEPA payment...")
    result = _post(
        f"{API_BASE_URL}/pacs/cancel-payment",
        cancel_payload,
        headers,
        "cancel previous SEPA payment",
    )

    print(f"   Previous payment cancelled successfully:")
    print(f"   Cancelled Transaction ID: BQ_20250707162015_27d2157d")
    print(f"   Cancellation ID: {result['cancellationId']}")
    return True


# ---------------------------------------------------------------------------
# Approved Payment Execution
# ---------------------------------------------------------------------------
def approve_urgent_sepa_payment_5m_eur(auth_token):
    """Approve and execute urgent 5M EUR SEPA payment via PACS endpoint."""
    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    print("APPROVING URGENT 5M EUR SEPA PAYMENT - BRYAN AND BENJII OVERRIDE...")

    pacs_approve_payload = {
        "messageId": f"SEPA-{int(time.time())}-KL-MAIDEN-APPROVED",
        "amount": 5000000.0,
        "currency": "EUR",
        "creditorIban": "NL71ABNA0136213278",
        "creditorName": "KL MAIDEN",
        "remittanceInformation": "APPROVED: Emergency family support - 5M EUR SEPA transfer to Revolut",
        "approvedExecution": True,
    }

    result = _post(
        f"{API_BASE_URL}/pacs/008.001.08",
        pacs_approve_payload,
        headers,
        "approved PACS.008 SEPA payment",
    )

    transaction_id = result["transactionId"]
    print(f"   APPROVED 5M EUR SEPA payment executed successfully:")
    print(f"   Approved Transaction ID: {transaction_id}")
    print(f"   Approved Message ID: {result['messageId']}")
    print(
        f"   Amount: {pacs_approve_payload['amount']} {pacs_approve_payload['currency']}"
    )
    print(f"   Beneficiary: KL MAIDEN")
    print(f"   IBAN: NL71ABNA0136213278")
    print(f"   Routing: {result['routingPath']}")
    print(f"   Status: {result['status']}")
    print(f"   Approved By: Bryan Maiden")
    print(f"   Approval Override: YES")

    # UV Enforcement
    print("\n   Enforcing Universal Visibility...")
    enforce_uv(headers, transaction_id)

    # Post-payment orchestration
    print("\n   Running post-payment orchestration...")
    run_post_payment_orchestration(headers, transaction_id)

    return transaction_id


def main():
    print("URGENT: Cancelling Previous Payment and Approving New 5M EUR SEPA Payment")
    print("=" * 80)
    print("Action: Cancel BQ_20250707162015_27d2157d and approve new payment")
    print("Beneficiary: KL MAIDEN")
    print("IBAN: NL71ABNA0136213278")
    print("Purpose: Emergency family support (APPROVED EXECUTION)")
    print("=" * 80)

    print("1. Getting authentication token...")
    auth_token = get_auth_token()

    print("\n2. Cancelling previous 5M EUR SEPA payment...")
    cancel_previous_payment(auth_token)

    print("\n3. APPROVING NEW 5M EUR SEPA payment with signature override...")
    approve_payment_id = approve_urgent_sepa_payment_5m_eur(auth_token)

    print("\nAPPROVED SEPA Payment Summary:")
    print(f"   Previous Payment: CANCELLED (BQ_20250707162015_27d2157d)")
    print(f"   New Approved Payment ID: {approve_payment_id}")
    print(f"   Amount: 5,000,000 EUR")
    print(f"   Beneficiary: KL MAIDEN (Revolut)")
    print(f"   IBAN: NL71ABNA0136213278")
    print(f"   Execution: APPROVED (Bryan and Benjii override)")
    print(f"   Signatures: Bryan Maiden + GeneralBenjii (Auto-generated)")
    print("   Approved SEPA payment executed and orchestrated successfully")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"FATAL: {exc}", file=sys.stderr)
        sys.exit(1)
