#!/usr/bin/env python3
import jwt
import datetime
from datetime import timezone
import sys


def generate_jwt_token():
    secret = "korenet-JWT-Secret-Key-2024-Production-Grade"
    payload = {
        "sub": "system",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": datetime.datetime.now(timezone.utc) + datetime.timedelta(hours=1),
        "iat": datetime.datetime.now(timezone.utc),
        "roles": "korevault.write,transfers.read,transfers.write,pdf.view,korevault.read",
    }
    token = jwt.encode(payload, secret, algorithm="HS256")
    return token


if __name__ == "__main__":
    print(generate_jwt_token())
