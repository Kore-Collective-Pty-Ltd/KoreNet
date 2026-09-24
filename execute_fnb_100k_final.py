#!/usr/bin/env python3
"""
Execute 100K ZAR FNB Payment - Final Attempt After PR #1521 Merge
"""

import base64
import hashlib
import hmac
import json
import os
import time
import uuid
from datetime import datetime, timezone

import requests

# Configuration
API_BASE = "https://api.korenet.cloud"
AMOUNT = 100000.00
CURRENCY = "ZAR"
BENEFICIARY_NAME = "Ambient Morrison Connect"
BENEFICIARY_ACCOUNT = "63137403232"
BANK_NAME = "FNB"
BRANCH_CODE = "250655"
SWIFT_CODE = "FIRNZAJJ"
SOURCE_VAULT = "OMEGA-OMEGA-PRIME-INFINITY-UV"
NOSTRO_VAULT = "INVESTEC-NOSTRO-MARJORIE-20B"

# LICK HMAC Key from Azure Key Vault
LICK_HMAC_KEY = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
if not LICK_HMAC_KEY:
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    LICK_HMAC_KEY = _lick_shim()
    if not LICK_HMAC_KEY:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to proceed.")
# Generate identifiers
timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
kore_id = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{timestamp[-4:]}"
uetr = str(uuid.uuid4())
unix_ts = str(int(time.time()))

print(f"=" * 80)
print(f"100K ZAR FNB PAYMENT - FINAL EXECUTION AFTER PR #1521 MERGE")
print(f"=" * 80)
print(f"KoreID: {kore_id}")
print(f"UETR: {uetr}")
print(f"Amount: {CURRENCY} {AMOUNT:,.2f}")
print(f"Beneficiary: {BENEFICIARY_NAME}")
print(f"Account: {BENEFICIARY_ACCOUNT}")
print(f"Bank: {BANK_NAME} ({SWIFT_CODE})")
print(f"Source Vault: {SOURCE_VAULT}")
print(f"=" * 80)


def generate_lick_signature(body_json, timestamp):
    """Generate LICK HMAC-SHA256 signature"""
    key_bytes = base64.b64decode(LICK_HMAC_KEY)
    canonical = body_json + "\n" + timestamp
    signature = hmac.new(
        key_bytes, canonical.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return signature


results = {
    "kore_id": kore_id,
    "uetr": uetr,
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "amount": AMOUNT,
    "currency": CURRENCY,
    "beneficiary": BENEFICIARY_NAME,
    "account": BENEFICIARY_ACCOUNT,
    "bank": BANK_NAME,
    "source_vault": SOURCE_VAULT,
    "endpoints_tried": [],
    "success": False,
}

# Try fnb-from-vault endpoint (AllowAnonymous - should work after migration)
print(f"\n[1] Trying fnb-from-vault endpoint (AllowAnonymous)...")
fnb_payload = {
    "vaultId": SOURCE_VAULT,
    "amount": AMOUNT,
    "currency": CURRENCY,
    "beneficiaryName": BENEFICIARY_NAME,
    "beneficiaryAccount": BENEFICIARY_ACCOUNT,
    "beneficiaryBank": BANK_NAME,
    "branchCode": BRANCH_CODE,
    "swiftCode": SWIFT_CODE,
    "reference": kore_id,
    "uetr": uetr,
    "settlementMode": "T+0",
}

headers = {"Content-Type": "application/json", "X-KoreID": kore_id, "X-UETR": uetr}

try:
    response = requests.post(
        f"{API_BASE}/api/transfer/fnb-from-vault",
        json=fnb_payload,
        headers=headers,
        timeout=60,
    )
    print(f"    Status: {response.status_code}")
    print(f"    Response: {response.text[:500]}")
    results["endpoints_tried"].append(
        {
            "endpoint": "fnb-from-vault",
            "status": response.status_code,
            "response": response.text[:1000],
        }
    )
    if response.status_code in [200, 201]:
        try:
            resp_json = response.json()
            if resp_json.get("success") or resp_json.get("status") == "initiated":
                results["success"] = True
                print(f"    SUCCESS!")
        except:
            pass
except Exception as e:
    print(f"    Error: {str(e)}")
    results["endpoints_tried"].append({"endpoint": "fnb-from-vault", "error": str(e)})

# Try vault-to-account endpoint with LICK
print(f"\n[2] Trying vault-to-account endpoint with LICK...")
vault_payload = {
    "fromVaultId": SOURCE_VAULT,
    "toAccountNumber": BENEFICIARY_ACCOUNT,
    "toAccountName": BENEFICIARY_NAME,
    "toBankSwift": SWIFT_CODE,
    "toBranchCode": BRANCH_CODE,
    "amount": AMOUNT,
    "currency": CURRENCY,
    "reference": kore_id,
    "uetr": uetr,
    "settlementMode": "T+0",
    "generatePdf": True,
}

body_json = json.dumps(vault_payload, separators=(",", ":"), sort_keys=True)
lick_sig = generate_lick_signature(body_json, unix_ts)

lick_headers = {
    "Content-Type": "application/json",
    "X-KoreID": kore_id,
    "X-UETR": uetr,
    "x-lick-ts": unix_ts,
    "x-lick-sig": lick_sig,
    "x-lick-authorization": "General Benjii",
    "x-sentinel-trace": str(uuid.uuid4()),
}

try:
    response = requests.post(
        f"{API_BASE}/api/transfer/vault-to-account",
        json=vault_payload,
        headers=lick_headers,
        timeout=60,
    )
    print(f"    Status: {response.status_code}")
    print(f"    Response: {response.text[:500]}")
    results["endpoints_tried"].append(
        {
            "endpoint": "vault-to-account",
            "status": response.status_code,
            "response": response.text[:1000],
        }
    )
    if response.status_code in [200, 201]:
        try:
            resp_json = response.json()
            if resp_json.get("success") or resp_json.get("status") == "initiated":
                results["success"] = True
                print(f"    SUCCESS!")
        except:
            pass
except Exception as e:
    print(f"    Error: {str(e)}")
    results["endpoints_tried"].append({"endpoint": "vault-to-account", "error": str(e)})

# Try straight-bank-transfer endpoint
print(f"\n[3] Trying straight-bank-transfer endpoint...")
bank_payload = {
    "sourceVaultId": SOURCE_VAULT,
    "destinationAccountNumber": BENEFICIARY_ACCOUNT,
    "destinationAccountName": BENEFICIARY_NAME,
    "destinationBankSwift": SWIFT_CODE,
    "destinationBranchCode": BRANCH_CODE,
    "amount": AMOUNT,
    "currency": CURRENCY,
    "reference": kore_id,
    "uetr": uetr,
    "settlementMode": "T+0",
}

try:
    response = requests.post(
        f"{API_BASE}/api/transfer/straight-bank-transfer",
        json=bank_payload,
        headers=lick_headers,
        timeout=60,
    )
    print(f"    Status: {response.status_code}")
    print(f"    Response: {response.text[:500]}")
    results["endpoints_tried"].append(
        {
            "endpoint": "straight-bank-transfer",
            "status": response.status_code,
            "response": response.text[:1000],
        }
    )
    if response.status_code in [200, 201]:
        try:
            resp_json = response.json()
            if resp_json.get("success") or resp_json.get("status") == "initiated":
                results["success"] = True
                print(f"    SUCCESS!")
        except:
            pass
except Exception as e:
    print(f"    Error: {str(e)}")
    results["endpoints_tried"].append(
        {"endpoint": "straight-bank-transfer", "error": str(e)}
    )

# Save results
output_file = f"fnb_100k_final_execution_{timestamp}.json"
with open(output_file, "w") as f:
    json.dump(results, f, indent=2)
print(f"\n[*] Results saved to: {output_file}")

# Summary
print(f"\n" + "=" * 80)
print(f"EXECUTION SUMMARY")
print(f"=" * 80)
print(f"KoreID: {kore_id}")
print(f"Overall Success: {results['success']}")
for ep in results["endpoints_tried"]:
    status = ep.get("status", "ERROR")
    print(f"  {ep['endpoint']}: {status}")
print(f"=" * 80)
