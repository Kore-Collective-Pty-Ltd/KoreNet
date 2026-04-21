#!/usr/bin/env python3
import json
import os
import uuid

import requests


def test_tron_api_directly():
    """Test Tron API calls directly to diagnose issues"""
    print("🔍 Testing Tron API Configuration...")

    with open(
        "/home/ubuntu/korenet-bank-transfers/KoreNet.API/appsettings.json", "r"
    ) as f:
        config = json.load(f)

    tron_config = config["Blockchain"]["Tron"]
    api_key = tron_config["ApiKey"]
    wallet_address = tron_config["WalletAddress"]
    private_key = tron_config["PrivateKey"]

    print(f"API Key configured: {'Yes' if api_key else 'No'}")
    print(f"Wallet Address configured: {'Yes' if wallet_address else 'No'}")
    print(f"Private Key configured: {'Yes' if private_key else 'No'}")

    if api_key:
        print(f"API Key (first 10 chars): {api_key[:10]}...")
    if wallet_address:
        print(f"Wallet Address: {wallet_address}")

    if api_key:
        print("\n🔗 Testing Tron API connectivity...")

        headers = {"TRON-PRO-API-KEY": api_key, "Content-Type": "application/json"}

        response = requests.get(
            f"https://api.trongrid.io/v1/accounts/{wallet_address}",
            headers=headers,
            timeout=10,
        )

        if response.status_code != 200:
            raise RuntimeError(
                f"Tron account info failed: HTTP {response.status_code} — {response.text[:300]}"
            )

        account_data = response.json()
        print(f"Account Balance: {account_data['data'][0]['balance'] / 1000000} TRX")

        print("\n🔗 Testing Smart Contract Trigger...")

        contract_data = {
            "owner_address": wallet_address,
            "contract_address": "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t",  # USDT contract
            "function_selector": "transfer(address,uint256)",
            "parameter": "000000000000000000000000"
            + "TGvyfkQvEaXUCA7C8gMT4VShV35zAWkXrg"[2:]
            + f"{int(10 * 1000000):064x}",
            "fee_limit": 100000000,
            "call_value": 0,
        }

        headers["X-Idempotency-Key"] = str(uuid.uuid4())
        response = requests.post(
            "https://api.trongrid.io/wallet/triggersmartcontract",
            headers=headers,
            json=contract_data,
            timeout=10,
        )

        if response.status_code not in [200, 201, 202]:
            raise RuntimeError(
                f"Smart contract trigger failed: HTTP {response.status_code} — {response.text[:300]}"
            )

        result = response.json()
        print(f"Smart Contract Status: {response.status_code}")
        print(f"Contract Response: {json.dumps(result, indent=2)}")

    ovex_config = config["Blockchain"]["Ovex"]
    ovex_jwt = ovex_config["JwtToken"]

    print(f"\n💰 OVEX JWT configured: {'Yes' if ovex_jwt else 'No'}")
    if ovex_jwt:
        print(f"OVEX JWT (first 20 chars): {ovex_jwt[:20]}...")

        print("\n🔗 Testing OVEX API connectivity...")

        ovex_headers = {
            "Authorization": f"Bearer {ovex_jwt}",
            "Content-Type": "application/json",
        }

        response = requests.get(
            "https://api.ovex.io/api/v2/account", headers=ovex_headers, timeout=10
        )

        if response.status_code != 200:
            raise RuntimeError(
                f"OVEX account check failed: HTTP {response.status_code} — {response.text[:300]}"
            )

        account_data = response.json()
        print(f"OVEX Account Status: {response.status_code}")
        print(f"OVEX Account: {json.dumps(account_data, indent=2)}")


if __name__ == "__main__":
    test_tron_api_directly()
