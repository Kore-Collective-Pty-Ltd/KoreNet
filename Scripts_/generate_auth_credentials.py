#!/usr/bin/env python3
"""Generate authentication credentials for credit line activation"""
import os
import sys
import jwt
import hashlib
from datetime import datetime, timedelta, timezone

JWT_SECRET = os.getenv("JWT_SECRET")
if not JWT_SECRET:
    print("ERROR: JWT_SECRET not found")
    sys.exit(1)

payload = {
    "sub": "superadmin",
    "name": "KoreNet Superadmin",
    "email": "superadmin@korenet.cloud",
    "role": "superadmin",
    "permissions": ["vault:create", "vault:write", "transfer:execute", "blockchain:production", 
                    "credit:facility:register", "credit:facility:activate", "lick:authenticate"],
    "iat": datetime.now(timezone.utc),
    "exp": datetime.now(timezone.utc) + timedelta(days=30),
    "iss": "korenet.cloud",
    "aud": "api.korenet.cloud"
}

token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")
lick_key = hashlib.sha256(f"LICK-{JWT_SECRET}".encode()).hexdigest()

print(token)
print(lick_key)
