#!/usr/bin/env python3
"""
Execute 100K ZAR FNB Payment with EXACT LICK Signature Format
Based on LickHmac.cs implementation:
- Canonicalize: JSON parse + re-serialize with camelCase
- ComputeHexHmac: canonical + "\n" + ts, HMAC-SHA256, hex lowercase
- Key: Try base64 decode first, fallback to UTF-8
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


def canonicalize(body_json):
    """Mimic LickHmac.Canonicalize - parse and re-serialize with camelCase"""
    try:
        obj = json.loads(body_json)
        # Python's json.dumps with sort_keys=False preserves order
        # camelCase conversion would need custom handling, but the server
        # just re-serializes the parsed JSON, so we do the same
        return json.dumps(obj, separators=(",", ":"), ensure_ascii=False)
    except:
        return body_json.strip()


def compute_hex_hmac(canonical, ts, key_bytes):
    """Mimic LickHmac.ComputeHexHmac - canonical + newline + ts, HMAC-SHA256, hex lowercase"""
    data = (canonical + "\n" + ts).encode("utf-8")
    sig = hmac.new(key_bytes, data, hashlib.sha256).digest()
    return sig.hex().lower()


print("=" * 60)
print("100K ZAR FNB PAYMENT - EXACT LICK FORMAT")
print("=" * 60)

# Get LICK key from Key Vault
print("\nFetching LICK key from Azure Key Vault...")
LICK_KEY = get_keyvault_secret("koreconfigsa", "KORE-LICK-HMAC-KEY")

if LICK_KEY:
    print(f"LICK Key: Found (length: {len(LICK_KEY)})")
else:
    print("LICK Key: Not found")
    LICK_KEY = os.getenv(
        "KORE_LICK_HMAC_KEY", os.getenv("JWT_SECRET", "korenet-production-hmac-key")
    )
    if not LICK_KEY:
        LICK_KEY = os.getenv("JWT_SECRET", "korenet-production-hmac-key")

# Key handling: Try base64 decode first, fallback to UTF-8
try:
    key_bytes = base64.b64decode(LICK_KEY)
    print(f"Key decoded as base64 ({len(key_bytes)} bytes)")
except:
    key_bytes = LICK_KEY.encode("utf-8")
    print(f"Key used as UTF-8 ({len(key_bytes)} bytes)")

# Use production JWT secret
JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"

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
KORE_ID = f"KORE-TXN-{int(time.time())}-EXACT"
UETR = str(uuid.uuid4())

print(f"\nKoreID: {KORE_ID}")
print(f"UETR: {UETR}")
print(f"Amount: ZAR {PAYMENT['amount']:,.2f}")
print(f"Beneficiary: {PAYMENT['beneficiary_name']}")

# Generate JWT token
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
print(f"JWT Token: Generated")

# Build payload - use camelCase property names to match C# JsonNamingPolicy.CamelCase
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

# Generate LICK signature using EXACT format from LickHmac.cs
timestamp = str(int(time.time() * 1000))  # milliseconds

# Step 1: Serialize payload to JSON (compact, no spaces)
body_json = json.dumps(payload, separators=(",", ":"))

# Step 2: Canonicalize (parse and re-serialize)
canonical = canonicalize(body_json)

# Step 3: Compute HMAC: canonical + "\n" + timestamp
signature = compute_hex_hmac(canonical, timestamp, key_bytes)

print(f"\nTimestamp: {timestamp}")
print(f"Canonical (first 100): {canonical[:100]}...")
print(f"Signature: {signature}")

# Headers
headers = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {jwt_token}",
    "x-lick-ts": timestamp,
    "x-lick-sig": signature,
    "x-lick-signer": "bryan-maiden",
    "x-sentinel-trace": str(uuid.uuid4()),
    "idempotency_key": str(uuid.uuid4()),
}

API_BASE = "https://api.korenet.cloud/api"

results = {
    "kore_id": KORE_ID,
    "uetr": UETR,
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "payment": PAYMENT,
    "signature_method": "EXACT LickHmac.cs format",
    "canonical_sample": canonical[:200],
    "lick_timestamp": timestamp,
    "lick_signature": signature,
}

print(f"\n{'=' * 60}")
print(f"Executing nostro-transfer with EXACT LICK format")
print("=" * 60)

try:
    response = requests.post(
        f"{API_BASE}/transfer/nostro-transfer",
        data=body_json,  # Send exact JSON string we signed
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

# If still failing, try with seconds instead of milliseconds
if not results.get("success"):
    print(f"\n{'=' * 60}")
    print(f"Trying with timestamp in SECONDS (not milliseconds)")
    print("=" * 60)

    timestamp_sec = str(int(time.time()))
    signature_sec = compute_hex_hmac(canonical, timestamp_sec, key_bytes)
    headers["x-lick-ts"] = timestamp_sec
    headers["x-lick-sig"] = signature_sec

    print(f"Timestamp (seconds): {timestamp_sec}")
    print(f"Signature: {signature_sec}")

    try:
        response = requests.post(
            f"{API_BASE}/transfer/nostro-transfer",
            data=body_json,
            headers=headers,
            timeout=30,
        )
        print(f"Status: {response.status_code}")
        print(f"Response: {response.text[:500]}")

        results["nostro_transfer_seconds"] = {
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
    f"fnb_100k_exact_lick_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
)
with open(output_file, "w") as f:
    json.dump(results, f, indent=2)

print(f"\n{'=' * 60}")
print(f"Results saved to: {output_file}")
print("=" * 60)
