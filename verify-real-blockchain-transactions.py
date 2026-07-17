#!/usr/bin/env python3
import requests
import json
import re
import time
import sys

BASE_URL = "https://api.korenet.cloud/api"


def test_tron_real_transaction():
    """Test that Tron transfers generate real blockchain transactions"""
    print("\n🔍 Testing Tron USDT Transfer...")

    transfer_data = {
        "network": "tron",
        "toAddress": "TGvyfkQvEaXUCA7C8gMT4VShV35zAWkXrg",
        "amount": 100.0,
        "currency": "USDT",
        "fromVault": True,
        "vaultId": "production-vault-001",
        "transferType": "vault-to-wallet",
    }

    try:
        response = requests.post(
            f"{BASE_URL}/api/transfer/crypto-transfer",
            json=transfer_data,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        print(f"Response Status: {response.status_code}")

        try:
            result = response.json()
            print(f"Response: {json.dumps(result, indent=2)}")

            tx_hash = result.get("transactionHash", "")

            if not tx_hash:
                print("❌ No transaction hash returned")
                return False

            if tx_hash.startswith("0x") and len(tx_hash) == 66:
                print(f"❌ Mock hash detected: {tx_hash}")
                return False
            elif re.match(r"^[a-f0-9]{64}$", tx_hash):
                print(f"✅ Real Tron transaction hash: {tx_hash}")
                print(f"🔗 TronScan: https://tronscan.org/#/transaction/{tx_hash}")
                return True
            else:
                print(f"⚠️ Unknown hash format: {tx_hash}")
                return False

        except Exception as json_error:
            print(f"❌ JSON decode error: {json_error}")
            print(f"Raw response: {response.text}")
            return False

    except Exception as e:
        print(f"❌ Request error: {e}")
        return False


def test_bitcoin_transfer():
    """Test Bitcoin transfer to Bryan's wallet"""
    print("\n🔍 Testing Bitcoin Transfer...")

    transfer_data = {
        "amount": 0.001,  # Small test amount
        "toAddress": "bc1qr6rx22jkgq45gycjyhjmc3hek6e6g7mvt95pmh",
        "purpose": "Test BTC transfer to Bryan's wallet",
        "signers": ["Bryan", "General Benjii"],
        "priority": "normal",
    }

    try:
        response = requests.post(
            f"{BASE_URL}/api/transfer/bitcoin-transfer",
            json=transfer_data,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        print(f"Response Status: {response.status_code}")

        try:
            result = response.json()
            print(f"Response: {json.dumps(result, indent=2)}")

            if result.get("success"):
                tx_hash = result.get("blockchainTxId", "")
                if tx_hash:
                    print(f"✅ Bitcoin transfer successful: {tx_hash}")
                    print(
                        f"🔗 Blockchain Explorer: https://blockstream.info/tx/{tx_hash}"
                    )
                    return True
                else:
                    print(
                        "⚠️ No blockchain transaction ID returned despite success status"
                    )
                    return False
            else:
                print(
                    f"❌ Bitcoin transfer failed: {result.get('error', 'Unknown error')}"
                )
                return False

        except Exception as json_error:
            print(f"❌ JSON decode error: {json_error}")
            print(f"Raw response: {response.text}")
            return False

    except Exception as e:
        print(f"❌ Request error: {e}")
        return False


def execute_3_btc_transfer():
    """Execute 3 BTC transfer to Bryan's wallet"""
    print("\n💰 Executing 3 BTC Transfer to Bryan's Wallet...")

    transfer_data = {
        "amount": 3.0,
        "toAddress": "bc1qr6rx22jkgq45gycjyhjmc3hek6e6g7mvt95pmh",
        "purpose": "Personal BTC transfer to Bryan's wallet",
        "signers": ["Bryan", "General Benjii"],
        "priority": "high",
    }

    try:
        response = requests.post(
            f"{BASE_URL}/api/transfer/bitcoin-transfer",
            json=transfer_data,
            headers={"Content-Type": "application/json"},
            timeout=60,
        )

        print(f"Response Status: {response.status_code}")

        try:
            result = response.json()
            print(f"Response: {json.dumps(result, indent=2)}")

            if result.get("success"):
                tx_hash = result.get("blockchainTxId", "")
                if tx_hash:
                    print(f"✅ 3 BTC Transfer SUCCESSFUL: {tx_hash}")
                    print(
                        f"🔗 Blockchain Explorer: https://blockstream.info/tx/{tx_hash}"
                    )
                    return True
                else:
                    print(
                        "⚠️ No blockchain transaction ID returned despite success status"
                    )
                    return False
            else:
                print(
                    f"❌ 3 BTC transfer FAILED: {result.get('error', 'Unknown error')}"
                )
                return False

        except Exception as json_error:
            print(f"❌ JSON decode error: {json_error}")
            print(f"Raw response: {response.text}")
            return False

    except Exception as e:
        print(f"❌ Request error: {e}")
        return False


def check_absa_sovereign_vault():
    """Check ABSA sovereign vault endpoint"""
    print("\n🏦 Checking ABSA Sovereign Vault Endpoint...")

    try:
        response = requests.get(
            f"{BASE_URL}/api/institutionalvault/absa/status",
            headers={"Content-Type": "application/json"},
            timeout=10,
        )

        print(f"Response Status: {response.status_code}")

        if response.status_code == 200:
            print("✅ ABSA sovereign vault endpoint is available")
            try:
                result = response.json()
                print(f"Response: {json.dumps(result, indent=2)}")
            except:
                print(f"Raw response: {response.text}")
            return True
        else:
            print("❌ ABSA sovereign vault endpoint is not available")
            return False

    except Exception as e:
        print(f"❌ Request error: {e}")
        return False


if __name__ == "__main__":
    print("🚀 Verifying Real Blockchain Transactions")
    print("========================================")

    run_all = len(sys.argv) <= 1 or sys.argv[1] == "all"
    run_tron = run_all or "tron" in sys.argv
    run_btc_test = run_all or "btc-test" in sys.argv
    run_btc_transfer = run_all or "btc-transfer" in sys.argv
    run_absa = run_all or "absa" in sys.argv

    results = {}

    if run_tron:
        results["tron"] = test_tron_real_transaction()

    if run_btc_test:
        results["btc_test"] = test_bitcoin_transfer()

    if run_absa:
        results["absa"] = check_absa_sovereign_vault()

    if run_btc_transfer and (not run_btc_test or results.get("btc_test", False)):
        confirmation = input(
            "\n⚠️ Are you sure you want to execute the 3 BTC transfer to Bryan's wallet? (yes/no): "
        )
        if confirmation.lower() == "yes":
            results["btc_transfer"] = execute_3_btc_transfer()
        else:
            print("3 BTC transfer skipped.")

    print("\n📊 Results Summary:")
    for test, result in results.items():
        print(f"{test}: {'✅ PASS' if result else '❌ FAIL'}")

    if all(results.values()):
        print(
            "\n🎉 All tests PASSED! Real blockchain transactions are working correctly."
        )
    else:
        print("\n⚠️ Some tests FAILED. Check the logs for details.")
