#!/usr/bin/env python3
"""
Test New Production Token for KoreNet API
Verify authentication and retry cryptocurrency transfers
"""

import requests
import json
import os
from datetime import datetime, timezone

KORENET_PROD_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3NTY4MDU5NTcsImlhdCI6MTc1NjcxOTU1Nywic3ViIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsIm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwidXNlcm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwicm9sZSI6InN1cGVyYWRtaW4iLCJyb2xlcyI6ImtvcmV2YXVsdC53cml0ZSx0cmFuc2ZlcnMucmVhZCx0cmFuc2ZlcnMud3JpdGUiLCJwZXJtaXNzaW9ucyI6InZhdWx0OmNyZWF0ZSx2YXVsdDpyZWFkLHZhdWx0OnVwZGF0ZSx2YXVsdDpkZWxldGUsdHJhbnNmZXI6ZXhlY3V0ZSx0cmFuc2ZlcjpyZWFkLHRyYW5zZmVyOmFwcHJvdmUsYmxvY2tjaGFpbjphY2Nlc3MsYmxvY2tjaGFpbjptYWlubmV0LGJsb2NrY2hhaW46cHJvZHVjdGlvbixhZG1pbjphY2Nlc3MsdmF1bHRfYWRtaW46YWNjZXNzIiwidmF1bHRfYWNjZXNzIjpbIioiXSwiYmxvY2tjaGFpbl9tb2RlIjoiUFJPRFVDVElPTiIsImh0dHA6Ly9zY2hlbWFzLnhtbHNvYXAub3JnL3dzLzIwMDUvMDUvaWRlbnRpdHkvY2xhaW1zL25hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiaHR0cDovL3NjaGVtYXMueG1sc29hcC5vcmcvd3MvMjAwNS8wNS9pZGVudGl0eS9jbGFpbXMvbmFtZWlkZW50aWZpZXIiOiJicnlhbkBrb3JlbmV0LmNsb3VkIn0.dJDC1F2k2mpNQdEqpTADoe5YjOeQs7LbanSE9kRF8F0"


def test_api_authentication():
    """Test KoreNet API authentication with new token"""
    print("🔐 TESTING NEW PRODUCTION TOKEN AUTHENTICATION")
    print("=" * 70)

    headers = {
        "Authorization": f"Bearer {KORENET_PROD_TOKEN}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    endpoints = [
        "/api/vault/list",
        "/api/transfer/status",
        "/api/Transfer/bitcoin-transfer",
        "/api/Transfer/crypto-transfer",
        "/api/transfer/vault-to-vault",
    ]

    base_url = "https://api.korenet.cloud"

    for endpoint in endpoints:
        try:
            print(f"\n🔄 Testing {endpoint}")

            if endpoint == "/api/transfer/vault-to-vault":
                test_payload = {
                    "fromVaultId": "test",
                    "toVaultId": "test",
                    "amount": 100,
                    "signers": ["bryan-maiden"],
                }
                response = requests.post(
                    f"{base_url}{endpoint}",
                    json=test_payload,
                    headers=headers,
                    timeout=30,
                )
            else:
                response = requests.get(
                    f"{base_url}{endpoint}", headers=headers, timeout=30
                )

            print(f"   Status: {response.status_code}")

            if response.status_code == 200:
                print(f"   ✅ Authentication successful")
                try:
                    data = response.json()
                    print(f"   Response: {json.dumps(data, indent=2)[:200]}...")
                except:
                    print(f"   Response: {response.text[:200]}...")
            elif response.status_code == 401:
                print(f"   ❌ Authentication failed")
            elif response.status_code == 404:
                print(f"   ⚠️ Endpoint not found")
            else:
                print(f"   ⚠️ Status {response.status_code}: {response.text[:100]}...")

        except Exception as e:
            print(f"   ❌ Error: {e}")

    return True


def retry_cryptocurrency_transfers():
    """Retry the 30 BTC and 1B USDT transfers with new token"""
    print(f"\n🎯 RETRYING CRYPTOCURRENCY TRANSFERS WITH NEW TOKEN")
    print("=" * 70)

    headers = {
        "Authorization": f"Bearer {KORENET_PROD_TOKEN}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    btc_payload = {
        "fromVaultId": "LIQUIDITY-BRIDGE",
        "toAddress": "bc1qch4fs6mf7gex3cu7p4yd57mgc923e86t9d20f7",
        "amount": 30.0,
        "currency": "BTC",
        "signers": ["Bryan", "General Benjii"],
        "purpose": "Production Bitcoin Transfer with New Token",
        "priority": "High",
    }

    usdt_payload = {
        "fromVaultId": "LIQUIDITY-BRIDGE",
        "toAddress": "0xEaf8A7F6B854Afd5399a2c7dfe1458EAa3EEed3c",
        "amount": 1000000000.0,
        "currency": "USDT",
        "signers": ["Bryan", "General Benjii"],
        "purpose": "Production USDT Transfer with New Token",
        "priority": "High",
    }

    base_url = "https://api.korenet.cloud"

    print(f"\n₿ ATTEMPTING 30 BTC TRANSFER")
    print(f"   From: LIQUIDITY-BRIDGE")
    print(f"   To: bc1qch4fs6mf7gex3cu7p4yd57mgc923e86t9d20f7")
    print(f"   Amount: 30 BTC")
    print(f"   Signers: Bryan + General Benjii")

    btc_success = False
    btc_txid = None

    for endpoint in ["/api/Transfer/bitcoin-transfer", "/api/Transfer/crypto-transfer"]:
        try:
            print(f"\n🔄 Trying {endpoint}")
            response = requests.post(
                f"{base_url}{endpoint}", json=btc_payload, headers=headers, timeout=120
            )

            print(f"   Status: {response.status_code}")
            print(f"   Response: {response.text[:300]}...")

            if response.status_code in [200, 201]:
                try:
                    result = response.json()
                    if result.get("success") and (
                        "transactionHash" in result or "transferId" in result
                    ):
                        btc_txid = result.get("transactionHash") or result.get(
                            "transferId"
                        )
                        print(f"   ✅ Bitcoin transfer successful!")
                        print(f"   Transaction Hash: {btc_txid}")
                        btc_success = True
                        break
                except json.JSONDecodeError:
                    if "success" in response.text.lower():
                        print(f"   ✅ Bitcoin transfer appears successful")
                        btc_success = True
                        break

        except Exception as e:
            print(f"   ❌ Error: {e}")

    print(f"\n💰 ATTEMPTING 1B USDT TRANSFER")
    print(f"   From: LIQUIDITY-BRIDGE")
    print(f"   To: 0xEaf8A7F6B854Afd5399a2c7dfe1458EAa3EEed3c")
    print(f"   Amount: 1,000,000,000 USDT")
    print(f"   Signers: Bryan + General Benjii")

    usdt_success = False
    usdt_txid = None

    for endpoint in ["/api/Transfer/crypto-transfer", "/api/transfer/usdt-transfer"]:
        try:
            print(f"\n🔄 Trying {endpoint}")
            response = requests.post(
                f"{base_url}{endpoint}", json=usdt_payload, headers=headers, timeout=120
            )

            print(f"   Status: {response.status_code}")
            print(f"   Response: {response.text[:300]}...")

            if response.status_code in [200, 201]:
                try:
                    result = response.json()
                    if result.get("success") and (
                        "transactionHash" in result or "transferId" in result
                    ):
                        usdt_txid = result.get("transactionHash") or result.get(
                            "transferId"
                        )
                        print(f"   ✅ USDT transfer successful!")
                        print(f"   Transaction Hash: {usdt_txid}")
                        usdt_success = True
                        break
                except json.JSONDecodeError:
                    if "success" in response.text.lower():
                        print(f"   ✅ USDT transfer appears successful")
                        usdt_success = True
                        break

        except Exception as e:
            print(f"   ❌ Error: {e}")

    return btc_success, btc_txid, usdt_success, usdt_txid


if __name__ == "__main__":
    print("🎯 TESTING NEW KORENET PRODUCTION TOKEN")
    print("=" * 80)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print("Token includes enhanced permissions:")
    print("  • korevault.write")
    print("  • transfers.read")
    print("  • transfers.write")
    print("  • blockchain:production mode")
    print("=" * 80)

    test_api_authentication()

    btc_success, btc_txid, usdt_success, usdt_txid = retry_cryptocurrency_transfers()

    print(f"\n📋 FINAL STATUS WITH NEW TOKEN")
    print("=" * 50)

    if btc_success and usdt_success:
        print("🎉 BOTH TRANSFERS SUCCESSFUL WITH NEW TOKEN!")
        print(f"   ₿ Bitcoin TX: {btc_txid}")
        print(f"   💰 USDT TX: {usdt_txid}")
        print("✅ Authentication issues resolved")
        print("✅ Production transfers executed")
    elif btc_success or usdt_success:
        print("⚠️ PARTIAL SUCCESS WITH NEW TOKEN")
        if btc_success:
            print(f"   ✅ Bitcoin transfer successful: {btc_txid}")
        if usdt_success:
            print(f"   ✅ USDT transfer successful: {usdt_txid}")
    else:
        print("❌ TRANSFERS STILL FAILING")
        print("New token authentication may be working but transfers blocked")

    print(f"\n🕐 Test completed: {datetime.now(timezone.utc).isoformat()}Z")
