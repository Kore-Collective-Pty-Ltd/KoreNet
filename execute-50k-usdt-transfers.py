#!/usr/bin/env python3
import json
import time

import requests

BASE_URL = "https://api.korenet.cloud"


def get_auth_token():
    """Get authentication token"""
    login_data = {"email": "eddy@korenet.vip", "password": "B0zzwell"}

    # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
    response = requests.post(
        f"{BASE_URL}/api/onboarding/login", json=login_data, verify=True
    )
    if response.status_code == 200:
        result = response.json()
        print(f"âœ… Authentication successful")
        return result.get("token")
    else:
        print(f"âŒ Authentication failed: {response.status_code}")
        return None


def execute_tron_transfer(auth_token):
    """Execute 50,000 USDT transfer to Tron wallet"""
    headers = {"Authorization": f"Bearer {auth_token}"}

    transfer_payload = {
        "amount": 50000,
        "currency": "USDT",
        "toAddress": "TGvyfkQvEaXUCA7C8gMT4VShV35zAWkXrg",
        "blockchain": "Tron",
        "transferType": "vault_to_wallet",
        "description": "50K USDT transfer to Tron wallet via validator",
    }

    response = requests.post(
        f"{BASE_URL}/api/validator/tron/transfer",
        json=transfer_payload,
        headers=headers,
        # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
        verify=True,
    )

    if response.status_code == 200:
        result = response.json()
        print(f"âœ… Tron transfer successful:")
        print(f"   Transaction Hash: {result.get('transactionHash')}")
        print(f"   Amount: {result.get('amount')} {result.get('currency')}")
        print(f"   To Address: {result.get('toAddress')}")
        return result.get("transactionHash")
    else:
        print(f"âŒ Tron transfer failed: {response.status_code}")
        print(f"   Error: {response.text}")
        return None


def execute_ovex_transfer(auth_token):
    """Execute 50,000 USDT ERC20 transfer to OVEX wallet"""
    headers = {"Authorization": f"Bearer {auth_token}"}

    transfer_payload = {
        "amount": 50000,
        "currency": "USDT",
        "toAddress": "0x742d35Cc6634C0532925a3b8D4C9db96C4b4d8b6",  # OVEX ERC20 address
        "blockchain": "Ethereum",
        "transferType": "vault_to_ovex",
        "description": "50K USDT ERC20 transfer to OVEX wallet",
    }

    response = requests.post(
        f"{BASE_URL}/api/validator/ethereum/transfer",
        json=transfer_payload,
        headers=headers,
        # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
        verify=True,
    )

    if response.status_code == 200:
        result = response.json()
        print(f"âœ… OVEX transfer successful:")
        print(f"   Transaction Hash: {result.get('transactionHash')}")
        print(f"   Amount: {result.get('amount')} {result.get('currency')}")
        print(f"   OVEX Integration: {result.get('ovexIntegration')}")
        return result.get("transactionHash")
    else:
        print(f"âŒ OVEX transfer failed: {response.status_code}")
        print(f"   Error: {response.text}")
        return None


def main():
    print("ðŸ’° Executing 50,000 USDT Transfers")
    print("=" * 50)

    print("1. Getting authentication token...")
    auth_token = get_auth_token()

    if not auth_token:
        print("âŒ Cannot proceed without authentication")
        return

    print("\n2. Executing 50,000 USDT transfer to Tron wallet...")
    tron_hash = execute_tron_transfer(auth_token)

    print("\n3. Executing 50,000 USDT ERC20 transfer to OVEX...")
    ovex_hash = execute_ovex_transfer(auth_token)

    print("\nðŸ“Š Transfer Summary:")
    print(f"   Tron Transfer Hash: {tron_hash or 'FAILED'}")
    print(f"   OVEX Transfer Hash: {ovex_hash or 'FAILED'}")

    if tron_hash and ovex_hash:
        print("\nðŸŽ‰ All transfers completed successfully!")
    else:
        print("\nâš ï¸  Some transfers failed - check logs above")


if __name__ == "__main__":
    main()
