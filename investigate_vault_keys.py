#!/usr/bin/env python3
"""
Investigate vault keys and available endpoints to understand the missing key error
"""

import requests
import json


def check_available_endpoints():
    """Check what endpoints are available and their requirements"""
    print("🔍 Investigating available endpoints and vault configuration")
    print("=" * 60)

    try:
        swagger_response = requests.get(
            "https://api.korenet.cloud/swagger/v1/swagger.json", timeout=10
        )
        if swagger_response.status_code == 200:
            swagger_data = swagger_response.json()

            paths = swagger_data.get("paths", {})
            transfer_endpoints = [
                path for path in paths.keys() if "transfer" in path.lower()
            ]

            print("📋 Available transfer endpoints:")
            for endpoint in transfer_endpoints:
                print(f"  - {endpoint}")

                endpoint_data = paths[endpoint]
                for method, details in endpoint_data.items():
                    if "parameters" in details:
                        print(
                            f"    {method.upper()} parameters: {[p.get('name') for p in details['parameters']]}"
                        )
                    if "requestBody" in details:
                        print(f"    {method.upper()} requires request body")

        else:
            print(
                f"❌ Could not fetch swagger documentation: {swagger_response.status_code}"
            )

    except Exception as e:
        print(f"❌ Error fetching swagger: {e}")


def check_vault_endpoints():
    """Check vault-related endpoints to understand available vaults"""
    print("\n🏦 Checking vault endpoints...")

    vault_endpoints = [
        "/api/Vault",
        "/api/vault/list",
        "/api/vault/all",
        "/api/Transfer/vaults",
    ]

    for endpoint in vault_endpoints:
        try:
            response = requests.get(f"https://api.korenet.cloud{endpoint}", timeout=10)
            print(f"  {endpoint}: {response.status_code}")
            if response.status_code == 200 and response.text:
                try:
                    data = response.json()
                    if isinstance(data, list) and len(data) > 0:
                        print(f"    Found {len(data)} items")
                        if isinstance(data[0], dict):
                            print(f"    Sample keys: {list(data[0].keys())[:5]}")
                    elif isinstance(data, dict):
                        print(f"    Response keys: {list(data.keys())[:5]}")
                except:
                    print(f"    Response length: {len(response.text)} chars")
        except Exception as e:
            print(f"  {endpoint}: Error - {e}")


def test_different_vault_ids():
    """Test different vault ID formats to find the correct one"""
    print("\n🔑 Testing different vault ID formats...")

    vault_ids = [
        "LIQUIDITY-BRIDGE",
        "liquidity-bridge",
        "LIQUIDITY_BRIDGE",
        "LiquidityBridge",
        "BRIDGE",
        "MAIN",
        "DEFAULT",
        "PRODUCTION",
        "BTC-VAULT",
        "USDT-VAULT",
    ]

    headers = {"Content-Type": "application/json", "Accept": "application/json"}

    for vault_id in vault_ids:
        payload = {
            "fromVaultId": vault_id,
            "toAddress": "bc1qch4fs6mf7gex3cu7p4yd57mgc923e86t9d20f7",
            "amount": 0.001,
            "currency": "BTC",
            "signers": ["bryan-maiden", "general-benjii"],
            "purpose": "Test vault ID",
        }

        try:
            response = requests.post(
                "https://api.korenet.cloud/api/Transfer/crypto-transfer-legacy",
                json=payload,
                headers=headers,
                timeout=10,
            )
            print(f"  {vault_id}: {response.status_code}")
            if response.status_code != 400 or "dictionary" not in response.text:
                print(f"    Response: {response.text[:200]}")
        except Exception as e:
            print(f"  {vault_id}: Error - {e}")


def check_api_info():
    """Get API information and configuration"""
    print("\n📊 Checking API information...")

    info_endpoints = ["/api/info", "/health", "/api/test-auth"]

    for endpoint in info_endpoints:
        try:
            response = requests.get(f"https://api.korenet.cloud{endpoint}", timeout=10)
            print(f"  {endpoint}: {response.status_code}")
            if response.status_code == 200:
                try:
                    data = response.json()
                    print(f"    {json.dumps(data, indent=2)}")
                except:
                    print(f"    {response.text}")
        except Exception as e:
            print(f"  {endpoint}: Error - {e}")


if __name__ == "__main__":
    check_api_info()
    check_available_endpoints()
    check_vault_endpoints()
    test_different_vault_ids()
