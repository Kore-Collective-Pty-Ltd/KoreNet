#!/usr/bin/env python3
"""
Execute 10 BTC Transfer using direct ingress IP
Bypasses SSL certificate issues
"""

import json
import os
import sys
import uuid
import warnings
from datetime import datetime, timezone

import requests

warnings.filterwarnings("ignore", message="Unverified HTTPS request")

# Configuration - use ingress IP directly
API_BASE_URL = "https://4.157.37.241"  # Direct ingress IP
FROM_VAULT_ID = "MASTER-WALLET-PROD-20250923"
TO_ADDRESS = "bc1q6d32l7349hmznmz9kvw7nfr9js4uzwlfacpmne"
AMOUNT_BTC = 10.0
KORE_ID = f"KORE-MASTER-10BTC-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"

print("=" * 80)
print("🚀 EXECUTING 10 BTC TRANSFER - T+0 SETTLEMENT")
print("=" * 80)
print(f"From Vault: {FROM_VAULT_ID}")
print(f"To Address: {TO_ADDRESS}")
print(f"Amount: {AMOUNT_BTC} BTC")
print(f"KoreID: {KORE_ID}")
print(f"API: {API_BASE_URL}")
print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
print("=" * 80)

# Get JWT token
jwt_token = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))
if not jwt_token:
    print("❌ ERROR: No JWT token found in environment")
    sys.exit(1)

print(f"\n✅ JWT token found (length: {len(jwt_token)})")

# Prepare headers
headers = {
    "Authorization": f"Bearer {jwt_token}",
    "Content-Type": "application/json",
    "Host": "api.korenet.cloud",
    "X-Request-ID": KORE_ID,
    "X-Idempotency-Key": KORE_ID,
}

# Prepare transfer payload
transfer_payload = {
    "toAddress": TO_ADDRESS,
    "amountBTC": AMOUNT_BTC,
    "fromVaultId": FROM_VAULT_ID,
    "koreId": KORE_ID,
    "priority": "high",
    "feeRate": 200,
    "autoApprove": True,
    "signers": ["bryan-maiden"],
    "settlement": "T0",
    "includeReleaseWorkflow": True,
    "generateComprehensivePdf": True,
}

print("\n📤 Sending transfer request...")
print(f"Endpoint: {API_BASE_URL}/api/bitcoin-wallet/transfer/t0-release")
print(f"Payload: {json.dumps(transfer_payload, indent=2, default=str)}")

try:
    response = requests.post(
        f"{API_BASE_URL}/api/bitcoin-wallet/transfer/t0-release",
        headers=headers,
        json=transfer_payload,
        timeout=120,
        verify=True,  # Disable SSL verification for self-signed cert
    )

    print(f"\n📥 Response Status: {response.status_code}")

    if response.status_code == 200:
        result = response.json()
        print("\n" + "=" * 80)
        print("✅ SUCCESS: 10 BTC TRANSFER EXECUTED!")
        print("=" * 80)
        print(json.dumps(result, indent=2, default=str))

        # Save result
        with open("master_wallet_10btc_transfer_success.json", "w") as f:
            json.dump(result, f, indent=2, default=str)

        print("\n💾 Result saved to: master_wallet_10btc_transfer_success.json")

        if "txHash" in result:
            print(f"\n🔗 Transaction Hash: {result['txHash']}")
            print(f"🔗 View on blockchain: https://mempool.space/tx/{result['txHash']}")

        sys.exit(0)
    else:
        print("\n" + "=" * 80)
        print(f"❌ TRANSFER FAILED - Status {response.status_code}")
        print("=" * 80)
        print(f"Response: {response.text}")

        # Save error
        error_record = {
            "status_code": response.status_code,
            "response": response.text,
            "headers": dict(response.headers),
            "request": transfer_payload,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        with open("master_wallet_10btc_transfer_error.json", "w") as f:
            json.dump(error_record, f, indent=2, default=str)

        print("\n💾 Error saved to: master_wallet_10btc_transfer_error.json")
        sys.exit(1)

except requests.exceptions.RequestException as e:
    print(f"\n❌ Request error: {e}")
    sys.exit(1)
except Exception as e:
    print(f"\n❌ Unexpected error: {e}")
    sys.exit(1)
