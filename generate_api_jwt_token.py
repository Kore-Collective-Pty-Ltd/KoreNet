#!/usr/bin/env python3
"""Generate superadmin JWT token for KoreNet API authentication"""

import jwt
import datetime
from datetime import timezone
import sys

# JWT secret from Azure Key Vault
JWT_SECRET = "6959e1f9d8910e33d367f78b9b95c6d568697b1861fb22f513f29ce0d20d538f"

# Token configuration
payload = {
    "sub": "superadmin@korenet.cloud",
    "email": "superadmin@korenet.cloud",
    "name": "Superadmin",
    "roles": "korevault.write,transfers.read,transfers.write,blockchain:production,vault_admin:access,vault:create,transfer:execute",
    "iss": "korenet.cloud",
    "aud": "api.korenet.cloud",
    "iat": datetime.datetime.now(timezone.utc),
    "exp": datetime.datetime.now(timezone.utc) + datetime.timedelta(days=365)
}

# Generate token
token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")
print(token)
