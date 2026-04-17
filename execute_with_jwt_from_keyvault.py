#!/usr/bin/env python3
"""
Execute 100K ZAR FNB Payment with JWT from Azure Key Vault
"""
import base64
import hashlib
import hmac
import json
import os
import subprocess
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone

import requests


# Get secrets from Azure Key Vault
def get_keyvault_secret(vault_name, secret_name):
    try:
        result = subprocess.run(
            [
                "az",
                "keyvault",
                "secret",
                "show",
                "--vault-name",
                vault_name,
                "--name",
                secret_name,
                "--query",
                "value",
                "-o",
                "tsv",
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode == 0:
            return result.stdout.strip()
    except Exception as e:
        print(f"Error getting secret {secret_name}: {e}")
    return None


print("=" * 60)
print("100K ZAR FNB PAYMENT - JWT FROM KEY VAULT")
print("=" * 60)

# Get JWT secret and LICK key from Key Vault
print("\nFetching secrets from Azure Key Vault...")
JWT_SECRET = get_keyvault_secret("koreconfigsa", "JWT-API-KEY")
LICK_KEY = get_keyvault_secret("koreconfigsa", "KORE-LICK-HMAC-KEY")

if JWT_SECRET:
    print(f"JWT Secret: Found (length: {len(JWT_SECRET)})")
else:
    print("JWT Secret: Not found")
    JWT_SECRET = os.getenv("JWT_SECRET", "korenet-default-jwt-secret")

if LICK_KEY:
    print(f"LICK Key: Found (length: {len(LICK_KEY)})")
else:
    print("LICK Key: Not found")
    LICK_KEY = os.getenv(
        "KORE_LICK_HMAC_KEY", os.getenv("JWT_SECRET", "korenet-production-hmac-key")
    )
    if not LICK_KEY:
        LICK_KEY = os.getenv("JWT_SECRET", "korenet-production-hmac-key")

# Generate JWT token
try:
    import jwt
except ImportError:
    os.system("pip install PyJWT")
    import jwt

# Payment details
PAYMENT = {
    "beneficiary_name": "Ambient Morrison Connect",
    "beneficiary_account": "63137403232",
    "bank_code": "250655",
    "swift_bic": "FIRNZAJJ",
    "amount": 100000,
    "currency": "ZAR",
    "source_vault": "OMEGA-OMEGA-PRIME-INFINITY-UV",
}

# Generate identifiers
KORE_ID = f"KORE-TXN-{int(time.time())}-JWTAUTH"
UETR = str(uuid.uuid4())
IDEMPOTENCY_KEY = str(uuid.uuid4())
SENTINEL_TRACE = str(uuid.uuid4())

print(f"\nKoreID: {KORE_ID}")
print(f"UETR: {UETR}")
print(f"Amount: ZAR {PAYMENT['amount']:,.2f}")
print(f"Beneficiary: {PAYMENT['beneficiary_name']}")
print(f"Account: {PAYMENT['beneficiary_account']}")

# Generate superadmin JWT token
now = datetime.now(timezone.utc)
jwt_payload = {
    "sub": "superadmin",
    "name": "Bryan Maiden",
    "email": "bryan@korenet.cloud",
    "roles": ["superadmin", "vault_admin", "transfer_admin"],
    "permissions": [
        "vault:create",
        "vault:read",
        "vault:write",
        "vault:delete",
        "transfer:execute",
        "transfer:read",
        "transfer:write",
        "blockchain:production",
        "korevault.write",
        "transfers.read",
        "transfers.write",
    ],
    "iss": "korenet.cloud",
    "aud": "api.korenet.cloud",
    "iat": int(now.timestamp()),
    "exp": int((now + timedelta(hours=24)).timestamp()),
    "jti": str(uuid.uuid4()),
}

# Try different key formats
jwt_token = None
for key_format in [
    JWT_SECRET,
    JWT_SECRET.encode(),
    base64.b64decode(JWT_SECRET) if JWT_SECRET else b"",
]:
    try:
        if isinstance(key_format, str):
            key_format = key_format.encode()
        jwt_token = jwt.encode(jwt_payload, key_format, algorithm="HS256")
        print(f"JWT Token generated successfully")
        break
    except Exception as e:
        continue

if not jwt_token:
    print("Failed to generate JWT token, using environment token")
    jwt_token = os.getenv("JWT_BEARER", "")

# Build nostro-transfer payload
payload = {
    "sourceVaultId": PAYMENT["source_vault"],
    "destinationVaultId": f"FNB-AMBIENT-MORRISON-{PAYMENT['beneficiary_account']}",
    "amount": PAYMENT["amount"],
    "currency": PAYMENT["currency"],
    "transferType": "nostro_to_bank",
    "priority": "IMMEDIATE",
    "settlementMode": "T0_REAL_TIME",
    "reference": KORE_ID,
    "authorizedSigners": ["bryan-maiden", "general-benjii"],
    "generateSwiftMT103": True,
    "enableAuditTrail": True,
    "complianceLevel": "ENHANCED",
    "beneficiaryCountry": "SOUTH AFRICA",
}

# Generate LICK signature
timestamp = str(int(time.time() * 1000))
body_json = json.dumps(payload, separators=(",", ":"))
canonical = body_json + "\n" + timestamp

try:
    key_bytes = base64.b64decode(LICK_KEY)
except:
    key_bytes = LICK_KEY.encode()

signature = hmac.new(key_bytes, canonical.encode(), hashlib.sha256).hexdigest()

# Headers with JWT and LICK
headers = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {jwt_token}",
    "x-lick-ts": timestamp,
    "x-lick-sig": signature,
    "x-sentinel-trace": SENTINEL_TRACE,
    "idempotency_key": IDEMPOTENCY_KEY,
    "X-KoreNet-Client": "payment-executor/v1.0",
}

print(f"\nLICK Timestamp: {timestamp}")
print(f"LICK Signature: {signature[:32]}...")

# API base URL
API_BASE = "https://api.korenet.cloud/api"

results = {
    "kore_id": KORE_ID,
    "uetr": UETR,
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "payment": PAYMENT,
    "jwt_generated": jwt_token is not None,
    "endpoints_tried": [],
}

# Try nostro-transfer endpoint
print(f"\n{'=' * 60}")
print(f"Executing nostro-transfer with JWT + LICK authentication")
print("=" * 60)

try:
    response = requests.post(
        f"{API_BASE}/transfer/nostro-transfer",
        json=payload,
        headers=headers,
        timeout=30,
    )
    print(f"Status: {response.status_code}")
    print(f"Response: {response.text[:500]}")

    results["nostro_transfer"] = {
        "status": response.status_code,
        "response": response.text[:1000],
    }

    if response.status_code == 200:
        try:
            resp_json = response.json()
            if resp_json.get("success"):
                print(f"\n*** NOSTRO-TRANSFER SUCCESS! ***")
                results["success"] = True
                results["response"] = resp_json
        except:
            pass
except Exception as e:
    print(f"Error: {e}")
    results["nostro_transfer"] = {"error": str(e)}

# Save results
output_file = (
    f"fnb_100k_jwt_keyvault_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
)
with open(output_file, "w") as f:
    json.dump(results, f, indent=2)

print(f"\n{'=' * 60}")
print(f"Results saved to: {output_file}")
print("=" * 60)
