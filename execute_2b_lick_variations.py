#!/usr/bin/env python3
"""
Try multiple LICK variations based on smart friend's suggestions
"""
import json
import requests
import uuid
import hmac
import hashlib
import time
import base64
from datetime import datetime, timezone

API_BASE_URL = "https://api.korenet.cloud/api"
KORENET_PROD_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwibmFtZSI6IkJyeWFuIE1haWRlbiIsInJvbGUiOiJzdXBlcmFkbWluIiwicm9sZXMiOiJrb3JldmF1bHQud3JpdGUsdHJhbnNmZXJzLnJlYWQsdHJhbnNmZXJzLndyaXRlLGJsb2NrY2hhaW46cHJvZHVjdGlvbix2YXVsdDpjcmVhdGUsdHJhbnNmZXI6ZXhlY3V0ZSx2YXVsdF9hZG1pbjphY2Nlc3MiLCJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJpYXQiOjE3NjE0MzExNDcsImV4cCI6MTc2MTUxNzU0Nywic3VwZXJhZG1pbk92ZXJyaWRlIjp0cnVlfQ.vxhae-BiFqKVufNK5R25IytodxUUxx5p3LoHRXPNM20"
LICK_HMAC_KEY = "jxE9d4jkcblx1DHgQ3myWOzGSIgvikn1cB/8NpuRang="

kore_id = f"KORE-TXN-{uuid.uuid4().hex[:8]}-{uuid.uuid4().hex[:8].upper()}"
uetr = str(uuid.uuid4())
transaction_ref = f"PAY-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"

print("=" * 80)
print("TESTING LICK VARIATIONS")
print("=" * 80)

# Simple test payload
test_payload = {"ping": 1}
canonical_json = json.dumps(test_payload, separators=(",", ":"))

print(f"Test payload: {canonical_json}")
print(f"Payload length: {len(canonical_json)} bytes")

# Variations to try
variations = [
    {
        "name": "No signer header",
        "signer": None,
        "ts_format": "seconds",
        "sig_format": "hex",
    },
    {
        "name": "Signer: bryan-maiden",
        "signer": "bryan-maiden",
        "ts_format": "seconds",
        "sig_format": "hex",
    },
    {
        "name": "Signer: SYSTEM",
        "signer": "SYSTEM",
        "ts_format": "seconds",
        "sig_format": "hex",
    },
    {
        "name": "Milliseconds timestamp",
        "signer": "bryan-maiden",
        "ts_format": "milliseconds",
        "sig_format": "hex",
    },
    {
        "name": "Base64 signature",
        "signer": "bryan-maiden",
        "ts_format": "seconds",
        "sig_format": "base64",
    },
]

endpoint = "/transfer/vault-to-vault"

for i, var in enumerate(variations, 1):
    print(f"\n{'='*80}")
    print(f"VARIATION {i}: {var['name']}")
    print(f"{'='*80}")

    # Fresh timestamp
    if var["ts_format"] == "seconds":
        timestamp = str(int(time.time()))
    else:
        timestamp = str(int(time.time() * 1000))

    # Canonical string
    canonical_string = canonical_json + "\n" + timestamp

    # Key
    key_bytes = LICK_HMAC_KEY.encode("utf-8")

    # Signature
    sig_bytes = hmac.new(
        key_bytes, canonical_string.encode("utf-8"), hashlib.sha256
    ).digest()
    if var["sig_format"] == "hex":
        signature = sig_bytes.hex().lower()
    else:
        signature = base64.b64encode(sig_bytes).decode("ascii")

    print(f"  Timestamp: {timestamp} ({var['ts_format']})")
    print(f"  Signature format: {var['sig_format']}")
    print(f"  Signature: {signature[:32]}...")

    headers = {
        "Authorization": f"Bearer {KORENET_PROD_TOKEN}",
        "Content-Type": "application/json; charset=utf-8",
        "x-lick-ts": timestamp,
        "x-lick-sig": signature,
    }

    if var["signer"]:
        headers["x-lick-signer"] = var["signer"]
        print(f"  Signer: {var['signer']}")
    else:
        print(f"  Signer: (default)")

    try:
        response = requests.post(
            f"{API_BASE_URL}{endpoint}",
            data=canonical_json,
            headers=headers,
            timeout=30,
            verify=True,
        )

        print(f"  Status: {response.status_code}")

        if response.status_code in [200, 201, 202]:
            print(f"\n✅ SUCCESS WITH: {var['name']}")
            print(json.dumps(response.json(), indent=2))
            break
        else:
            print(f"  Response: {response.text[:150]}")

    except Exception as e:
        print(f"  Error: {str(e)[:150]}")

print("\n" + "=" * 80)
