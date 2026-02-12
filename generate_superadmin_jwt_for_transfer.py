#!/usr/bin/env python3
"""
Generate Superadmin JWT Token for 49M USDT Transfer
"""
import jwt
import json
from datetime import datetime, timedelta, timezone

JWT_SECRET = "FqZ4zNkaQ4eWOGNWsJsKHf2cdzYd7Dioa9Mf+/vAwlg="

payload = {
    "sub": "superadmin",
    "email": "superadmin@korenet.cloud",
    "role": "SuperAdmin",
    "permissions": [
        "vault:create",
        "vault:read",
        "vault:write",
        "vault:delete",
        "transfer:execute",
        "transfer:approve",
        "blockchain:production",
        "korevault.write",
        "transfers.read",
        "transfers.write",
        "vault_admin:access",
    ],
    "iss": "korenet.cloud",
    "aud": "api.korenet.cloud",
    "iat": datetime.now(timezone.utc),
    "exp": datetime.now(timezone.utc) + timedelta(hours=24),
    "superadminOverride": True,
}

token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")
print(token)
