#!/usr/bin/env python3
"""
Dual Payment Execution Script with New JWT Secret
Executes both payments in parallel:
1. 50K ZAR to BW Maiden at FNB (Account: 63143136273)
2. $2B USD to Hire One Vet at Chase Bank (Account: 701988997)
"""

import json
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

import requests

# Configuration
API_BASE_URL = "https://api.korenet.cloud/api"
try:
    JWT_TOKEN = open("/tmp/test_jwt_token.txt", "r").read().strip()
except (FileNotFoundError, OSError):
    print(f"Warning: File /tmp/test_jwt_token.txt not found, skipping")
    pass

HEADERS = {
    "Authorization": f"Bearer {JWT_TOKEN}",
    "Content-Type": "application/json",
    "X-KoreNet-Client": "escrow-release/v1.2",
    "X-Superadmin-Override": "true",
}


def execute_fnb_payment():
    """Execute 50K ZAR payment to BW Maiden at FNB"""
    print("\n" + "=" * 80)
    print("EXECUTING: 50K ZAR to BW Maiden at FNB")
    print("=" * 80)

    payload = {
        "amount": 50000.00,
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

    try:
        print(
            f"\n📤 Sending request to: {API_BASE_URL}/InstitutionalVault/fnb/bank-transfer"
        )
        print(f"📋 Payload: {json.dumps(payload, indent=2, default=str)}")

        response = requests.post(
            f"{API_BASE_URL}/InstitutionalVault/fnb/bank-transfer",
            headers=HEADERS,
            json=payload,
            timeout=60,
        )

        print(f"\n📥 Response Status: {response.status_code}")
        print(f"📥 Response Headers: {dict(response.headers)}")

        if response.status_code == 200:
            result = response.json()
            print(f"✅ FNB Payment SUCCESS")
            print(f"📄 Response: {json.dumps(result, indent=2, default=str)}")
            return {"status": "success", "payment": "50K ZAR", "data": result}
        else:
            print(f"❌ FNB Payment FAILED: {response.status_code}")
            print(f"📄 Response: {response.text}")
            return {
                "status": "failed",
                "payment": "50K ZAR",
                "error": response.text,
                "status_code": response.status_code,
            }

    except Exception as e:
        print(f"❌ FNB Payment EXCEPTION: {str(e)}")
        return {"status": "error", "payment": "50K ZAR", "error": str(e)}


def execute_chase_payment():
    """Execute $2B USD payment to Hire One Vet at Chase Bank"""
    print("\n" + "=" * 80)
    print("EXECUTING: $2B USD to Hire One Vet at Chase Bank")
    print("=" * 80)

    payload = {
        "method": "WIRE_TRANSFER",
        "fromAccount": "INVESTEC-NOSTRO-MARJORIE-20B",
        "toAccount": "701988997",
        "amount": 2000000000.00,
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

    try:
        print(f"\n📤 Sending request to: {API_BASE_URL}/Payments")
        print(f"📋 Payload: {json.dumps(payload, indent=2, default=str)}")

        response = requests.post(
            f"{API_BASE_URL}/Payments", headers=HEADERS, json=payload, timeout=60
        )

        print(f"\n📥 Response Status: {response.status_code}")
        print(f"📥 Response Headers: {dict(response.headers)}")

        if response.status_code == 200:
            result = response.json()
            print(f"✅ Chase Payment SUCCESS")
            print(f"📄 Response: {json.dumps(result, indent=2, default=str)}")
            return {"status": "success", "payment": "$2B USD", "data": result}
        else:
            print(f"❌ Chase Payment FAILED: {response.status_code}")
            print(f"📄 Response: {response.text}")
            return {
                "status": "failed",
                "payment": "$2B USD",
                "error": response.text,
                "status_code": response.status_code,
            }

    except Exception as e:
        print(f"❌ Chase Payment EXCEPTION: {str(e)}")
        return {"status": "error", "payment": "$2B USD", "error": str(e)}


def main():
    print("\n" + "=" * 80)
    print("DUAL PAYMENT EXECUTION - NEW JWT SECRET")
    print("=" * 80)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print(f"API Base URL: {API_BASE_URL}")
    print(f"JWT Token Length: {len(JWT_TOKEN)} characters")
    print("=" * 80)

    # Execute both payments in parallel
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = {
            executor.submit(execute_fnb_payment): "FNB Payment",
            executor.submit(execute_chase_payment): "Chase Payment",
        }

        results = []
        for future in as_completed(futures):
            payment_name = futures[future]
            try:
                result = future.result()
                results.append(result)
                print(f"\n✅ {payment_name} completed")
            except Exception as e:
                print(f"\n❌ {payment_name} failed with exception: {str(e)}")
                results.append(
                    {"status": "error", "payment": payment_name, "error": str(e)}
                )

    # Save results
    output_file = f"dual_payment_results_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, "w") as f:
        json.dump(
            {
                "timestamp": datetime.now(timezone.utc, default=str).isoformat(),
                "results": results,
            },
            f,
            indent=2,
        )

    print("\n" + "=" * 80)
    print("DUAL PAYMENT EXECUTION SUMMARY")
    print("=" * 80)
    for result in results:
        print(f"\n{result['payment']}: {result.get('status', 'unknown').upper()}")
        if result.get("status", None) == "success":
            print(f"✅ Payment executed successfully")
        else:
            print(f"❌ Error: {result.get('error', 'Unknown error')}")

    print(f"\n📄 Results saved to: {output_file}")
    print("=" * 80)

    return results


if __name__ == "__main__":
    main()
