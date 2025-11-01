#!/usr/bin/env python3
"""
Generate production JWT token using the correct KoreNet Enterprise secret
"""
import jwt
import datetime
import os


def generate_production_jwt():
    """Generate JWT token with production secret"""
    secret = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"

    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "sub": "superadmin",
        "roles": "korevault.write,transfers.read,transfers.write,blockchain:production,vault_admin:access",
        "exp": int(
            (datetime.datetime.utcnow() + datetime.timedelta(hours=24)).timestamp()
        ),
        "iat": int(datetime.datetime.utcnow().timestamp()),
    }

    token = jwt.encode(payload, secret, algorithm="HS256")
    return token


if __name__ == "__main__":
    token = generate_production_jwt()
    print(token)
