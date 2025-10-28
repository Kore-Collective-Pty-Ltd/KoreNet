#!/usr/bin/env python3
"""
Execute 1M ZAR FNB Payment - Final Version with Correct Endpoints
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
LICK_HMAC_KEY = "jxE9d4jkcblx1DHgQ3myWOzGSIgvikn1cB/8NpuRang="

# Payment payload for FNB bank transfer
payment_payload = {
    "amount": 1000000.00,
    "currency": "ZAR",
    "beneficiaryAccount": "63143889898",
    "beneficiaryName": "Corne Kotze",
    "bankName": "First National Bank",
    "branchCode": "250655",
    "swiftCode": "FIRNZAJJ"
}

kore_id = f"KORE-TXN-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{str(uuid.uuid4())[:8].upper()}"
uetr = str(uuid.uuid4())

print(f"🎯 EXECUTING 1M ZAR FNB PAYMENT")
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

# Serialize payload
body_json = json.dumps(payment_payload, separators=(',', ':'))

# Generate LICK signature
timestamp = str(int(time.time()))
key_bytes = LICK_HMAC_KEY.encode('utf-8')
canonical = body_json + '\n' + timestamp
sig_bytes = hmac.new(key_bytes, canonical.encode('utf-8'), hashlib.sha256).digest()
signature = sig_bytes.hex().lower()

print(f"\n🔐 LICK Authentication:")
print(f"   Timestamp: {timestamp}")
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

# Try correct endpoints
endpoints = [
    "/api/InstitutionalVault/fnb/bank-transfer",
    "/api/v1/payment/execute",
    "/api/Payments"
]

for endpoint in endpoints:
    url = f"{API_BASE}{endpoint}"
    print(f"\n📡 Attempting: {url}")
    
    try:
        response = requests.post(
            url,
            data=body_json,
            headers=headers,
            timeout=30
        )
        
        print(f"   Status: {response.status_code}")
        print(f"   Response: {response.text[:500]}")
        
        if response.status_code == 200:
            print(f"\n✅ PAYMENT EXECUTED SUCCESSFULLY!")
            print(f"📋 KoreID: {kore_id}")
            print(f"🔗 UETR: {uetr}")
            try:
                result = response.json()
                print(f"💾 Response: {json.dumps(result, indent=2)}")
            except:
                print(f"💾 Response: {response.text}")
            
            # Save result
            with open(f"/tmp/payment_result_{kore_id}.json", "w") as f:
                json.dump({
                    "kore_id": kore_id,
                    "uetr": uetr,
                    "endpoint": endpoint,
                    "response": response.text,
                    "timestamp": datetime.now(timezone.utc).isoformat()
                }, f, indent=2)
            
            break
        elif response.status_code == 401:
            print(f"   ❌ Authentication failed")
            continue
        elif response.status_code == 404:
            print(f"   ❌ Endpoint not found")
            continue
        else:
            print(f"   ⚠️ Status {response.status_code}")
            continue
            
    except Exception as e:
        print(f"   ❌ Error: {str(e)}")
        continue

print(f"\n" + "=" * 100)
