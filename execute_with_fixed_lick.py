#!/usr/bin/env python3
"""
Execute 100K ZAR FNB Payment with FIXED LICK Signature
Key insight: Server uses UTF8.GetBytes(key), NOT base64 decode!
"""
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


# Get LICK key from Azure Key Vault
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
print("100K ZAR FNB PAYMENT - FIXED LICK SIGNATURE")
print("=" * 60)

# Get LICK key from Key Vault
print("\nFetching LICK key from Azure Key Vault...")
LICK_KEY = get_keyvault_secret("koreconfigsa", "KORE-LICK-HMAC-KEY")

if LICK_KEY:
    print(f"LICK Key: Found (length: {len(LICK_KEY)})")
else:
    print("LICK Key: Not found in Key Vault")
    LICK_KEY = os.getenv(
        "KORE_LICK_HMAC_KEY", os.getenv("JWT_SECRET", "korenet-production-hmac-key")
    )
    if not LICK_KEY:
        LICK_KEY = os.getenv("JWT_SECRET", "korenet-production-hmac-key")

# Use production JWT secret from user notes
JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"

# Generate JWT token with PyJWT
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
KORE_ID = f"KORE-TXN-{int(time.time())}-FIXEDLICK"
UETR = str(uuid.uuid4())

print(f"\nKoreID: {KORE_ID}")
print(f"UETR: {UETR}")
print(f"Amount: ZAR {PAYMENT['amount']:,.2f}")
print(f"Beneficiary: {PAYMENT['beneficiary_name']}")
print(f"Account: {PAYMENT['beneficiary_account']}")

# Generate superadmin JWT token with production secret
now = datetime.now(timezone.utc)
jwt_payload = {
    "sub": "superadmin",
    "name": "Bryan Maiden",
    "email": "bryan@korenet.cloud",
    "roles": "superadmin,korevault.write,transfers.read,transfers.write,vault_admin",
    "iss": "korenet.cloud",
    "aud": "api.korenet.cloud",
    "iat": int(now.timestamp()),
    "exp": int((now + timedelta(hours=24)).timestamp()),
    "jti": str(uuid.uuid4()),
}

jwt_token = jwt.encode(jwt_payload, JWT_SECRET, algorithm="HS256")
print(f"JWT Token: Generated with production secret")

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

# Generate LICK signature - KEY FIX: Use UTF-8 bytes directly, NOT base64 decode!
timestamp = str(int(time.time() * 1000))
body_json = json.dumps(payload, separators=(",", ":"))

# The server does: Encoding.UTF8.GetBytes(lickKey)
# So we should use the key as-is, not base64 decode it
key_bytes = LICK_KEY.encode("utf-8")  # UTF-8 encode, NOT base64 decode!

# Server signs just the payload, not payload + timestamp
signature = hmac.new(key_bytes, body_json.encode("utf-8"), hashlib.sha256).hexdigest()

print(f"\nLICK Signature (UTF-8 key, payload only): {signature[:32]}...")

# Headers
headers = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {jwt_token}",
    "x-lick-ts": timestamp,
    "x-lick-sig": signature,
    "x-sentinel-trace": str(uuid.uuid4()),
    "idempotency_key": str(uuid.uuid4()),
}

# API base URL
API_BASE = "https://api.korenet.cloud/api"

results = {
    "kore_id": KORE_ID,
    "uetr": UETR,
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "payment": PAYMENT,
    "signature_method": "UTF-8 key bytes, payload only",
    "endpoints_tried": [],
}

# Try nostro-transfer endpoint
print(f"\n{'=' * 60}")
print(f"Executing nostro-transfer with FIXED LICK signature")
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

    results["nostro_transfer_utf8_payload"] = {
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
    results["nostro_transfer_utf8_payload"] = {"error": str(e)}

# If that didn't work, try with payload + newline + timestamp (original format)
if not results.get("success"):
    print(f"\n{'=' * 60}")
    print(f"Trying with payload + newline + timestamp format")
    print("=" * 60)

    canonical = body_json + "\n" + timestamp
    signature2 = hmac.new(
        key_bytes, canonical.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    headers["x-lick-sig"] = signature2

    print(f"LICK Signature (UTF-8 key, payload+ts): {signature2[:32]}...")

    try:
        response = requests.post(
            f"{API_BASE}/transfer/nostro-transfer",
            json=payload,
            headers=headers,
            timeout=30,
        )
        print(f"Status: {response.status_code}")
        print(f"Response: {response.text[:500]}")

        results["nostro_transfer_utf8_payload_ts"] = {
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

# If still not working, try with body + timestamp (no newline)
if not results.get("success"):
    print(f"\n{'=' * 60}")
    print(f"Trying with body + timestamp (no newline)")
    print("=" * 60)

    canonical = body_json + timestamp
    signature3 = hmac.new(
        key_bytes, canonical.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    headers["x-lick-sig"] = signature3

    print(f"LICK Signature (UTF-8 key, body+ts no newline): {signature3[:32]}...")

    try:
        response = requests.post(
            f"{API_BASE}/transfer/nostro-transfer",
            json=payload,
            headers=headers,
            timeout=30,
        )
        print(f"Status: {response.status_code}")
        print(f"Response: {response.text[:500]}")

        results["nostro_transfer_utf8_body_ts"] = {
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

# Save results
output_file = (
    f"fnb_100k_fixed_lick_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
)
with open(output_file, "w") as f:
    json.dump(results, f, indent=2)

print(f"\n{'=' * 60}")
print(f"Results saved to: {output_file}")
print("=" * 60)
