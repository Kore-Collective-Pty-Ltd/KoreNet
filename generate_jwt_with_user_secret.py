#!/usr/bin/env python3
"""
Generate JWT token using the user-provided base64 secret key
"""

import base64
import jwt
import os
import datetime
import json


def main():
    # W26: JWT signing secret from env / Key Vault only.
    secret_b64 = os.environ.get("KORENET_JWT_SECRET") or os.environ.get("JWT_SECRET")
    if not secret_b64:
        raise RuntimeError("KORENET_JWT_SECRET (or JWT_SECRET) env var is required (W26)")
    secret_bytes = base64.b64decode(secret_b64)

    print("🔧 Generating JWT token with user-provided secret...")
    print(f"Secret (base64): {secret_b64}")
    print(f"Secret (decoded): {secret_bytes.decode('utf-8')}")

    payload = {
        "iss": "korenet.cloud",
        "aud": "korenet.api",
        "exp": datetime.datetime.now(datetime.timezone.utc)
        + datetime.timedelta(hours=24),
        "iat": datetime.datetime.now(datetime.timezone.utc),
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
        "http://schemas.microsoft.com/ws/2008/06/identity/claims/role": "superadmin",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/emailaddress": "bryan@korenet.cloud",
    }

    token = jwt.encode(payload, secret_bytes, algorithm="HS256")

    print("\n🔑 New JWT Token with user provided secret:")
    print(token)

    print("\n📋 Token Claims:")
    decoded = jwt.decode(token, options={"verify_signature": False})
    print(json.dumps(decoded, indent=2, default=str))

    print("\n🔧 Environment variable:")
    print(f'export KORENET_PROD_TOKEN="{token}"')

    print("\n🔧 JWT Configuration for appsettings:")
    config = {
        "JWT": {
            "SecretKey": secret_b64,
            "Issuer": "korenet.cloud",
            "Audience": "korenet.api",
        }
    }
    print(json.dumps(config, indent=2))

    return token


if __name__ == "__main__":
    main()
