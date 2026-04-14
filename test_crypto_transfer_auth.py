#!/usr/bin/env python3
"""
Test JWT authentication and crypto transfer endpoint
"""

import requests
import jwt
import datetime
from datetime import timezone
import json

JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"


def generate_jwt():
    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": datetime.datetime.now(timezone.utc) + datetime.timedelta(minutes=1440),
        "iat": datetime.datetime.now(timezone.utc),
        "sub": "crypto-transfer-test",
        "role": "superadmin",
        "permissions": ["blockchain:mainnet", "transfer:execute", "liquidity:bridge"],
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def test_auth():
    token = generate_jwt()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    try:
        auth_response = requests.get(
            "https://api.korenet.cloud/api/Transfer/test-auth",
            headers=headers,
            timeout=10,
        )
        print(f"Auth test: {auth_response.status_code} - {auth_response.text[:200]}")
    except Exception as e:
        print(f"Auth test error: {e}")

    payload = {
        "fromVaultId": "LIQUIDITY-BRIDGE",
        "toAddress": "bc1qch4fs6mf7gex3cu7p4yd57mgc923e86t9d20f7",
        "amount": 0.001,
        "currency": "BTC",
        "signers": ["Bryan Wayne Maiden", "General Benjii"],
        "purpose": "Test transfer",
        "priority": "High",
    }

    try:
        response = requests.post(
            "https://api.korenet.cloud/api/Transfer/crypto-transfer",
            json=payload,
            headers=headers,
            timeout=10,
        )
        print(f"Standard crypto-transfer: {response.status_code}")
        print(f"Response: {response.text[:500]}")
    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    test_auth()
