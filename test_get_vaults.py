#!/usr/bin/env python3
import hashlib
from datetime import datetime, timedelta, timezone

import jwt
import requests


def generate_jwt_token():
    JWT_SECRET = os.environ["JWT_SECRET"]

    secret_bytes = hashlib.sha256(JWT_SECRET.encode("utf-8")).digest()

    payload = {
        "iss": "korenet.cloud",
        "aud": "korenet.api",
        "exp": datetime.now(timezone.utc) + timedelta(hours=24),
        "iat": datetime.now(timezone.utc),
        "sub": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "name": "bryan@korenet.cloud",
        "username": "bryan@korenet.cloud",
        "role": "superadmin",
        "permissions": ["vault:read", "vault:write", "transfer:execute", "admin:all"],
    }

    return jwt.encode(payload, secret_bytes, algorithm="HS256")


def test_get_vaults():
    token = generate_jwt_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "vault-test/v1.0",
    }

    url = "https://api.korenet.cloud/api/Vault/get-vaults"

    try:
        response = requests.get(url, headers=headers, timeout=10)
        print(f"Status: {response.status_code}")
        print(f"Response: {response.text}")
    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    test_get_vaults()
