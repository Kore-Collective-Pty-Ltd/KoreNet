#!/usr/bin/env python3
"""Generate Superadmin JWT Token for KoreNet Production"""

import jwt
import datetime

JWT_SECRET = "6959e1f9d8910e33d367f78b9b95c6d568697b1861fb22f513f29ce0d20d538f"

def generate_superadmin_token():
    """Generate superadmin JWT token with enhanced permissions"""
    
    payload = {
        "sub": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "name": "Bryan Maiden",
        "iat": datetime.datetime.utcnow(),
        "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=24),
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "roles": "korevault.write,transfers.read,transfers.write,blockchain:production,vault:create,transfer:execute,settlement:execute,treasury:admin,swift:dispatch",
        "permissions": [
            "vault:create",
            "vault:read",
            "vault:write",
            "transfer:execute",
            "transfer:read",
            "transfer:write",
            "settlement:execute",
            "treasury:admin",
            "swift:dispatch",
            "blockchain:production",
            "superadmin:override"
        ],
        "superadmin": True,
        "superadminOverride": True
    }
    
    token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")
    return token

if __name__ == "__main__":
    token = generate_superadmin_token()
    print(token)
