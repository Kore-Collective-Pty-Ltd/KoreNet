#!/usr/bin/env python3
"""
Test JWT authentication with KoreNet API using exact working method
"""

import requests
import jwt
import datetime
from datetime import timezone

JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"


def generate_test_jwt_token():
    """Generate JWT token using exact working method"""
    payload = {
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "exp": datetime.datetime.now(timezone.utc) + datetime.timedelta(minutes=1440),
        "iat": datetime.datetime.now(timezone.utc),
        "sub": "test-auth",
        "role": "superadmin",
        "permissions": [
            "blockchain:mainnet",
            "transfer:execute",
            "liquidity:bridge",
            "ethereum:send",
            "usdt:transfer",
            "vault:access",
        ],
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "vault_access": ["KORE-KCSA-EUR500B", "LIQUIDITY-BRIDGE"],
        "blockchain_mode": "PRODUCTION",
        "bridge_access": True,
    }

    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def test_auth():
    token = generate_test_jwt_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-KoreNet-Client": "test-auth/v1.0",
    }

    test_payload = {
        "sourceType": "LIQUIDITY_BRIDGE",
        "vaultId": "LIQUIDITY-BRIDGE",
        "amount": 1.0,
        "currency": "USDT",
        "network": "ETH",
        "tokenType": "ERC20",
        "toAddress": "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87",
        "purpose": "Authentication Test",
        "blockchain_mode": "PRODUCTION",
    }

    try:
        response = requests.post(
            "https://api.korenet.cloud/api/transfer/crypto-transfer",
            json=test_payload,
            headers=headers,
            timeout=30,
        )

        print(f"Auth Test Response: {response.status_code}")
        print(f"Response: {response.text}")
        return (
            response.status_code == 200 or response.status_code == 400
        )  # 400 might be validation error but auth worked

    except Exception as e:
        print(f"Auth test error: {e}")
        return False


if __name__ == "__main__":
    print("Testing JWT authentication...")
    success = test_auth()
    print(f"Auth test {'PASSED' if success else 'FAILED'}")
