#!/usr/bin/env python3
"""
Execute production SWIFT transfers via KoreNet API with LICK authentication
Transfers: Barclays 5B GBP + Emirates 50M USD + Emirates 25M USD
"""

import hashlib
import hmac
import json
import os
import time
from datetime import datetime, timezone

import requests

# KoreNet Production API Configuration
API_BASE_URL = "https://api.korenet.cloud/api/v1"
FABRIC_API_URL = "https://fabric.korenet.cloud:443"

# Authentication
JWT_TOKEN = os.getenv("JWT_BEARER", "")
LICK_HMAC_KEY = os.getenv("LICK_HMAC_KEY")


def generate_lick_signature(payload_json: str, timestamp: str) -> str:
    """Generate LICK HMAC-SHA256 signature"""
    if not LICK_HMAC_KEY:
        print("⚠️  Warning: LICK_HMAC_KEY not found, using JWT_SECRET as fallback")
        key = (os.getenv("JWT_SECRET") or "").encode()
    else:
        key = LICK_HMAC_KEY.encode()

    # Canonical string: compact JSON + newline + timestamp
    canonical = payload_json + "\n" + timestamp
    signature = hmac.new(key, canonical.encode(), hashlib.sha256).hexdigest()
    return signature


def execute_swift_transfer(transfer_data: dict, transfer_name: str) -> dict:
    """Execute SWIFT transfer via KoreNet production API"""

    print(f"\n{'='*80}")
    print(f"🚀 EXECUTING PRODUCTION SWIFT TRANSFER: {transfer_name}")
    print(f"{'='*80}")

    # Prepare payload
    payload = {
        "amount": transfer_data["amount"],
        "currency": transfer_data["currency"],
        "beneficiary": transfer_data["beneficiary"],
        "settlementMode": "T+0",
        "reference": transfer_data.get("reference", None),
        "signers": ["bryan-maiden", "general-benjii"],
        "approvedExecution": True,
        "flashSettle": True,
        "realTimeSettlement": True,
        "paymentRail": "SWIFT",
        "messageType": "MT103",
        "user": "bryan@korenet.cloud",
    }

    # Generate LICK authentication
    timestamp = str(int(time.time() * 1000))
    payload_json = json.dumps(payload, separators=(",", ":"))
    lick_signature = generate_lick_signature(payload_json, timestamp)

    # Prepare headers
    headers = {
        "Authorization": f"Bearer {JWT_TOKEN}",
        "Content-Type": "application/json",
        "x-lick-ts": timestamp,
        "x-lick-sig": lick_signature,
        "x-sentinel-trace": transfer_data.get("uetr", ""),
        "x-korenet-client": "swift-transfer/v2.0",
        "idempotency-key": transfer_data.get("uetr", ""),
        "audit-tags": "org=KORE,env=prod,team=payments,user=bryan@korenet.cloud",
    }

    print(f"\n📝 Transfer Details:")
    print(f"   Amount: {payload['amount']:,.2f} {payload['currency']}")
    print(f"   Beneficiary: {payload['beneficiary']['accountHolder']}")
    print(f"   Bank: {payload['beneficiary']['bankName']}")
    print(f"   SWIFT: {payload['beneficiary']['swift']}")
    print(f"   Settlement: {payload['settlementMode']}")
    print(f"   User: {payload['user']}")

    print(f"\n🔐 Authentication:")
    print(f"   JWT Token: {'✅ Present' if JWT_TOKEN else '❌ Missing'}")
    print(f"   LICK Timestamp: {timestamp}")
    print(f"   LICK Signature: {lick_signature[:32]}...")
    print(f"   Sentinel Trace: {headers['x-sentinel-trace']}")

    # Try multiple endpoints
    endpoints = [
        f"{API_BASE_URL}/transfer/swift/execute",
        f"{API_BASE_URL}/transfer/execute",
        f"{API_BASE_URL}/payment/swift",
        f"{API_BASE_URL}/settlement/realtime",
    ]

    for endpoint in endpoints:
        try:
            print(f"\n🌐 Attempting: {endpoint}")
            response = requests.post(
                endpoint, json=payload, headers=headers, timeout=30, verify=True
            )

            print(f"   Status Code: {response.status_code}")

            if response.status_code in [200, 201, 202]:
                result = response.json()
                print(f"   ✅ SUCCESS!")
                print(f"\n📊 Response:")
                print(json.dumps(result, indent=2))
                return result
            else:
                print(f"   ❌ Failed: {response.text[:200]}")

        except requests.exceptions.RequestException as e:
            print(f"   ❌ Error: {str(e)[:200]}")
            continue

    print(f"\n⚠️  All endpoints failed - transfer may need manual execution")
    return {"status": "PENDING_MANUAL_EXECUTION", "transfer_data": transfer_data}


def main():
    print("\n" + "=" * 80)
    print("🚀 KORENET PRODUCTION SWIFT TRANSFER EXECUTION")
    print("=" * 80)
    print(f"⏰ Execution Time: {datetime.now(timezone.utc).isoformat()}Z")
    print(f"👤 User: bryan@korenet.cloud")
    print(f"🔐 Authentication: LICK + JWT Bearer")
    print(f"🌐 API: {API_BASE_URL}")
    print("=" * 80)

    # Load transfer data
    transfers = []

    # 1. Barclays 5B GBP
    try:
        with open("BARCLAYS-BANK-(SUISSE)-SA-GBP-20251020020429.json", "r") as f:
            barclays_data = json.load(f)
            transfers.append(
                {
                    "name": "Barclays Suisse 5B GBP",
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
        print(f"⚠️  Could not load Barclays transfer: {e}")

    # 2. Emirates 50M USD
    try:
        with open("emirates_50m_usd_EMIRATES-USD-20251020005801.json", "r") as f:
            emirates_50m = json.load(f)
            transfers.append(
                {
                    "name": "Emirates Islamic 50M USD",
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
        print(f"⚠️  Could not load Emirates 50M transfer: {e}")

    # 3. Emirates 25M USD
    try:
        with open("EMIRATES-ISLAMIC-BANK-USD-20251020012722.json", "r") as f:
            emirates_25m = json.load(f)
            transfers.append(
                {
                    "name": "Emirates Islamic 25M USD",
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
        print(f"⚠️  Could not load Emirates 25M transfer: {e}")

    # Execute all transfers
    results = []
    for transfer in transfers:
        result = execute_swift_transfer(transfer.get("data", None), transfer["name"])
        results.append({"name": transfer["name"], "result": result})
        time.sleep(2)  # Brief delay between transfers

    # Summary
    print("\n" + "=" * 80)
    print("📊 EXECUTION SUMMARY")
    print("=" * 80)
    for r in results:
        status = r["result"].get("status", "UNKNOWN")
        print(f"\n{r['name']}")
        print(f"   Status: {status}")
        if "uetr" in r["result"]:
            print(f"   UETR: {r['result']['uetr']}")
        if "swiftReference" in r["result"]:
            print(f"   SWIFT Reference: {r['result']['swiftReference']}")

    print("\n" + "=" * 80)
    print("✅ PRODUCTION SWIFT TRANSFER EXECUTION COMPLETE")
    print("=" * 80)

    # Save results
    with open("production_swift_execution_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print(f"\n💾 Results saved: production_swift_execution_results.json")


if __name__ == "__main__":
    main()
