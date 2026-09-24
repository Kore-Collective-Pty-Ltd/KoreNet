#!/usr/bin/env python3
"""
Execute all 6 payments using JWT authentication via REST API.
This script generates a superadmin JWT token and executes payments through the internal KoreNet API.
"""
import hashlib
import hmac
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone

import jwt
import requests

JWT_SECRET = os.environ.get("JWT_SECRET", "")
if not JWT_SECRET:
    print("❌ JWT_SECRET environment variable not set")
    sys.exit(1)

print(f"✅ Using JWT secret ({len(JWT_SECRET)} characters)")


def generate_superadmin_jwt():
    """Generate superadmin JWT token with enhanced permissions"""
    payload = {
        "sub": "superadmin-settlement",
        "email": "settlement.executor@korenet.vip",
        "role": "SuperAdmin",
        "permissions": [
            "vault:*",
            "transfer:*",
            "settlement:*",
            "blockchain:*",
            "admin:*",
        ],
        "iss": "korenet.cloud",
        "aud": "korenet-api.korenet-prod.svc.cluster.local",
        "iat": int(time.time()),
        "exp": int(time.time()) + 3600,
        "nbf": int(time.time()) - 60,
    }

    token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")
    return token


payments = [
    {
        "id": 1,
        "beneficiary": "BFJ CONSULTING (PTY) LTD",
        "bank": "First National Bank",
        "swift": "FIRNZAJJ",
        "account": "62749749795",
        "branch": "250655",
        "amount": 50000000.00,
        "currency": "ZAR",
        "reference": "Payment to BFJ Consulting Pty Ltd",
    },
    {
        "id": 2,
        "beneficiary": "Corne Kotze",
        "bank": "First National Bank - Fusion Premier",
        "swift": "FIRNZAJJ",
        "account": "63143889898",
        "branch": "250655",
        "amount": 5000000.00,
        "currency": "ZAR",
        "reference": "Payment to Corne Kotze - FNB Fusion Premier",
    },
    {
        "id": 3,
        "beneficiary": "Dawn Ford",
        "bank": "ABSA Bank",
        "swift": "ABSAZAJJ",
        "account": "3803456114",
        "branch": "632005",
        "amount": 2000000.00,
        "currency": "ZAR",
        "reference": "Payment to Dawn Ford - ABSA Cheque Account",
    },
    {
        "id": 4,
        "beneficiary": "Blackstone UK Investments Limited",
        "bank": "Wise Payments Limited",
        "swift": "TRWIGB2LXXX",
        "iban": "GB13TRWI23080192461400",
        "amount": 5000000.00,
        "currency": "GBP",
        "reference": "International payment to Blackstone UK",
    },
    {
        "id": 5,
        "beneficiary": "Nkeza trading and projects pty ltd",
        "bank": "Capitec Bank",
        "swift": "CABLZAJJ",
        "account": "1051447178",
        "branch": "470010",
        "amount": 100000000.00,
        "currency": "ZAR",
        "reference": "Payment to Nkeza Trading Pty Ltd",
    },
    {
        "id": 6,
        "beneficiary": "Victor",
        "bank": "First National Bank",
        "swift": "FIRNZAJJ",
        "account": "63054171491",
        "branch": "250655",
        "amount": 90000000.00,
        "currency": "ZAR",
        "reference": "Payment to Victor - FNB Account",
    },
]

print("\n" + "=" * 80)
print("PAYMENT EXECUTION PLAN")
print("=" * 80)
print(f"Total Payments: {len(payments)}")
print(
    f"Total ZAR: R{sum(p['amount'] for p in payments if p['currency'] == 'ZAR'):,.2f}"
)
print(
    f"Total GBP: £{sum(p['amount'] for p in payments if p['currency'] == 'GBP'):,.2f}"
)
print("=" * 80)

print("\n🔐 Generating superadmin JWT token...")
jwt_token = generate_superadmin_jwt()
print(f"✅ Generated JWT token: {jwt_token[:50]}...")

REST_API_ENDPOINT = (
    "http://korenet-api.korenet-prod.svc.cluster.local:8080/api/Transfer/vault-to-bank"
)

print(f"\n📡 Using REST API Endpoint: {REST_API_ENDPOINT}")
print("🔧 Execution Method: All payments via internal REST API with JWT authentication")

results = []

for payment in payments:
    print(f"\n{'='*80}")
    print(f"EXECUTING PAYMENT #{payment['id']} OF {len(payments)}")
    print(f"{'='*80}")
    print(f"Beneficiary: {payment['beneficiary']}")
    print(f"Bank: {payment['bank']} ({payment['swift']})")
    if "iban" in payment:
        print(f"IBAN: {payment['iban']}")
    else:
        print(f"Account: {payment['account']}")
        print(f"Branch Code: {payment['branch']}")
    print(f"Amount: {payment['currency']} {payment['amount']:,.2f}")
    print(f"Reference: {payment.get('reference', '')}")
    print(f"Method: REST API with JWT authentication")
    print("-" * 80)

    timestamp_ms = int(time.time() * 1000)
    idempotency_key = f"payment-{payment['id']}-{timestamp_ms}"

    if payment["currency"] == "GBP":
        payload = {
            "sourceVaultId": "INVESTEC-NOSTRO-MARJORIE-20B",
            "iban": payment["iban"],
            "amount": payment["amount"],
            "currency": payment["currency"],
            "reference": payment.get("reference", None),
            "beneficiaryName": payment["beneficiary"],
            "swiftCode": payment["swift"],
        }
    else:
        payload = {
            "sourceVaultId": "INVESTEC-NOSTRO-MARJORIE-20B",
            "beneficiaryName": payment["beneficiary"],
            "beneficiaryAccount": payment["account"],
            "beneficiaryBank": payment["bank"],
            "swiftCode": payment["swift"],
            "branchCode": payment["branch"],
            "amount": payment["amount"],
            "currency": payment["currency"],
            "reference": payment.get("reference", None),
        }

    payload_json = json.dumps(payload, separators=(",", ":"))

    print(f"📋 Idempotency Key: {idempotency_key}")
    print(f"🚀 Executing REST API transfer request...")

    payload_file = f'/tmp/payment_{payment["id"]}.json'
    with open(payload_file, "w") as f:
        f.write(payload_json)

    cmd = [
        "curl",
        "-X",
        "POST",
        "-H",
        "Content-Type: application/json",
        "-H",
        f"Authorization: Bearer {jwt_token}",
        "-H",
        f"idempotency-key: {idempotency_key}",
        "-d",
        f"@{payload_file}",
        "-w",
        "\\nHTTP_CODE:%{http_code}",
        "-s",
        REST_API_ENDPOINT,
    ]

    print(f"📤 Sending request to {REST_API_ENDPOINT}...")
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)

    print(f"\n{'='*60}")
    print("📥 PAYMENT EXECUTION RESULT")
    print("=" * 60)
    print(f"Return Code: {result.returncode}")

    if result.returncode == 0:
        output = result.stdout
        http_code_match = output.split("HTTP_CODE:")
        response_body = http_code_match[0] if len(http_code_match) > 1 else output
        http_code = (
            http_code_match[1].strip() if len(http_code_match) > 1 else "unknown"
        )

        print(f"HTTP Status Code: {http_code}")

        if http_code.startswith("2"):
            print(f"✅ Payment #{payment['id']} SUCCESSFUL")
            try:
                response_data = (
                    json.loads(response_body) if response_body.strip() else {}
                )
                print(f"📄 Response: {json.dumps(response_data, indent=2)}")
                results.append(
                    {
                        "payment_id": payment["id"],
                        "beneficiary": payment["beneficiary"],
                        "amount": f"{payment['currency']} {payment['amount']:,.2f}",
                        "method": "REST API (JWT)",
                        "http_code": http_code,
                        "status": "success",
                        "response": response_data,
                    }
                )
            except:
                print(f"📄 Response: {response_body}")
                results.append(
                    {
                        "payment_id": payment["id"],
                        "beneficiary": payment["beneficiary"],
                        "amount": f"{payment['currency']} {payment['amount']:,.2f}",
                        "method": "REST API (JWT)",
                        "http_code": http_code,
                        "status": "success",
                        "response": response_body,
                    }
                )
        else:
            print(f"❌ Payment #{payment['id']} FAILED - HTTP {http_code}")
            print(f"📄 Response: {response_body}")
            results.append(
                {
                    "payment_id": payment["id"],
                    "beneficiary": payment["beneficiary"],
                    "amount": f"{payment['currency']} {payment['amount']:,.2f}",
                    "method": "REST API (JWT)",
                    "http_code": http_code,
                    "status": "failed",
                    "error": response_body,
                }
            )
    else:
        print(f"❌ Payment #{payment['id']} FAILED")
        if result.stderr:
            print(f"⚠️  Error Output:\n{result.stderr}")
        if result.stdout:
            print(f"📄 Standard Output:\n{result.stdout}")
        results.append(
            {
                "payment_id": payment["id"],
                "beneficiary": payment["beneficiary"],
                "amount": f"{payment['currency']} {payment['amount']:,.2f}",
                "method": "REST API (JWT)",
                "status": "failed",
                "error": result.stderr or result.stdout,
            }
        )

print("\n" + "=" * 80)
print("EXECUTION SUMMARY")
print("=" * 80)
successful = sum(1 for r in results if r.get("status") == "success")
failed = sum(1 for r in results if r.get("status") == "failed")
print(f"Total Payments: {len(payments)}")
print(f"✅ Successful: {successful}")
print(f"❌ Failed: {failed}")

if successful > 0:
    print(f"\n✅ SUCCESSFUL PAYMENTS:")
    for r in results:
        if r.get("status") == "success":
            print(f"  - Payment #{r['payment_id']}: {r['beneficiary']} - {r['amount']}")

if failed > 0:
    print(f"\n❌ FAILED PAYMENTS:")
    for r in results:
        if r.get("status") == "failed":
            print(f"  - Payment #{r['payment_id']}: {r['beneficiary']} - {r['amount']}")
            print(f"    Error: {r.get('error', 'Unknown error')}")

print("=" * 80)

results_file = "/tmp/payment_results_jwt.json"
with open(results_file, "w") as f:
    json.dump(results, f, indent=2)
print(f"\n📄 Detailed results saved to: {results_file}")

if failed > 0:
    print(f"\n⚠️  {failed} payment(s) failed. Please review the results above.")
    sys.exit(1)
else:
    print(f"\n🎉 All {successful} payments executed successfully!")
    sys.exit(0)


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
        try:
            return response.json()
        except (ValueError, Exception):
            return {
                "status": "error",
                "message": (
                    response.text[:500]
                    if hasattr(response, "text")
                    else "Unknown error"
                ),
            }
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
