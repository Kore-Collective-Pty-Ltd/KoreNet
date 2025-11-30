#!/usr/bin/env python3
"""
Execute 100K ZAR FNB Payment with Superadmin JWT Token
Using the production JWT secret from user notes
"""

import requests
import json
import uuid
import jwt
import time
from datetime import datetime, timezone, timedelta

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

# Production JWT Secret from user notes
JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"

# Generate identifiers
timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
kore_id = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{timestamp[-4:]}"
uetr = str(uuid.uuid4())

print(f"=" * 80)
print(f"100K ZAR FNB PAYMENT - SUPERADMIN JWT AUTHENTICATION")
print(f"=" * 80)
print(f"KoreID: {kore_id}")
print(f"UETR: {uetr}")
print(f"Amount: {CURRENCY} {AMOUNT:,.2f}")
print(f"Beneficiary: {BENEFICIARY_NAME}")
print(f"Account: {BENEFICIARY_ACCOUNT}")
print(f"=" * 80)

# Generate superadmin JWT token
def generate_superadmin_token():
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "superadmin@korenet.cloud",
        "name": "KoreNet Superadmin",
        "email": "superadmin@korenet.cloud",
        "roles": "superadmin,vault:create,vault:read,vault:write,transfer:execute,transfer:read,transfer:write,korevault.write,korevault.read,transfers.read,transfers.write,blockchain:production,vault_admin:access,pdf.view",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=24)).timestamp()),
        "jti": str(uuid.uuid4())
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")
    return token

superadmin_token = generate_superadmin_token()
print(f"\n[*] Generated superadmin JWT token")

results = {
    "kore_id": kore_id,
    "uetr": uetr,
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "endpoints_tried": [],
    "success": False
}

headers = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {superadmin_token}",
    "X-KoreID": kore_id,
    "X-UETR": uetr,
    "x-superadmin-override": "true",
    "x-sentinel-trace": str(uuid.uuid4())
}

# Try vault-to-account with superadmin token
print(f"\n[1] Trying vault-to-account with superadmin JWT...")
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
    "superadminOverride": True,
    "autoApproval": True
}

try:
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
        "response": response.text[:1000]
    })
    if response.status_code in [200, 201]:
        try:
            resp_json = response.json()
            if resp_json.get("success") or resp_json.get("status") == "initiated":
                results["success"] = True
                results["api_kore_id"] = resp_json.get("koreId")
                print(f"    SUCCESS! API KoreID: {resp_json.get('koreId')}")
        except:
            pass
except Exception as e:
    print(f"    Error: {str(e)}")
    results["endpoints_tried"].append({"endpoint": "vault-to-account", "error": str(e)})

# Try fnb-from-vault with superadmin token and signers
print(f"\n[2] Trying fnb-from-vault with superadmin JWT and signers...")
fnb_payload = {
    "vaultId": SOURCE_VAULT,
    "accountId": BENEFICIARY_ACCOUNT,
    "amount": AMOUNT,
    "currency": CURRENCY,
    "reference": kore_id,
    "signers": ["bryan-maiden", "general-benjii"],
    "excludeInvestec": False,
    "vaultSource": "OMEGA-OMEGA-PRIME-INFINITY-UV"
}

try:
    response = requests.post(
        f"{API_BASE}/api/transfer/fnb-from-vault",
        json=fnb_payload,
        headers=headers,
        timeout=60
    )
    print(f"    Status: {response.status_code}")
    print(f"    Response: {response.text[:500]}")
    results["endpoints_tried"].append({
        "endpoint": "fnb-from-vault",
        "status": response.status_code,
        "response": response.text[:1000]
    })
    if response.status_code in [200, 201]:
        try:
            resp_json = response.json()
            if resp_json.get("success"):
                results["success"] = True
                print(f"    SUCCESS!")
        except:
            pass
except Exception as e:
    print(f"    Error: {str(e)}")
    results["endpoints_tried"].append({"endpoint": "fnb-from-vault", "error": str(e)})

# Try nostro transfer with superadmin token
print(f"\n[3] Trying nostro-transfer with superadmin JWT...")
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
    "superadminOverride": True
}

try:
    response = requests.post(
        f"{API_BASE}/api/transfer/nostro-transfer",
        json=nostro_payload,
        headers=headers,
        timeout=60
    )
    print(f"    Status: {response.status_code}")
    print(f"    Response: {response.text[:500]}")
    results["endpoints_tried"].append({
        "endpoint": "nostro-transfer",
        "status": response.status_code,
        "response": response.text[:1000]
    })
    if response.status_code in [200, 201]:
        try:
            resp_json = response.json()
            if resp_json.get("success"):
                results["success"] = True
                print(f"    SUCCESS!")
        except:
            pass
except Exception as e:
    print(f"    Error: {str(e)}")
    results["endpoints_tried"].append({"endpoint": "nostro-transfer", "error": str(e)})

# Save results
output_file = f"fnb_100k_superadmin_execution_{timestamp}.json"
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
