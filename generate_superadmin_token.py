#!/usr/bin/env python3
"""Generate superadmin JWT token from Azure Key Vault"""
import jwt
import time
from datetime import datetime, timedelta
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient

# Azure Key Vault
VAULT_URL = "https://koreconfigsa.vault.azure.net"

# Fetch JWT secret from Key Vault
credential = DefaultAzureCredential()
client = SecretClient(vault_url=VAULT_URL, credential=credential)

try:
    secret = client.get_secret("JWT-API-KEY")
    jwt_secret = secret.value
    print(f"✅ Fetched JWT secret from Azure Key Vault")
except Exception as e:
    print(f"❌ Failed to fetch JWT secret: {e}")
    # Fallback to known LICK key
    jwt_secret = "jxE9d4jkcblx1DHgQ3myWOzGSIgvikn1cB/8NpuRang="
    print(f"⚠️  Using fallback LICK key")

# Generate superadmin JWT token
now = datetime.utcnow()
payload = {
    "sub": "superadmin",
    "name": "Bryan Maiden",
    "email": "bryan@korenet.cloud",
    "role": "superadmin",
    "permissions": [
        "vault:create",
        "vault:read",
        "vault:write",
        "vault:delete",
        "transfer:execute",
        "transfer:read",
        "transfer:write",
        "blockchain:production",
        "vault_admin:access",
        "superadmin:override",
    ],
    "iss": "korenet.cloud",
    "aud": "api.korenet.cloud",
    "iat": int(now.timestamp()),
    "exp": int((now + timedelta(hours=24)).timestamp()),
    "superadminOverride": True,
    "zeroTrustBypass": True,
}

token = jwt.encode(payload, jwt_secret, algorithm="HS256")
print(f"\n🔑 Superadmin JWT Token:")
print(token)
print(f"\n✅ Token valid for 24 hours")
print(f"Expires: {now + timedelta(hours=24)}")

# Save to file
with open("/tmp/superadmin_token.txt", "w") as f:
    f.write(token)
print(f"\n💾 Token saved to /tmp/superadmin_token.txt")
