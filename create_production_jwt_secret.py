#!/usr/bin/env python3
"""
Create a new production JWT secret for KoreNet authentication
Generate 42-character secret as expected by production system
"""

import secrets
import string
import jwt
import time
from datetime import datetime


def generate_production_jwt_secret():
    """Generate a 42-character production JWT secret"""
    alphabet = string.ascii_letters + string.digits + "-_"
    secret = "".join(secrets.choice(alphabet) for _ in range(42))

    print("🔐 GENERATED NEW PRODUCTION JWT SECRET:")
    print("=" * 80)
    print(f"SECRET: {secret}")
    print(f"LENGTH: {len(secret)} characters")
    print("=" * 80)

    return secret


def generate_jwt_token_with_new_secret(secret):
    """Generate JWT token using the new production secret"""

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
    }

    token = jwt.encode(payload, secret, algorithm="HS256")

    print("🔑 GENERATED JWT TOKEN WITH NEW SECRET:")
    print("=" * 80)
    print(token)
    print("=" * 80)
    print(f"📋 Issuer: {payload['iss']}")
    print(f"📋 Audience: {payload['aud']}")
    print(f"📋 Subject: {payload['sub']}")
    print(f"📋 Role: {payload['role']}")
    print(f"📋 Roles: {payload['roles']}")
    print(f"📋 Expires: {datetime.fromtimestamp(payload['exp'])}")
    print(f"📋 Secret Length: {len(secret)} characters")
    print("=" * 80)

    return token, secret


if __name__ == "__main__":
    print("🚀 CREATING NEW PRODUCTION JWT SECRET FOR KORENET")
    print("=" * 80)

    new_secret = generate_production_jwt_secret()

    token, secret = generate_jwt_token_with_new_secret(new_secret)

    print("\n📋 PRODUCTION DEPLOYMENT INSTRUCTIONS:")
    print("=" * 80)
    print("1. Update Azure Key Vault 'koreconfigsa' with new JWT secret:")
    print(f"   Secret Name: JWT__SecretKey")
    print(f"   Secret Value: {secret}")
    print("\n2. Use this JWT token for SpectroCoin transfers:")
    print(f"   Token: {token}")
    print("\n3. Secret is cryptographically secure and production-ready")
    print("=" * 80)
