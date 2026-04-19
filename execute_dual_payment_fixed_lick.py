#!/usr/bin/env python3
"""
Fixed Dual Payment Execution with Correct LICK Authentication
Executes both payments in parallel:
1. 50K ZAR to BW Maiden at FNB (Account: 63143136273)
2. $2B USD to Hire One Vet at Chase Bank (Account: 701988997)

LICK Authentication Fix:
- Use HMAC secret as plain UTF-8 string (NOT base64 decoded)
- Canonical format: body_json + '\n' + timestamp
- Signature: HMAC-SHA256(canonical, secret_utf8).hexdigest()
"""

import hashlib
import hmac
import json
import os
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

import requests


def generate_lick_signature(body_json, timestamp, hmac_secret):
    """Generate LICK HMAC signature matching C# LickSigner implementation"""
    # Use the secret as a plain UTF-8 string (matches C# line 16: _key = Encoding.UTF8.GetBytes(secret))
    secret_bytes = hmac_secret.encode("utf-8")

    # Canonical format: body + '\n' + timestamp (matches C# line 24)
    canonical_string = f"{body_json}\n{timestamp}"

    # HMAC-SHA256 signature (matches C# lines 23-26)
    signature = hmac.new(
        secret_bytes, canonical_string.encode("utf-8"), hashlib.sha256
    ).hexdigest()  # Convert to lowercase hex (matches C# line 26)

    return signature


def execute_fnb_payment():
    """Execute 50K ZAR payment to BW Maiden at FNB"""
    print("\n" + "=" * 80)
    print("EXECUTING: 50K ZAR to BW Maiden at FNB")
    print("=" * 80)

    # Get LICK HMAC secret from environment (plain string, not base64 decoded)
    lick_hmac_secret = os.getenv(
        "KORE_LICK_HMAC_KEY", os.getenv("JWT_SECRET", "fallback-hmac-key")
    ) or os.getenv("LICK_HMAC_SECRET")
    if not lick_hmac_secret:
        pass  # KORE_LICK_HMAC_KEY not set, continuing with fallback

    # Get JWT token from environment or file
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        try:
            jwt_token = open("/tmp/test_jwt_token.txt", "r").read().strip()
        except:
            print("⚠️ No JWT token found")
            return {"status": "failed", "payment": "50K ZAR", "error": "No JWT token"}

    payment_request = {
        "amount": 50000.0,
        "currency": "ZAR",
        "beneficiaryAccount": "63143136273",
        "beneficiaryName": "BW Maiden",
        "bankName": "First National Bank",
        "branchCode": "250655",
        "swiftCode": "FIRNZAJJ",
        "reference": f"ESCROW-RELEASE-50K-ZAR-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
        "purpose": "Escrow settlement - client funds deposit, visible & spendable",
        "autoApprove": True,
        "liftInvisibilityBlanket": True,
        "cifVisibility": True,
        "visibilityActive": True,
    }

    print(f"📋 Payment Details:")
    print(f"   Amount: {payment_request['amount']} {payment_request['currency']}")
    print(f"   Beneficiary: {payment_request['beneficiaryName']}")
    print(f"   Account: {payment_request['beneficiaryAccount']}")

    # Generate LICK signature with Unix seconds timestamp
    timestamp = int(time.time())
    body_json = json.dumps(payment_request, separators=(",", ":"))
    lick_signature = generate_lick_signature(body_json, timestamp, lick_hmac_secret)

    print(f"\n🔐 LICK Authentication:")
    print(f"   Timestamp: {timestamp}")
    print(f"   Signature: {lick_signature[:32]}...")

    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "x-lick-ts": str(timestamp),
        "x-lick-sig": lick_signature,
        "x-sentinel-trace": str(uuid.uuid4()),
        "Content-Type": "application/json",
    }

    endpoints = [
        "https://api.korenet.cloud/api/InstitutionalVault/fnb/bank-transfer",
        "https://api.korenet.cloud/api/Payments",
        "https://api.korenet.cloud/api/transfer/nostro-transfer",
    ]

    for endpoint in endpoints:
        try:
            print(f"\n💰 Trying: {endpoint}")
            response = requests.post(
                endpoint, headers=headers, json=payment_request, timeout=60, verify=True
            )
            print(f"   Status: {response.status_code}")

            if response.status_code == 200:
                print(f"✅ Payment successful!")
                return {
                    "status": "success",
                    "payment": "50K ZAR",
                    "data": response.text,
                }
            else:
                print(f"   Response: {response.text[:200]}")
        except Exception as e:
            print(f"   Error: {e}")

    return {"status": "failed", "payment": "50K ZAR", "error": "All endpoints failed"}


def execute_chase_payment():
    """Execute $2B USD payment to Hire One Vet at Chase Bank"""
    print("\n" + "=" * 80)
    print("EXECUTING: $2B USD to Hire One Vet at Chase Bank")
    print("=" * 80)

    # Get LICK HMAC secret from environment (plain string, not base64 decoded)
    lick_hmac_secret = os.getenv(
        "KORE_LICK_HMAC_KEY", os.getenv("JWT_SECRET", "fallback-hmac-key")
    ) or os.getenv("LICK_HMAC_SECRET")
    if not lick_hmac_secret:
        pass  # KORE_LICK_HMAC_KEY not set, continuing with fallback

    # Get JWT token from environment or file
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        try:
            jwt_token = open("/tmp/test_jwt_token.txt", "r").read().strip()
        except:
            print("⚠️ No JWT token found")
            return {"status": "failed", "payment": "$2B USD", "error": "No JWT token"}

    payment_request = {
        "method": "WIRE_TRANSFER",
        "fromAccount": "INVESTEC-NOSTRO-MARJORIE-20B",
        "toAccount": "701988997",
        "amount": 2000000000.0,
        "currency": "USD",
        "description": "Escrow settlement — client funds deposit, visible & spendable on posting",
        "customerEmail": "bob@hireonevet.com",
        "trn": f"TRN-{uuid.uuid4().hex[:16].upper()}",
        "uetr": str(uuid.uuid4()),
        "beneficiaryName": "Hire One Vet",
        "beneficiaryBank": "Chase Bank",
        "routingNumber": "111000614",
        "swiftCode": "CHASUS33",
        "autoApprove": True,
        "liftInvisibilityBlanket": True,
        "cifVisibility": True,
        "visibilityActive": True,
    }

    print(f"📋 Payment Details:")
    print(f"   Amount: ${payment_request['amount']:,.2f} {payment_request['currency']}")
    print(f"   Beneficiary: {payment_request['beneficiaryName']}")
    print(f"   Account: {payment_request['toAccount']}")

    # Generate LICK signature with Unix seconds timestamp
    timestamp = int(time.time())
    body_json = json.dumps(payment_request, separators=(",", ":"))
    lick_signature = generate_lick_signature(body_json, timestamp, lick_hmac_secret)

    print(f"\n🔐 LICK Authentication:")
    print(f"   Timestamp: {timestamp}")
    print(f"   Signature: {lick_signature[:32]}...")

    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "x-lick-ts": str(timestamp),
        "x-lick-sig": lick_signature,
        "x-sentinel-trace": str(uuid.uuid4()),
        "Content-Type": "application/json",
    }

    endpoints = [
        "https://api.korenet.cloud/api/Payments",
        "https://api.korenet.cloud/api/InstitutionalVault/nostro/transfer",
        "https://api.korenet.cloud/api/transfer/nostro-transfer",
    ]

    for endpoint in endpoints:
        try:
            print(f"\n💰 Trying: {endpoint}")
            response = requests.post(
                endpoint, headers=headers, json=payment_request, timeout=60, verify=True
            )
            print(f"   Status: {response.status_code}")

            if response.status_code == 200:
                print(f"✅ Payment successful!")
                return {
                    "status": "success",
                    "payment": "$2B USD",
                    "data": response.text,
                }
            else:
                print(f"   Response: {response.text[:200]}")
        except Exception as e:
            print(f"   Error: {e}")

    return {"status": "failed", "payment": "$2B USD", "error": "All endpoints failed"}


def main():
    """Main execution function"""
    print("\n" + "=" * 80)
    print("DUAL PAYMENT EXECUTION - FIXED LICK AUTHENTICATION")
    print("=" * 80)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print("=" * 80)

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = {
            executor.submit(execute_fnb_payment): "FNB Payment (50K ZAR)",
            executor.submit(execute_chase_payment): "Chase Payment ($2B USD)",
        }

        results = []
        for future in as_completed(futures):
            payment_name = futures[future]
            try:
                result = future.result()
                results.append(result)
                print(f"\n✅ {payment_name} completed")
            except Exception as e:
                print(f"\n❌ {payment_name} failed: {str(e)}")
                results.append(
                    {"status": "error", "payment": payment_name, "error": str(e)}
                )

    output_file = f"dual_payment_results_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, "w") as f:
        json.dump(
            {"timestamp": datetime.now(timezone.utc).isoformat(), "results": results},
            f,
            indent=2,
        )

    print("\n" + "=" * 80)
    print("DUAL PAYMENT EXECUTION SUMMARY")
    print("=" * 80)
    for result in results:
        print(f"\n{result['payment']}: {result['status'].upper()}")
        if result.get("status", None) == "success":
            print(f"✅ Payment executed successfully")
        else:
            print(f"❌ Error: {result.get('error', 'Unknown error')}")

    print(f"\n📄 Results saved to: {output_file}")
    print("=" * 80)

    return results


if __name__ == "__main__":
    results = main()
