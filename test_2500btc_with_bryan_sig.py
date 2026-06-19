#!/usr/bin/env python3
"""
Test 2500 BTC transfer with Bryan signature key using Standard LICK
"""
import os
import sys
import json
import hmac
import hashlib
import time
from datetime import datetime, timezone
import requests

# Configuration
VAULT_ID = "sohar-bank-vault"
DESTINATION_ADDRESS = "bc1qsmeaxecyfhg07rqseaf764vrtn63uzu6gsmck5"
AMOUNT_BTC = 2500.0
API_URL = "https://api.korenet.cloud/api/vault/crypto/withdraw"
BRYAN_SIGNATURE_KEY = "p-2XZyaoUWDa8-bOTSrMBy3v8a9fAhu6hJ8cNNVy6yxFgU18K_2aHGySUe94YCKD9w8BwqMLw6iHuO4-o_rVAA"


def compute_standard_lick_signature(
    body_json: str, timestamp_sec: int, hmac_key: str
) -> str:
    """Compute Standard LICK HMAC-SHA256 signature"""
    # Standard LICK uses: HMAC-SHA256(body + "\n" + timestamp, key)
    message = f"{body_json}\n{timestamp_sec}"
    signature = hmac.new(
        hmac_key.encode("utf-8"), message.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return signature


def execute_btc_withdrawal():
    """Execute BTC withdrawal with Standard LICK authentication"""

    # Prepare request body
    timestamp_sec = int(time.time())

    payload = {
        "vault_id": VAULT_ID,
        "currency": "BTC",
        "amount": AMOUNT_BTC,
        "destination_address": DESTINATION_ADDRESS,
        "purpose": "Production BTC Transfer - 2500 BTC to Bitcoin Core Wallet",
        "operator": "bryan@korechain.cloud",
        "flash_settle": True,
        "approved_execution": True,
        "dry_run": False,
        "signers": [
            {
                "name": "bryan-maiden",
                "email": "bryan@korechain.cloud",
                "role": "primary_authority",
                "timestamp": timestamp_sec,
            }
        ],
    }

    body_json = json.dumps(payload, separators=(",", ":"))

    # Compute Standard LICK signature
    lick_signature = compute_standard_lick_signature(
        body_json, timestamp_sec, BRYAN_SIGNATURE_KEY
    )

    # Prepare headers
    headers = {
        "Content-Type": "application/json",
        "x-lick-ts": str(timestamp_sec),
        "x-lick-sig": lick_signature,
        "x-lick-signer": "bryan-maiden",
        "x-sentinel-trace": "btc-2500-sohar-to-core-" + str(timestamp_sec),
    }

    print("=" * 80)
    print("🔐 STANDARD LICK AUTHENTICATION TEST")
    print("=" * 80)
    print(f"Timestamp (seconds): {timestamp_sec}")
    print(f"HMAC Key: {BRYAN_SIGNATURE_KEY[:20]}...")
    print(f"Signature: {lick_signature}")
    print(f"API Endpoint: {API_URL}")
    print("=" * 80)

    try:
        response = requests.post(API_URL, json=payload, headers=headers, timeout=30)

        print(f"\n✅ Response Status: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        print(f"Response Body: {response.text[:500]}")

        if response.status_code == 200:
            print("\n🎉 SUCCESS! BTC withdrawal authenticated and initiated!")
            result = response.json()
            print(json.dumps(result, indent=2))
            return result
        elif response.status_code == 401:
            print(f"\n❌ AUTHENTICATION FAILED: {response.text}")
            return None
        else:
            print(f"\n⚠️ Unexpected response: {response.status_code}")
            return None

    except Exception as e:
        print(f"\n❌ Error: {str(e)}")
        return None


if __name__ == "__main__":
    result = execute_btc_withdrawal()
    sys.exit(0 if result else 1)
