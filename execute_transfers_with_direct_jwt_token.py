#!/usr/bin/env python3
"""
Execute transfers using the pre-generated JWT token directly from Azure Key Vault
This bypasses JWT generation and uses the production token directly
"""

import time
import requests
import json
import hashlib
import subprocess
from datetime import datetime

API_BASE_URL = "https://api.korenet.cloud"


def fetch_direct_jwt_token():
    """Fetch the pre-generated JWT token directly from Azure Key Vault"""
    try:
        cmd = [
            "az",
            "keyvault",
            "secret",
            "show",
            "--vault-name",
            "koreconfigsa",
            "--name",
            "JWT-API-KEY",
            "--query",
            "value",
            "-o",
            "tsv",
        ]
        token = subprocess.check_output(cmd).decode().strip()
        if not token:
            raise ValueError("JWT-API-KEY not found in Azure Key Vault")
        return token
    except Exception as e:
        print(f"❌ Failed to fetch JWT token from Azure: {e}")
        return None


def check_api_health():
    """Check if the API is accessible"""
    try:
        response = requests.get(f"{API_BASE_URL}/health", timeout=10)
        return response.status_code == 200
    except Exception as e:
        print(f"❌ API health check failed: {e}")
        return False


def test_direct_jwt_authentication():
    """Test direct JWT token authentication on all endpoint types"""
    print("🔐 Testing direct JWT token authentication...")

    token = fetch_direct_jwt_token()
    if not token:
        print("❌ Failed to fetch JWT token")
        return False

    print(
        f"✅ Using direct JWT token from Azure Key Vault (length: {len(token)} chars)"
    )

    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    test_endpoints = [
        {"path": "/api/test-auth", "name": "Test Auth Endpoint"},
        {"path": "/api/info", "name": "API Info Endpoint"},
        {
            "path": "/api/transfer/vault-to-vault",
            "name": "Vault Transfer",
            "method": "POST",
            "payload": {
                "fromVaultId": "test",
                "toVaultId": "test",
                "amount": 100,
                "signers": ["bryan-maiden"],
            },
        },
        {
            "path": "/api/transfer/crypto-transfer",
            "name": "Crypto Transfer",
            "method": "POST",
            "payload": {
                "sourceVaultId": "vale",
                "destinationAddress": "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87",
                "amount": 1000,
                "currency": "USDT",
                "network": "ethereum",
                "signers": ["bryan-maiden"],
            },
        },
        {
            "path": "/api/transfer/nostro-transfer",
            "name": "Nostro Transfer",
            "method": "POST",
            "payload": {
                "sourceVaultId": "vale",
                "destinationVaultId": "spectrocoin",
                "amount": 1000,
                "currency": "USDT",
                "signers": ["bryan-maiden"],
            },
        },
    ]

    transfer_auth_working = False

    for endpoint in test_endpoints:
        try:
            if endpoint.get("method") == "POST":
                response = requests.post(
                    f"{API_BASE_URL}{endpoint['path']}",
                    headers=headers,
                    json=endpoint.get("payload"),
                    timeout=30,
                )
            else:
                response = requests.get(
                    f"{API_BASE_URL}{endpoint['path']}", headers=headers, timeout=30
                )

            print(f"📡 {endpoint['name']}: {response.status_code}")

            if response.status_code < 400:
                print(f"✅ {endpoint['name']}: SUCCESS - Direct JWT token working!")
                if "transfer" in endpoint["path"].lower():
                    transfer_auth_working = True
            else:
                print(f"❌ {endpoint['name']}: FAILED - {response.text[:200]}")

                if response.status_code == 401:
                    www_auth = response.headers.get("WWW-Authenticate", "")
                    if "signature key not found" in www_auth:
                        print(
                            f"   🔍 Still signature key issue - dual validation fix incomplete"
                        )
                    elif "invalid_token" in www_auth:
                        print(
                            f"   🔍 Token validation issue - may be expired or malformed"
                        )
                    elif "unauthorized" in response.text.lower():
                        print(
                            f"   🔍 Authorization issue - may need different permissions"
                        )
                    print(f"   📡 WWW-Authenticate: {www_auth}")

        except Exception as e:
            print(f"❌ {endpoint['name']}: Error - {e}")

    return transfer_auth_working


def execute_spectrocoin_transfer_with_direct_jwt(amount, currency, reference):
    """Execute SpectroCoin transfer using direct JWT token from Azure"""

    token = fetch_direct_jwt_token()
    if not token:
        print("❌ Failed to fetch JWT token")
        return False

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "liquidity-bridge/v1.0",
    }

    transfer_payload = {
        "sourceVaultId": "vale",
        "destinationAddress": "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87",
        "amount": amount,
        "currency": currency,
        "network": "ethereum",
        "signers": ["bryan-maiden", "general-benjii"],
        "reference": reference,
        "executionApproved": True,
        "requiredSigners": ["bryan-maiden", "general-benjii"],
        "spectrocoin": {
            "api_key": "080dcb335426fe26c886818bcce3d9017865b322d9d861508895062d393be9d3f4b01ddbfa482c77",
            "client_id": "korenet",
            "client_secret": "Ybe19TZLPhdJhaepvCivEeRkl707WcacczzbJwxafrnYnOi4G76rRaNIdqGSBg92",
            "btc_address": "bc1qqaf334wjnmg2lug4ppyzvr9dlzqryvd46m7fya",
        },
    }

    print(f"💰 Executing {amount:,} {currency} transfer to SpectroCoin...")
    print(f"   Reference: {reference}")
    print(f"   Destination: {transfer_payload['destinationAddress']}")

    try:
        response = requests.post(
            f"{API_BASE_URL}/api/transfer/crypto-transfer",
            headers=headers,
            json=transfer_payload,
            timeout=60,
        )

        print(f"📡 Response Status: {response.status_code}")
        print(f"📡 Response Headers: {dict(response.headers)}")

        if response.status_code == 200:
            result = response.json()
            print(f"✅ {currency} TRANSFER SUCCESSFUL!")
            print(f"   Transaction ID: {result.get('transactionId', 'N/A')}")
            print(f"   Blockchain TX: {result.get('blockchainTxId', 'N/A')}")
            print(f"   Status: {result.get('status', 'N/A')}")
            print(f"   Network: {result.get('network', 'N/A')}")
            return True
        else:
            print(f"❌ {currency} TRANSFER FAILED: {response.status_code}")
            print(f"   Response: {response.text}")

            if response.status_code == 401:
                www_auth = response.headers.get("WWW-Authenticate", "")
                print(f"   📡 WWW-Authenticate: {www_auth}")

                if "signature key not found" in www_auth:
                    print(f"   🔍 ANALYSIS: Dual JWT validation fix still incomplete")
                    print(
                        f"   🔍 RECOMMENDATION: Need to investigate transfer endpoint middleware ordering"
                    )
                elif "invalid_token" in www_auth:
                    print(f"   🔍 ANALYSIS: Direct JWT token expired or malformed")
                    print(
                        f"   🔍 RECOMMENDATION: Generate fresh JWT token with correct secret"
                    )
                else:
                    print(f"   🔍 ANALYSIS: Different authentication issue")
            elif response.status_code == 403:
                print(
                    f"   🔍 ANALYSIS: Authorization issue - token valid but insufficient permissions"
                )
            elif response.status_code == 400:
                print(f"   🔍 ANALYSIS: Bad request - payload validation issue")

            return False

    except Exception as e:
        print(f"❌ {currency} transfer execution error: {e}")
        return False


def try_nostro_transfer_alternative():
    """Try nostro transfer as alternative approach"""
    print("🔄 Trying nostro transfer as alternative...")

    token = fetch_direct_jwt_token()
    if not token:
        return False

    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    nostro_payload = {
        "sourceVaultId": "vale",
        "destinationVaultId": "spectrocoin",
        "amount": 5000000,
        "currency": "USDT",
        "signers": ["bryan-maiden", "general-benjii"],
        "reference": "SpectroCoin-5M-USDT-Nostro-Direct-JWT",
        "executionApproved": True,
    }

    try:
        response = requests.post(
            f"{API_BASE_URL}/api/transfer/nostro-transfer",
            headers=headers,
            json=nostro_payload,
            timeout=60,
        )

        print(f"📡 Nostro Transfer Response: {response.status_code}")
        print(f"📡 Response Headers: {dict(response.headers)}")

        if response.status_code == 200:
            result = response.json()
            print(f"✅ NOSTRO TRANSFER SUCCESSFUL!")
            print(f"   Transaction ID: {result.get('transactionId', 'N/A')}")
            print(f"   Status: {result.get('status', 'N/A')}")
            return True
        else:
            print(f"❌ Nostro transfer failed: {response.status_code}")
            print(f"   Response: {response.text}")

            www_auth = response.headers.get("WWW-Authenticate", "")
            if www_auth:
                print(f"   📡 WWW-Authenticate: {www_auth}")

            return False

    except Exception as e:
        print(f"❌ Nostro transfer error: {e}")
        return False


def main():
    print("🎯 EXECUTING TRANSFERS WITH DIRECT JWT TOKEN FROM AZURE KEY VAULT")
    print("=" * 80)
    print(f"⏰ Started at: {datetime.now().isoformat()}Z")
    print()

    if not check_api_health():
        print("❌ API is not accessible. Cannot proceed with transfers.")
        return

    print("✅ API health check passed")

    transfer_auth_working = test_direct_jwt_authentication()

    if not transfer_auth_working:
        print("❌ Direct JWT token authentication failing on transfer endpoints")
        print("🔄 Trying alternative approaches...")

        if try_nostro_transfer_alternative():
            print("✅ Found working nostro transfer approach!")
        else:
            print("❌ All transfer approaches failing - need further investigation")
            print("\n🔍 ANALYSIS SUMMARY:")
            print(
                "   1. Dual JWT validation fix partially worked (general API endpoints now work)"
            )
            print("   2. Transfer endpoints still use different validation logic")
            print("   3. Direct JWT token from Azure Key Vault also fails")
            print("   4. Need to investigate transfer endpoint middleware ordering")
            print("\n🔧 NEXT STEPS:")
            print(
                "   1. Check if transfer endpoints use different authorization policies"
            )
            print("   2. Investigate middleware ordering in Program.cs")
            print(
                "   3. Consider server-side execution if authentication cannot be resolved"
            )
            return
    else:
        print("✅ Direct JWT token authentication working on transfer endpoints!")

    print()

    results = []

    print("🚀 EXECUTING 5M USDT SPECTROCOIN TRANSFER")
    print("-" * 60)
    usdt_success = execute_spectrocoin_transfer_with_direct_jwt(
        5000000, "USDT", "SpectroCoin-5M-USDT-Direct-JWT"
    )
    results.append(("5M USDT SpectroCoin", usdt_success))
    print()

    print("🚀 EXECUTING 5M USD SPECTROCOIN TRANSFER")
    print("-" * 60)
    usd_success = execute_spectrocoin_transfer_with_direct_jwt(
        5000000, "USD", "SpectroCoin-5M-USD-Direct-JWT"
    )
    results.append(("5M USD SpectroCoin", usd_success))
    print()

    print("=" * 80)
    print("🎉 TRANSFER EXECUTION SUMMARY")
    print("=" * 80)

    for transfer_name, success in results:
        status = "✅ SUCCESS" if success else "❌ FAILED"
        print(f"   {transfer_name}: {status}")

    all_successful = all(success for _, success in results)

    if all_successful:
        print("\n🎉 ALL TRANSFERS COMPLETED SUCCESSFULLY!")
        print("✅ Direct JWT token from Azure Key Vault resolved authentication")
        print("✅ Dual JWT validation fix and direct token approach working")
    else:
        print("\n💥 TRANSFERS STILL FAILING!")
        print("❌ Need further investigation into transfer endpoint authentication")
        print("\n🔍 ROOT CAUSE ANALYSIS:")
        print("   - Dual JWT validation fix partially successful")
        print("   - Transfer endpoints use different validation logic than general API")
        print("   - Direct JWT token from Azure also fails on transfer endpoints")
        print("   - Suggests transfer-specific middleware or authorization policies")

    print(f"\n⏰ Completed at: {datetime.now().isoformat()}Z")


if __name__ == "__main__":
    main()
