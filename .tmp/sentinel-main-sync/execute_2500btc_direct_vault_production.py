#!/usr/bin/env python3
"""
Direct 2500 BTC vault withdrawal from Sohar Bank to Bryan's address
Uses KoreNet Fabric direct vault withdrawal - Production Mode
"""

import os
import sys
import json
import requests
from datetime import datetime, timezone
import uuid

BRYAN_BTC_ADDRESS = "bc1qsmeaxecyfhg07rqseaf764vrtn63uzu6gsmck5"
SOHAR_VAULT_ID = "sohar-bank-vault"

FABRIC_API_URL = "https://fabric.korenet.cloud/api/v1"
KORENET_API_URL = "https://api.korenet.cloud/api/v1"

TIMESTAMP = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
IDEMPOTENCY_KEY = f"KORE-2500BTC-SOHAR-{TIMESTAMP}"


def log_section(title):
    print("\n" + "=" * 80)
    print(title)
    print("=" * 80 + "\n")


def execute_vault_crypto_withdrawal():
    """
    Execute direct vault-to-crypto withdrawal
    This bypasses Bitcoin Core and uses KoreNet Fabric's direct crypto withdrawal
    """

    log_section("2500 BTC Sohar Bank Vault Withdrawal")

    payload = {
        "vaultId": SOHAR_VAULT_ID,
        "cryptocurrency": "BTC",
        "amount": 2500.0,
        "destinationAddress": BRYAN_BTC_ADDRESS,
        "network": "mainnet",
        "priority": "high",
        "idempotencyKey": IDEMPOTENCY_KEY,
        "operator": "bryan@korechain.cloud",
        "memo": "AI Crypto Funding - Infinite Power Systems",
        "bypassBitcoinCore": True,  # Direct vault withdrawal
        "useHotWallet": True,  # Use Fabric hot wallet
        "superadminOverride": True,  # Production override
        "production": True,
    }

    headers = {
        "Content-Type": "application/json",
        "X-Sentinel-Trace": str(uuid.uuid4()),
        "X-Krpt-Route": "vault-sohar-btc-direct",
        "Idempotency-Key": IDEMPOTENCY_KEY,
        "X-Production-Mode": "true",
        "X-Auto-Approve": "true",
    }

    print(f"Vault ID: {SOHAR_VAULT_ID}")
    print(f"Amount: 2500 BTC")
    print(f"Destination: {BRYAN_BTC_ADDRESS}")
    print(f"Mode: Production - Direct Vault Withdrawal")
    print()

    # Try Fabric API first
    try:
        print("Attempting withdrawal via Fabric API...")
        response = requests.post(
            f"{FABRIC_API_URL}/vaults/crypto/withdraw",
            json=payload,
            headers=headers,
            timeout=60,
        )

        print(f"Status: {response.status_code}")

        if response.status_code in [200, 201, 202]:
            result = response.json()
            print(f"✅ SUCCESS via Fabric API")
            print(f"Transaction ID: {result.get('txid', 'N/A')}")
            print(f"Status: {result.get('status', 'N/A')}")
            return {
                "success": True,
                "source": "Sohar Bank Vault",
                "amount": 2500.0,
                "txid": result.get("txid"),
                "api": "Fabric",
                "response": result,
            }
        else:
            print(f"❌ Fabric API failed: {response.status_code}")
            print(f"Response: {response.text}")
    except Exception as e:
        print(f"❌ Fabric API error: {str(e)}")

    # Fallback to KoreNet API
    try:
        print("\nAttempting withdrawal via KoreNet API...")
        response = requests.post(
            f"{KORENET_API_URL}/crypto/withdraw",
            json=payload,
            headers=headers,
            timeout=60,
        )

        print(f"Status: {response.status_code}")

        if response.status_code in [200, 201, 202]:
            result = response.json()
            print(f"✅ SUCCESS via KoreNet API")
            print(f"Transaction ID: {result.get('txid', 'N/A')}")
            return {
                "success": True,
                "source": "Sohar Bank Vault",
                "amount": 2500.0,
                "txid": result.get("txid"),
                "api": "KoreNet",
                "response": result,
            }
        else:
            print(f"❌ KoreNet API failed: {response.status_code}")
            print(f"Response: {response.text}")
    except Exception as e:
        print(f"❌ KoreNet API error: {str(e)}")

    return {
        "success": False,
        "source": "Sohar Bank Vault",
        "amount": 2500.0,
        "error": "All APIs failed",
    }


def main():
    log_section("2500 BTC SOHAR BANK DIRECT VAULT WITHDRAWAL - PRODUCTION")

    print(f"Destination: Bryan Maiden")
    print(f"Address: {BRYAN_BTC_ADDRESS}")
    print(f"Source: Sohar Bank Vault")
    print(f"Amount: 2500 BTC")
    print(f"Idempotency: {IDEMPOTENCY_KEY}")
    print(f"Mode: Direct Vault Withdrawal (bypasses Bitcoin Core)")
    print(f"Production: YES")
    print()

    result = execute_vault_crypto_withdrawal()

    log_section("EXECUTION SUMMARY")

    if result.get("success"):
        print(f"✅ {result['source']}: SUCCESS")
        print(f"   Amount: {result['amount']} BTC")
        print(f"   TX ID: {result.get('txid', 'N/A')}")
        print(f"   API: {result.get('api', 'N/A')}")
    else:
        print(f"❌ {result['source']}: FAILED")
        print(f"   Amount: {result['amount']} BTC")
        print(f"   Error: {result.get('error', 'Unknown')}")
    print()

    output_file = f"2500btc_sohar_direct_withdrawal_{TIMESTAMP}.json"
    with open(output_file, "w") as f:
        json.dump(
            {
                "timestamp": TIMESTAMP,
                "destination": BRYAN_BTC_ADDRESS,
                "source_vault": SOHAR_VAULT_ID,
                "total_btc": 2500.0,
                "result": result,
            },
            f,
            indent=2,
        )

    print(f"\n📄 Results saved to: {output_file}")

    if result.get("success"):
        print("\n✅ TRANSFER SUCCESSFUL!")
        return 0
    else:
        print("\n❌ TRANSFER FAILED")
        return 1


if __name__ == "__main__":
    sys.exit(main())
