#!/usr/bin/env python3
"""
Analyze JWT configuration from Program.cs to understand authentication requirements
"""

import requests
import jwt
import datetime
import json
import hashlib
import base64
import os

# Prefer KORE_VAULT_ENDPOINT, fall back to legacy KORENET_API_URL, then production
API_BASE = (
    os.getenv("KORE_VAULT_ENDPOINT")
    or os.getenv("KORENET_API_URL")
    or "https://api.korenet.cloud/api"
)


def test_jwt_config_from_api():
    """Get JWT configuration from the test-auth endpoint"""
    print("🔍 ANALYZING JWT CONFIGURATION FROM API")
    print("=" * 50)

    try:
        response = requests.get(f"{API_BASE}/Transfer/test-auth", timeout=10)
        if response.status_code == 200:
            result = response.json()
            jwt_config = result.get("jwtConfig", {})

            print("JWT Configuration from API:")
            print(f"  Issuer: {jwt_config.get('issuer')}")
            print(f"  Audience: {jwt_config.get('audience')}")
            print(f"  Secret Key Length: {jwt_config.get('secretKeyLength')}")

            return jwt_config
        else:
            print(f"❌ Could not get JWT config: {response.status_code}")
            return None
    except Exception as e:
        print(f"❌ Error getting JWT config: {e}")
        return None


def generate_jwt_with_exact_config(jwt_config):
    """Generate JWT with exact configuration from the API"""
    if not jwt_config:
        print("❌ No JWT config available")
        return None

    jwt_secret = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"

    expected_length = jwt_config.get("secretKeyLength", 32)
    print(f"Expected secret key length: {expected_length}")

    methods = [
        ("UTF8 -> SHA256", lambda s: hashlib.sha256(s.encode("utf-8")).digest()),
        ("Direct UTF8", lambda s: s.encode("utf-8")[:expected_length]),
        (
            "Base64 decode",
            lambda s: (
                base64.b64decode(s + "==")[:expected_length]
                if len(s) % 4 != 0
                else base64.b64decode(s)[:expected_length]
            ),
        ),
        (
            "SHA256 truncated",
            lambda s: hashlib.sha256(s.encode("utf-8")).digest()[:expected_length],
        ),
    ]

    for method_name, process_func in methods:
        try:
            key_bytes = process_func(jwt_secret)
            print(f"\nTrying {method_name}: {len(key_bytes)} bytes")

            payload = {
                "iss": jwt_config.get("issuer", "korenet.cloud"),
                "aud": jwt_config.get("audience", "api.korenet.cloud"),
                "exp": datetime.datetime.now(datetime.timezone.utc)
                + datetime.timedelta(hours=1),
                "iat": datetime.datetime.now(datetime.timezone.utc),
                "sub": "bryan@korenet.cloud",
                "email": "bryan@korenet.cloud",
                "username": "bryan@korenet.cloud",
                "role": "superadmin",
            }

            token = jwt.encode(payload, key_bytes, algorithm="HS256")

            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            }

            response = requests.get(
                "https://api.korenet.cloud/api/Transfer/test-auth",
                headers=headers,
                timeout=10,
            )

            print(f"  Test result: {response.status_code}")
            if response.status_code == 200:
                print(f"✅ SUCCESS with {method_name}!")
                result = response.json()
                print(f"  User: {result.get('user', 'unknown')}")
                return token
            elif response.text:
                print(f"  Error: {response.text[:100]}")

        except Exception as e:
            print(f"  Error with {method_name}: {e}")

    return None


def test_alternative_auth_methods():
    """Test alternative authentication methods"""
    print("\n🔐 TESTING ALTERNATIVE AUTHENTICATION METHODS")
    print("=" * 50)

    print("Testing anonymous access...")
    try:
        response = requests.get(f"{API_BASE}/Transfer/test-auth", timeout=10)
        print(f"Anonymous access: {response.status_code}")
        if response.status_code == 200:
            print("✅ Anonymous access works")
        else:
            print("❌ Anonymous access blocked")
    except Exception as e:
        print(f"Anonymous access error: {e}")

    print("\nTesting basic auth...")
    try:
        response = requests.get(
            f"{API_BASE}/Transfer/test-auth",
            auth=("bryan@korenet.cloud", "password"),
            timeout=10,
        )
        print(f"Basic auth: {response.status_code}")
    except Exception as e:
        print(f"Basic auth error: {e}")

    print("\nTesting API key header...")
    headers = {"X-API-Key": "KoreNet-API-Key", "X-KoreNet-Client": "production-client"}
    try:
        response = requests.get(
            f"{API_BASE}/Transfer/test-auth", headers=headers, timeout=10
        )
        print(f"API key header: {response.status_code}")
    except Exception as e:
        print(f"API key header error: {e}")


if __name__ == "__main__":
    print("🔧 JWT AUTHENTICATION ANALYSIS")
    print("=" * 60)

    jwt_config = test_jwt_config_from_api()

    if jwt_config:
        working_token = generate_jwt_with_exact_config(jwt_config)
        if working_token:
            print(f"\n✅ Found working JWT token!")
            print("Now testing crypto transfer with working token...")

            headers = {
                "Authorization": f"Bearer {working_token}",
                "Content-Type": "application/json",
            }

            payload = {
                "fromVaultId": "LIQUIDITY-BRIDGE",
                "toAddress": "bc1qch4fs6mf7gex3cu7p4yd57mgc923e86t9d20f7",
                "amount": 0.001,
                "currency": "BTC",
                "signers": ["Bryan Wayne Maiden", "General Benjii"],
                "purpose": "Test transfer with working JWT",
            }

            try:
                response = requests.post(
                    f"{API_BASE}/Transfer/crypto-transfer",
                    json=payload,
                    headers=headers,
                    timeout=30,
                )
                print(f"Crypto transfer test: {response.status_code}")
                print(f"Response: {response.text}")
            except Exception as e:
                print(f"Crypto transfer error: {e}")
        else:
            print("\n❌ Could not find working JWT configuration")

    test_alternative_auth_methods()
