#!/usr/bin/env python3
"""
Fix JWT authentication by matching the server-side key processing logic
"""

import requests
import jwt
import datetime
import json
import hashlib
import base64

JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"


def process_jwt_secret_like_server():
    """Process JWT secret exactly like the server does in Program.cs"""
    print(f"Raw secret: {JWT_SECRET}")

    try:
        decoded_secret = base64.b64decode(JWT_SECRET)
        secret_string = decoded_secret.decode("utf-8")
        print(f"Decoded K8s secret: {secret_string}")

        key_bytes = base64.b64decode(secret_string)
        print(
            f"Successfully decoded double base64 secret, final length: {len(key_bytes)} bytes"
        )
    except Exception as ex:
        print(f"Failed to decode double base64, trying single decode: {ex}")
        try:
            key_bytes = base64.b64decode(JWT_SECRET)
            print(
                f"Successfully decoded single base64 secret, length: {len(key_bytes)} bytes"
            )
        except Exception as ex2:
            print(f"Failed to decode base64, using UTF8: {ex2}")
            key_bytes = JWT_SECRET.encode("utf-8")
            print(f"Using UTF8 secret, length: {len(key_bytes)} bytes")

    if len(key_bytes) not in [16, 24, 32]:
        print(f"Invalid key size {len(key_bytes)}, using SHA256 hash")
        key_bytes = hashlib.sha256(key_bytes).digest()
        print(f"Final key size after SHA256: {len(key_bytes)} bytes")

    return key_bytes


def generate_correct_jwt():
    """Generate JWT with correctly processed secret"""
    key_bytes = process_jwt_secret_like_server()

    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": datetime.datetime.now(datetime.timezone.utc)
        + datetime.timedelta(minutes=1440),
        "iat": datetime.datetime.now(datetime.timezone.utc),
        "sub": "liquidity-bridge-transfer",
        "role": "superadmin",
        "permissions": ["blockchain:mainnet", "transfer:execute", "liquidity:bridge"],
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
    }

    return jwt.encode(payload, key_bytes, algorithm="HS256")


def test_corrected_auth():
    """Test authentication with corrected JWT"""
    token = generate_correct_jwt()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    print(f"\n=== Testing corrected JWT authentication ===")

    try:
        auth_response = requests.get(
            "https://api.korenet.cloud/api/Transfer/test-auth",
            headers=headers,
            timeout=10,
        )
        print(f"Auth test: {auth_response.status_code}")
        if auth_response.text:
            print(f"Response: {auth_response.text[:500]}")

        if auth_response.status_code == 200:
            print("✅ JWT Authentication successful!")
            return True
        else:
            print("❌ JWT Authentication still failing")
            return False

    except Exception as e:
        print(f"Auth test error: {e}")
        return False


def test_crypto_transfer():
    """Test crypto transfer with corrected JWT"""
    token = generate_correct_jwt()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    payload = {
        "fromVaultId": "LIQUIDITY-BRIDGE",
        "toAddress": "bc1qch4fs6mf7gex3cu7p4yd57mgc923e86t9d20f7",
        "amount": 0.001,
        "currency": "BTC",
        "signers": ["Bryan Wayne Maiden", "General Benjii"],
        "purpose": "Test liquidity bridge transfer",
        "priority": "High",
    }

    try:
        response = requests.post(
            "https://api.korenet.cloud/api/Transfer/crypto-transfer",
            json=payload,
            headers=headers,
            timeout=30,
        )
        print(f"\nCrypto transfer test: {response.status_code}")
        print(f"Response: {response.text[:1000]}")

        if response.status_code == 200:
            print("✅ Crypto transfer endpoint accessible!")
            return True
        else:
            print("❌ Crypto transfer endpoint still failing")
            return False

    except Exception as e:
        print(f"Crypto transfer error: {e}")
        return False


if __name__ == "__main__":
    print("🔧 Fixing JWT Authentication")
    print("=" * 50)

    auth_success = test_corrected_auth()

    if auth_success:
        print("\n🚀 Testing crypto transfer endpoint...")
        test_crypto_transfer()
    else:
        print("\n❌ Authentication still failing - need to investigate further")
