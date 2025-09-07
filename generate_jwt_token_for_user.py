#!/usr/bin/env python3
"""
Generate JWT token using user's exact secret with KoreNetJwtValidator structure
"""

import jwt
import time
from datetime import datetime

USER_JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"

def generate_korenet_jwt_token():
    """Generate JWT token using KoreNet JWT Validator structure"""
    
    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": int(time.time()) + 172800,  # 48 hours
        "iat": int(time.time()),
        "sub": "bryan@korenet.cloud",
        "name": "bryan@korenet.cloud",
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
        "roles": "transfers.read,transfers.write,korevault.write",
        "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION"
    }
    
    key_bytes = USER_JWT_SECRET.encode('utf-8')
    token = jwt.encode(payload, key_bytes, algorithm="HS256")
    
    print("🔑 GENERATED JWT TOKEN FOR USER:")
    print("=" * 80)
    print(token)
    print("=" * 80)
    print(f"📋 Issuer: {payload['iss']}")
    print(f"📋 Audience: {payload['aud']}")
    print(f"📋 Subject: {payload['sub']}")
    print(f"📋 Role: {payload['role']}")
    print(f"📋 Roles: {payload['roles']}")
    print(f"📋 Expires: {datetime.fromtimestamp(payload['exp'])}")
    print(f"📋 Secret Used: {USER_JWT_SECRET}")
    print("=" * 80)
    
    return token

if __name__ == "__main__":
    token = generate_korenet_jwt_token()
