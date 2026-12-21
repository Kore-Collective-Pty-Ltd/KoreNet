#!/usr/bin/env python3
"""Generate superadmin JWT token for production operations"""

import jwt
import os
from datetime import datetime, timedelta, timezone
import subprocess

# Retrieve JWT secret from Azure Key Vault
result = subprocess.run(
    ["az", "keyvault", "secret", "show", "--vault-name", "koreconfigsa", "--name", "JWT-API-KEY", "--query", "value", "-o", "tsv"],
    capture_output=True,
    text=True,
    timeout=30
)

if result.returncode != 0:
    raise ValueError(f"Failed to retrieve JWT secret: {result.stderr}")

JWT_SECRET = result.stdout.strip()

# Generate superadmin token with enhanced permissions
payload = {
    "sub": "superadmin",
    "email": "bryan@korenet.cloud",
    "roles": "korevault.write,transfers.read,transfers.write,vault_admin:access,blockchain:production,vault:create,transfer:execute,cards:admin,cards:read,cards:write,openbanking:admin",
    "iss": "korenet.cloud",
    "aud": "api.korenet.cloud",
    "exp": datetime.now(timezone.utc) + timedelta(days=30),
    "iat": datetime.now(timezone.utc)
}

token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")
print(token)
