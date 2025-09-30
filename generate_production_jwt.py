#!/usr/bin/env python3
"""Generate production JWT token for korenet-api authentication."""

import jwt
import datetime
import base64
import os
import hashlib

JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"

def process_jwt_secret(secret):
    """Process JWT secret using the same logic as korenet-api Program.cs"""
    try:
        decoded_secret = base64.b64decode(secret)
        secret_string = decoded_secret.decode('utf-8')
        key_bytes = base64.b64decode(secret_string)
    except:
        try:
            key_bytes = base64.b64decode(secret)
        except:
            key_bytes = secret.encode('utf-8')
    
    if len(key_bytes) not in [16, 24, 32]:
        key_bytes = hashlib.sha256(key_bytes).digest()
    
    return key_bytes

ISSUER = "korenet.cloud"
AUDIENCE = "api.korenet.cloud"

def generate_superadmin_jwt():
    """Generate superadmin JWT token with enhanced permissions."""
    now = datetime.datetime.utcnow()
    
    payload = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": "superadmin",
        "roles": "korevault.write,transfers.read,transfers.write,pdf.view,korevault.read,admin,superadmin",
        "iat": now,
        "exp": now + datetime.timedelta(hours=24),
        "nbf": now,
        "jti": "korenet-superadmin-production-token"
    }
    
    processed_secret = process_jwt_secret(JWT_SECRET)
    token = jwt.encode(payload, processed_secret, algorithm="HS256")
    return token

if __name__ == "__main__":
    token = generate_superadmin_jwt()
    print(f"Production JWT Token: {token}")
    
    os.environ["KORENET_PROD_TOKEN"] = token
    print(f"\nToken length: {len(token)}")
    print(f"Expires in 24 hours from generation")
