#!/usr/bin/env python3
"""
Generate comprehensive SEPA payment documentation with SWIFT MT103 and
PACS.008/009 MX confirmation, fetching live transaction state from API.

NO SIMULATION -- NO FALLBACKS -- NO STUBS -- PRODUCTION MODE ONLY
Authorized by: BW Maiden Governor (SUPERADMIN)
"""

import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone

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


def _get(url, headers, op):
    """Execute a GET with strict failure handling."""
    resp = requests.get(url, headers=headers, timeout=15)
    if resp.status_code not in [200]:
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
# Documentation Generation
# ---------------------------------------------------------------------------
def fetch_transaction_state(headers, transaction_id):
    """Fetch live transaction state from API."""
    result = _get(
        f"{API_BASE_URL}/transactions/{transaction_id}",
        headers,
        "fetch transaction state",
    )
    return result


def generate_mt103_from_server(headers, transaction_id):
    """Request MT103 generation from the server."""
    payload = {
        "transactionId": transaction_id,
        "format": "MT103",
        "messageType": "CUSTOMER_CREDIT_TRANSFER",
    }
    result = _post(
        f"{API_BASE_URL}/messaging/generate-mt103",
        payload,
        headers,
        "generate MT103",
    )
    return result


def generate_pacs008_from_server(headers, transaction_id):
    """Request PACS.008 MX generation from the server."""
    payload = {
        "transactionId": transaction_id,
        "format": "PACS.008.001.08",
        "messageType": "FIToFICustomerCreditTransfer",
    }
    result = _post(
        f"{API_BASE_URL}/messaging/generate-pacs008",
        payload,
        headers,
        "generate PACS.008",
    )
    return result


def generate_compliance_report(headers, transaction_id):
    """Fetch compliance report from server."""
    result = _get(
        f"{API_BASE_URL}/compliance/report/{transaction_id}",
        headers,
        "fetch compliance report",
    )
    return result


def build_documentation_pack(headers, transaction_id):
    """Build comprehensive documentation pack from live API data."""
    print(f"   Fetching transaction state for {transaction_id}...")
    txn_state = fetch_transaction_state(headers, transaction_id)

    print("   Generating MT103 confirmation...")
    mt103_data = generate_mt103_from_server(headers, transaction_id)

    print("   Generating PACS.008 MX document...")
    pacs008_data = generate_pacs008_from_server(headers, transaction_id)

    print("   Fetching compliance report...")
    compliance_data = generate_compliance_report(headers, transaction_id)

    documentation_pack = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "transactionId": transaction_id,
        "transactionState": txn_state,
        "mt103": mt103_data,
        "pacs008": pacs008_data,
        "compliance": compliance_data,
        "metadata": {
            "generator": "KoreNet PACS Processing System",
            "version": "production",
            "koreId": txn_state["koreId"],
            "uetr": txn_state["uetr"],
        },
    }

    return documentation_pack


def write_documentation(documentation_pack, transaction_id):
    """Write documentation pack to files."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    mt103_filename = f"SWIFT_MT103_CONFIRMATION_{transaction_id}.json"
    with open(mt103_filename, "w") as f:
        json.dump(documentation_pack["mt103"], f, indent=2)
    print(f"   Generated MT103: {mt103_filename}")

    pacs_filename = f"PACS008_CONFIRMATION_{timestamp}.json"
    with open(pacs_filename, "w") as f:
        json.dump(documentation_pack["pacs008"], f, indent=2)
    print(f"   Generated PACS.008: {pacs_filename}")

    pack_filename = f"DOCUMENTATION_PACK_{transaction_id}_{timestamp}.json"
    with open(pack_filename, "w") as f:
        json.dump(documentation_pack, f, indent=2)
    print(f"   Generated full pack: {pack_filename}")

    return mt103_filename, pacs_filename, pack_filename


def main():
    """Generate all payment documentation from live API data."""
    transaction_id = os.getenv("KORENET_TRANSACTION_ID", "TXN-20250816-2530D269")

    print("=" * 80)
    print("KORENET SEPA PACS.008 PAYMENT DOCUMENTATION GENERATOR")
    print("=" * 80)
    print(f"Transaction ID: {transaction_id}")
    print("Mode: PRODUCTION (live API)")
    print("=" * 80)

    print("\n1. Getting authentication token...")
    auth_token = get_auth_token()
    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    print("\n2. Building documentation pack from live data...")
    documentation_pack = build_documentation_pack(headers, transaction_id)

    print("\n3. Writing documentation files...")
    mt103_file, pacs_file, pack_file = write_documentation(
        documentation_pack, transaction_id
    )

    print("\n4. Enforcing Universal Visibility...")
    enforce_uv(headers, transaction_id)

    print("\n5. Running post-payment orchestration...")
    run_post_payment_orchestration(headers, transaction_id)

    txn = documentation_pack["transactionState"]
    print("\n" + "=" * 80)
    print("PAYMENT DOCUMENTATION SUMMARY")
    print("=" * 80)
    print(f"   Transaction ID: {transaction_id}")
    print(f"   Amount: {txn['amount']} {txn['currency']}")
    print(f"   Beneficiary: {txn['beneficiary']}")
    print(f"   IBAN: {txn['iban']}")
    print(f"   Status: {txn['status']}")
    print(f"   KoreID: {txn['koreId']}")
    print(f"   UETR: {txn['uetr']}")
    print(f"   MT103 File: {mt103_file}")
    print(f"   PACS.008 File: {pacs_file}")
    print(f"   Full Pack File: {pack_file}")
    print("=" * 80)
    print("Documentation generated and orchestrated successfully")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"FATAL: {exc}", file=sys.stderr)
        sys.exit(1)
