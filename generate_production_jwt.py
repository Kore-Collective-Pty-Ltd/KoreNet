#!/usr/bin/env python3
"""Generate production JWT token for KoreNet API"""

import jwt
import sys
from datetime import datetime, timedelta, timezone

JWT_SECRET = "Notmycircus_NotmyMonkeys"
ISSUER = "korenet.cloud"
AUDIENCE = "api.korenet.cloud"

def generate_superadmin_token():
    """Generate superadmin JWT token with all permissions"""
    
    now = datetime.now(timezone.utc)
    expiry = now + timedelta(days=365)
    
    payload = {
        "sub": "superadmin",
        "name": "KoreNet Superadmin",
        "email": "superadmin@korenet.cloud",
        "roles": "korevault.write,transfers.read,transfers.write,pdf.view,korevault.read,blockchain:production,vault:create,transfer:execute,vault_admin:access",
        "iss": ISSUER,
        "aud": AUDIENCE,
        "iat": int(now.timestamp()),
        "exp": int(expiry.timestamp()),
        "nbf": int(now.timestamp())
    }
    
    token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")
    return token

if __name__ == "__main__":
    token = generate_superadmin_token()
    print(token)
