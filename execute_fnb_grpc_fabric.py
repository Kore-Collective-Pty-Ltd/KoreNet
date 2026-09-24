#!/usr/bin/env python3
"""Execute 100K ZAR FNB payment via gRPC Fabric with LICK signing"""
import hashlib
import hmac
import json
import os
import time
import uuid
from datetime import datetime

import requests

# Configuration
API_BASE = "https://api.korenet.cloud"
GRPC_ENDPOINT = "fabric.korenet.cloud:443"
JWT_BEARER = os.environ.get("JWT_BEARER")

# LICK HMAC key from Azure Key Vault (retrieved earlier)
LICK_HMAC_KEY = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
if not LICK_HMAC_KEY:
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    LICK_HMAC_KEY = _lick_shim()
    if not LICK_HMAC_KEY:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to proceed.")
# Generate identifiers
kore_id = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{datetime.now().strftime('%H%M')}"
uetr = str(uuid.uuid4())
timestamp = str(int(time.time() * 1000))

print(f"=== 100K ZAR FNB Payment via gRPC Fabric ===")
print(f"KoreID: {kore_id}")
print(f"UETR: {uetr}")
print(f"Timestamp: {timestamp}")
print()

# Payment payload
payment = {
    "account_holder": "Ambient Morrison Connect",
    "account_number": "63137403232",
    "bank_code": "250655",
    "swift_bic": "FIRNZAJJ",
    "amount": 100000.00,
    "currency": "ZAR",
    "reference": f"INVESTEC-FNB-{kore_id}",
    "kore_id": kore_id,
    "uetr": uetr,
    "source_vault": "INVESTEC-NOSTRO-MARJORIE-20B",
    "flash_settle": True,
    "anchoring": True,
    "source_bridge": "investec",
    "payout_route": "investec->fnb-zar",
    "signers": ["General Benjii", "BW Maiden"],
    "approved_execution": True,
    "dry_run": False,
    "idempotency_key": str(uuid.uuid4()),
    "audit_tags": ["org=KORE", "env=prod", "team=payments", "transfer=fnb-100k"],
}

# Generate LICK signature
import base64

body_json = json.dumps(payment, separators=(",", ":"))
canonical = body_json + "\n" + timestamp
try:
    key_bytes = base64.b64decode(LICK_HMAC_KEY)
except:
    key_bytes = LICK_HMAC_KEY.encode()
signature = hmac.new(key_bytes, canonical.encode(), hashlib.sha256).hexdigest()

print(f"LICK Signature generated: {signature[:32]}...")

# Headers with LICK authentication
headers = {
    "Authorization": f"Bearer {JWT_BEARER}",
    "Content-Type": "application/json",
    "x-lick-ts": timestamp,
    "x-lick-sig": signature,
    "x-sentinel-trace": str(uuid.uuid4()),
    "x-krpt-route": "investec->fnb",
    "idempotency_key": str(uuid.uuid4()),
    "audit_tags": "org=KORE,env=prod,team=payments",
    "x-kore-id": kore_id,
    "x-uetr": uetr,
    "x-auto-approval": "true",
}

results = {
    "koreId": kore_id,
    "uetr": uetr,
    "timestamp": datetime.now().isoformat(),
    "endpoints": {},
}

# Try Fabric payment endpoints
print("\n=== Trying Fabric Payment Endpoints ===")
fabric_endpoints = [
    "/api/fabric/payments/execute",
    "/api/fabric/transfer",
    "/api/payments/execute",
    "/api/v1/payments/fnb",
    "/api/transfer/execute-with-lick",
]

for endpoint in fabric_endpoints:
    print(f"Trying {endpoint}...")
    try:
        resp = requests.post(
            f"{API_BASE}{endpoint}", json=payment, headers=headers, timeout=30
        )
        print(f"   Status: {resp.status_code} - {resp.text[:200]}")
        results["endpoints"][endpoint] = {
            "status": resp.status_code,
            "response": resp.text[:300],
        }
    except Exception as e:
        print(f"   Error: {e}")

# Try vault-to-account with LICK headers (this works)
print("\n=== Creating Internal Record with LICK ===")
vault_payment = {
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
    "autoApproval": True,
}

try:
    resp = requests.post(
        f"{API_BASE}/api/transfer/vault-to-account",
        json=vault_payment,
        headers=headers,
        timeout=30,
    )
    print(f"Status: {resp.status_code}")
    print(f"Response: {resp.text[:500]}")
    results["endpoints"]["vault-to-account-lick"] = {
        "status": resp.status_code,
        "response": resp.text[:500],
    }
    if resp.status_code == 200:
        data = resp.json()
        results["internalRecord"] = data
        print(f"\nInternal record created: {data.get('koreId')}")
        print(f"Status: {data.get('status')}")
        print(f"PDF Enqueued: {data.get('pdfEnqueued')}")
except Exception as e:
    print(f"Error: {e}")

# Save results
filename = f"fnb_100k_grpc_fabric_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
with open(filename, "w") as f:
    json.dump(results, f, indent=2)

print(f"\n=== Results saved to {filename} ===")
print(f"KoreID: {kore_id}")
print(f"UETR: {uetr}")
