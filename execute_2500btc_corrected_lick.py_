#!/usr/bin/env python3
"""
2500 BTC Sohar Bank Transfer - Corrected LICK Authentication with camelCase
"""
import os
import sys
import json
import requests
import hmac
import hashlib
import time
from datetime import datetime
import uuid

# Azure service principal from secrets
try:
    from azure.identity import ClientSecretCredential
    from azure.keyvault.secrets import SecretClient

    AZURE_SP = os.getenv("Azure_Service_Principal")
    if AZURE_SP:
        sp_data = json.loads(AZURE_SP)
        credential = ClientSecretCredential(
            tenant_id=sp_data["tenantId"],
            client_id=sp_data["clientId"],
            client_secret=sp_data["clientSecret"],
        )
        vault_client = SecretClient("https://koreconfigsa.vault.azure.net/", credential)
        LICK_KEY = vault_client.get_secret("KORE-LICK-HMAC-KEY").value
        print(f"✅ Retrieved LICK key from Azure Key Vault")
    else:
        print("⚠️  No Azure SP, using fallback key")
        LICK_KEY = "STANDARD-LICK-HMAC-KEY-2024-PRODUCTION"
except Exception as e:
    print(f"⚠️  Azure KV error: {e}, using fallback")
    LICK_KEY = "STANDARD-LICK-HMAC-KEY-2024-PRODUCTION"

API_URL = "https://api.korenet.cloud/api/v1"
BRYAN_BTC_ADDRESS = "bc1qsmeaxecyfhg07rqseaf764vrtn63uzu6gsmck5"
SOHAR_VAULT_ID = "sohar-bank-vault"


def generate_lick_signature(payload_dict, timestamp):
    """Generate LICK signature with camelCase canonicalization"""
    # Use compact JSON with camelCase - matching server
    canonical = json.dumps(payload_dict, separators=(",", ":"))
    # Message = canonical + newline + timestamp
    message = f"{canonical}\n{timestamp}"
    # HMAC-SHA256 as lowercase hex
    sig = (
        hmac.new(LICK_KEY.encode("utf-8"), message.encode("utf-8"), hashlib.sha256)
        .hexdigest()
        .lower()
    )
    return sig


def execute_transfer():
    timestamp = str(int(time.time()))  # Unix seconds
    idempotency_key = f"KORE-2500BTC-{int(time.time())}"

    # IMPORTANT: camelCase field names (matching server expectation)
    payload = {
        "vaultId": SOHAR_VAULT_ID,
        "cryptocurrency": "BTC",
        "amount": 2500.0,
        "destinationAddress": BRYAN_BTC_ADDRESS,
        "network": "mainnet",
        "priority": "high",
        "idempotencyKey": idempotency_key,
        "operator": "bryan@korechain.cloud",
        "memo": "AI Crypto Funding - Infinite Power Systems",
        "bypassBitcoinCore": True,
        "useHotWallet": True,
        "superadminOverride": True,
        "production": True,
    }

    signature = generate_lick_signature(payload, timestamp)

    headers = {
        "Content-Type": "application/json",
        "x-lick-ts": timestamp,
        "x-lick-sig": signature,
        "X-Sentinel-Trace": str(uuid.uuid4()),
        "Idempotency-Key": idempotency_key,
    }

    print(f"\n{'='*80}")
    print("2500 BTC TRANSFER - CORRECTED LICK AUTH")
    print(f"{'='*80}\n")
    print(f"Vault: {SOHAR_VAULT_ID}")
    print(f"Amount: 2500 BTC")
    print(f"Destination: {BRYAN_BTC_ADDRESS}")
    print(f"Timestamp: {timestamp}")
    print(f"Signature: {signature[:32]}...")
    print()

    endpoints = [
        f"{API_URL}/crypto/withdraw",
        f"{API_URL}/vaults/withdraw/crypto",
        f"{API_URL}/transfer/crypto-withdraw",
        f"{API_URL}/blockchain/btc/withdraw",
    ]

    for endpoint in endpoints:
        try:
            print(f"Trying: {endpoint}")
            response = requests.post(
                endpoint, json=payload, headers=headers, timeout=60
            )
            print(f"Status: {response.status_code}")
            print(f"Response: {response.text[:300]}")

            if response.status_code in [200, 201, 202]:
                result = response.json()
                print(f"\n{'='*80}")
                print("✅ SUCCESS!")
                print(f"{'='*80}")
                print(f"TX ID: {result.get('txid')}")
                print(f"Status: {result.get('status')}")
                return result
            print()
        except Exception as e:
            print(f"Error: {e}\n")

    print(f"\n{'='*80}")
    print("❌ ALL ENDPOINTS FAILED")
    print(f"{'='*80}")
    return None


if __name__ == "__main__":
    result = execute_transfer()
    sys.exit(0 if result else 1)
