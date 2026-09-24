#!/usr/bin/env python3
"""
Simple JWT token generator for KoreNet production
"""

import jwt
import os
import json
from datetime import datetime, timedelta, timezone


def main():
    jwt_secret_json = os.environ.get("JWT_SECRET")
    if jwt_secret_json:
        jwt_config = json.loads(jwt_secret_json)
        secret_key = jwt_config.get("SecretKey", "")
    else:
        secret_key = os.environ.get("JWT_SECRET_KEY")

    if not secret_key:
        print("ERROR: JWT_SECRET or JWT_SECRET_KEY not found")
        exit(1)

    payload = {
        "sub": "superadmin@korenet.cloud",
        "name": "KoreNet Superadmin",
        "role": "superadmin",
        "permissions": ["vault:*", "transfer:*", "blockchain:*", "admin:*"],
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": datetime.now(timezone.utc) + timedelta(days=30),
        "iat": datetime.now(timezone.utc),
    }

    token = jwt.encode(payload, secret_key, algorithm="HS256")
    print(token)


if __name__ == "__main__":
    main()
