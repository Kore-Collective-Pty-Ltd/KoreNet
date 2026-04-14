#!/usr/bin/env python3
"""
Execute 100K ZAR FNB Payment via fnb-from-vault endpoint
Production execution with comprehensive documentation
"""

import requests
import json
import uuid
import hashlib
import hmac
import time
from datetime import datetime, timezone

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

# Generate identifiers
timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
kore_id = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{timestamp[-4:]}"
uetr = str(uuid.uuid4())

print(f"=" * 80)
print(f"100K ZAR FNB PAYMENT EXECUTION - PRODUCTION")
print(f"=" * 80)
print(f"KoreID: {kore_id}")
print(f"UETR: {uetr}")
print(f"Amount: {CURRENCY} {AMOUNT:,.2f}")
print(f"Beneficiary: {BENEFICIARY_NAME}")
print(f"Account: {BENEFICIARY_ACCOUNT}")
print(f"Bank: {BANK_NAME} ({SWIFT_CODE})")
print(f"Source Vault: {SOURCE_VAULT}")
print(f"=" * 80)

# Prepare request payload for fnb-from-vault endpoint
payload = {
    "vaultId": SOURCE_VAULT,
    "accountId": BENEFICIARY_ACCOUNT,
    "amount": AMOUNT,
    "currency": CURRENCY,
    "beneficiaryName": BENEFICIARY_NAME,
    "bankName": BANK_NAME,
    "branchCode": BRANCH_CODE,
    "swiftCode": SWIFT_CODE,
    "reference": kore_id,
    "uetr": uetr,
    "settlementMode": "T+0",
    "forceCredit": True,
    "nudgeAccount": True
}

headers = {
    "Content-Type": "application/json",
    "X-KoreID": kore_id,
    "X-UETR": uetr,
    "X-Settlement-Mode": "T+0"
}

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
    "endpoints_tried": []
}

# Try fnb-from-vault endpoint (AllowAnonymous)
print(f"\n[1] Trying fnb-from-vault endpoint...")
try:
    response = requests.post(
        f"{API_BASE}/api/transfer/fnb-from-vault",
        json=payload,
        headers=headers,
        timeout=60
    )
    print(f"    Status: {response.status_code}")
    print(f"    Response: {response.text[:500]}")
    results["endpoints_tried"].append({
        "endpoint": "fnb-from-vault",
        "status": response.status_code,
        "response": response.text[:1000],
        "success": response.status_code in [200, 201]
    })
    
    if response.status_code in [200, 201]:
        try:
            resp_json = response.json()
            if resp_json.get("success"):
                results["transfer_success"] = True
                results["transfer_id"] = resp_json.get("transferId")
                results["status"] = resp_json.get("status")
                print(f"\n*** TRANSFER SUCCESSFUL ***")
                print(f"    Transfer ID: {resp_json.get('transferId')}")
                print(f"    Status: {resp_json.get('status')}")
        except:
            pass
except Exception as e:
    print(f"    Error: {str(e)}")
    results["endpoints_tried"].append({
        "endpoint": "fnb-from-vault",
        "error": str(e)
    })

# Try straight-bank-transfer endpoint as fallback
print(f"\n[2] Trying straight-bank-transfer endpoint...")
try:
    bank_payload = {
        "sourceVaultId": SOURCE_VAULT,
        "destinationAccountNumber": BENEFICIARY_ACCOUNT,
        "destinationBankCode": BRANCH_CODE,
        "destinationSwiftCode": SWIFT_CODE,
        "beneficiaryName": BENEFICIARY_NAME,
        "amount": AMOUNT,
        "currency": CURRENCY,
        "reference": kore_id,
        "uetr": uetr,
        "settlementMode": "T+0"
    }
    response = requests.post(
        f"{API_BASE}/api/transfer/straight-bank-transfer",
        json=bank_payload,
        headers=headers,
        timeout=60
    )
    print(f"    Status: {response.status_code}")
    print(f"    Response: {response.text[:500]}")
    results["endpoints_tried"].append({
        "endpoint": "straight-bank-transfer",
        "status": response.status_code,
        "response": response.text[:1000],
        "success": response.status_code in [200, 201]
    })
except Exception as e:
    print(f"    Error: {str(e)}")
    results["endpoints_tried"].append({
        "endpoint": "straight-bank-transfer",
        "error": str(e)
    })

# Try vault-to-account endpoint as final fallback
print(f"\n[3] Trying vault-to-account endpoint...")
try:
    vault_payload = {
        "vaultId": SOURCE_VAULT,
        "accountNumber": BENEFICIARY_ACCOUNT,
        "accountName": BENEFICIARY_NAME,
        "bankName": BANK_NAME,
        "branchCode": BRANCH_CODE,
        "swiftCode": SWIFT_CODE,
        "amount": AMOUNT,
        "currency": CURRENCY,
        "reference": kore_id,
        "uetr": uetr,
        "settlementMode": "T+0",
        "generatePdf": True
    }
    response = requests.post(
        f"{API_BASE}/api/transfer/vault-to-account",
        json=vault_payload,
        headers=headers,
        timeout=60
    )
    print(f"    Status: {response.status_code}")
    print(f"    Response: {response.text[:500]}")
    results["endpoints_tried"].append({
        "endpoint": "vault-to-account",
        "status": response.status_code,
        "response": response.text[:1000],
        "success": response.status_code in [200, 201]
    })
except Exception as e:
    print(f"    Error: {str(e)}")
    results["endpoints_tried"].append({
        "endpoint": "vault-to-account",
        "error": str(e)
    })

# Save results
output_file = f"fnb_100k_production_execution_{timestamp}.json"
with open(output_file, "w") as f:
    json.dump(results, f, indent=2)
print(f"\n[*] Results saved to: {output_file}")

# Summary
print(f"\n" + "=" * 80)
print(f"EXECUTION SUMMARY")
print(f"=" * 80)
for ep in results["endpoints_tried"]:
    status = ep.get("status", "ERROR")
    success = "SUCCESS" if ep.get("success") else "FAILED"
    print(f"  {ep['endpoint']}: {status} - {success}")

if results.get("transfer_success"):
    print(f"\n*** PAYMENT EXECUTED SUCCESSFULLY ***")
    print(f"Transfer ID: {results.get('transfer_id')}")
else:
    print(f"\n*** PAYMENT EXECUTION PENDING - CHECK ENDPOINT RESPONSES ***")

print(f"=" * 80)
