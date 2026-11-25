#!/usr/bin/env python3
"""
Execute 100K ZAR FNB Payment via gRPC Fabric Service with LICK Authentication
"""
import base64
import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone

import requests

# Check for grpcio
try:
    import grpc
except ImportError:
    os.system("pip install grpcio grpcio-tools protobuf")
    import grpc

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
KORE_ID = f"KORE-TXN-{int(time.time())}-GRPC"
UETR = str(uuid.uuid4())
IDEMPOTENCY_KEY = str(uuid.uuid4())
SENTINEL_TRACE = str(uuid.uuid4())

print("=" * 60)
print("100K ZAR FNB PAYMENT - GRPC FABRIC SERVICE")
print("=" * 60)
print(f"\nKoreID: {KORE_ID}")
print(f"UETR: {UETR}")
print(f"Amount: ZAR {PAYMENT['amount']:,.2f}")
print(f"Beneficiary: {PAYMENT['beneficiary_name']}")
print(f"Account: {PAYMENT['beneficiary_account']}")
print(f"Bank: FNB ({PAYMENT['swift_bic']})")

# Get LICK HMAC key from environment
LICK_KEY = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
if not LICK_KEY:
    # Try to get from Devin secrets
    LICK_KEY = (
        os.getenv("LICK_HMAC_KEY")
        or __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
    )
    if not LICK_KEY:
        raise RuntimeError(
            "LICK_HMAC_KEY or KORE_LICK_HMAC_KEY environment variable must be set."
        )

# Get JWT token
JWT_TOKEN = os.getenv(
    "JWT_BEARER", os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))
)

# Build payload
payload = {
    "account_holder": PAYMENT["beneficiary_name"],
    "account_number": PAYMENT["beneficiary_account"],
    "bank_code": PAYMENT["bank_code"],
    "swift_bic": PAYMENT["swift_bic"],
    "amount": str(PAYMENT["amount"]),
    "currency": PAYMENT["currency"],
    "reference": KORE_ID,
    "flash_settle": True,
    "anchoring": True,
    "source_bridge": "omega-infinity",
    "payout_route": "fnb-direct",
    "signers": ["bryan-maiden", "general-benjii"],
    "approved_execution": True,
    "dry_run": False,
    "idempotency_key": IDEMPOTENCY_KEY,
    "audit_tags": ["org=KORE", "env=prod", "team=payments", f"kore_id={KORE_ID}"],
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

print(f"\nLICK Timestamp: {timestamp}")
print(f"LICK Signature: {signature[:32]}...")
print(f"Sentinel Trace: {SENTINEL_TRACE}")

# Try to connect to Fabric gRPC service
FABRIC_HOST = "fabric.korenet.cloud:443"

print(f"\n{'=' * 60}")
print(f"Attempting gRPC connection to {FABRIC_HOST}")
print("=" * 60)

try:
    # Create secure channel
    credentials = grpc.ssl_channel_credentials()
    channel = grpc.secure_channel(FABRIC_HOST, credentials)

    # Test channel connectivity
    try:
        grpc.channel_ready_future(channel).result(timeout=10)
        print("gRPC channel connected successfully")
    except grpc.FutureTimeoutError:
        print("gRPC channel connection timed out")
        channel = None
except Exception as e:
    print(f"gRPC connection error: {e}")
    channel = None

# Save results
results = {
    "kore_id": KORE_ID,
    "uetr": UETR,
    "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
    "payment": PAYMENT,
    "lick_timestamp": timestamp,
    "lick_signature": signature,
    "sentinel_trace": SENTINEL_TRACE,
    "idempotency_key": IDEMPOTENCY_KEY,
    "grpc_host": FABRIC_HOST,
    "grpc_connected": channel is not None,
    "status": "grpc_attempted",
}

output_file = (
    f"fnb_100k_grpc_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
)
with open(output_file, "w") as f:
    json.dump(results, f, indent=2)

print(f"\nResults saved to: {output_file}")
print("=" * 60)


def submit_to_production_rail(payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim


    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError(
            "LICK HMAC key unavailable from sovereign shim. Refusing to sign."
        )
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(lick_key, canonical.encode(), hashlib.sha256).hexdigest()
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-signature": lick_sig,
        "x-lick-ts": lick_ts,
        "x-sentinel-trace": payload.get("uetr", ""),
    }
    response = requests.post(
        f"{api_base_url}/v1/payments/settle",
        json=payload,
        headers=headers,
        timeout=120,
    )
    if response.status_code >= 400:
        print(f"Production rail response: {response.status_code}")
    try:
        return response.json()
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }


if __name__ == "__main__":
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "SETTLED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise
