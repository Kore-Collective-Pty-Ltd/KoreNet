#!/usr/bin/env python3
"""
Execute 100K ZAR FNB Payment via App Service API (api.korenet.cloud)
"""
import base64
import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone

import requests

# Payment details
PAYMENT = {
    "beneficiary_name": "Ambient Morrison Connect",
    "beneficiary_account": "63137403232",
    "bank_code": "250655",
    "swift_bic": "FIRNZAJJ",
    "amount": 100000,
    "currency": "ZAR",
    "source_vault": "OMEGA-OMEGA-PRIME-INFINITY-UV",
}

# Generate identifiers
KORE_ID = f"KORE-TXN-{int(time.time())}-APPSERVICE"
UETR = str(uuid.uuid4())
IDEMPOTENCY_KEY = str(uuid.uuid4())
SENTINEL_TRACE = str(uuid.uuid4())

print("=" * 60)
print("100K ZAR FNB PAYMENT - APP SERVICE API")
print("=" * 60)
print(f"\nKoreID: {KORE_ID}")
print(f"UETR: {UETR}")
print(f"Amount: ZAR {PAYMENT['amount']:,.2f}")
print(f"Beneficiary: {PAYMENT['beneficiary_name']}")
print(f"Account: {PAYMENT['beneficiary_account']}")
print(f"Bank: FNB ({PAYMENT['swift_bic']})")

# Get authentication tokens
JWT_TOKEN = os.getenv(
    "JWT_BEARER", os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))
)
from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
LICK_KEY = _lick_shim()
if not LICK_KEY:
    raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to proceed.")

# API base URL
API_BASE = "https://api.korenet.cloud/api"

# Build nostro-transfer payload with both required signers
payload = {
    "sourceVaultId": PAYMENT["source_vault"],
    "destinationVaultId": f"FNB-AMBIENT-MORRISON-{PAYMENT['beneficiary_account']}",
    "amount": PAYMENT["amount"],
    "currency": PAYMENT["currency"],
    "transferType": "nostro_to_bank",
    "priority": "IMMEDIATE",
    "settlementMode": "T0_REAL_TIME",
    "reference": KORE_ID,
    "authorizedSigners": ["bryan-maiden", "general-benjii"],
    "generateSwiftMT103": True,
    "enableAuditTrail": True,
    "complianceLevel": "ENHANCED",
    "beneficiaryCountry": "SOUTH AFRICA",
}

# Generate LICK signature
timestamp = str(int(time.time() * 1000))
body_json = json.dumps(payload, separators=(",", ":"))
canonical = body_json + "\n" + timestamp

try:
    key_bytes = LICK_KEY  # already bytes from sovereign shim
except Exception:
    raise RuntimeError("LICK_KEY must be bytes from sovereign shim.")

signature = hmac.new(key_bytes, canonical.encode(), hashlib.sha256).hexdigest()

# Headers
headers = {
    "Content-Type": "application/json",
    "x-lick-ts": timestamp,
    "x-lick-sig": signature,
    "x-sentinel-trace": SENTINEL_TRACE,
    "idempotency_key": IDEMPOTENCY_KEY,
    "X-KoreNet-Client": "payment-executor/v1.0",
}

if JWT_TOKEN:
    headers["Authorization"] = f"Bearer {JWT_TOKEN}"

print(f"\nLICK Timestamp: {timestamp}")
print(f"LICK Signature: {signature[:32]}...")
print(f"Sentinel Trace: {SENTINEL_TRACE}")

results = {
    "kore_id": KORE_ID,
    "uetr": UETR,
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "payment": PAYMENT,
    "endpoints_tried": [],
}

# Try multiple endpoints
endpoints = [
    ("nostro-transfer", f"{API_BASE}/transfer/nostro-transfer"),
    ("vault-to-account", f"{API_BASE}/transfer/vault-to-account"),
    ("straight-bank-transfer", f"{API_BASE}/transfer/straight-bank-transfer"),
    ("fnb-from-vault", f"{API_BASE}/transfer/fnb-from-vault"),
]

for name, url in endpoints:
    print(f"\n{'=' * 60}")
    print(f"Trying {name} endpoint: {url}")
    print("=" * 60)

    try:
        response = requests.post(url, json=payload, headers=headers, timeout=30)
        print(f"Status: {response.status_code}")
        print(f"Response: {response.text[:500]}")

        results["endpoints_tried"].append(
            {
                "name": name,
                "url": url,
                "status": response.status_code,
                "response": response.text[:1000],
            }
        )

        if response.status_code == 200:
            try:
                resp_json = response.json()
                if resp_json.get("success"):
                    print(f"\n*** SUCCESS on {name} endpoint! ***")
                    results["success"] = True
                    results["successful_endpoint"] = name
                    results["response"] = resp_json
                    break
            except:
                pass
    except Exception as e:
        print(f"Error: {e}")
        results["endpoints_tried"].append({"name": name, "url": url, "error": str(e)})

# Save results
output_file = (
    f"fnb_100k_appservice_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
)
with open(output_file, "w") as f:
    json.dump(results, f, indent=2)

print(f"\n{'=' * 60}")
print(f"Results saved to: {output_file}")
print("=" * 60)
