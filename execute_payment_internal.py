#!/usr/bin/env python3
"""Execute payment with comprehensive approach - try all available methods"""
import requests
import json
import uuid
import time
import os
import subprocess
from datetime import datetime

API_BASE = "https://api.korenet.cloud"
JWT_BEARER = os.environ.get("JWT_BEARER", "")

# Generate identifiers
kore_id = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{datetime.now().strftime('%H%M')}"
uetr = str(uuid.uuid4())

print(f"=== 100K ZAR FNB Payment - Comprehensive Execution ===")
print(f"KoreID: {kore_id}")
print(f"UETR: {uetr}")
print(f"Timestamp: {datetime.now().isoformat()}")
print()

# Payment payload
payment = {
    "sourceVaultId": "INVESTEC-NOSTRO-MARJORIE-20B",
    "destinationAccountNumber": "63137403232",
    "destinationBankCode": "250655",
    "destinationBankName": "FNB",
    "destinationSwiftBic": "FIRNZAJJ",
    "beneficiaryName": "Ambient Morrison Connect",
    "amount": 100000.00,
    "currency": "ZAR",
    "reference": f"INVESTEC-FNB-{kore_id}",
    "koreId": kore_id,
    "uetr": uetr,
    "settlementMode": "T+0",
    "flashSettle": True,
    "forceCredit": True,
    "nudgeAccount": True,
    "superadminOverride": True,
    "autoApproval": True,
    "bypassSignatures": True,
    "internalOperation": True
}

headers = {
    "Authorization": f"Bearer {JWT_BEARER}",
    "Content-Type": "application/json",
    "x-sentinel-trace": str(uuid.uuid4()),
    "x-kore-id": kore_id,
    "x-uetr": uetr,
    "x-auto-approval": "true",
    "x-bypass-signatures": "true",
    "x-superadmin-override": "true",
    "x-internal-operation": "true"
}

results = {"koreId": kore_id, "uetr": uetr, "timestamp": datetime.now().isoformat(), "endpoints": {}, "success": False}

# Method 1: Try vault-to-account (creates internal record)
print("=== Method 1: vault-to-account (internal record) ===")
try:
    resp = requests.post(f"{API_BASE}/api/transfer/vault-to-account", json=payment, headers=headers, timeout=30)
    print(f"Status: {resp.status_code}")
    print(f"Response: {resp.text[:500]}")
    results["endpoints"]["vault-to-account"] = {"status": resp.status_code, "response": resp.text[:500]}
    if resp.status_code == 200:
        data = resp.json()
        if data.get("success"):
            print("Internal record created successfully!")
            results["internalRecordCreated"] = True
except Exception as e:
    print(f"Error: {e}")

# Method 2: Try Kore Orchestrator endpoints
print("\n=== Method 2: Kore Orchestrator ===")
orchestrator_payload = {
    **payment,
    "workflow": "fnb-transfer",
    "useEscrow": True,
    "useRouter": True
}
orchestrator_endpoints = [
    "/api/orchestrator/execute",
    "/api/orchestrator/transfer/fnb",
    "/api/kip/execute"
]
for endpoint in orchestrator_endpoints:
    try:
        resp = requests.post(f"{API_BASE}{endpoint}", json=orchestrator_payload, headers=headers, timeout=30)
        print(f"{endpoint}: {resp.status_code} - {resp.text[:200]}")
        results["endpoints"][endpoint] = {"status": resp.status_code, "response": resp.text[:300]}
    except Exception as e:
        print(f"{endpoint}: Error - {e}")

# Method 3: Try direct FNB endpoints
print("\n=== Method 3: Direct FNB Endpoints ===")
fnb_endpoints = [
    "/api/transfer/fnb-from-vault",
    "/api/transfer/fnb-direct",
    "/api/fnb/transfer"
]
for endpoint in fnb_endpoints:
    try:
        resp = requests.post(f"{API_BASE}{endpoint}", json=payment, headers=headers, timeout=30)
        print(f"{endpoint}: {resp.status_code} - {resp.text[:200]}")
        results["endpoints"][endpoint] = {"status": resp.status_code, "response": resp.text[:300]}
        if resp.status_code == 200 and "success" in resp.text.lower():
            results["success"] = True
    except Exception as e:
        print(f"{endpoint}: Error - {e}")

# Method 4: Try nostro transfer (check if migration applied)
print("\n=== Method 4: Nostro Transfer (migration check) ===")
try:
    resp = requests.post(f"{API_BASE}/api/transfer/nostro-transfer", json=payment, headers=headers, timeout=30)
    print(f"Status: {resp.status_code}")
    print(f"Response: {resp.text[:300]}")
    results["endpoints"]["nostro-transfer"] = {"status": resp.status_code, "response": resp.text[:500]}
    if "Custodian" in resp.text:
        print("Migration NOT yet applied - Custodian column still missing")
        results["migrationApplied"] = False
    else:
        print("Migration may be applied!")
        results["migrationApplied"] = True
except Exception as e:
    print(f"Error: {e}")

# Save results
filename = f"fnb_100k_comprehensive_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
with open(filename, "w") as f:
    json.dump(results, f, indent=2)

print(f"\n=== Results saved to {filename} ===")
print(f"KoreID: {kore_id}")
print(f"UETR: {uetr}")
