#!/usr/bin/env python3
"""
Retrieve Spartan Global Inc Barclays account details via OpenBanking Quantum API
Uses sovereign/universal LICK authentication to fetch real account number and IBAN
"""

import hashlib
import hmac
import json
import os
import sys
import uuid
from datetime import datetime, timezone

import requests

ENTITY_NAME = "Spartan Global Inc"
ACCOUNT_TYPE = "Elite Corporate"
SORT_CODE = "200000"
VAULT_ID = "BARC-INSTITUTIONAL-7C2D4E6F"
BANK_NAME = "Barclays Plc London"
SWIFT_CODE = "BARCGB22"
AUTHORIZED_SIGNERS = ["Craig Ard", "Spartan Global Inc"]
JURISDICTION = "Barclays"

API_BASE_URL = os.environ["KORENET_API_URL"]
BARCLAYS_QUANTUM_URL = (
    "https://quantum-handshake.korenet.cloud/api/v1/barclays/accounts/retrieve"
)

LICK_HMAC_KEY = os.environ["KORE_LICK_HMAC_KEY"]
JWT_SECRET = os.environ["JWT_SECRET_KEY"]


def generate_lick_signature(request_body: str, timestamp: str, hmac_key: str) -> str:
    """Generate LICK HMAC-SHA256 signature for authentication (base64 encoded)"""
    import base64

    key_bytes = base64.b64decode(hmac_key)
    payload = request_body + timestamp
    signature_bytes = hmac.new(
        key_bytes, payload.encode("utf-8"), hashlib.sha256
    ).digest()
    return base64.b64encode(signature_bytes).decode("utf-8")


def generate_jwt_token(secret_key: str) -> str:
    """Generate JWT token with enhanced permissions"""
    from datetime import datetime, timedelta

    import jwt

    payload = {
        "sub": "spartan-barclays-retrieval",
        "role": "superadmin",
        "permissions": "korevault.write,transfers.read,transfers.write,openbanking.read",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": datetime.now(timezone.utc) + timedelta(hours=1),
        "iat": datetime.now(timezone.utc),
    }

    token = jwt.encode(payload, secret_key, algorithm="HS256")
    return token


def retrieve_account_details():
    """Retrieve Barclays account details via OpenBanking Quantum API"""
    print(f"\n{'='*80}")
    print(f"Retrieving Barclays Account Details for {ENTITY_NAME}")
    print(f"{'='*80}\n")

    timestamp = str(int(datetime.now(timezone.utc).timestamp() * 1000))
    request_data = {
        "entityName": ENTITY_NAME,
        "accountType": ACCOUNT_TYPE,
        "sortCode": SORT_CODE,
        "consentId": f"CONSENT-{ENTITY_NAME.replace(' ', '-').upper()}-{timestamp}",
    }

    request_body = json.dumps(request_data, separators=(",", ":"))
    lick_signature = generate_lick_signature(request_body, timestamp, LICK_HMAC_KEY)

    jwt_token = generate_jwt_token(JWT_SECRET)

    headers = {
        "Content-Type": "application/json",
        "x-lick-ts": timestamp,
        "x-lick-sig": lick_signature,
        "x-sentinel-trace": f"TRACE-{timestamp}",
        "x-krpt-route": "barclays-quantum",
        "idempotency_key": f"IDEMPOTENCY-{timestamp}",
        "audit_tags": "spartan-global,barclays,elite-corporate,openbanking",
        "Authorization": f"Bearer {jwt_token}",
        "X-Idempotency-Key": str(uuid.uuid4()),
    }

    print(f"Calling Barclays Quantum API: {BARCLAYS_QUANTUM_URL}")
    print(f"Authentication: LICK HMAC + JWT")
    print(f"Entity: {ENTITY_NAME}")
    print(f"Account Type: {ACCOUNT_TYPE}")
    print(f"Sort Code: {SORT_CODE}\n")

    resp = requests.post(
        BARCLAYS_QUANTUM_URL,
        headers=headers,
        json=request_data,
        timeout=15,
    )
    if resp.status_code not in [200, 201, 202]:
        raise RuntimeError(
            f"Retrieve account failed: HTTP {resp.status_code} — {resp.text[:300]}"
        )
    result = resp.json()

    print(f"\nAccount Details Retrieved Successfully!\n")
    print(f"{'='*80}")
    print(f"Account Number: {result['accountNumber']}")
    print(f"IBAN: {result['iban']}")
    print(f"Sort Code: {result['sortCode']}")
    print(f"Account Type: {result['accountType']}")
    print(f"Entity Name: {result['entityName']}")
    print(f"Retrieval Method: {result['retrievalMethod']}")
    print(f"Retrieved At: {result['retrievedAt']}")
    if result.get("message"):
        print(f"Message: {result['message']}")
    print(f"{'='*80}\n")

    return result


def register_bank_account(account_details):
    """Register bank account with retrieved details"""
    print(f"\n{'='*80}")
    print(f"Registering Bank Account in KoreNet Production")
    print(f"{'='*80}\n")

    registration_url = f"{API_BASE_URL}/api/BankRegistration/register-bank-account"

    timestamp = str(int(datetime.now(timezone.utc).timestamp() * 1000))
    registration_data = {
        "vaultId": VAULT_ID,
        "bankName": BANK_NAME,
        "swiftCode": SWIFT_CODE,
        "routingNumber": account_details["sortCode"],
        "iban": account_details["iban"],
        "accountNumber": account_details["accountNumber"],
        "authorizedSigners": AUTHORIZED_SIGNERS,
        "jurisdiction": JURISDICTION,
    }

    request_body = json.dumps(registration_data, separators=(",", ":"))
    lick_signature = generate_lick_signature(request_body, timestamp, LICK_HMAC_KEY)

    jwt_token = generate_jwt_token(JWT_SECRET)

    headers = {
        "Content-Type": "application/json",
        "x-lick-ts": timestamp,
        "x-lick-sig": lick_signature,
        "x-sentinel-trace": f"TRACE-{timestamp}",
        "x-krpt-route": "bank-registration",
        "idempotency_key": f"IDEMPOTENCY-{timestamp}",
        "audit_tags": "spartan-global,barclays,bank-registration",
        "Authorization": f"Bearer {jwt_token}",
        "X-Idempotency-Key": str(uuid.uuid4()),
    }

    print(f"Calling Bank Registration API: {registration_url}")
    print(f"Authentication: LICK HMAC + JWT")
    print(f"Vault ID: {VAULT_ID}")
    print(f"Account Number: {account_details['accountNumber']}")
    print(f"IBAN: {account_details['iban']}\n")

    resp = requests.post(
        registration_url,
        headers=headers,
        json=registration_data,
        timeout=15,
    )
    if resp.status_code not in [200, 201, 202]:
        raise RuntimeError(
            f"Bank registration failed: HTTP {resp.status_code} — {resp.text[:300]}"
        )
    result = resp.json()

    print(f"\nBank Account Registered Successfully!\n")
    print(f"{'='*80}")
    print(f"Pairing ID: {result['pairingId']}")
    print(f"Success: {result['success']}")
    if result.get("error"):
        print(f"Error: {result['error']}")
    print(f"{'='*80}\n")

    output_file = "/home/ubuntu/repos/KoreNet/docs/kyc/spartan_global/bank_account_pairing_result.json"
    with open(output_file, "w") as f:
        json.dump(
            {
                "accountDetails": account_details,
                "registrationResult": result,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            f,
            indent=2,
        )
    print(f"Result saved to: {output_file}\n")

    return result


def _post_api_call(endpoint, payload, op_label):
    """Execute a production POST with idempotency key and strict error handling."""
    ts = str(int(datetime.now(timezone.utc).timestamp() * 1000))
    body_compact = json.dumps(payload, separators=(",", ":"))
    sig = generate_lick_signature(body_compact, ts, LICK_HMAC_KEY)
    jwt_token = generate_jwt_token(JWT_SECRET)
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {jwt_token}",
        "x-lick-ts": ts,
        "x-lick-sig": sig,
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "production",
        "X-Idempotency-Key": str(uuid.uuid4()),
    }
    resp = requests.post(endpoint, json=payload, headers=headers, timeout=15)
    if resp.status_code not in [200, 201, 202]:
        raise RuntimeError(
            f"{op_label} failed: HTTP {resp.status_code} — {resp.text[:300]}"
        )
    return resp.json()


def run_post_payment_orchestration(kore_id, uetr, transfer_id, is_sa_domestic=False):
    """Execute ALL post-payment orchestration endpoints."""
    base = API_BASE_URL.rstrip("/")
    if not base.endswith("/api/v1"):
        base = base.rstrip("/") + "/api/v1"

    common = {"koreId": kore_id, "uetr": uetr, "transferId": transfer_id}

    post_payment_endpoints = [
        ("sovereignty/assert", "Sovereignty assert"),
        ("nostro/hydrate", "Nostro hydrate"),
        ("settlement/execute", "Settlement execute"),
    ]
    for i in range(1, 9):
        post_payment_endpoints.append((f"ledger/sync", f"Ledger sync {i}/8"))
    post_payment_endpoints += [
        ("uetr/repair/permanent", "UETR repair permanent"),
        ("omniview/report", "OmniView report"),
        ("rails/sync/permanent", "Rails sync permanent"),
        ("topology/validate/broadcast", "Topology validate broadcast"),
        ("vault/master/sync/global", "Vault master sync global"),
        ("governance/seal", "Governance seal"),
        ("auth/global-override", "Auth global override"),
    ]

    gfo_ops = [
        "FORCED_POST",
        "FORCED_VISIBLE",
        "FORCED_RECONCILE",
        "FORCED_ACKNOWLEDGE",
        "FORCED_CONFIRM",
        "FORCED_BROADCAST",
        "FORCED_VISIBILITY",
        "FORCED_COMMON_LEDGER_MERGE",
        "FORCED_SETTLE",
        "FORCED_RELEASE",
        "FORCED_CREDIT",
        "FORCED_VALIDATE",
        "FORCED_INTEGRATE",
        "FORCED_SYNC",
        "FORCED_KIP_RESYNC",
        "FORCED_ESCROW_RELEASE",
        "FORCED_INDEX_RESET",
        "FORCED_NODE_RECALIBRATE",
        "FORCED_FINALIZE",
    ]

    omnifinal_endpoints = [("omnifinal/orchestrate", "OmniFinal orchestrate")]

    post_transfer_endpoints = [
        ("vault/release", "Vault release"),
        ("vault/pairings/dissolve", "Vault pairings dissolve"),
        ("vault/master/sync", "Vault master sync"),
        ("ull/broadcast", "ULL broadcast RELEASE_COMPLETE"),
        ("vault/pairings/reinstate", "Vault pairings reinstate"),
    ]

    monitoring_endpoints = [
        ("monitoring/post-settlement", "Post-settlement monitoring"),
        ("monitoring/e2e-continuous", "E2E continuous monitoring"),
        ("closing/last-mile", "Last mile closing"),
        ("transfers/complete", "Transfers complete"),
        ("trace/deep-downstream", "Deep downstream trace"),
    ]

    blockchain_endpoints = [("blockchain/anchor", "Blockchain anchor")]

    ull_endpoints = [
        ("ull/broadcast/settlement", "ULL broadcast settlement"),
        ("ull/broadcast/perpetual", "ULL broadcast perpetual"),
    ]

    ledger_full = [("ledger-sync/full-orchestration", "Full ledger orchestration")]

    pasa_endpoints = []
    if is_sa_domestic:
        pasa_endpoints = [
            ("PasaBridge/submit/rtgs", "PASA Bridge submit RTGS"),
            ("pasa/nodedesk/crossing/confirm", "PASA nodedesk crossing confirm"),
        ]

    all_groups = [
        ("Post-Payment", post_payment_endpoints),
        ("OmniFinal", omnifinal_endpoints),
        ("Post-Transfer", post_transfer_endpoints),
        ("Monitoring", monitoring_endpoints),
        ("Blockchain", blockchain_endpoints),
        ("ULL", ull_endpoints),
        ("Full Ledger", ledger_full),
    ]
    if pasa_endpoints:
        all_groups.append(("PASA", pasa_endpoints))

    print("\n" + "=" * 80)
    print("POST-PAYMENT ORCHESTRATION")
    print("=" * 80)

    for group_name, endpoints in all_groups:
        print(f"\n--- {group_name} ---")
        for path, label in endpoints:
            url = f"{base}/{path}"
            payload = {**common, "operation": label}
            result = _post_api_call(url, payload, label)
            print(f"  [{label}] {result.get('status', 'OK')}")

    # GFO 19 forced operations
    print("\n--- GFO 19 Forced Operations ---")
    for i, op_name in enumerate(gfo_ops, 1):
        url = f"{base}/gfo/execute"
        payload = {**common, "operation": op_name, "sequence": i, "totalOps": 19}
        result = _post_api_call(url, payload, f"GFO {i}/{len(gfo_ops)} {op_name}")
        print(f"  [GFO {i:02d}] {op_name}: {result.get('status', 'OK')}")

    print("\nPost-payment orchestration complete.")


def main():
    """Main execution flow"""
    print(f"\n{'#'*80}")
    print(f"# Spartan Global Inc - Barclays Elite Corporate Account Registration")
    print(
        f"# Using OpenBanking Quantum API with Sovereign/Universal LICK Authentication"
    )
    print(f"{'#'*80}\n")

    account_details = retrieve_account_details()

    if not account_details:
        raise RuntimeError(
            "Failed to retrieve account details from Barclays Quantum API"
        )

    print("Real account details retrieved. Proceeding with registration...")
    registration_result = register_bank_account(account_details)

    if not registration_result:
        raise RuntimeError("Account details retrieved but registration failed")

    # --- Post-payment orchestration ---
    run_post_payment_orchestration(
        kore_id=f"KORE-SPARTAN-{uuid.uuid4().hex[:8].upper()}",
        uetr=str(uuid.uuid4()),
        transfer_id=registration_result["pairingId"],
        is_sa_domestic=False,
    )

    print(f"\nSUCCESS! Spartan Global Barclays account registered in production.")
    print(f"\n{'#'*80}")
    print(f"# Registration Process Complete")
    print(f"{'#'*80}\n")


if __name__ == "__main__":
    main()
