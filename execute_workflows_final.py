#!/usr/bin/env python3
"""
Final Workflow Execution with Correct JWT Token
"""

import json
import os
import time
from datetime import datetime, timedelta, timezone

import jwt as pyjwt
import requests

# Generate JWT token with Devin secrets JWT_SECRET
JWT_SECRET = os.getenv("JWT_SECRET", "fallback-jwt-secret")


def generate_jwt_token():
    """Generate superadmin JWT token"""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "superadmin",
        "email": "bryan@korechain.cloud",
        "name": "Bryan Maiden",
        "roles": "korevault.write,transfers.read,transfers.write,vault:create,transfer:execute,blockchain:production,pdf.view,korevault.read",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=365)).timestamp()),
        "nbf": int(now.timestamp()),
    }
    return pyjwt.encode(payload, JWT_SECRET, algorithm="HS256")


API_BASE_URL = "https://api.korenet.cloud/api"
JWT_BEARER = generate_jwt_token()

PAYMENTS = [
    {
        "name": "Emirates 200M USD",
        "uetr": "3d7370bf-4401-48c2-ac35-c3e87f6e7640",
        "pid": "PID-72a721a7",
        "koreId": "72a721a7-9ae5-4304-9f5e-a8e4d857a2b3",
    },
    {
        "name": "Wells Fargo 25M USD",
        "uetr": "60ebd745-44f4-48ea-a996-2ed0f048d71d",
        "pid": "PID-KORE-WF",
        "koreId": "KORE-WF-25M-1762981102-FEAC9BC8",
    },
]


def generate_postpayment_report(payment):
    """Generate post-payment report"""
    print(f"\n{'='*80}")
    print(f"📄 {payment['name']}: Generating Post-Payment Report")
    print(f"   UETR: {payment['uetr']}")
    print(f"{'='*80}")

    headers = {
        "Authorization": f"Bearer {JWT_BEARER}",
        "Content-Type": "application/json",
    }

    url = f"{API_BASE_URL}/escrow/postpaymentreport"
    params = {"uetr": payment["uetr"], "pid": payment["pid"]}

    try:
        response = requests.post(url, headers=headers, params=params, timeout=60)
        print(f"Status: {response.status_code}")

        if response.status_code == 200:
            try:
                result = response.json()
                print(f"✅ Success: {json.dumps(result, indent=2)}")
                return {"success": True, "data": result}
            except:
                print(f"✅ Success (empty response)")
                return {"success": True, "data": {}}
        else:
            print(f"❌ Failed: {response.text}")
            return {"success": False, "error": f"HTTP {response.status_code}"}
    except Exception as e:
        print(f"❌ Error: {e}")
        return {"success": False, "error": str(e)}


def main():
    print("\n" + "=" * 80)
    print("🚀 FINAL WORKFLOW EXECUTION")
    print("=" * 80)
    print(f"JWT Token: {JWT_BEARER[:50]}...")
    print("=" * 80)

    results = []
    for payment in PAYMENTS:
        result = generate_postpayment_report(payment)
        results.append(
            {"payment": payment["name"], "uetr": payment["uetr"], "result": result}
        )
        time.sleep(2)

    output_file = f"final_workflows_{int(time.time())}.json"
    with open(output_file, "w") as f:
        json.dump(results, f, indent=2)

    successful = len([r for r in results if r["result"].get("success")])
    print(f"\n{'='*80}")
    print(f"✅ Completed: {successful}/{len(results)} successful")
    print(f"Results: {output_file}")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    main()
