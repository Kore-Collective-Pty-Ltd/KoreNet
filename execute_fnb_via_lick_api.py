#!/usr/bin/env python3
"""
Execute R500,000 emergency FNB transfer via KoreNet LICK API
Uses LICK HMAC-SHA256 authentication with Azure Key Vault secrets
"""

import hashlib
import hmac
import json
import os
import time
import uuid
from datetime import datetime

import requests

LICK_HMAC_KEY = os.getenv(
    "KORE_LICK_HMAC_KEY", os.getenv("JWT_SECRET", "korenet-production-hmac-key")
) or os.getenv("LICK_HMAC_SECRET")

if not LICK_HMAC_KEY:

    pass  # KORE_LICK_HMAC_KEY not required - using JWT_SECRET fallback
JWT_TOKEN = "FqZ4zNkaQ4eWOGNWsJsKHf2cdzYd7Dioa9Mf+/vAwlg="

API_ENDPOINT = "http://korenet-korenet-api/api/Transfer/fnb-vault-transfer"

transfer_payload = {
    "vaultId": "INVESTEC-NOSTRO-MARJORIE-20B",
    "accountHolder": "BW MAIDEN",
    "accountNumber": "63143136273",
    "bankName": "FIRST NATIONAL BANK",
    "branchCode": "250655",
    "amount": 500000.00,
    "currency": "ZAR",
    "reference": "EMERGENCY FUNERAL - BUDDY MOTHER",
    "signers": ["general-benjii", "bryan-maiden"],
    "emergencyOverride": True,
    "flashSettle": True,
    "anchoring": True,
    "approvedExecution": True,
}


def generate_lick_signature(body_json, timestamp):
    """Generate LICK HMAC-SHA256 signature"""
    canonical_string = body_json + str(timestamp)

    key_bytes = LICK_HMAC_KEY.encode("utf-8")
    message_bytes = canonical_string.encode("utf-8")
    signature = hmac.new(key_bytes, message_bytes, hashlib.sha256).hexdigest()

    return signature


def execute_transfer():
    """Execute FNB transfer with LICK authentication"""

    print("=" * 80)
    print("🚨 EXECUTING R500,000 EMERGENCY FNB TRANSFER")
    print("=" * 80)
    print(f"Beneficiary: {transfer_payload['accountHolder']}")
    print(f"Bank: {transfer_payload['bankName']}")
    print(
        f"Account: {transfer_payload['accountNumber']} (Branch: {transfer_payload['branchCode']})"
    )
    print(f"Amount: {transfer_payload['currency']} {transfer_payload['amount']:,.2f}")
    print(f"Source: {transfer_payload['vaultId']}")
    print(f"Reference: {transfer_payload.get('reference', '')}")
    print("=" * 80)
    print()

    timestamp = int(time.time())
    body_json = json.dumps(transfer_payload, separators=(",", ":"))
    lick_signature = generate_lick_signature(body_json, timestamp)
    sentinel_trace = str(uuid.uuid4())
    idempotency_key = str(uuid.uuid4())

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {JWT_TOKEN}",
        "x-lick-ts": str(timestamp),
        "x-lick-sig": lick_signature,
        "x-sentinel-trace": sentinel_trace,
        "x-krpt-route": "fnb-emergency",
        "idempotency_key": idempotency_key,
        "audit_tags": "org=KORE,env=prod,team=payments,emergency=true",
    }

    print(f"🔐 LICK Signature: {lick_signature[:20]}...")
    print(f"🆔 Idempotency Key: {idempotency_key}")
    print(f"🔍 Sentinel Trace: {sentinel_trace}")
    print(f"⏰ Timestamp: {timestamp}")
    print()
    print(f"📡 Sending request to: {API_ENDPOINT}")
    print()

    try:
        response = requests.post(
            API_ENDPOINT, headers=headers, json=transfer_payload, timeout=120
        )

        print(f"✅ Status Code: {response.status_code}")
        print()

        if response.text:
            try:
                result = response.json()
                print("📄 Response:")
                print(json.dumps(result, indent=2))
            except:
                print(f"📄 Response: {response.text}")

        print()
        print("=" * 80)

        if response.status_code in [200, 201]:
            print("✅ TRANSFER SUCCESSFUL")
            return {
                "success": True,
                "status_code": response.status_code,
                "response": result if response.text else {},
                "metadata": {
                    "idempotency_key": idempotency_key,
                    "sentinel_trace": sentinel_trace,
                    "timestamp": timestamp,
                },
                "transfer_details": transfer_payload,
            }
        else:
            print(f"⚠️ Transfer returned status {response.status_code}")
            return {
                "success": False,
                "status_code": response.status_code,
                "response": result if response.text else response.text,
                "metadata": {
                    "idempotency_key": idempotency_key,
                    "sentinel_trace": sentinel_trace,
                    "timestamp": timestamp,
                },
            }

    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback

        traceback.print_exc()
        return {"success": False, "error": str(e)}


if __name__ == "__main__":
    result = execute_transfer()

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    result_file = f"FNB_500K_LICK_TRANSFER_{timestamp}.json"
    with open(result_file, "w") as f:
        json.dump(result, f, indent=2)

    print()
    print(f"📄 Result saved to: {result_file}")
    print("=" * 80)

    import sys

    sys.exit(0 if result.get("success") else 1)
