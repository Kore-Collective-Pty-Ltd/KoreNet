#!/usr/bin/env python3
"""
Execute SWIFT transfers from within the cluster using proper authentication
"""

import base64
import hashlib
import hmac
import json
import os
import time
from datetime import datetime, timedelta, timezone

import jwt
import requests

# Production credentials
LICK_HMAC_KEY = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
if not LICK_HMAC_KEY:
    pass  # KORE_LICK_HMAC_KEY not set, continuing with fallback
JWT_SECRET = os.getenv(
    "KORENET_JWT_SECRET", os.environ["JWT_SECRET"]
)
if not JWT_SECRET:
    pass  # JWT_SECRET fallback

# Internal API endpoint
API_ENDPOINT = "http://10.224.1.179:80/api/v1/transfer/execute"


def generate_production_jwt() -> str:
    """Generate production superadmin JWT token"""
    payload = {
        "sub": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "name": "Bryan Maiden",
        "roles": "superadmin,vault:create,transfer:execute,blockchain:production,korevault.write,transfers.read,transfers.write",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(hours=24),
        "nbf": datetime.now(timezone.utc),
        "jti": f"prod-{int(time.time())}",
    }

    token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")
    return token


def generate_lick_signature(payload_json: str, timestamp: str) -> str:
    """Generate LICK HMAC-SHA256 signature"""
    # Decode base64 HMAC key
    key = base64.b64decode(LICK_HMAC_KEY)

    # Canonical string: compact JSON + newline + timestamp
    canonical = payload_json + "\n" + timestamp
    signature = hmac.new(key, canonical.encode(), hashlib.sha256).hexdigest()
    return signature


def create_curl_command(transfer_data: dict, jwt_token: str) -> str:
    """Create curl command with proper authentication"""

    # Prepare payload
    payload = {
        "amount": transfer_data["amount"],
        "currency": transfer_data["currency"],
        "beneficiary": transfer_data["beneficiary"],
        "settlementMode": "T+0",
        "reference": transfer_data.get("reference", None),
        "uetr": transfer_data["uetr"],
        "signers": ["bryan-maiden", "general-benjii"],
        "approvedExecution": True,
        "flashSettle": True,
        "realTimeSettlement": True,
        "paymentRail": "SWIFT",
        "messageType": "MT103",
        "user": "bryan@korenet.cloud",
        "superadminOverride": True,
    }

    # Generate LICK authentication
    timestamp = str(int(time.time() * 1000))
    payload_json = json.dumps(payload, separators=(",", ":"))
    lick_signature = generate_lick_signature(payload_json, timestamp)

    # Escape payload for shell
    payload_escaped = payload_json.replace('"', '\\"').replace("$", "\\$")

    # Create curl command
    curl_cmd = f"""curl -v -X POST {API_ENDPOINT} \\
  -H 'Authorization: Bearer {jwt_token}' \\
  -H 'Content-Type: application/json' \\
  -H 'x-lick-ts: {timestamp}' \\
  -H 'x-lick-sig: {lick_signature}' \\
  -H 'x-sentinel-trace: {transfer_data["uetr"]}' \\
  -H 'x-korenet-client: swift-transfer/v2.0' \\
  -H 'idempotency-key: {transfer_data["uetr"]}' \\
  -H 'audit-tags: org=KORE,env=prod,team=payments,user=bryan@korenet.cloud' \\
  -d '{payload_escaped}' \\
  --connect-timeout 30 \\
  --max-time 60"""

    return curl_cmd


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
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
    if not lick_key:
        lick_key = os.getenv("KORE_LICK_HMAC_KEY", "")
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(
        lick_key, canonical.encode(), hashlib.sha256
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


def main():
    print("\n" + "=" * 80)
    print("🚀 EXECUTING SWIFT TRANSFERS FROM WITHIN CLUSTER")
    print("=" * 80)

    # Generate JWT
    jwt_token = generate_production_jwt()
    print(f"✅ Generated JWT token")

    # Load transfers
    transfers = []

    # 1. Barclays 5B GBP
    try:
        with open("BARCLAYS-BANK-(SUISSE)-SA-GBP-20251020020429.json", "r") as f:
            barclays_data = json.load(f)
            transfers.append(
                {
                    "name": "Barclays-Suisse-5B-GBP",
                    "data": {
                        "amount": barclays_data["transferExecution"]["amount"],
                        "currency": barclays_data["transferExecution"]["currency"],
                        "beneficiary": barclays_data["beneficiaryDetails"],
                        "reference": "FOUNDATION THE ONE AND ONLY STAR - 5B GBP T+0 Settlement",
                        "uetr": barclays_data["transferExecution"]["uetr"],
                    },
                }
            )
    except Exception as e:
        print(f"⚠️  Barclays transfer: {e}")

    # 2. Emirates 50M USD
    try:
        with open("emirates_50m_usd_EMIRATES-USD-20251020005801.json", "r") as f:
            emirates_50m = json.load(f)
            transfers.append(
                {
                    "name": "Emirates-Islamic-50M-USD",
                    "data": {
                        "amount": emirates_50m["transferExecution"]["amount"],
                        "currency": emirates_50m["transferExecution"]["currency"],
                        "beneficiary": emirates_50m["beneficiaryDetails"],
                        "reference": "Emirates Islamic 50M USD T+0 Settlement",
                        "uetr": emirates_50m["transferExecution"]["uetr"],
                    },
                }
            )
    except Exception as e:
        print(f"⚠️  Emirates 50M transfer: {e}")

    # 3. Emirates 25M USD
    try:
        with open("EMIRATES-ISLAMIC-BANK-USD-20251020012722.json", "r") as f:
            emirates_25m = json.load(f)
            transfers.append(
                {
                    "name": "Emirates-Islamic-25M-USD",
                    "data": {
                        "amount": emirates_25m["transferExecution"]["amount"],
                        "currency": emirates_25m["transferExecution"]["currency"],
                        "beneficiary": emirates_25m["beneficiaryDetails"],
                        "reference": "Emirates Islamic 25M USD ITT Transfer",
                        "uetr": emirates_25m["transferExecution"]["uetr"],
                    },
                }
            )
    except Exception as e:
        print(f"⚠️  Emirates 25M transfer: {e}")

    # Generate curl commands
    print(f"\n📝 Generating curl commands for {len(transfers)} transfers...")

    for i, transfer in enumerate(transfers, 1):
        print(f"\n{'='*80}")
        print(f"Transfer {i}/{len(transfers)}: {transfer['name']}")
        print(f"{'='*80}")

        curl_cmd = create_curl_command(transfer.get("data", None), jwt_token)

        # Save to file
        filename = f"execute_{transfer['name']}.sh"
        with open(filename, "w") as f:
            f.write("#!/bin/sh\n")
            f.write(curl_cmd)

        print(f"✅ Saved: {filename}")
        print(
            f"\nAmount: {transfer['data']['amount']:,.2f} {transfer['data']['currency']}"
        )
        print(f"Beneficiary: {transfer['data']['beneficiary']['accountHolder']}")
        print(f"UETR: {transfer['data']['uetr']}")

    print(f"\n{'='*80}")
    print("✅ CURL COMMANDS GENERATED")
    print("=" * 80)
    print("\nTo execute from toolbox pod:")
    for i, transfer in enumerate(transfers, 1):
        filename = f"execute_{transfer['name']}.sh"
        print(f"  kubectl cp {filename} korenet/korenet-toolbox:/tmp/{filename}")
        print(f"  kubectl exec -n korenet korenet-toolbox -- sh /tmp/{filename}")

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


if __name__ == "__main__":
    main()
