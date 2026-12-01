#!/usr/bin/env python3
"""
Generate JWT token using the exact secret key from appsettings.json
"""

import os
import jwt
import datetime
from datetime import timezone


def generate_jwt_token():
    secret_key = os.environ["KORENET_JWT_SECRET"]

    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": int(
            (datetime.datetime.now(timezone.utc) + datetime.timedelta(hours=24)).timestamp()
        ),
        "iat": int(datetime.datetime.now(timezone.utc).timestamp()),
        "sub": "bryan@korenet.cloud",
        "name": "bryan@korenet.cloud",
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
        "permissions": [
            "vault:create",
            "vault:read",
            "vault:update",
            "vault:delete",
            "transfer:execute",
            "transfer:read",
            "transfer:approve",
            "blockchain:access",
            "blockchain:mainnet",
            "blockchain:production",
            "admin:access",
            "vault_admin:access",
        ],
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
    }

    token = jwt.encode(payload, secret_key, algorithm="HS256")
    return token


if __name__ == "__main__":
    token = generate_jwt_token()
    print(f"Generated JWT Token: {token}")
