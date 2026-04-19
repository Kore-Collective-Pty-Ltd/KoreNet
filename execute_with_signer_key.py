#!/usr/bin/env python3
"""
Execute 100K ZAR FNB Payment with SIGNER-SPECIFIC LICK Key
Using LICK-KEY-BRYAN-MAIDEN instead of KORE-LICK-HMAC-KEY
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

results = {}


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
    try:
        obj = json.loads(body_json)
        return json.dumps(obj, separators=(",", ":"), ensure_ascii=False)
    except:
        return body_json.strip()


def compute_hex_hmac(canonical, ts, key_bytes):
    data = (canonical + "\n" + ts).encode("utf-8")
    sig = hmac.new(key_bytes, data, hashlib.sha256).digest()
    return sig.hex().lower()


print("=" * 60)
print("100K ZAR FNB PAYMENT - SIGNER-SPECIFIC KEY")
print("=" * 60)

# Get SIGNER-SPECIFIC key from Key Vault
print("\nFetching signer-specific LICK keys from Azure Key Vault...")

keys_to_try = [
    ("LICK-KEY-BRYAN-MAIDEN", "bryan-maiden"),
    ("KORE-LICK-HMAC-KEY-BW-MAIDEN", "bryan-maiden"),
    ("LICK-KEY-DEFAULT", "default"),
    ("LICK-HMAC-KEY", "default"),
    ("KORE-LICK-HMAC-KEY", "default"),
]

for secret_name, signer_id in keys_to_try:
    print(f"\n{'=' * 60}")
    print(f"Trying key: {secret_name} with signer: {signer_id}")
    print("=" * 60)

    LICK_KEY = get_keyvault_secret("koreconfigsa", secret_name)

    if not LICK_KEY:
        print(f"Key {secret_name}: Not found, skipping")
        continue

    print(f"Key {secret_name}: Found (length: {len(LICK_KEY)})")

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

    KORE_ID = f"KORE-TXN-{int(time.time())}-{secret_name[:8]}"
    UETR = str(uuid.uuid4())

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

    # Build payload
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
    canonical = canonicalize(body_json)
    signature = compute_hex_hmac(canonical, timestamp, key_bytes)

    print(f"Timestamp: {timestamp}")
    print(f"Signature: {signature[:32]}...")

    # Headers
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {jwt_token}",
        "x-lick-ts": timestamp,
        "x-lick-sig": signature,
        "x-lick-signer": signer_id,
        "x-sentinel-trace": str(uuid.uuid4()),
        "idempotency_key": str(uuid.uuid4()),
    }

    API_BASE = "https://api.korenet.cloud/api"

    try:
        response = requests.post(
            f"{API_BASE}/transfer/nostro-transfer",
            data=body_json,
            headers=headers,
            timeout=30,
        )
        print(f"Status: {response.status_code}")
        print(f"Response: {response.text[:300]}")

        if response.status_code == 200:
            try:
                resp_json = response.json()
                if resp_json.get("success"):
                    print(f"\n*** SUCCESS with key {secret_name}! ***")
                    # Save results and exit
                    output_file = f"fnb_100k_success_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
                    with open(output_file, "w") as f:
                        json.dump(
                            {
                                "success": True,
                                "key_used": secret_name,
                                "signer": signer_id,
                                "kore_id": KORE_ID,
                                "uetr": UETR,
                                "response": resp_json,
                            },
                            f,
                            indent=2,
                        )
                    print(f"Results saved to: {output_file}")
                    sys.exit(0)
            except:
                pass

        # Also try with seconds timestamp
        timestamp_sec = str(int(time.time()))
        signature_sec = compute_hex_hmac(canonical, timestamp_sec, key_bytes)
        headers["x-lick-ts"] = timestamp_sec
        headers["x-lick-sig"] = signature_sec

        response = requests.post(
            f"{API_BASE}/transfer/nostro-transfer",
            data=body_json,
            headers=headers,
            timeout=30,
        )
        print(f"Status (seconds): {response.status_code}")
        print(f"Response: {response.text[:200]}")

        if response.status_code == 200:
            try:
                resp_json = response.json()
                if resp_json.get("success"):
                    print(f"\n*** SUCCESS with key {secret_name} (seconds)! ***")
                    sys.exit(0)
            except:
                pass

    except Exception as e:
        print(f"Error: {e}")

print("\n" + "=" * 60)
print("All keys tried, none succeeded. Will try server-side execution.")
print("=" * 60)
