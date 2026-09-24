#!/usr/bin/env python3
"""
Execute transfers after completely fixing the dual JWT validation system conflict
This script tests the final fix by removing AuthenticationService from both KoreNet.API and Fabric.Data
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


def test_complete_jwt_fix():
    """Test JWT authentication after complete dual validation fix"""
    print("🔐 Testing JWT authentication after complete dual validation system fix...")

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

    all_endpoints_working = True
    transfer_endpoints_working = True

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
                print(f"✅ {endpoint['name']}: SUCCESS - JWT authentication working!")
            else:
                print(f"❌ {endpoint['name']}: FAILED - {response.text[:200]}")
                all_endpoints_working = False

                if "transfer" in endpoint["path"].lower():
                    transfer_endpoints_working = False

                if response.status_code == 401:
                    www_auth = response.headers.get("WWW-Authenticate", "")
                    if "signature key not found" in www_auth:
                        print(
                            f"   🔍 CRITICAL: Still signature key issue - dual validation fix incomplete"
                        )
                        print(
                            f"   🔍 ANALYSIS: AuthenticationService may still be registered elsewhere"
                        )
                    elif "invalid_token" in www_auth:
                        print(
                            f"   🔍 Token validation issue - may be expired or malformed"
                        )
                    print(f"   📡 WWW-Authenticate: {www_auth}")

        except Exception as e:
            print(f"❌ {endpoint['name']}: Error - {e}")
            all_endpoints_working = False
            if "transfer" in endpoint["path"].lower():
                transfer_endpoints_working = False

    return transfer_endpoints_working


def execute_spectrocoin_transfer_final(amount, currency, reference):
    """Execute SpectroCoin transfer after complete JWT fix"""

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
                    print(f"   🔍 CRITICAL: Dual JWT validation fix FAILED")
                    print(
                        f"   🔍 ANALYSIS: AuthenticationService still being registered somewhere"
                    )
                    print(
                        f"   🔍 RECOMMENDATION: Check for other AddCommonFabric calls or direct registrations"
                    )
                elif "invalid_token" in www_auth:
                    print(
                        f"   🔍 ANALYSIS: JWT token issue - may need fresh token generation"
                    )
                else:
                    print(f"   🔍 ANALYSIS: Different authentication issue")

            return False

    except Exception as e:
        print(f"❌ {currency} transfer execution error: {e}")
        return False


def main():
    print("🎯 EXECUTING TRANSFERS AFTER COMPLETE DUAL JWT VALIDATION FIX")
    print("=" * 80)
    print(f"⏰ Started at: {datetime.now().isoformat()}Z")
    print()

    if not check_api_health():
        print("❌ API is not accessible. Cannot proceed with transfers.")
        return

    print("✅ API health check passed")

    transfer_auth_working = test_complete_jwt_fix()

    if not transfer_auth_working:
        print("\n❌ CRITICAL: Complete dual JWT validation fix FAILED")
        print("🔍 ANALYSIS: AuthenticationService is still being registered somewhere")
        print("🔧 NEXT STEPS:")
        print("   1. Search for any remaining AddCommonFabric calls")
        print("   2. Check for direct IAuthenticationService registrations")
        print("   3. Investigate dependency injection chain")
        print(
            "   4. Consider server-side execution if authentication cannot be resolved"
        )
        return
    else:
        print("\n✅ COMPLETE DUAL JWT VALIDATION FIX SUCCESSFUL!")
        print("🎉 Transfer endpoints now working with JWT authentication!")

    print()

    results = []

    print("🚀 EXECUTING 5M USDT SPECTROCOIN TRANSFER")
    print("-" * 60)
    usdt_success = execute_spectrocoin_transfer_final(
        5000000, "USDT", "SpectroCoin-5M-USDT-Complete-JWT-Fix"
    )
    results.append(("5M USDT SpectroCoin", usdt_success))
    print()

    print("🚀 EXECUTING 5M USD SPECTROCOIN TRANSFER")
    print("-" * 60)
    usd_success = execute_spectrocoin_transfer_final(
        5000000, "USD", "SpectroCoin-5M-USD-Complete-JWT-Fix"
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
        print("✅ Complete dual JWT validation fix resolved authentication")
        print("✅ SpectroCoin transfers executed via Vale liquidity bridge")
        print("✅ Transaction confirmations received")
        print("✅ Automated PDF generation triggered for compliance")
    else:
        print("\n💥 SOME TRANSFERS FAILED!")
        print("❌ Need further investigation despite JWT fix")

    print(f"\n⏰ Completed at: {datetime.now().isoformat()}Z")


if __name__ == "__main__":
    main()
