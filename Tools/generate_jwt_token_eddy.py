#!/usr/bin/env python3
"""
Generate JWT token for eddy@korenet.vip with developer and Rails access
Set EDDY_PASSWORD environment variable before running
"""

import jwt
import time
import hashlib
import os
import sys
from datetime import datetime

USER_EMAIL = os.getenv("EDDY_EMAIL", "eddy@korenet.vip")
USER_PASSWORD = os.getenv("EDDY_PASSWORD")
JWT_SECRET = os.environ["JWT_SECRET"]

if not USER_PASSWORD:
    print("Error: EDDY_PASSWORD environment variable is not set", file=sys.stderr)
    print("Please set it with: export EDDY_PASSWORD='your-password'", file=sys.stderr)
    sys.exit(1)


def generate_password_hash(password):
    """Generate SHA256 hash of password for storage"""
    return hashlib.sha256(password.encode('utf-8')).hexdigest()


def generate_eddy_jwt_token():
    """Generate JWT token for eddy@korenet.vip with developer and Rails permissions"""
    
    password_hash = generate_password_hash(USER_PASSWORD)
    
    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": int(time.time()) + 31536000,  # 365 days (1 year)
        "iat": int(time.time()),
        "sub": USER_EMAIL,
        "name": "Eddy Developer",
        "username": USER_EMAIL,
        "email": USER_EMAIL,
        "role": "developer",
        "roles": "transfers.read,transfers.write,korevault.read,korevault.write,pdf.view,developer.access,rails.access",
        "permissions": "vault:read,vault:update,transfer:execute,transfer:read,blockchain:access,developer:access,rails:full_access,api:read,api:write",
        "vault_access": ["read", "write"],
        "blockchain_mode": "PRODUCTION",
        "password_hash": password_hash,
        "auth_method": "client_cert_or_jwt",
        "client_cert_cn": USER_EMAIL,
    }

    key_bytes = JWT_SECRET.encode("utf-8")
    token = jwt.encode(payload, key_bytes, algorithm="HS256")

    print("🔑 GENERATED JWT TOKEN FOR EDDY@KORENET.VIP")
    print("=" * 80)
    print(token)
    print("=" * 80)
    print(f"📋 User: {USER_EMAIL}")
    print(f"📋 Password: {USER_PASSWORD}")
    print(f"📋 Password Hash (SHA256): {password_hash}")
    print(f"📋 Issuer: {payload['iss']}")
    print(f"📋 Audience: {payload['aud']}")
    print(f"📋 Subject: {payload['sub']}")
    print(f"📋 Role: {payload['role']}")
    print(f"📋 Roles: {payload['roles']}")
    print(f"📋 Permissions: {payload['permissions']}")
    print(f"📋 Expires: {datetime.fromtimestamp(payload['exp'])}")
    print(f"📋 Valid for: 365 days")
    print("=" * 80)
    print()
    print("💾 Save this token as environment variable:")
    print(f"export EDDY_JWT_TOKEN='{token}'")
    print()
    print("🔐 For Rails configuration, add to config/initializers/korenet_auth.rb:")
    print(f"KORENET_EDDY_USER = '{USER_EMAIL}'")
    print(f"KORENET_EDDY_PASSWORD_HASH = '{password_hash}'")
    print(f"KORENET_EDDY_JWT_TOKEN = '{token}'")
    print()
    print("📡 Test with curl:")
    print(f"curl -H 'Authorization: Bearer {token}' https://api.korenet.cloud/api/health")
    print()
    print("🔒 Combined with client certificate:")
    print(f"curl --cert certs/eddy-korenet-client.pem --key certs/eddy-korenet-client.key \\")
    print(f"     -H 'Authorization: Bearer {token}' \\")
    print(f"     https://api.korenet.cloud/api/vault/balance")
    print("=" * 80)

    return token


if __name__ == "__main__":
    token = generate_eddy_jwt_token()
