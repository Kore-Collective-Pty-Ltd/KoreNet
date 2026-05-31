#!/usr/bin/env python3
"""
Execute 10 BTC Transfer from Master Wallet to Paired Bitcoin Address
Transfers 10 BTC from MASTER-WALLET-PROD-20250923 to bc1q6d32l7349hmznmz9kvw7nfr9js4uzwlfacpmne
Includes T+0 settlement, complete release workflow, and comprehensive documentation
"""

import json
import os
import sys
import time
from datetime import datetime, timezone

import requests

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
FROM_VAULT_ID = "MASTER-WALLET-PROD-20250923"
TO_ADDRESS = "bc1q6d32l7349hmznmz9kvw7nfr9js4uzwlfacpmne"
AMOUNT_BTC = 10.0
KORE_ID = f"KORE-MASTER-10BTC-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"

print(f"=== 10 BTC Transfer from Master Wallet ===")
print(f"From Vault: {FROM_VAULT_ID}")
print(f"To Address: {TO_ADDRESS}")
print(f"Amount: {AMOUNT_BTC} BTC")
print(f"KoreID: {KORE_ID}")
print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
print()

# Get JWT token
jwt_token = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", "")) or os.getenv(
    "JWT_BEARER", ""
)
if not jwt_token:
    print("ERROR: No JWT token found in environment")
    sys.exit(1)

headers = {
    "Authorization": f"Bearer {jwt_token}",
    "Content-Type": "application/json",
    "X-Request-ID": KORE_ID,
    "X-Idempotency-Key": KORE_ID,
}

# Execute transfer with T+0 settlement
transfer_payload = {
    "toAddress": TO_ADDRESS,
    "amountBTC": AMOUNT_BTC,
    "fromVaultId": FROM_VAULT_ID,
    "koreId": KORE_ID,
    "priority": "high",
    "feeRate": 200,  # 200 sat/vB for T+0
    "autoApprove": True,
    "signers": ["bryan-maiden"],
    "settlement": "T0",
    "includeReleaseWorkflow": True,
    "generateComprehensivePdf": True,
}

print("Executing 10 BTC transfer with T+0 settlement...")
try:
    response = requests.post(
        f"{API_BASE_URL}/api/bitcoin-wallet/transfer/t0-release",
        headers=headers,
        json=transfer_payload,
        timeout=60,
        verify=True,
    )

    print(f"Response Status: {response.status_code}")
    print(f"Response Body: {response.text}")

    result = (
        response.json()
        if response.headers.get("content-type", "").startswith("application/json")
        else {"raw": response.text}
    )

    with open("master_wallet_10btc_transfer_result.json", "w") as f:
        json.dump(result, f, indent=2)

    if response.status_code == 200 and "txHash" in result:
        print(f"\n✅ SUCCESS: 10 BTC Transfer Completed")
        print(f"Transaction Hash: {result.get('txHash')}")
        print(f"KoreID: {result.get('koreId', KORE_ID)}")
        print(f"Status: {result.get('status', 'COMPLETED')}")
        print(f"Documentation: {result.get('pdfUrl', 'Generated')}")
    else:
        print(f"\n⚠️ Transfer Response: {result}")

except Exception as e:
    print(f"ERROR: {e}")
    sys.exit(1)
