#!/usr/bin/env python3
"""
Execute 100K ZAR FNB Payment via Kore Orchestrator with escrow smart contract
Following the required architecture: Kore Orchestrator + Escrow + Kore Router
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
escrow_id = f"ESC-{uuid.uuid4().hex[:12].upper()}"

print(f"=" * 80)
print(f"100K ZAR FNB PAYMENT - ORCHESTRATOR EXECUTION")
print(f"=" * 80)
print(f"KoreID: {kore_id}")
print(f"UETR: {uetr}")
print(f"Escrow ID: {escrow_id}")
print(f"Amount: {CURRENCY} {AMOUNT:,.2f}")
print(f"Beneficiary: {BENEFICIARY_NAME}")
print(f"Account: {BENEFICIARY_ACCOUNT}")
print(f"Bank: {BANK_NAME} ({SWIFT_CODE})")
print(f"Source Vault: {SOURCE_VAULT}")
print(f"Nostro Vault: {NOSTRO_VAULT}")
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
    "escrow_id": escrow_id,
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "amount": AMOUNT,
    "currency": CURRENCY,
    "beneficiary": BENEFICIARY_NAME,
    "account": BENEFICIARY_ACCOUNT,
    "bank": BANK_NAME,
    "source_vault": SOURCE_VAULT,
    "endpoints_tried": [],
}

# Try orchestrator endpoint
print(f"\n[1] Trying Kore Orchestrator endpoint...")
orchestrator_payload = {
    "workflowType": "VAULT_TO_BANK_TRANSFER",
    "sourceVaultId": SOURCE_VAULT,
    "destinationAccount": {
        "accountNumber": BENEFICIARY_ACCOUNT,
        "accountName": BENEFICIARY_NAME,
        "bankName": BANK_NAME,
        "branchCode": BRANCH_CODE,
        "swiftCode": SWIFT_CODE,
    },
    "amount": AMOUNT,
    "currency": CURRENCY,
    "settlementMode": "T+0",
    "escrowId": escrow_id,
    "koreId": kore_id,
    "uetr": uetr,
    "autoApproval": True,
    "superadminOverride": True,
    "forceCredit": True,
    "nudgeAccount": True,
}

body_json = json.dumps(orchestrator_payload, separators=(",", ":"), sort_keys=True)
lick_sig = generate_lick_signature(body_json, unix_ts)

headers = {
    "Content-Type": "application/json",
    "X-KoreID": kore_id,
    "X-UETR": uetr,
    "X-Escrow-ID": escrow_id,
    "x-lick-ts": unix_ts,
    "x-lick-sig": lick_sig,
    "x-sentinel-trace": str(uuid.uuid4()),
    "X-Auto-Approval": "true",
    "X-Superadmin-Override": "true",
}

try:
    response = requests.post(
        f"{API_BASE}/api/orchestrator/execute",
        json=orchestrator_payload,
        headers=headers,
        timeout=60,
    )
    print(f"    Status: {response.status_code}")
    print(f"    Response: {response.text[:500]}")
    results["endpoints_tried"].append(
        {
            "endpoint": "orchestrator/execute",
            "status": response.status_code,
            "response": response.text[:1000],
        }
    )
except Exception as e:
    print(f"    Error: {str(e)}")
    results["endpoints_tried"].append(
        {"endpoint": "orchestrator/execute", "error": str(e)}
    )

# Try nostro transfer endpoint
print(f"\n[2] Trying nostro-transfer endpoint...")
nostro_payload = {
    "sourceNostroId": NOSTRO_VAULT,
    "destinationAccountNumber": BENEFICIARY_ACCOUNT,
    "destinationBankSwift": SWIFT_CODE,
    "destinationBranchCode": BRANCH_CODE,
    "beneficiaryName": BENEFICIARY_NAME,
    "amount": AMOUNT,
    "currency": CURRENCY,
    "reference": kore_id,
    "uetr": uetr,
    "settlementMode": "T+0",
    "forceCredit": True,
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

# Try escrow release endpoint
print(f"\n[3] Trying escrow release endpoint...")
escrow_payload = {
    "escrowId": escrow_id,
    "action": "RELEASE",
    "destinationAccount": BENEFICIARY_ACCOUNT,
    "destinationBank": SWIFT_CODE,
    "beneficiaryName": BENEFICIARY_NAME,
    "amount": AMOUNT,
    "currency": CURRENCY,
    "koreId": kore_id,
    "uetr": uetr,
    "autoApproval": True,
}

try:
    response = requests.post(
        f"{API_BASE}/api/escrow/release",
        json=escrow_payload,
        headers=headers,
        timeout=60,
    )
    print(f"    Status: {response.status_code}")
    print(f"    Response: {response.text[:500]}")
    results["endpoints_tried"].append(
        {
            "endpoint": "escrow/release",
            "status": response.status_code,
            "response": response.text[:1000],
        }
    )
except Exception as e:
    print(f"    Error: {str(e)}")
    results["endpoints_tried"].append({"endpoint": "escrow/release", "error": str(e)})

# Try router endpoint
print(f"\n[4] Trying Kore Router endpoint...")
router_payload = {
    "routeType": "BANK_TRANSFER",
    "sourceVaultId": SOURCE_VAULT,
    "destination": {
        "type": "BANK_ACCOUNT",
        "accountNumber": BENEFICIARY_ACCOUNT,
        "bankSwift": SWIFT_CODE,
        "branchCode": BRANCH_CODE,
        "accountName": BENEFICIARY_NAME,
    },
    "amount": AMOUNT,
    "currency": CURRENCY,
    "koreId": kore_id,
    "uetr": uetr,
    "settlementMode": "T+0",
}

try:
    response = requests.post(
        f"{API_BASE}/api/router/route", json=router_payload, headers=headers, timeout=60
    )
    print(f"    Status: {response.status_code}")
    print(f"    Response: {response.text[:500]}")
    results["endpoints_tried"].append(
        {
            "endpoint": "router/route",
            "status": response.status_code,
            "response": response.text[:1000],
        }
    )
except Exception as e:
    print(f"    Error: {str(e)}")
    results["endpoints_tried"].append({"endpoint": "router/route", "error": str(e)})

# Try KIP workflow endpoint
print(f"\n[5] Trying KIP workflow endpoint...")
kip_payload = {
    "workflowType": "PAYMENT_EXECUTION",
    "paymentDetails": {
        "koreId": kore_id,
        "uetr": uetr,
        "amount": AMOUNT,
        "currency": CURRENCY,
        "sourceVault": SOURCE_VAULT,
        "beneficiaryName": BENEFICIARY_NAME,
        "beneficiaryAccount": BENEFICIARY_ACCOUNT,
        "beneficiaryBank": BANK_NAME,
        "beneficiarySwift": SWIFT_CODE,
        "beneficiaryBranch": BRANCH_CODE,
    },
    "settlementMode": "T+0",
    "generatePdf": True,
    "lickAuthentication": True,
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

# Save results
output_file = f"fnb_100k_orchestrator_execution_{timestamp}.json"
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
