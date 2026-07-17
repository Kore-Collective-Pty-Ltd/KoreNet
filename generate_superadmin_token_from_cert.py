#!/usr/bin/env python3
"""
Generate superadmin JWT token using certificate as secret
"""
import jwt
import datetime
from datetime import timezone
import hashlib
import base64
import os

# Read the certificate private key
with open("korenet-client-key.pem", "r") as f:
    cert_key = f.read()

# Use the certificate key as the JWT secret (hash it for consistent length)
jwt_secret = hashlib.sha256(cert_key.encode()).hexdigest()

print("🔐 Generating Superadmin JWT Token from Certificate")
print("=" * 80)
print(f"JWT Secret (from cert): {jwt_secret[:40]}...")
print()

# Generate superadmin JWT token
payload = {
    "sub": "bryan-maiden",
    "name": "Bryan Maiden",
    "email": "bryan@korenet.cloud",
    "role": "superadmin",
    "permissions": [
        "korevault.read",
        "korevault.write",
        "transfers.read",
        "transfers.write",
        "blockchain:production",
        "vault:create",
        "vault:release",
        "vault:admin",
        "transfer:execute",
        "escrow:manage",
        "settlement:execute",
        "lick:authenticate",
        "universal-lick:authenticate",
        "swift:transmit",
        "banking:all",
        "admin:all",
    ],
    "iss": "korenet.cloud",
    "aud": "api.korenet.cloud",
    "iat": datetime.datetime.now(timezone.utc),
    "exp": datetime.datetime.now(timezone.utc) + datetime.timedelta(days=365),  # 1 year validity
    "jti": "superadmin-cert-token-2025",
}

# Generate token
token = jwt.encode(payload, jwt_secret, algorithm="HS256")

print("✅ Superadmin JWT Token Generated!")
print("=" * 80)
print()
print("Token:")
print(token)
print()
print("=" * 80)
print()
print("Token Details:")
print(f"  Subject: {payload['sub']}")
print(f"  Name: {payload['name']}")
print(f"  Email: {payload['email']}")
print(f"  Role: {payload['role']}")
print(f"  Issuer: {payload['iss']}")
print(f"  Audience: {payload['aud']}")
print(f"  Issued At: {payload['iat']}")
print(f"  Expires: {payload['exp']}")
print(f"  Permissions: {len(payload['permissions'])} permissions")
print()

# Save to files
with open("superadmin_jwt_token.txt", "w") as f:
    f.write(token)

with open("jwt_secret_from_cert.txt", "w") as f:
    f.write(jwt_secret)

print("📁 Saved to files:")
print("  - superadmin_jwt_token.txt")
print("  - jwt_secret_from_cert.txt")
print()

# Output for environment variable
print("🔧 Environment Variable:")
print(f"export KORENET_PROD_TOKEN='{token}'")
print()
print(f"export JWT_SECRET_KEY='{jwt_secret}'")
print()
