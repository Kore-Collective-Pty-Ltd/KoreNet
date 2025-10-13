#!/usr/bin/env python3
"""
Generate Superadmin JWT Token for KoreNet Production
Uses production JWT secret key
"""

import jwt
import time
import json

def generate_superadmin_token():
    """Generate superadmin JWT token with full permissions"""
    
    jwt_secret = "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"
    
    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": int(time.time()) + 259200,  # 72 hours
        "iat": int(time.time()),
        "nbf": int(time.time()),
        "sub": "general-benjii",
        "name": "General Benjii",
        "email": "benjii@korenet.cloud",
        "role": "superadmin",
        "roles": "korevault.write,transfers.read,transfers.write,pdf.view,korevault.read,admin.access,vault_admin.access,forced_credit.execute",
        "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:production,admin:access,vault_admin:access,forced_credit:execute,emergency:override",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
        "transfer_authority": "superadmin",
        "multi_signature_override": True,
        "force_credit_enabled": True,
        "emergency_override": True
    }
    
    token = jwt.encode(payload, jwt_secret, algorithm="HS256")
    
    return token, payload

if __name__ == "__main__":
    print("=" * 80)
    print("KORENET SUPERADMIN JWT TOKEN GENERATOR")
    print("=" * 80)
    print()
    
    token, payload = generate_superadmin_token()
    
    print("✅ Superadmin JWT Token Generated")
    print()
    print("Token Payload:")
    print(json.dumps(payload, indent=2))
    print()
    print("=" * 80)
    print("SUPERADMIN JWT TOKEN:")
    print("=" * 80)
    print(token)
    print("=" * 80)
    print()
    print("Valid for: 72 hours")
    print("Permissions: Full superadmin access")
    print()
    print("Usage:")
    print(f'export KORENET_PROD_TOKEN="{token}"')
    print()
    print("Or in headers:")
    print(f'Authorization: Bearer {token}')
    print("=" * 80)
