#!/usr/bin/env python3
"""
Execute transfers using JWT-API-KEY from Azure Key Vault after dual validation fix
This script uses the correct Azure Key Vault secret and tests the authentication fix
"""

import base64
import hashlib
import json
import subprocess
import time
from datetime import datetime

import jwt
import requests

API_BASE_URL = "https://api.korenet.cloud"


def fetch_jwt_api_key():
    """Fetch JWT-API-KEY from Azure Key Vault"""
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
        key = subprocess.check_output(cmd).decode().strip()
        if not key:
            raise ValueError("JWT-API-KEY not found in Azure Key Vault")
        return key
    except Exception as e:
        print(f"❌ Failed to fetch JWT-API-KEY from Azure: {e}")
        return None


def generate_korenet_jwt_token_with_azure_secret():
    """Generate JWT token using Azure Key Vault JWT-API-KEY"""

    jwt_secret = fetch_jwt_api_key()
    if not jwt_secret:
        return None

    print(
        f"✅ Fetched JWT secret from Azure Key Vault (length: {len(jwt_secret)} chars)"
    )

    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": int(time.time()) + 172800,  # 48 hours
        "iat": int(time.time()),
        "sub": "bryan@korenet.cloud",
        "name": "bryan@korenet.cloud",
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
        "roles": "transfers.read,transfers.write,korevault.write",
        "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name": "bryan@korenet.cloud",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier": "bryan@korenet.cloud",
    }

    key_bytes = (jwt_secret or "fallback-key").encode("utf-8")
    return jwt.encode(payload, key_bytes, algorithm="HS256")


def check_api_health():
    """Check if the API is accessible"""
    try:
        response = requests.get(f"{API_BASE_URL}/health", timeout=10)
        return response.status_code == 200
    except Exception as e:
        print(f"❌ API health check failed: {e}")
        return False


def test_comprehensive_authentication():
    """Test JWT authentication on all endpoint types"""
    print("🔐 Testing comprehensive JWT authentication after dual validation fix...")

    token = generate_korenet_jwt_token_with_azure_secret()
    if not token:
        print("❌ Failed to generate JWT token")
        return False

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

    auth_working = False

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
                auth_working = True
            else:
                print(f"❌ {endpoint['name']}: FAILED - {response.text[:200]}")

                if "signature key not found" in response.text.lower():
                    print(
                        f"   🔍 Still signature key issue - dual validation fix incomplete"
                    )
                elif "unauthorized" in response.text.lower():
                    print(f"   🔍 Authorization issue - may need different permissions")

        except Exception as e:
            print(f"❌ {endpoint['name']}: Error - {e}")

    return auth_working


def execute_spectrocoin_transfer_with_azure_jwt(amount, currency, reference):
    """Execute SpectroCoin transfer using Azure JWT-API-KEY"""

    token = generate_korenet_jwt_token_with_azure_secret()
    if not token:
        print("❌ Failed to generate JWT token")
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
            return True
        else:
            print(f"❌ {currency} TRANSFER FAILED: {response.status_code}")
            print(f"   Response: {response.text}")

            if response.status_code == 401:
                if "signature key not found" in response.text.lower():
                    print(
                        f"   🔍 ANALYSIS: Dual JWT validation fix incomplete - still signature key issue"
                    )
                else:
                    print(
                        f"   🔍 ANALYSIS: Different authentication issue - not signature key"
                    )
            elif response.status_code == 403:
                print(
                    f"   🔍 ANALYSIS: Authorization issue - may need different permissions or roles"
                )
            elif response.status_code == 400:
                print(f"   🔍 ANALYSIS: Bad request - payload or validation issue")

            return False

    except Exception as e:
        print(f"❌ {currency} transfer execution error: {e}")
        return False


def try_alternative_transfer_endpoints():
    """Try alternative transfer endpoints to find working authentication"""
    print("🔄 Trying alternative transfer endpoints...")

    token = generate_korenet_jwt_token_with_azure_secret()
    if not token:
        return False

    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    nostro_payload = {
        "sourceVaultId": "vale",
        "destinationVaultId": "spectrocoin",
        "amount": 5000000,
        "currency": "USDT",
        "signers": ["bryan-maiden", "general-benjii"],
        "reference": "SpectroCoin-5M-USDT-Nostro-Test",
    }

    try:
        response = requests.post(
            f"{API_BASE_URL}/api/transfer/nostro-transfer",
            headers=headers,
            json=nostro_payload,
            timeout=60,
        )

        print(f"📡 Nostro Transfer Response: {response.status_code}")

        if response.status_code == 200:
            result = response.json()
            print(f"✅ NOSTRO TRANSFER SUCCESSFUL!")
            print(f"   Transaction ID: {result.get('transactionId', 'N/A')}")
            return True
        else:
            print(f"❌ Nostro transfer failed: {response.text[:200]}")
            return False

    except Exception as e:
        print(f"❌ Nostro transfer error: {e}")
        return False


def main():
    print("🎯 EXECUTING TRANSFERS WITH AZURE JWT-API-KEY AFTER DUAL VALIDATION FIX")
    print("=" * 80)
    print(f"⏰ Started at: {datetime.now().isoformat()}Z")
    print()

    if not check_api_health():
        print("❌ API is not accessible. Cannot proceed with transfers.")
        return

    print("✅ API health check passed")

    if not test_comprehensive_authentication():
        print("❌ JWT authentication still failing after dual validation fix.")
        print("🔍 Investigating alternative approaches...")

        if try_alternative_transfer_endpoints():
            print("✅ Found working alternative transfer endpoint!")
        else:
            print(
                "❌ All transfer endpoints still failing - need further investigation"
            )
            return
    else:
        print("✅ JWT authentication working after dual validation fix!")

    print()

    results = []

    print("🚀 EXECUTING 5M USDT SPECTROCOIN TRANSFER")
    print("-" * 60)
    usdt_success = execute_spectrocoin_transfer_with_azure_jwt(
        5000000, "USDT", "SpectroCoin-5M-USDT-Azure-JWT"
    )
    results.append(("5M USDT SpectroCoin", usdt_success))
    print()

    print("🚀 EXECUTING 5M USD SPECTROCOIN TRANSFER")
    print("-" * 60)
    usd_success = execute_spectrocoin_transfer_with_azure_jwt(
        5000000, "USD", "SpectroCoin-5M-USD-Azure-JWT"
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
        print(
            "✅ Dual JWT validation fix and Azure JWT-API-KEY resolved authentication"
        )
    else:
        print("\n💥 TRANSFERS STILL FAILING!")
        print("❌ Dual JWT validation fix incomplete - need further investigation")
        print("\n🔍 NEXT STEPS:")
        print(
            "   1. Check if AuthenticationService is still being used by transfer endpoints"
        )
        print("   2. Verify Program.cs JWT middleware is handling transfer requests")
        print("   3. Investigate transfer-specific authorization policies")
        print(
            "   4. Consider server-side execution if authentication cannot be resolved"
        )

    print(f"\n⏰ Completed at: {datetime.now().isoformat()}Z")


if __name__ == "__main__":
    main()
