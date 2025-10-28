#!/usr/bin/env python3
"""
Execute 1M ZAR FNB Payment with Corrected LICK Authentication
Based on exact implementation from KoreNet.API/Program.cs and LickKeyService.cs
"""
import requests
import json
import time
import hmac
import hashlib
import uuid
from datetime import datetime, timezone

# Configuration
API_BASE = "https://api.korenet.cloud"
LICK_HMAC_KEY = "jxE9d4jkcblx1DHgQ3myWOzGSIgvikn1cB/8NpuRang="  # From Azure Key Vault

# Payment details
payment_payload = {
    "accountHolder": "Corne Kotze",
    "accountNumber": "63143889898",
    "branchCode": "250655",
    "bankName": "First National Bank",
    "swiftBic": "FIRNZAJJ",
    "amount": 1000000.00,
    "currency": "ZAR",
    "reference": f"1M ZAR Payment to Corne Kotze FNB Account",
    "flashSettle": True,
    "escrowSettlement": True,
    "ullSync": True,
    "anchoring": True,
    "sourceBridge": "korenet",
    "payoutRoute": "fnb-zar"
}

# Generate KoreID and UETR
kore_id = f"KORE-TXN-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{str(uuid.uuid4())[:8].upper()}"
uetr = str(uuid.uuid4())
payment_payload["koreId"] = kore_id
payment_payload["uetr"] = uetr

print(f"🎯 EXECUTING 1M ZAR FNB PAYMENT WITH CORRECTED LICK AUTH")
print(f"=" * 100)
print(f"⏰ Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
print(f"💰 Amount: R1,000,000.00 ZAR")
print(f"🏦 Bank: First National Bank (FNB)")
print(f"👤 Beneficiary: Corne Kotze")
print(f"🔢 Account: 63143889898")
print(f"🌐 Branch Code: 250655")
print(f"📋 KoreID: {kore_id}")
print(f"🔗 UETR: {uetr}")
print(f"=" * 100)

# Serialize payload with camelCase (matching LickHmac.Canonicalize)
body_json = json.dumps(payment_payload, separators=(',', ':'))

# Generate LICK signature - Standard LICK (no nonce)
# Based on LickKeyService.ValidateLickSignatureAsync (line 46-53)
timestamp = str(int(time.time()))  # Unix seconds
key_bytes = LICK_HMAC_KEY.encode('utf-8')  # UTF-8 bytes, no base64 decode

# Canonical format: body + "\n" + timestamp
canonical = body_json + '\n' + timestamp
sig_bytes = hmac.new(key_bytes, canonical.encode('utf-8'), hashlib.sha256).digest()
signature = sig_bytes.hex().lower()  # Lowercase hex

print(f"\n🔐 LICK Authentication (Standard):")
print(f"   Timestamp: {timestamp}")
print(f"   Signer: bryan-maiden")
print(f"   Canonical length: {len(canonical)} bytes")
print(f"   Signature: {signature[:32]}...")

# Headers
headers = {
    "Content-Type": "application/json",
    "x-lick-ts": timestamp,
    "x-lick-sig": signature,
    "x-lick-signer": "bryan-maiden",
    "x-sentinel-trace": str(uuid.uuid4()),
    "idempotency_key": str(uuid.uuid4())
}

# Try multiple endpoints
endpoints = [
    "/api/transfer/bank-transfer",
    "/api/transfer/execute",
    "/api/gateway/process-payment",
    "/api/transfer/escrow-settlement"
]

for endpoint in endpoints:
    url = f"{API_BASE}{endpoint}"
    print(f"\n📡 Attempting: {url}")
    
    try:
        response = requests.post(
            url,
            data=body_json,  # Send exact string we signed
            headers=headers,
            timeout=30
        )
        
        print(f"   Status: {response.status_code}")
        print(f"   Response: {response.text[:200]}")
        
        if response.status_code == 200:
            print(f"\n✅ PAYMENT EXECUTED SUCCESSFULLY!")
            print(f"📋 KoreID: {kore_id}")
            print(f"🔗 UETR: {uetr}")
            result = response.json() if response.headers.get('content-type', '').startswith('application/json') else response.text
            print(f"💾 Response: {json.dumps(result, indent=2) if isinstance(result, dict) else result}")
            break
        elif response.status_code == 401:
            print(f"   ❌ Authentication failed - trying next endpoint")
            continue
        elif response.status_code == 404:
            print(f"   ❌ Endpoint not found - trying next endpoint")
            continue
        else:
            print(f"   ⚠️ Unexpected status - trying next endpoint")
            continue
            
    except Exception as e:
        print(f"   ❌ Error: {str(e)}")
        continue

print(f"\n" + "=" * 100)
print(f"Payment script completed")
