#!/usr/bin/env python3
"""Generate superadmin JWT token using production secret"""

import jwt
import datetime

# Production JWT secret from notes
JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"

# Token configuration
payload = {
    "sub": "superadmin@korenet.cloud",
    "email": "superadmin@korenet.cloud",
    "name": "Superadmin",
    "roles": "korevault.write,transfers.read,transfers.write,blockchain:production,vault_admin:access,vault:create,transfer:execute",
    "iss": "korenet.cloud",
    "aud": "api.korenet.cloud",
    "iat": datetime.datetime.now(datetime.UTC),
    "exp": datetime.datetime.now(datetime.UTC) + datetime.timedelta(days=365)
}

# Generate token
token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")
print(token)
