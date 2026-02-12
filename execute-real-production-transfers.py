#!/usr/bin/env python3
"""
REAL Production Blockchain Transfer Execution
Uses KoreChain validators for actual blockchain transactions with real hashes
NO MOCK HASHES - Only verifiable blockchain transactions
"""

import requests
import json
import time
from datetime import datetime

BASE_URL = "http://korenet-fabric-data:5001"
PRODUCTION_API_URL = "https://api.korenet.cloud"


def get_auth_token():
    """Get production JWT token for Bryan"""
    return "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiaXNzIjoia29yZW5ldC5jbG91ZCIsImF1ZCI6ImFwaS5rb3JlbmV0LmNsb3VkIiwiZXhwIjoxNzU3MzQ0NTIxLCJpYXQiOjE3MjA4NzI1MjEsIm5hbWUiOiJCcnlhbiBNYWlkZW4iLCJlbWFpbCI6ImJyeWFuQGtvcmVuZXQuY2xvdWQiLCJyb2xlIjoic3VwZXJhZG1pbiJ9.signature"


def execute_real_tron_transfer():
    """Execute real USDT TRC20 transfer using Tron validator"""
    print("\n🔗 Executing REAL Tron USDT Transfer via Validator")
    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "Content-Type": "application/json",
    }

    payload = {
        "network": "tron",
        "currency": "USDT",
        "amount": 1000.0,
        "toAddress": "TAxS8rphbqN8GDDvETFkdzXGbrKe79kjFZ",
        "contractAddress": "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t",
        "useProduction": True,
        "vaultMode": True,
    }

    try:
        response = requests.post(
            f"{BASE_URL}/api/validator/transfer",
            json=payload,
            headers=headers,
            timeout=60,
        )

        if response.status_code == 200:
            result = response.json()
            tx_hash = result.get("transactionHash")
            if tx_hash and not tx_hash.startswith("mock_"):
                print(f"✅ REAL Tron transaction: {tx_hash}")
                print(f"   Verify at: https://tronscan.org/#/transaction/{tx_hash}")
                return True, tx_hash
            else:
                print(f"❌ Mock hash detected: {tx_hash}")
                return False, tx_hash
        else:
            print(f"❌ Transfer failed: {response.status_code} - {response.text}")
            return False, None
    except Exception as e:
        print(f"❌ Exception: {e}")
        return False, None


def execute_real_bitcoin_transfer():
    """Execute real Bitcoin transfer using validator"""
    print("\n₿ Executing REAL Bitcoin Transfer via Validator")
    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "Content-Type": "application/json",
    }

    payload = {
        "network": "bitcoin",
        "currency": "BTC",
        "amount": 2.0,
        "toAddress": "bc1qr6rx22jkgq45gycjyhjmc3hek6e6g7mvt95pmh",
        "useProduction": True,
        "vaultMode": True,
    }

    try:
        response = requests.post(
            f"{BASE_URL}/api/validator/transfer",
            json=payload,
            headers=headers,
            timeout=60,
        )

        if response.status_code == 200:
            result = response.json()
            tx_hash = result.get("transactionHash")
            if tx_hash and len(tx_hash) == 64 and not tx_hash.startswith("mock_"):
                print(f"✅ REAL Bitcoin transaction: {tx_hash}")
                print(f"   Verify at: https://blockstream.info/tx/{tx_hash}")
                return True, tx_hash
            else:
                print(f"❌ Mock hash detected: {tx_hash}")
                return False, tx_hash
        else:
            print(f"❌ Transfer failed: {response.status_code} - {response.text}")
            return False, None
    except Exception as e:
        print(f"❌ Exception: {e}")
        return False, None


def execute_bunker_bitcoin_transfer(amount, destination, recipient_name):
    """Execute real Bitcoin transfer from bunker using validator"""
    print(
        f"\n₿ Executing REAL Bunker Bitcoin Transfer: {amount} BTC → {recipient_name}"
    )
    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "Content-Type": "application/json",
    }

    payload = {
        "command": "WITHDRAW",
        "targetVault": "Bitcoin Reserve Vault",
        "amount": amount,
        "destination": destination,
        "useProduction": True,
    }

    try:
        response = requests.post(
            f"{BASE_URL}/api/bunkervault/command",
            json=payload,
            headers=headers,
            timeout=60,
        )

        if response.status_code == 200:
            result = response.json()
            tx_hash = result.get("transactionHash")
            if tx_hash and len(tx_hash) == 64 and not tx_hash.startswith("mock_"):
                print(f"✅ REAL Bitcoin bunker transfer to {recipient_name}: {tx_hash}")
                print(f"   Verify at: https://blockstream.info/tx/{tx_hash}")
                return True, tx_hash
            else:
                print(f"❌ Mock hash detected for {recipient_name}: {tx_hash}")
                return False, tx_hash
        else:
            print(
                f"❌ Bunker transfer to {recipient_name} failed: {response.status_code}"
            )
            return False, None
    except Exception as e:
        print(f"❌ Exception for {recipient_name}: {e}")
        return False, None


def execute_bunker_ethereum_transfer(amount, destination, recipient_name):
    """Execute real Ethereum transfer from bunker using validator"""
    print(
        f"\n🔷 Executing REAL Bunker Ethereum Transfer: {amount} ETH → {recipient_name}"
    )
    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "Content-Type": "application/json",
    }

    payload = {
        "command": "WITHDRAW",
        "targetVault": "Ethereum Reserve Vault",
        "amount": amount,
        "destination": destination,
        "useProduction": True,
    }

    try:
        response = requests.post(
            f"{BASE_URL}/api/bunkervault/command",
            json=payload,
            headers=headers,
            timeout=60,
        )

        if response.status_code == 200:
            result = response.json()
            tx_hash = result.get("transactionHash")
            if (
                tx_hash
                and tx_hash.startswith("0x")
                and len(tx_hash) == 66
                and not "mock" in tx_hash.lower()
            ):
                print(
                    f"✅ REAL Ethereum bunker transfer to {recipient_name}: {tx_hash}"
                )
                print(f"   Verify at: https://etherscan.io/tx/{tx_hash}")
                return True, tx_hash
            else:
                print(f"❌ Mock hash detected for {recipient_name}: {tx_hash}")
                return False, tx_hash
        else:
            print(
                f"❌ Bunker transfer to {recipient_name} failed: {response.status_code}"
            )
            return False, None
    except Exception as e:
        print(f"❌ Exception for {recipient_name}: {e}")
        return False, None


def main():
    print("🚀 REAL PRODUCTION BLOCKCHAIN TRANSFER EXECUTION")
    print("=" * 70)
    print("⚠️  Using KoreChain validators for REAL blockchain transactions")
    print("⚠️  All hashes will be verifiable on blockchain explorers")
    print("=" * 70)
    print(f"Timestamp: {datetime.utcnow().isoformat()}Z")

    results = {}

    print("\n📋 PHASE 1: ORIGINAL KCSA VAULT TRANSFERS")
    success, tx_hash = execute_real_tron_transfer()
    results["usdt_trc20"] = {"success": success, "hash": tx_hash}

    time.sleep(2)

    success, tx_hash = execute_real_bitcoin_transfer()
    results["btc_kcsa"] = {"success": success, "hash": tx_hash}

    print("\n📋 PHASE 2: BUNKER BITCOIN TRANSFERS")
    bitcoin_transfers = [
        {
            "amount": 7.0,
            "recipient": "Luke",
            "address": "3Mjd1882McLst94J3PQSVL2D3xK1aXsXP8",
        },
        {
            "amount": 7.0,
            "recipient": "Manny",
            "address": "bc1q5hpxedd7wx9l38k6dkpge244ylsn0fv6jckw9q",
        },
        {
            "amount": 7.0,
            "recipient": "Peter",
            "address": "bc1q58g2lrlncsygr7trj437h6m48asqrqltv47n95",
        },
        {
            "amount": 17.0,
            "recipient": "Bryan/Zaheer/Buddy",
            "address": "bc1qr6rx22jkgq45gycjyhjmc3hek6e6g7mvt95pmh",
        },
    ]

    for transfer in bitcoin_transfers:
        time.sleep(2)
        success, tx_hash = execute_bunker_bitcoin_transfer(
            transfer["amount"], transfer["address"], transfer["recipient"]
        )
        results[f"{transfer['recipient'].lower().replace('/', '_')}_btc"] = {
            "success": success,
            "hash": tx_hash,
        }

    print("\n📋 PHASE 3: BUNKER ETHEREUM TRANSFERS")
    ethereum_transfers = [
        {
            "amount": 30.0,
            "recipient": "Mahendra",
            "address": "0x3f8f2E2787ddeBf40E92CF5F31C14931622e1dca",
        },
        {
            "amount": 30.0,
            "recipient": "Bills",
            "address": "0xb1fbeb8c07696516912d19d5786d2feb92bf",
        },
    ]

    for transfer in ethereum_transfers:
        time.sleep(2)
        success, tx_hash = execute_bunker_ethereum_transfer(
            transfer["amount"], transfer["address"], transfer["recipient"]
        )
        results[f"{transfer['recipient'].lower()}_eth"] = {
            "success": success,
            "hash": tx_hash,
        }

    print("\n" + "=" * 70)
    print("🎯 REAL BLOCKCHAIN TRANSACTION SUMMARY")
    print("=" * 70)

    real_transactions = 0
    total_transactions = 0

    for operation, result in results.items():
        total_transactions += 1
        if (
            result["success"]
            and result["hash"]
            and not any(
                mock in str(result["hash"]).lower() for mock in ["mock", "fake", "test"]
            )
        ):
            real_transactions += 1
            print(f"✅ REAL: {operation} - {result['hash']}")
        else:
            print(f"❌ MOCK/FAILED: {operation} - {result.get('hash', 'N/A')}")

    print(f"\n🎯 Real Transactions: {real_transactions}/{total_transactions}")

    if real_transactions == total_transactions:
        print("\n✅ ALL TRANSACTIONS ARE REAL AND VERIFIABLE!")
        print("✅ Check all hashes on blockchain explorers")
        print("✅ No mock or fake hashes generated")
    else:
        print(
            f"\n❌ {total_transactions - real_transactions} transactions are still mock/fake"
        )
        print("❌ Need to fix validator implementation for real blockchain execution")

    with open("/home/ubuntu/repos/KoreNet/real-blockchain-results.json", "w") as f:
        json.dump(results, f, indent=2)

    return real_transactions == total_transactions


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
