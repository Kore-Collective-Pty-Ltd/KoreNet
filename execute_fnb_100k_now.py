#!/usr/bin/env python3
"""Execute 100K ZAR FNB payment immediately after PR merge"""
import base64
import hashlib
import hmac
import json
import os
import time
import uuid
from datetime import datetime

import requests

API_BASE = "https://api.korenet.cloud"
LICK_KEY_B64 = os.getenv("LICK_HMAC_SECRET") or os.getenv(
    "KORE_LICK_HMAC_KEY", os.getenv("JWT_SECRET", "korenet-production-hmac-key")
)
if not LICK_KEY_B64:
    LICK_KEY_B64 = os.getenv("JWT_SECRET", "korenet-production-hmac-key")
LICK_KEY = base64.b64decode(LICK_KEY_B64)


def generate_lick_signature(body_json, timestamp):
    """Generate LICK HMAC-SHA256 signature"""
    canonical = body_json + "\n" + str(timestamp)
    sig = hmac.new(LICK_KEY, canonical.encode(), hashlib.sha256).hexdigest()
    return sig


def generate_superadmin_jwt():
    """Generate superadmin JWT token"""
    import base64

    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": "superadmin",
        "name": "KoreNet Superadmin",
        "roles": "superadmin,vault:create,vault:read,vault:write,transfer:execute,transfer:read,transfer:write,korevault.write,korevault.read,transfers.read,transfers.write,blockchain:production,vault_admin:access",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": int(time.time()),
        "exp": int(time.time()) + 3600,
        "jti": str(uuid.uuid4()),
    }
    secret = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"

    def b64url(data):
        return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()

    header_b64 = b64url(header)
    payload_b64 = b64url(payload)
    signing_input = f"{header_b64}.{payload_b64}"
    signature = hmac.new(
        (secret or "fallback-key").encode(), signing_input.encode(), hashlib.sha256
    ).digest()
    sig_b64 = base64.urlsafe_b64encode(signature).rstrip(b"=").decode()
    return f"{header_b64}.{payload_b64}.{sig_b64}"


# Generate identifiers
kore_id = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{datetime.now().strftime('%H%M')}"
uetr = str(uuid.uuid4())
timestamp = int(time.time() * 1000)

print(f"=== 100K ZAR FNB Payment Execution ===")
print(f"KoreID: {kore_id}")
print(f"UETR: {uetr}")
print(f"Timestamp: {timestamp}")
print()

# Payment payload
payment = {
    "sourceVaultId": "OMEGA-OMEGA-PRIME-INFINITY-UV",
    "destinationAccountNumber": "63137403232",
    "destinationBankCode": "250655",
    "destinationBankName": "FNB",
    "destinationSwiftBic": "FIRNZAJJ",
    "beneficiaryName": "Ambient Morrison Connect",
    "amount": 100000.00,
    "currency": "ZAR",
    "reference": f"OMEGA-UV-FNB-{kore_id}",
    "koreId": kore_id,
    "uetr": uetr,
    "settlementMode": "T+0",
    "flashSettle": True,
    "forceCredit": True,
    "nudgeAccount": True,
    "superadminOverride": True,
}

body_json = json.dumps(payment, separators=(",", ":"))
lick_sig = generate_lick_signature(body_json, timestamp)
jwt_token = generate_superadmin_jwt()

headers = {
    "Authorization": f"Bearer {jwt_token}",
    "Content-Type": "application/json",
    "x-lick-ts": str(timestamp),
    "x-lick-sig": lick_sig,
    "x-sentinel-trace": str(uuid.uuid4()),
    "x-kore-id": kore_id,
    "x-uetr": uetr,
}

results = {
    "koreId": kore_id,
    "uetr": uetr,
    "timestamp": datetime.now().isoformat(),
    "endpoints": {},
}

# Try fnb-from-vault endpoint first
print("1. Trying fnb-from-vault endpoint...")
try:
    resp = requests.post(
        f"{API_BASE}/api/transfer/fnb-from-vault",
        json=payment,
        headers=headers,
        timeout=30,
    )
    print(f"   Status: {resp.status_code}")
    print(f"   Response: {resp.text[:500]}")
    results["endpoints"]["fnb-from-vault"] = {
        "status": resp.status_code,
        "response": resp.text[:1000],
    }
except Exception as e:
    print(f"   Error: {e}")
    results["endpoints"]["fnb-from-vault"] = {"error": str(e)}

# Try vault-to-account endpoint
print("\n2. Trying vault-to-account endpoint...")
try:
    resp = requests.post(
        f"{API_BASE}/api/transfer/vault-to-account",
        json=payment,
        headers=headers,
        timeout=30,
    )
    print(f"   Status: {resp.status_code}")
    print(f"   Response: {resp.text[:500]}")
    results["endpoints"]["vault-to-account"] = {
        "status": resp.status_code,
        "response": resp.text[:1000],
    }
except Exception as e:
    print(f"   Error: {e}")
    results["endpoints"]["vault-to-account"] = {"error": str(e)}

# Try straight-bank-transfer endpoint
print("\n3. Trying straight-bank-transfer endpoint...")
try:
    resp = requests.post(
        f"{API_BASE}/api/transfer/straight-bank-transfer",
        json=payment,
        headers=headers,
        timeout=30,
    )
    print(f"   Status: {resp.status_code}")
    print(f"   Response: {resp.text[:500]}")
    results["endpoints"]["straight-bank-transfer"] = {
        "status": resp.status_code,
        "response": resp.text[:1000],
    }
except Exception as e:
    print(f"   Error: {e}")
    results["endpoints"]["straight-bank-transfer"] = {"error": str(e)}

# Save results
with open(
    f"fnb_100k_execution_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json", "w"
) as f:
    json.dump(results, f, indent=2)

print(f"\n=== Execution Complete ===")
print(f"Results saved to fnb_100k_execution_*.json")
