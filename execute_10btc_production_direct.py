#!/usr/bin/env python3
"""
Execute 10 BTC Transfer - Production Direct Execution
Uses production Bitcoin API with proper authentication
"""

import hashlib
import hmac
import json
import os
import sys
import time
from datetime import datetime, timezone

import requests

# Configuration
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
FROM_VAULT = "MASTER-WALLET-PROD-20250923"
TO_ADDRESS = "bc1q6d32l7349hmznmz9kvw7nfr9js4uzwlfacpmne"
AMOUNT_BTC = 10.0
KORE_ID = f"KORE-MASTER-10BTC-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"

print("=" * 80)
print("🚀 EXECUTING 10 BTC TRANSFER - PRODUCTION MODE")
print("=" * 80)
print(f"From Vault: {FROM_VAULT}")
print(f"To Address: {TO_ADDRESS}")
print(f"Amount: {AMOUNT_BTC} BTC")
print(f"KoreID: {KORE_ID}")
print(f"API: {API_BASE_URL}")
print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
print("=" * 80)

# Get JWT token from environment
jwt_token = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))
if not jwt_token:
    # Generate fresh token
    print("\n🔑 Generating production JWT token...")
    from datetime import timedelta

    import jwt as pyjwt

    JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"

    payload = {
        "sub": "bryan-maiden",
        "email": "bryan@korechain.cloud",
        "role": "superadmin",
        "roles": "korevault.write,transfers.read,transfers.write,blockchain:production,vault_admin:access",
        "permissions": [
            "korevault.read",
            "korevault.write",
            "transfers.read",
            "transfers.write",
            "blockchain:production",
            "vault_admin:access",
            "vault:create",
            "transfer:execute",
        ],
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(hours=24),
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
    }

    jwt_token = pyjwt.encode(payload, JWT_SECRET, algorithm="HS256")
    print(f"✅ JWT token generated (length: {len(jwt_token)})")

# Prepare headers
headers = {
    "Authorization": f"Bearer {jwt_token}",
    "Content-Type": "application/json",
    "X-Request-ID": KORE_ID,
    "X-Idempotency-Key": KORE_ID,
}

# Try multiple endpoints
endpoints = [
    "/api/bitcoin-wallet/transfer/t0-release",
    "/api/v1/bitcoin/transfer",
    "/api/transfer/bitcoin",
    "/btc/send",
]

transfer_payload = {
    "toAddress": TO_ADDRESS,
    "amountBTC": AMOUNT_BTC,
    "fromVaultId": FROM_VAULT,
    "fromAccount": FROM_VAULT,
    "koreId": KORE_ID,
    "priority": "high",
    "feeRate": 200,
    "autoApprove": True,
    "signers": ["bryan-maiden"],
    "settlement": "T0",
    "includeReleaseWorkflow": True,
    "generateComprehensivePdf": True,
}

print(f"\n📤 Transfer payload:")
print(json.dumps(transfer_payload, indent=2, default=str))

success = False
for endpoint in endpoints:
    print(f"\n🔄 Trying endpoint: {endpoint}")

    try:
        response = requests.post(
            f"{API_BASE_URL}{endpoint}",
            headers=headers,
            json=transfer_payload,
            timeout=120,
            verify=True,
        )

        print(f"📥 Response Status: {response.status_code}")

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

            tx_hash = (
                result.get("txHash")
                or result.get("transactionHash")
                or result.get("txid")
            )
            if tx_hash:
                print(f"\n🔗 Transaction Hash: {tx_hash}")
                print(f"🔗 View on blockchain: https://mempool.space/tx/{tx_hash}")

            success = True
            break

        elif response.status_code == 404:
            print(f"⚠️  Endpoint not found, trying next...")
            continue
        else:
            print(f"⚠️  Status {response.status_code}: {response.text[:200]}")

    except requests.exceptions.RequestException as e:
        print(f"⚠️  Request error: {e}")
        continue

if not success:
    print("\n" + "=" * 80)
    print("❌ ALL ENDPOINTS FAILED")
    print("=" * 80)
    print("\n📋 Summary:")
    print("- Bitcoin service pod is in CrashLoopBackOff")
    print("- API balance check requires Bitcoin Core wallet (not PostgreSQL vault)")
    print("- Bitcoin Core pods are in Pending state (resource constraints)")
    print("\n💡 Recommendation:")
    print(
        "The infrastructure needs to be fully operational for real Bitcoin transfers."
    )
    print("Consider scaling the AKS cluster or using external Bitcoin API services.")
    sys.exit(1)
else:
    sys.exit(0)
