#!/usr/bin/env python3
"""
Generate a new JWT token using the user's request to "Generate new jwt token"
Using the exact payload structure from JWT_BEARER but with fresh timestamps
"""

import jwt
import datetime
from datetime import timezone
import requests
import os


def generate_new_jwt_token():
    """Generate new JWT token using exact format from JWT_BEARER with fresh timestamps"""

    now = datetime.datetime.now(timezone.utc)
    exp_time = now + datetime.timedelta(hours=48)  # 48 hour expiration

    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": int(exp_time.timestamp()),
        "iat": int(now.timestamp()),
        "sub": "bryan@korenet.cloud",
        "name": "bryan@korenet.cloud",
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
        "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name": "bryan@korenet.cloud",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier": "bryan@korenet.cloud",
    }

    jwt_secret = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"

    token = jwt.encode(payload, jwt_secret, algorithm="HS256")

    print(f"Generated new JWT token with fresh timestamps:")
    print(f"Issued at: {datetime.datetime.fromtimestamp(payload['iat']).isoformat()}Z")
    print(f"Expires at: {datetime.datetime.fromtimestamp(payload['exp']).isoformat()}Z")
    print(f"Token: {token}")

    return token


if __name__ == "__main__":
    print("🔄 Generating new JWT token as requested...")
    new_token = generate_new_jwt_token()

    with open("new_jwt_token.txt", "w") as f:
        f.write(new_token)

    print(f"\n💾 New JWT token saved to new_jwt_token.txt")
    print(f"✅ Token ready for use in transfer scripts")
