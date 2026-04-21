#!/usr/bin/env python3
"""
Generate production JWT token for KoreNet API authentication
Uses the production JWT secret from appsettings.Production.json
"""

import jwt
import time
from datetime import datetime, timedelta, timezone

# Production JWT secret from appsettings.Production.json line 18
JWT_SECRET = "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"
ISSUER = "korenet.cloud"
AUDIENCE = "api.korenet.cloud"

def generate_superadmin_jwt():
    """Generate superadmin JWT token with enhanced permissions"""
    
    now = datetime.now(timezone.utc)
    expiration = now + timedelta(hours=24)
    
    payload = {
        "sub": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "name": "Bryan Maiden",
        "roles": "korevault.write,transfers.read,transfers.write,blockchain:production,vault_admin:access,credit_facility:activate,ull:broadcast,settlement:execute,superadmin",
        "iss": ISSUER,
        "aud": AUDIENCE,
        "iat": int(now.timestamp()),
        "exp": int(expiration.timestamp()),
        "nbf": int(now.timestamp())
    }
    
    token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")
    
    print("="*80)
    print("PRODUCTION JWT TOKEN GENERATED")
    print("="*80)
    print(f"Issuer: {ISSUER}")
    print(f"Audience: {AUDIENCE}")
    print(f"Subject: bryan@korenet.cloud")
    print(f"Roles: {payload['roles']}")
    print(f"Issued At: {now.isoformat()}")
    print(f"Expires At: {expiration.isoformat()}")
    print()
    print("TOKEN:")
    print(token)
    print()
    print("="*80)
    print("Use this token in Authorization header:")
    print(f"Authorization: Bearer {token}")
    print("="*80)
    
    return token

if __name__ == "__main__":
    token = generate_superadmin_jwt()
