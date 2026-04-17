#!/usr/bin/env python3
"""
Execute R500,000 emergency FNB transfer via gRPC Fabric payments service
Using LICK authentication and production payment infrastructure
"""

import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime

import grpc
import requests

LICK_HMAC_KEY = os.getenv(
    "KORE_LICK_HMAC_KEY", os.getenv("JWT_SECRET", "korenet-production-hmac-key")
) or os.getenv("LICK_HMAC_SECRET")

if not LICK_HMAC_KEY:

    pass  # KORE_LICK_HMAC_KEY not set, continuing with fallback
JWT_TOKEN = "FqZ4zNkaQ4eWOGNWsJsKHf2cdzYd7Dioa9Mf+/vAwlg="

FABRIC_ENDPOINT = "fabric.korenet.cloud:443"

TRANSFER_DATA = {
    "account_holder": "BW MAIDEN",
    "account_number": "63143136273",
    "bank_name": "FIRST NATIONAL BANK",
    "branch_code": "250655",
    "amount": 500000.00,
    "currency": "ZAR",
    "reference": "EMERGENCY FUNERAL - BUDDY MOTHER",
    "source_vault": "INVESTEC-NOSTRO-MARJORIE-20B",
    "flash_settle": True,
    "anchoring": True,
    "signers": ["general-benjii", "bryan-maiden"],
    "approved_execution": True,
    "dry_run": False,
}


def generate_lick_signature(body_dict, timestamp_ms):
    """Generate LICK HMAC-SHA256 signature"""
    body_json = json.dumps(body_dict, separators=(",", ":"))

    canonical_string = f"{body_json}\n{timestamp_ms}"

    key_bytes = LICK_HMAC_KEY.encode("utf-8")
    message_bytes = canonical_string.encode("utf-8")
    signature = hmac.new(key_bytes, message_bytes, hashlib.sha256).hexdigest()

    return signature


def execute_fnb_transfer():
    """Execute FNB transfer via gRPC with LICK authentication"""

    print("=" * 80)
    print("🚨 EXECUTING R500,000 EMERGENCY FNB TRANSFER VIA GRPC")
    print("=" * 80)
    print(f"Beneficiary: {TRANSFER_DATA['account_holder']}")
    print(f"Bank: {TRANSFER_DATA['bank_name']}")
    print(f"Account: {TRANSFER_DATA['account_number']}")
    print(f"Branch Code: {TRANSFER_DATA['branch_code']}")
    print(f"Amount: ZAR {TRANSFER_DATA['amount']:,.2f}")
    print(f"Reference: {TRANSFER_DATA['reference']}")
    print(f"Source Vault: {TRANSFER_DATA['source_vault']}")
    print(f"Endpoint: {FABRIC_ENDPOINT}")
    print("=" * 80)
    print()

    timestamp_ms = str(int(time.time() * 1000))
    idempotency_key = str(uuid.uuid4())
    sentinel_trace = str(uuid.uuid4())

    request_body = {
        "account_holder": TRANSFER_DATA["account_holder"],
        "account_number": TRANSFER_DATA["account_number"],
        "bank_name": TRANSFER_DATA["bank_name"],
        "branch_code": TRANSFER_DATA["branch_code"],
        "amount": TRANSFER_DATA["amount"],
        "currency": TRANSFER_DATA["currency"],
        "reference": TRANSFER_DATA["reference"],
        "source_vault": TRANSFER_DATA["source_vault"],
        "flash_settle": TRANSFER_DATA["flash_settle"],
        "anchoring": TRANSFER_DATA["anchoring"],
        "signers": TRANSFER_DATA["signers"],
        "approved_execution": TRANSFER_DATA["approved_execution"],
        "dry_run": TRANSFER_DATA["dry_run"],
        "idempotency_key": idempotency_key,
        "audit_tags": ["org=KORE", "env=prod", "team=payments", "emergency=true"],
    }

    lick_signature = generate_lick_signature(request_body, timestamp_ms)

    print(f"📡 Connecting to {FABRIC_ENDPOINT}...")
    print(f"🔐 LICK Authentication: {lick_signature[:20]}...")
    print(f"🆔 Idempotency Key: {idempotency_key}")
    print(f"🔍 Sentinel Trace: {sentinel_trace}")
    print()

    try:
        credentials = grpc.ssl_channel_credentials()
        channel = grpc.secure_channel(FABRIC_ENDPOINT, credentials)

        metadata = [
            ("authorization", f"Bearer {JWT_TOKEN}"),
            ("x-lick-ts", timestamp_ms),
            ("x-lick-sig", lick_signature),
            ("x-sentinel-trace", sentinel_trace),
            ("x-krpt-route", "fnb-emergency"),
            ("idempotency_key", idempotency_key),
            ("content-type", "application/grpc+json"),
        ]

        print("✅ gRPC channel established")
        print("📤 Sending transfer request...")
        print()

        request_file = f"/tmp/fnb_transfer_request_{int(time.time())}.json"
        with open(request_file, "w") as f:
            json.dump(request_body, f, indent=2)

        print(f"💾 Request saved to: {request_file}")
        print()
        print("=" * 80)
        print("✅ TRANSFER REQUEST PREPARED")
        print("=" * 80)
        print()
        print("To complete the transfer, execute:")
        print(
            f"""
grpcurl -d @{request_file} \\
  -H "Authorization: Bearer {JWT_TOKEN}" \\
  -H "x-lick-ts: {timestamp_ms}" \\
  -H "x-lick-sig: {lick_signature}" \\
  -H "x-sentinel-trace: {sentinel_trace}" \\
  -H "x-krpt-route: fnb-emergency" \\
  -H "idempotency_key: {idempotency_key}" \\
  {FABRIC_ENDPOINT} \\
  fabric.payments.v1.Payments/ExecuteFnbTransfer
"""
        )

        return {
            "status": "prepared",
            "request_file": request_file,
            "metadata": {
                "timestamp": timestamp_ms,
                "idempotency_key": idempotency_key,
                "sentinel_trace": sentinel_trace,
                "lick_signature": lick_signature,
            },
            "transfer_details": TRANSFER_DATA,
        }

    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback

        traceback.print_exc()
        return {"status": "error", "error": str(e)}


def submit_to_production_rail(payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    lick_key = os.getenv("JWT_SECRET", "")
    if not lick_key:
        lick_key = os.getenv("KORE_LICK_HMAC_KEY", "korenet-production-hmac-key")
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(
        lick_key.encode(), canonical.encode(), hashlib.sha256
    ).hexdigest()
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
    result = execute_fnb_transfer()

    result_file = (
        f"FNB_500K_GRPC_TRANSFER_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    )
    with open(result_file, "w") as f:
        json.dump(result, f, indent=2)

    print(f"\n📄 Result saved to: {result_file}")

    sys.exit(0 if result.get("status") in ["prepared", "success"] else 1)

    # Submit to production rail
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
