#!/usr/bin/env python3
"""
Execute 1M USDT transfer with Bryan and Benjii authorization
"""

import requests
import json


def execute_usdt_transfer(vault_id):
    """Execute 1M USDT transfer with multi-signature authorization"""

    transfer_payload = {
        "toAddress": "TGvyfkQvEaXUCA7C8gMT4VShV35zAWkXrg",
        "amount": 1000000.0,
        "signers": ["bryan-maiden", "benjii"],
    }

    print("💰 Executing 1M USDT Transfer")
    print(f"From Vault: {vault_id}")
    print(f"To Address: TGvyfkQvEaXUCA7C8gMT4VShV35zAWkXrg")
    print(f"Amount: 1,000,000 USDT")
    print(f"Authorized by: Bryan Maiden & Benjii")

    response = requests.post(
        f"https://api.korenet.cloud/api/vault/{vault_id}/transfer-usdt",
        json=transfer_payload,
        headers={"Content-Type": "application/json"},
    )

    if response.status_code == 200:
        transfer_data = response.json()
        print(f"✅ USDT transfer successful: {transfer_data}")
        return True
    else:
        print(f"❌ USDT transfer failed: {response.text}")
        return False


if __name__ == "__main__":
    vault_id = input("Enter vault ID: ")
    success = execute_usdt_transfer(vault_id)
    print(f"\n🎯 Transfer Result: {'SUCCESS' if success else 'FAILED'}")
