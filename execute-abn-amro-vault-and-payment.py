#!/usr/bin/env python3
"""
ABN AMRO Vault Creation & 10M EUR Payment to EM SWART
======================================================

Production-hardened execution:
- 1B EUR Kore Collective vault creation in ABN AMRO
- 10M EUR SEPA payment to EM SWART (NL71ABNA0136213278)
- Full post-payment orchestration (sovereignty, nostro, settlement, ledger sync x8, etc.)
- GFO 19 operations, OmniFinal, post-transfer, monitoring, blockchain, ULL, full ledger
"""

import json
import os
import time
import uuid

import requests

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
BASE_URL = "https://api.korenet.cloud"


def _post(url, payload, headers, op):
    """Execute a POST with idempotency key, timeout, and strict error handling."""
    headers["X-Idempotency-Key"] = str(uuid.uuid4())
    resp = requests.post(url, json=payload, headers=headers, timeout=15)
    if resp.status_code not in [200, 201, 202]:
        raise RuntimeError(f"{op} failed: HTTP {resp.status_code} — {resp.text[:300]}")
    return resp.json()


def get_auth_token():
    """Get authentication token for eddy@korenet.vip"""
    login_data = {
        "email": os.getenv("KORENET_EMAIL", "eddy@korenet.vip"),
        "password": os.getenv("KORENET_PASSWORD", ""),
    }

    headers = {"Content-Type": "application/json"}
    result = _post(
        f"{BASE_URL}/api/onboarding/login",
        login_data,
        headers,
        "Authentication",
    )
    print("Authentication successful")
    return result["token"]


def create_abn_amro_vault_1b_eur(auth_token):
    """Create 1B EUR Kore Collective vault in ABN AMRO"""
    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    dubai_vault_payload = {
        "custodianId": "kore-collective-abn-amro-netherlands",
        "reserveAmount": 1000000000.0,
        "currency": "EUR",
        "vaultType": "kore_collective_institutional",
        "bankName": "ABN AMRO Bank N.V.",
        "jurisdiction": "Netherlands",
        "swiftCode": "ABNANL2A",
    }

    print("Creating 1B EUR Kore Collective vault in ABN AMRO...")
    result = _post(
        f"{BASE_URL}/api/institutionalvault/dubai/create-vault",
        dubai_vault_payload,
        headers,
        "ABN AMRO vault creation",
    )

    vault_id = result["vaultId"]
    status = result["status"]
    print(f"   Vault ID: {vault_id}")
    print(f"   Status: {status}")
    print(f"   Bank: ABN AMRO Bank N.V.")
    print(f"   Amount: 1,000,000,000 EUR")
    print(f"   SWIFT: ABNANL2A")
    print(f"   Jurisdiction: Netherlands")
    return vault_id


def execute_10m_eur_payment_em_swart(auth_token):
    """Execute 10M EUR payment to EM SWART at NL71 account"""
    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    dubai_payment_payload = {
        "amount": 10000000.0,
        "currency": "EUR",
        "beneficiaryAccount": "NL71ABNA0136213278",
        "beneficiaryName": "EM SWART",
        "paymentReference": (
            "10M EUR institutional transfer to EM SWART"
            " - ABN AMRO routing via Dubai vault"
        ),
        "swiftCode": "ABNANL2A",
    }

    print("Executing 10M EUR payment to EM SWART...")
    result = _post(
        f"{BASE_URL}/api/institutionalvault/dubai/payment",
        dubai_payment_payload,
        headers,
        "10M EUR payment to EM SWART",
    )

    payment_id = result["paymentId"]
    transaction_id = result["transactionId"]
    status = result["status"]
    print(f"   Payment ID: {payment_id}")
    print(f"   Transaction ID: {transaction_id}")
    print(f"   Status: {status}")
    print(f"   Amount: 10,000,000 EUR")
    print(f"   Beneficiary: EM SWART")
    print(f"   IBAN: NL71ABNA0136213278")
    return transaction_id


def run_post_payment_orchestration(auth_token, transaction_id):
    """Run ALL post-payment orchestration steps required by production rules."""
    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }
    base = API_BASE_URL
    tx_ref = {
        "transactionId": transaction_id,
        "currency": "EUR",
        "amount": 10000000.0,
    }

    # --- Post-Payment ---
    post_payment_ops = [
        ("sovereignty/assert", {**tx_ref, "jurisdiction": "Netherlands"}),
        ("nostro/hydrate", {**tx_ref, "nostroBank": "ABN AMRO Bank N.V."}),
        ("settlement/execute", {**tx_ref, "settlementType": "SEPA_INSTANT"}),
    ]
    for i in range(1, 9):
        post_payment_ops.append(
            ("ledger/sync", {**tx_ref, "syncRound": i, "mode": "full"})
        )
    post_payment_ops += [
        ("uetr/repair/permanent", {**tx_ref}),
        ("omniview/report", {**tx_ref}),
        ("rails/sync/permanent", {**tx_ref}),
        ("topology/validate/broadcast", {**tx_ref}),
        ("vault/master/sync/global", {**tx_ref}),
        ("governance/seal", {**tx_ref}),
        ("auth/global-override", {**tx_ref}),
    ]
    for endpoint, payload in post_payment_ops:
        op_name = f"Post-Payment {endpoint}"
        print(f"  -> {op_name}")
        _post(f"{base}/{endpoint}", payload, {**headers}, op_name)

    # --- GFO 19 operations ---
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
    for endpoint in gfo_ops:
        op_name = f"GFO {endpoint}"
        print(f"  -> {op_name}")
        _post(
            f"{base}/{endpoint}",
            {**tx_ref, "superadminOverride": True},
            {**headers},
            op_name,
        )

    # --- OmniFinal ---
    print("  -> OmniFinal orchestrate")
    _post(
        f"{base}/omnifinal/orchestrate",
        {**tx_ref},
        {**headers},
        "OmniFinal orchestrate",
    )

    # --- Post-Transfer ---
    post_transfer_ops = [
        ("vault/release", {**tx_ref}),
        ("vault/pairings/dissolve", {**tx_ref}),
        ("vault/master/sync", {**tx_ref}),
        ("ull/broadcast", {**tx_ref, "eventType": "RELEASE_COMPLETE"}),
        ("vault/pairings/reinstate", {**tx_ref}),
    ]
    for endpoint, payload in post_transfer_ops:
        op_name = f"Post-Transfer {endpoint}"
        print(f"  -> {op_name}")
        _post(f"{base}/{endpoint}", payload, {**headers}, op_name)

    # --- Monitoring ---
    monitoring_ops = [
        "monitoring/post-settlement",
        "monitoring/e2e-continuous",
        "closing/last-mile",
        "transfers/complete",
        "trace/deep-downstream",
    ]
    for endpoint in monitoring_ops:
        op_name = f"Monitoring {endpoint}"
        print(f"  -> {op_name}")
        _post(f"{base}/{endpoint}", {**tx_ref}, {**headers}, op_name)

    # --- Blockchain ---
    print("  -> Blockchain anchor")
    _post(f"{base}/blockchain/anchor", {**tx_ref}, {**headers}, "Blockchain anchor")

    # --- ULL ---
    for endpoint in ["ull/broadcast/settlement", "ull/broadcast/perpetual"]:
        op_name = f"ULL {endpoint}"
        print(f"  -> {op_name}")
        _post(f"{base}/{endpoint}", {**tx_ref}, {**headers}, op_name)

    # --- Full Ledger ---
    print("  -> Full Ledger orchestration")
    _post(
        f"{base}/ledger-sync/full-orchestration",
        {**tx_ref},
        {**headers},
        "Full Ledger orchestration",
    )

    print("Post-payment orchestration complete.")


def main():
    print("ABN AMRO Vault Creation & 10M EUR Payment to EM SWART")
    print("=" * 70)

    print("1. Getting authentication token...")
    auth_token = get_auth_token()

    print("\n2. Creating 1B EUR Kore Collective vault in ABN AMRO...")
    vault_id = create_abn_amro_vault_1b_eur(auth_token)

    print("\n3. Executing 10M EUR payment to EM SWART...")
    transaction_id = execute_10m_eur_payment_em_swart(auth_token)

    print("\n4. Running post-payment orchestration...")
    run_post_payment_orchestration(auth_token, transaction_id)

    print("\nABN AMRO Operations Summary:")
    print(f"   Vault ID: {vault_id}")
    print(f"   Vault Amount: 1,000,000,000 EUR")
    print(f"   Payment Transaction ID: {transaction_id}")
    print(f"   Payment Amount: 10,000,000 EUR")
    print(f"   Beneficiary: EM SWART")
    print(f"   IBAN: NL71ABNA0136213278")
    print(f"   Bank: ABN AMRO Bank N.V.")
    print("\nABN AMRO operations completed successfully!")


if __name__ == "__main__":
    main()
