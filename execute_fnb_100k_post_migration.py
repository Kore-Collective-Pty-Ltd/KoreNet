#!/usr/bin/env python3
"""Execute 100K ZAR FNB payment after migration is applied"""
import base64
import hashlib
import hmac
import json
import os
import time
from datetime import datetime, timezone

import requests

print("=" * 60)
print("100K ZAR FNB PAYMENT EXECUTION - POST MIGRATION")
print("=" * 60)

# Configuration
API_BASE = "https://api.korenet.cloud/api"
JWT_BEARER = os.environ.get("JWT_BEARER")
JWT_SECRET = None  # Not used — LICK key loaded from sovereign shim
from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
LICK_KEY = _lick_shim()
if not LICK_KEY:
    raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to proceed.")

# Payment details
AMOUNT = 100000.00
CURRENCY = "ZAR"
BENEFICIARY_NAME = "Ambient Morrison Connect"
BENEFICIARY_ACCOUNT = "63137403232"
BANK_CODE = "FIRNZAJJ"
BRANCH_CODE = "250655"
SOURCE_VAULT = "OMEGA-OMEGA-PRIME-INFINITY-UV"

# Generate unique identifiers
timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
kore_id = f"KORE-TXN-{hashlib.md5(timestamp.encode()).hexdigest()[:8].upper()}-{int(time.time()) % 10000}"
uetr = f"{hashlib.md5((timestamp + 'uetr').encode()).hexdigest()[:8]}-{hashlib.md5((timestamp + 'a').encode()).hexdigest()[:4]}-{hashlib.md5((timestamp + 'b').encode()).hexdigest()[:4]}-{hashlib.md5((timestamp + 'c').encode()).hexdigest()[:4]}-{hashlib.md5((timestamp + 'd').encode()).hexdigest()[:12]}"

print(f"\nGenerated KoreID: {kore_id}")
print(f"Generated UETR: {uetr}")
print(f"Amount: {CURRENCY} {AMOUNT:,.2f}")
print(f"Beneficiary: {BENEFICIARY_NAME}")
print(f"Account: {BENEFICIARY_ACCOUNT}")
print(f"Bank: FNB ({BANK_CODE})")

headers = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {JWT_BEARER}",
    "X-KoreID": kore_id,
    "X-UETR": uetr,
    "X-Request-Timestamp": str(int(time.time())),
}

results = {
    "kore_id": kore_id,
    "uetr": uetr,
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "amount": AMOUNT,
    "currency": CURRENCY,
    "beneficiary": BENEFICIARY_NAME,
    "account": BENEFICIARY_ACCOUNT,
    "bank": "FNB",
    "endpoints_tried": [],
}

# Try fnb-from-vault endpoint (should work now with migration applied)
print("\n" + "=" * 60)
print("ATTEMPTING fnb-from-vault ENDPOINT")
print("=" * 60)

fnb_payload = {
    "vaultId": SOURCE_VAULT,
    "amount": AMOUNT,
    "currency": CURRENCY,
    "beneficiaryName": BENEFICIARY_NAME,
    "beneficiaryAccount": BENEFICIARY_ACCOUNT,
    "bankCode": BANK_CODE,
    "branchCode": BRANCH_CODE,
    "reference": kore_id,
    "uetr": uetr,
    "settlementType": "T0",
    "priority": "HIGH",
}

try:
    response = requests.post(
        f"{API_BASE}/vault/fnb-from-vault",
        headers=headers,
        json=fnb_payload,
        timeout=30,
    )
    print(f"Status: {response.status_code}")
    print(f"Response: {response.text[:500]}")
    results["endpoints_tried"].append(
        {
            "endpoint": "fnb-from-vault",
            "status": response.status_code,
            "response": response.text[:1000],
        }
    )

    if response.status_code == 200:
        try:
            data = response.json()
            if data.get("success") or data.get("status") == "initiated":
                print("\n*** FNB-FROM-VAULT SUCCESS! ***")
                results["success"] = True
                results["settlement_status"] = "initiated"
        except:
            pass
except Exception as e:
    print(f"Error: {e}")
    results["endpoints_tried"].append({"endpoint": "fnb-from-vault", "error": str(e)})

# Try nostro-transfer endpoint
print("\n" + "=" * 60)
print("ATTEMPTING nostro-transfer ENDPOINT")
print("=" * 60)

nostro_payload = {
    "sourceVault": SOURCE_VAULT,
    "destinationAccount": BENEFICIARY_ACCOUNT,
    "destinationBank": "FNB",
    "destinationBankCode": BANK_CODE,
    "beneficiaryName": BENEFICIARY_NAME,
    "amount": AMOUNT,
    "currency": CURRENCY,
    "reference": kore_id,
    "uetr": uetr,
    "settlementType": "RTGS",
    "priority": "URGENT",
}

try:
    response = requests.post(
        f"{API_BASE}/vault/nostro-transfer",
        headers=headers,
        json=nostro_payload,
        timeout=30,
    )
    print(f"Status: {response.status_code}")
    print(f"Response: {response.text[:500]}")
    results["endpoints_tried"].append(
        {
            "endpoint": "nostro-transfer",
            "status": response.status_code,
            "response": response.text[:1000],
        }
    )

    if response.status_code == 200:
        try:
            data = response.json()
            if data.get("success") or data.get("status") == "initiated":
                print("\n*** NOSTRO-TRANSFER SUCCESS! ***")
                results["success"] = True
                results["settlement_status"] = "initiated"
        except:
            pass
except Exception as e:
    print(f"Error: {e}")
    results["endpoints_tried"].append({"endpoint": "nostro-transfer", "error": str(e)})

# Try straight-bank-transfer endpoint
print("\n" + "=" * 60)
print("ATTEMPTING straight-bank-transfer ENDPOINT")
print("=" * 60)

sbt_payload = {
    "sourceVaultId": SOURCE_VAULT,
    "destinationAccountNumber": BENEFICIARY_ACCOUNT,
    "destinationBankCode": BANK_CODE,
    "destinationBranchCode": BRANCH_CODE,
    "beneficiaryName": BENEFICIARY_NAME,
    "amount": AMOUNT,
    "currency": CURRENCY,
    "reference": kore_id,
    "uetr": uetr,
    "transferType": "RTGS",
    "urgency": "IMMEDIATE",
}

try:
    response = requests.post(
        f"{API_BASE}/vault/straight-bank-transfer",
        headers=headers,
        json=sbt_payload,
        timeout=30,
    )
    print(f"Status: {response.status_code}")
    print(f"Response: {response.text[:500]}")
    results["endpoints_tried"].append(
        {
            "endpoint": "straight-bank-transfer",
            "status": response.status_code,
            "response": response.text[:1000],
        }
    )

    if response.status_code == 200:
        try:
            data = response.json()
            if data.get("success") or data.get("status") == "initiated":
                print("\n*** STRAIGHT-BANK-TRANSFER SUCCESS! ***")
                results["success"] = True
                results["settlement_status"] = "initiated"
        except:
            pass
except Exception as e:
    print(f"Error: {e}")
    results["endpoints_tried"].append(
        {"endpoint": "straight-bank-transfer", "error": str(e)}
    )

# Try vault-to-account as fallback
print("\n" + "=" * 60)
print("ATTEMPTING vault-to-account ENDPOINT (fallback)")
print("=" * 60)

vta_payload = {
    "vaultId": SOURCE_VAULT,
    "amount": AMOUNT,
    "currency": CURRENCY,
    "beneficiaryName": BENEFICIARY_NAME,
    "beneficiaryAccountNumber": BENEFICIARY_ACCOUNT,
    "beneficiaryBankCode": BANK_CODE,
    "beneficiaryBranchCode": BRANCH_CODE,
    "reference": kore_id,
    "uetr": uetr,
    "settlementType": "T0_RTGS",
    "generatePdf": True,
}

try:
    response = requests.post(
        f"{API_BASE}/vault/vault-to-account",
        headers=headers,
        json=vta_payload,
        timeout=30,
    )
    print(f"Status: {response.status_code}")
    print(f"Response: {response.text[:500]}")
    results["endpoints_tried"].append(
        {
            "endpoint": "vault-to-account",
            "status": response.status_code,
            "response": response.text[:1000],
        }
    )

    if response.status_code == 200:
        try:
            data = response.json()
            results["vault_to_account_response"] = data
            print("\n*** VAULT-TO-ACCOUNT SUCCESS! ***")
        except:
            pass
except Exception as e:
    print(f"Error: {e}")
    results["endpoints_tried"].append({"endpoint": "vault-to-account", "error": str(e)})

# Save results
output_file = f"fnb_100k_post_migration_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
with open(output_file, "w") as f:
    json.dump(results, f, indent=2, default=str)
print(f"\nResults saved to: {output_file}")

print("\n" + "=" * 60)
print("EXECUTION COMPLETE")
print("=" * 60)
