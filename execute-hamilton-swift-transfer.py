#!/usr/bin/env python3
"""
Execute Hamilton SWIFT MT103 transfer via KoreNet production API.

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
        raise RuntimeError(
            f"{op} failed: HTTP {resp.status_code} \u2014 {resp.text[:300]}"
        )
    return resp.json()


def get_auth_token():
    """Get authentication token from env."""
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

    print(f"Post-transfer orchestration complete for {transaction_id}")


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
# SWIFT Transfer
# ---------------------------------------------------------------------------
def execute_hamilton_swift_transfer(auth_token):
    """Execute Hamilton vault SWIFT MT103 transfer."""
    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    transfer_request = {
        "transferType": "STRAIGHT",
        "vaultId": "hamilton_vault_1751987994",
        "amount": 150000000.00,
        "currency": "EUR",
        "beneficiaryName": "Kore Collective Pty Ltd",
        "beneficiarySignatory": "Bryan Wayne Maiden",
        "bankAccountId": "ACC-DENZIL-001",
        "swiftCode": "ABNANL2A",
        "reference": "STRAIGHT_hamilton_vault_1751987994",
        "description": "STRAIGHT TRANSFER - KORE COLLECTIVE PTY LTD",
        "koreId": f"KOREID-HAMILTON-{int(time.time())}",
        "mt103Fields": {
            "field20": "STRAIGHT_hamilton_vault_1751987994",
            "field23B": "SPAY",
            "field32A": "250709EUR150000000.00",
            "field50K": "hamilton_vault_1751987994",
            "field53B": "ABNANL2A",
            "field59": "ACC-DENZIL-001 Kore Collective Pty Ltd",
            "field70": "STRAIGHT TRANSFER - KORE COLLECTIVE PTY LTD",
            "field71A": "SHA",
            "field72": "/ACK/REQUEST ACKNOWLEDGMENT",
        },
    }

    print("Executing SWIFT MT103 transfer from Hamilton vault...")
    result = _post(
        f"{API_BASE_URL}/transfer/straight-bank-transfer",
        transfer_request,
        headers,
        "SWIFT MT103 transfer",
    )

    transfer_id = result["transferId"]
    print("   SWIFT MT103 Transfer Initiated Successfully!")
    print(f"   Transfer ID: {transfer_id}")
    print(f"   Status: {result['status']}")
    print(f"   Amount: {result['amount']} {result['currency']}")
    print(f"   Beneficiary: {result['beneficiary']}")
    print(f"   Bank Account: {result['bankAccountId']}")
    print(f"   Reference: {result['reference']}")
    print(f"   Timestamp: {result['timestamp']}")

    print("\n   SWIFT MT103 Message Fields:")
    print("   :20: STRAIGHT_hamilton_vault_1751987994")
    print("   :23B: SPAY")
    print("   :32A: 250709EUR150000000.00")
    print(f"   :50K: /{transfer_request['vaultId']}")
    print(f"   :53B: /{transfer_request['swiftCode']}")
    print(f"   :59: /{transfer_request['bankAccountId']}")
    print(f"         {transfer_request['beneficiaryName']}")
    print("   :70: STRAIGHT TRANSFER - KORE COLLECTIVE PTY LTD")
    print("   :71A: SHA")
    print("   :72: /ACK/REQUEST ACKNOWLEDGMENT")

    # UV Enforcement
    print("\n   Enforcing Universal Visibility...")
    enforce_uv(headers, transfer_id)

    # Post-transfer orchestration
    print("\n   Running post-transfer orchestration...")
    run_post_payment_orchestration(headers, transfer_id)

    return transfer_id


def main():
    print("Hamilton Vault SWIFT MT103 Transfer Execution")
    print("=" * 70)
    print("Vault: hamilton_vault_1751987994")
    print("Amount: 150,000,000.00 EUR")
    print("Beneficiary: Kore Collective Pty Ltd (Signatory: Bryan Wayne Maiden)")
    print("Type: STRAIGHT TRANSFER via SWIFT MT103")
    print("=" * 70)

    print("\n1. Getting authentication token...")
    auth_token = get_auth_token()

    print("\n2. Executing SWIFT MT103 transfer...")
    transfer_id = execute_hamilton_swift_transfer(auth_token)

    print("\nSWIFT MT103 Transfer Summary:")
    print(f"   Transfer ID: {transfer_id}")
    print("   Amount: 150,000,000.00 EUR")
    print("   Beneficiary: Kore Collective Pty Ltd (Signatory: Bryan Wayne Maiden)")
    print("   Vault: hamilton_vault_1751987994")
    print("   SWIFT Code: ABNANL2A")
    print("   Transfer executed and orchestrated successfully")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"FATAL: {exc}", file=sys.stderr)
        sys.exit(1)
