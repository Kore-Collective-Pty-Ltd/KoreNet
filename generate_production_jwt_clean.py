#!/usr/bin/env python3
import jwt
import sys
from datetime import datetime, timedelta, timezone

JWT_SECRET = "korenet-superadmin-jwt-secret-key-2024-production-military-grade"

payload = {
    "sub": "bryan-maiden",
    "email": "bryan@korechain.cloud",
    "role": "superadmin",
    "permissions": [
        "korevault.read",
        "korevault.write",
        "transfers.read",
        "transfers.write",
        "blockchain:production",
        "vault_admin:access",
        "vault:create",
        "transfer:execute"
    ],
    "iat": datetime.now(timezone.utc),
    "exp": datetime.now(timezone.utc) + timedelta(hours=24),
    "iss": "korenet-production",
    "aud": "korenet-api"
}

token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")
sys.stdout.write(token)
sys.stdout.flush()
