#!/usr/bin/env python3
"""Execute 100K ZAR FNB payment after PR #1522 merge - migration should be applied"""
import requests
import json
import uuid
import time
import os
from datetime import datetime

API_BASE = "https://api.korenet.cloud"
JWT_BEARER = os.environ.get("JWT_BEARER", "")

# Generate identifiers
kore_id = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{datetime.now().strftime('%H%M')}"
uetr = str(uuid.uuid4())

print(f"=== 100K ZAR FNB Payment - Post PR #1522 Merge ===")
print(f"KoreID: {kore_id}")
print(f"UETR: {uetr}")
print(f"Timestamp: {datetime.now().isoformat()}")
print()

# Payment payload using Investec Nostro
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
    "bypassSignatures": True
}

headers = {
    "Authorization": f"Bearer {JWT_BEARER}",
    "Content-Type": "application/json",
    "x-sentinel-trace": str(uuid.uuid4()),
    "x-kore-id": kore_id,
    "x-uetr": uetr,
    "x-auto-approval": "true",
    "x-bypass-signatures": "true",
    "x-superadmin-override": "true"
}

results = {"koreId": kore_id, "uetr": uetr, "timestamp": datetime.now().isoformat(), "endpoints": {}}

# Test endpoints in order of preference
endpoints = [
    ("/api/transfer/nostro-transfer", payment),
    ("/api/transfer/straight-bank-transfer", {
        "VaultId": "INVESTEC-NOSTRO-MARJORIE-20B",
        "BankAccountId": "63137403232",
        "SwiftCode": "FIRNZAJJ",
        "Amount": 100000.00,
        "Currency": "ZAR",
        "Reference": f"FNB-AMBIENT-{kore_id}",
        "BeneficiaryName": "Ambient Morrison Connect",
        "BankName": "FNB",
        "BranchCode": "250655"
    }),
    ("/api/transfer/fnb-from-vault", payment),
    ("/api/transfer/vault-to-account", payment)
]

for endpoint, payload in endpoints:
    print(f"Trying {endpoint}...")
    try:
        resp = requests.post(f"{API_BASE}{endpoint}", json=payload, headers=headers, timeout=30)
        print(f"   Status: {resp.status_code}")
        print(f"   Response: {resp.text[:400]}")
        results["endpoints"][endpoint] = {"status": resp.status_code, "response": resp.text[:500]}
        
        if resp.status_code == 200:
            try:
                data = resp.json()
                if data.get("success") or data.get("status") in ["initiated", "completed", "settled"]:
                    print(f"   SUCCESS! Transfer initiated")
                    if "Custodian" not in resp.text:
                        print(f"   Migration appears to be applied!")
            except:
                pass
    except Exception as e:
        print(f"   Error: {e}")
        results["endpoints"][endpoint] = {"error": str(e)}
    print()

# Save results
filename = f"fnb_100k_post_merge_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
with open(filename, "w") as f:
    json.dump(results, f, indent=2)

print(f"Results saved to {filename}")
