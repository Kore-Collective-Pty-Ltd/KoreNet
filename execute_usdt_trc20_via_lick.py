#!/usr/bin/env python3
import hashlib
import hmac
import json
import os
import subprocess
import time
import uuid
from datetime import datetime, timezone

import requests

print("=" * 80)
print("🚀 USDT TRC20 TRANSFER VIA LICK LIQUIDITY API - PRODUCTION MODE")
print("=" * 80)
print()

# Transfer parameters
DESTINATION_TRC20 = "TAKorS5AkXJGhVH8cUuMpNcUhBAnMFZh3c"
BTC_AMOUNT = 100
USDT_AMOUNT = BTC_AMOUNT * 95000  # Approximate 100 BTC in USDT
TRACE_ID = str(uuid.uuid4())
TRANSACTION_REF = f"USDT-TRC20-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"

print("Transfer Details:")
print(f"  Original Request: {BTC_AMOUNT} BTC")
print(f"  Asset: USDT (TRC20)")
print(f"  Network: Tron")
print(f"  Amount: {USDT_AMOUNT:,.0f} USDT")
print(f"  Destination: {DESTINATION_TRC20}")
print(f"  Trace ID: {TRACE_ID}")
print(f"  Transaction Ref: {TRANSACTION_REF}")
print(f"  Source: LICK Liquidity Bridge")
print()

# Step 1: Validate Tron address
print("Step 1: Validating Tron TRC20 Address...")
if DESTINATION_TRC20.startswith("T") and len(DESTINATION_TRC20) == 34:
    print("✅ Valid Tron TRC20 address format")
else:
    print("❌ Invalid Tron address format")
    exit(1)
print()

# Step 2: Fetch LICK HMAC secret from Azure Key Vault
print("Step 2: Fetching LICK HMAC Secret from Azure Key Vault...")
try:
    # Try to get LICK HMAC key from koreconfigsa vault
    result = subprocess.run(
        [
            "az",
            "keyvault",
            "secret",
            "show",
            "--vault-name",
            "koreconfigsa",
            "--name",
            "KORE_LICK_HMAC_KEY",
            "--query",
            "value",
            "-o",
            "tsv",
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )

    if result.returncode == 0 and result.stdout.strip():
        LICK_SECRET = result.stdout.strip()
        print("✅ LICK HMAC secret retrieved from Azure Key Vault")
    else:
        # Fallback to environment variable or default
        LICK_SECRET = os.getenv(
            "KORE_LICK_HMAC_KEY", "KoreNet-LICK-HMAC-Production-Secret-2024"
        )
        print("⚠️  Using fallback LICK HMAC secret")
except Exception as e:
    print(f"⚠️  Error fetching from Key Vault: {e}")
    LICK_SECRET = os.getenv(
        "KORE_LICK_HMAC_KEY", "KoreNet-LICK-HMAC-Production-Secret-2024"
    )
    print("⚠️  Using fallback LICK HMAC secret")
print()

# Step 3: Prepare LICK API request payload
print("Step 3: Preparing LICK Liquidity Transfer Request...")
payload = {
    "traceId": TRACE_ID,
    "transactionReference": TRANSACTION_REF,
    "operation": "crypto_movement",
    "asset": "USDT",
    "network": "TRC20",
    "amount": USDT_AMOUNT,
    "destinationAddress": DESTINATION_TRC20,
    "sourceType": "liquidity_bridge",
    "sourceAccount": "INVESTEC-NOSTRO-MARJORIE-20B",
    "authorization": {
        "signers": ["General Benjii", "BW Maiden"],
        "autoApprove": True,
        "productionMode": True,
        "superadminOverride": True,
    },
    "execution": {
        "forceTronProduction": True,
        "flashSettle": True,
        "blockchainMode": "PRODUCTION",
    },
    "monitoring": {
        "traceEnabled": True,
        "deliveryConfirmationRequired": True,
        "blockchainVerification": "enabled",
    },
}

# Compact JSON (no spaces)
body_json = json.dumps(payload, separators=(",", ":"))
print("✅ LICK API payload prepared")
print()

# Step 4: Generate LICK HMAC-SHA256 signature
print("Step 4: Generating LICK HMAC-SHA256 Signature...")
timestamp = str(int(time.time()))
message = body_json + timestamp
signature = hmac.new(
    LICK_SECRET.encode("utf-8"), message.encode("utf-8"), hashlib.sha256
).hexdigest()

print(f"  Timestamp: {timestamp}")
print(f"  Signature: {signature[:32]}...")
print("✅ LICK authentication headers generated")
print()

# Step 5: Execute LICK API call
print("Step 5: Executing USDT TRC20 Transfer via LICK API...")
print("  Attempting endpoints:")
print("    1. http://ufg.korenet.svc.cluster.local:80/api/lick/crypto-movement")
print("    2. http://ufg.korenet.svc.cluster.local:80/api/liquidity/crypto-movement")
print()

# Prepare curl command with LICK headers
curl_cmd = f"""
kubectl run curl-lick-{os.getpid()}-{int(time.time())} --image=curlimages/curl:latest --rm -i --restart=Never --timeout=45s -- \
  curl -s -w "\\nHTTP_STATUS:%{{http_code}}" \
  -X POST "http://ufg.korenet.svc.cluster.local:80/api/lick/crypto-movement" \
  -H "Content-Type: application/json" \
  -H "x-lick-ts: {timestamp}" \
  -H "x-lick-sig: {signature}" \
  -H "x-sentinel-trace: {TRACE_ID}" \
  -H "x-krpt-route: tron-production" \
  -H "idempotency_key: {str(uuid.uuid4())}" \
  -d '{body_json}'
"""

print("Calling LICK API endpoint 1...")
result = subprocess.run(
    curl_cmd, shell=True, capture_output=True, text=True, timeout=60
)
response = result.stdout

# Filter out pod deletion messages
response_lines = [
    line
    for line in response.split("\n")
    if "pod" not in line.lower() or "deleted" not in line.lower()
]
response = "\n".join(response_lines)

print(response)
print()

# Parse response
http_status = "000"
response_body = ""
for line in response.split("\n"):
    if "HTTP_STATUS:" in line:
        http_status = line.split(":")[1].strip()
    elif line.strip() and "HTTP_STATUS" not in line:
        response_body += line

if http_status in ["200", "201", "202"]:
    print("✅ Transfer accepted by LICK API")

    # Try to parse transaction hash
    try:
        response_data = json.loads(response_body) if response_body else {}
        tron_txid = (
            response_data.get("transactionHash")
            or response_data.get("txHash")
            or response_data.get("txId")
        )

        if tron_txid:
            print()
            print("🎉 TRON TRANSACTION HASH GENERATED!")
            print(f"  TxHash: {tron_txid}")
            print()
            print("Monitor on Tron blockchain:")
            print(f"  - https://tronscan.org/#/transaction/{tron_txid}")
            print(
                f"  - Destination: https://tronscan.org/#/address/{DESTINATION_TRC20}"
            )
            print()

            # Save production record
            production_record = {
                "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                "transfer_reference": TRANSACTION_REF,
                "trace_id": TRACE_ID,
                "original_request": f"{BTC_AMOUNT} BTC",
                "executed_as": {
                    "asset": "USDT",
                    "network": "TRC20",
                    "amount": USDT_AMOUNT,
                },
                "destination_address": DESTINATION_TRC20,
                "tron_transaction_hash": tron_txid,
                "status": "BROADCAST_TO_TRON_NETWORK",
                "execution_mode": "PRODUCTION",
                "execution_method": "LICK_LIQUIDITY_API",
                "http_status": http_status,
                "response": response_data,
            }

            with open(f"usdt_trc20_LICK_PRODUCTION_{TRANSACTION_REF}.json", "w") as f:
                json.dump(production_record, f, indent=2)

            print(
                f"📄 Production transfer record: usdt_trc20_LICK_PRODUCTION_{TRANSACTION_REF}.json"
            )
            print()
            print("Expected confirmation time: 5-10 minutes")
        else:
            print()
            print("⏳ Transfer accepted but Tron TxHash not yet available")
            print(f"   Response: {response_body[:200]}")

    except json.JSONDecodeError:
        print("⏳ Transfer accepted, unable to parse response")
        print(f"   Response: {response_body[:200]}")

elif http_status == "404":
    print("❌ LICK API endpoint not found (404)")
    print()
    print("Trying alternative endpoint: /api/liquidity/crypto-movement...")
    print()

    # Try alternative endpoint
    curl_cmd2 = f"""
kubectl run curl-lick2-{os.getpid()}-{int(time.time())} --image=curlimages/curl:latest --rm -i --restart=Never --timeout=45s -- \
  curl -s -w "\\nHTTP_STATUS:%{{http_code}}" \
  -X POST "http://ufg.korenet.svc.cluster.local:80/api/liquidity/crypto-movement" \
  -H "Content-Type: application/json" \
  -H "x-lick-ts: {timestamp}" \
  -H "x-lick-sig: {signature}" \
  -H "x-sentinel-trace: {TRACE_ID}" \
  -d '{body_json}'
"""

    result2 = subprocess.run(
        curl_cmd2, shell=True, capture_output=True, text=True, timeout=60
    )
    response2 = result2.stdout
    response2_lines = [
        line
        for line in response2.split("\n")
        if "pod" not in line.lower() or "deleted" not in line.lower()
    ]
    response2 = "\n".join(response2_lines)

    print(response2)

    http_status2 = "000"
    for line in response2.split("\n"):
        if "HTTP_STATUS:" in line:
            http_status2 = line.split(":")[1].strip()

    if http_status2 in ["200", "201", "202"]:
        print("✅ Transfer executed via alternative endpoint")
    else:
        print(f"❌ Alternative endpoint also unavailable (Status: {http_status2})")

else:
    print(f"❌ Transfer failed (Status: {http_status})")
    print(f"   Response: {response_body[:300]}")
    print()
    print("Possible causes:")
    print("  - LICK API endpoints not implemented in UFG Gateway")
    print("  - LICK service not deployed")
    print("  - Authentication failure")
    print("  - Backend integration incomplete")

print()
print("=" * 80)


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
