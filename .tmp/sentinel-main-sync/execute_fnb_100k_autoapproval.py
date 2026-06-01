#!/usr/bin/env python3
"""
Execute 100K ZAR FNB Payment via AutoApproval with SuperadminOverride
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

# LICK HMAC Key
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
print(f"100K ZAR FNB PAYMENT - AUTO APPROVAL WITH SUPERADMIN OVERRIDE")
print(f"=" * 80)
print(f"KoreID: {kore_id}")
print(f"UETR: {uetr}")
print(f"Amount: {CURRENCY} {AMOUNT:,.2f}")
print(f"Beneficiary: {BENEFICIARY_NAME}")
print(f"Account: {BENEFICIARY_ACCOUNT}")
print(f"=" * 80)


def generate_lick_signature(body_json, timestamp):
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
    "endpoints_tried": [],
    "success": False,
}

# Try KIP Payment endpoint with superadmin override
print(f"\n[1] Trying KIP Payment endpoint with SuperadminOverride...")
kip_payload = {
    "koreId": kore_id,
    "uetr": uetr,
    "amount": AMOUNT,
    "currency": CURRENCY,
    "sourceVaultId": SOURCE_VAULT,
    "beneficiaryName": BENEFICIARY_NAME,
    "beneficiaryAccount": BENEFICIARY_ACCOUNT,
    "beneficiaryBank": BANK_NAME,
    "beneficiarySwift": SWIFT_CODE,
    "beneficiaryBranch": BRANCH_CODE,
    "settlementMode": "T+0",
    "superadminOverride": True,
    "autoApproval": True,
    "generatePdf": True,
}

body_json = json.dumps(kip_payload, separators=(",", ":"), sort_keys=True)
lick_sig = generate_lick_signature(body_json, unix_ts)

headers = {
    "Content-Type": "application/json",
    "X-KoreID": kore_id,
    "X-UETR": uetr,
    "x-lick-ts": unix_ts,
    "x-lick-sig": lick_sig,
    "x-superadmin-override": "true",
    "x-sentinel-trace": str(uuid.uuid4()),
}

try:
    response = requests.post(
        f"{API_BASE}/api/kip/execute", json=kip_payload, headers=headers, timeout=60
    )
    print(f"    Status: {response.status_code}")
    print(f"    Response: {response.text[:500]}")
    results["endpoints_tried"].append(
        {
            "endpoint": "kip/execute",
            "status": response.status_code,
            "response": response.text[:1000],
        }
    )
except Exception as e:
    print(f"    Error: {str(e)}")
    results["endpoints_tried"].append({"endpoint": "kip/execute", "error": str(e)})

# Try AutoApproval force-execute endpoint
print(f"\n[2] Trying AutoApproval force-execute endpoint...")
autoapproval_payload = {
    "payments": [
        {
            "koreId": kore_id,
            "amount": AMOUNT,
            "currency": CURRENCY,
            "sourceVaultId": SOURCE_VAULT,
            "beneficiaryName": BENEFICIARY_NAME,
            "beneficiaryAccount": BENEFICIARY_ACCOUNT,
            "beneficiaryBank": BANK_NAME,
            "beneficiarySwift": SWIFT_CODE,
            "beneficiaryBranch": BRANCH_CODE,
        }
    ]
}

try:
    response = requests.post(
        f"{API_BASE}/api/AutoApproval/force-execute-approved-payments",
        json=autoapproval_payload,
        headers=headers,
        timeout=60,
    )
    print(f"    Status: {response.status_code}")
    print(f"    Response: {response.text[:500]}")
    results["endpoints_tried"].append(
        {
            "endpoint": "AutoApproval/force-execute",
            "status": response.status_code,
            "response": response.text[:1000],
        }
    )
except Exception as e:
    print(f"    Error: {str(e)}")
    results["endpoints_tried"].append(
        {"endpoint": "AutoApproval/force-execute", "error": str(e)}
    )

# Try Nostro transfer with auto approval
print(f"\n[3] Trying Nostro transfer with EnableAutoApproval...")
nostro_payload = {
    "sourceNostroId": "INVESTEC-NOSTRO-MARJORIE-20B",
    "destinationAccountNumber": BENEFICIARY_ACCOUNT,
    "destinationBankSwift": SWIFT_CODE,
    "destinationBranchCode": BRANCH_CODE,
    "beneficiaryName": BENEFICIARY_NAME,
    "amount": AMOUNT,
    "currency": CURRENCY,
    "reference": kore_id,
    "uetr": uetr,
    "settlementMode": "T+0",
    "enableAutoApproval": True,
    "superadminOverride": True,
}

try:
    response = requests.post(
        f"{API_BASE}/api/transfer/nostro-transfer",
        json=nostro_payload,
        headers=headers,
        timeout=60,
    )
    print(f"    Status: {response.status_code}")
    print(f"    Response: {response.text[:500]}")
    results["endpoints_tried"].append(
        {
            "endpoint": "nostro-transfer",
            "status": response.status_code,
            "response": response.text[:1000],
        }
    )
except Exception as e:
    print(f"    Error: {str(e)}")
    results["endpoints_tried"].append({"endpoint": "nostro-transfer", "error": str(e)})

# Try OmniversalIntegration endpoint
print(f"\n[4] Trying OmniversalIntegration endpoint...")
omni_payload = {
    "transferType": "BANK_TRANSFER",
    "sourceVaultId": SOURCE_VAULT,
    "destinationAccount": BENEFICIARY_ACCOUNT,
    "destinationBank": BANK_NAME,
    "destinationSwift": SWIFT_CODE,
    "destinationBranch": BRANCH_CODE,
    "beneficiaryName": BENEFICIARY_NAME,
    "amount": AMOUNT,
    "currency": CURRENCY,
    "reference": kore_id,
    "superadminOverride": True,
}

try:
    response = requests.post(
        f"{API_BASE}/api/omniversal/execute-transfer",
        json=omni_payload,
        headers=headers,
        timeout=60,
    )
    print(f"    Status: {response.status_code}")
    print(f"    Response: {response.text[:500]}")
    results["endpoints_tried"].append(
        {
            "endpoint": "omniversal/execute-transfer",
            "status": response.status_code,
            "response": response.text[:1000],
        }
    )
except Exception as e:
    print(f"    Error: {str(e)}")
    results["endpoints_tried"].append(
        {"endpoint": "omniversal/execute-transfer", "error": str(e)}
    )

# Save results
output_file = f"fnb_100k_autoapproval_execution_{timestamp}.json"
with open(output_file, "w") as f:
    json.dump(results, f, indent=2)
print(f"\n[*] Results saved to: {output_file}")

# Summary
print(f"\n" + "=" * 80)
print(f"EXECUTION SUMMARY")
print(f"=" * 80)
for ep in results["endpoints_tried"]:
    status = ep.get("status", "ERROR")
    print(f"  {ep['endpoint']}: {status}")
print(f"=" * 80)
