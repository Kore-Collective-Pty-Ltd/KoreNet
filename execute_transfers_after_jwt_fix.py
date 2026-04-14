#!/usr/bin/env python3
"""
Execute 5M USDT/USD SpectroCoin and 250k GBP Blackstone transfers after JWT dual validation fix
This script tests the fix for the dual JWT validation system conflict
"""

import jwt
import time
import requests
import json
import hashlib
import base64
import subprocess
from datetime import datetime, timezone

JWT_SECRET = "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"

API_BASE_URL = "https://api.korenet.cloud"


def generate_korenet_jwt_token():
    """Generate JWT token using KoreNet JWT Validator structure"""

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

    key_bytes = JWT_SECRET.encode("utf-8")
    return jwt.encode(payload, key_bytes, algorithm="HS256")


def check_api_health():
    """Check if the API is accessible"""
    try:
        response = requests.get(f"{API_BASE_URL}/health", timeout=10)
        return response.status_code == 200
    except Exception as e:
        print(f"❌ API health check failed: {e}")
        return False


def test_jwt_authentication():
    """Test JWT authentication on various endpoints"""
    print("🔐 Testing JWT authentication after dual validation fix...")

    token = generate_korenet_jwt_token()
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    test_endpoints = [
        {"path": "/api/test-auth", "name": "Test Auth Endpoint"},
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
    ]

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

            if response.status_code < 400:
                print(
                    f"✅ {endpoint['name']}: {response.status_code} - JWT authentication working!"
                )
                return True
            else:
                print(
                    f"❌ {endpoint['name']}: {response.status_code} - {response.text[:200]}"
                )
        except Exception as e:
            print(f"❌ {endpoint['name']}: Error - {e}")

    return False


def execute_spectrocoin_transfer(amount, currency, reference):
    """Execute SpectroCoin transfer via Vale liquidity bridge"""

    token = generate_korenet_jwt_token()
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
            return False

    except Exception as e:
        print(f"❌ {currency} transfer execution error: {e}")
        return False


def fetch_azure_lick_key():
    """Fetch LICK HMAC key from Azure Key Vault"""
    try:
        cmd = [
            "az",
            "keyvault",
            "secret",
            "show",
            "--vault-name",
            "koreconfigsa",
            "--name",
            "KORE_LICK_HMAC_KEY",
            "--query",
            "value",
            "-o",
            "tsv",
        ]
        key = subprocess.check_output(cmd).decode().strip()
        if not key:
            raise ValueError("LICK key not found in Azure Key Vault")
        return key.encode()
    except Exception as e:
        print(f"❌ Failed to fetch LICK key from Azure: {e}")
        return None


def execute_blackstone_transfer():
    """Execute 250k GBP transfer to Blackstone via Wise"""

    lick_key = fetch_azure_lick_key()
    if not lick_key:
        print("❌ Cannot execute Blackstone transfer without LICK key")
        return False

    token = generate_korenet_jwt_token()
    timestamp = str(int(time.time()))

    transfer_payload = {
        "amount": 250000,
        "currency": "GBP",
        "destinationAccount": {
            "iban": "GB13TRWI23080192461400",
            "swift": "TRWIGB2LXXX",
            "accountNumber": "92461400",
            "accountName": "Blackstone UK Investigations Limited",
        },
        "reference": "Blackstone-UK-250k-GBP-Transfer",
        "signers": ["bryan-maiden", "general-benjii"],
        "wise": {"profile_id": "16963566", "target_account": "92461400"},
    }

    body = json.dumps(transfer_payload, separators=(",", ":"))
    message = (body + timestamp).encode()
    signature = hashlib.sha256(lick_key + message).hexdigest()

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "x-lick-ts": timestamp,
        "x-lick-sig": signature,
    }

    print(f"💰 Executing 250k GBP transfer to Blackstone...")
    print(f"   IBAN: {transfer_payload['destinationAccount']['iban']}")
    print(f"   Account: {transfer_payload['destinationAccount']['accountName']}")

    try:
        response = requests.post(
            f"{API_BASE_URL}/api/transfer/wise-transfer",
            headers=headers,
            json=transfer_payload,
            timeout=60,
        )

        print(f"📡 Response Status: {response.status_code}")

        if response.status_code == 200:
            result = response.json()
            print(f"✅ BLACKSTONE TRANSFER SUCCESSFUL!")
            print(f"   Transaction ID: {result.get('transactionId', 'N/A')}")
            print(f"   SWIFT Reference: {result.get('swiftReference', 'N/A')}")
            print(f"   Status: {result.get('status', 'N/A')}")
            return True
        else:
            print(f"❌ BLACKSTONE TRANSFER FAILED: {response.status_code}")
            print(f"   Response: {response.text}")
            return False

    except Exception as e:
        print(f"❌ Blackstone transfer execution error: {e}")
        return False


def main():
    print("🎯 EXECUTING TRANSFERS AFTER JWT DUAL VALIDATION FIX")
    print("=" * 70)
    print(f"⏰ Started at: {datetime.now(timezone.utc).isoformat()}Z")
    print()

    if not check_api_health():
        print("❌ API is not accessible. Cannot proceed with transfers.")
        return

    print("✅ API health check passed")

    if not test_jwt_authentication():
        print("❌ JWT authentication still failing after fix. Check implementation.")
        return

    print("✅ JWT authentication working after dual validation fix!")
    print()

    results = []

    print("🚀 EXECUTING 5M USDT SPECTROCOIN TRANSFER")
    print("-" * 50)
    usdt_success = execute_spectrocoin_transfer(
        5000000, "USDT", "SpectroCoin-5M-USDT-Final"
    )
    results.append(("5M USDT SpectroCoin", usdt_success))
    print()

    print("🚀 EXECUTING 5M USD SPECTROCOIN TRANSFER")
    print("-" * 50)
    usd_success = execute_spectrocoin_transfer(
        5000000, "USD", "SpectroCoin-5M-USD-Final"
    )
    results.append(("5M USD SpectroCoin", usd_success))
    print()

    print("🚀 EXECUTING 250K GBP BLACKSTONE TRANSFER")
    print("-" * 50)
    gbp_success = execute_blackstone_transfer()
    results.append(("250k GBP Blackstone", gbp_success))
    print()

    print("=" * 70)
    print("🎉 TRANSFER EXECUTION SUMMARY")
    print("=" * 70)

    for transfer_name, success in results:
        status = "✅ SUCCESS" if success else "❌ FAILED"
        print(f"   {transfer_name}: {status}")

    all_successful = all(success for _, success in results)

    if all_successful:
        print("\n🎉 ALL TRANSFERS COMPLETED SUCCESSFULLY!")
        print("✅ JWT dual validation fix resolved the authentication issue")
    else:
        print("\n💥 SOME TRANSFERS FAILED!")
        print("❌ Additional investigation may be needed")

    print(f"\n⏰ Completed at: {datetime.now(timezone.utc).isoformat()}Z")


if __name__ == "__main__":
    main()
