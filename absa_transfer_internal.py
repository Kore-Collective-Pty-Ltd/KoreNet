#!/usr/bin/env python3
"""
Internal cluster ABSA transfer script - runs inside python-bastion pod.
Uses Python's http.client to make API calls without needing curl.
"""

import json
import http.client
import sys
from datetime import datetime, timezone


def execute_transfer(transfer_data):
    """Execute ABSA transfer using internal cluster API"""

    conn = http.client.HTTPConnection(
        "korenet-api.korenet-prod.svc.cluster.local", 8080
    )

    headers = {
        "Content-Type": "application/json",
        "X-KoreNet-Client": "internal-bastion/v1.0",
        "X-Internal-Request": "true",
    }

    body = json.dumps(transfer_data)

    try:
        conn.request("POST", "/api/transfer/absa-from-vault", body, headers)
        response = conn.getresponse()

        response_data = response.read().decode()
        status_code = response.status

        return {
            "success": status_code in [200, 201],
            "status_code": status_code,
            "response": response_data,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    finally:
        conn.close()


def main():
    print("🔧 ABSA Transfer Execution - Internal Cluster")
    print("=" * 70)

    payments = [
        {
            "name": "133M ZAR - Marjorie Bingham Attorneys",
            "VaultId": "KORE-VLT-CF417B36-4B58",
            "AccountId": "4073903162",
            "Amount": 133000000.00,
            "Currency": "ZAR",
            "Reference": "ABSA-133M-MARJORIE-BINGHAM-TRUST",
            "Signers": ["General Benjii", "BW Maiden"],
        },
        {
            "name": "30M ZAR - Marjorie Bingham Attorneys",
            "VaultId": "KORE-VLT-CF417B36-4B58",
            "AccountId": "4073903162",
            "Amount": 30000000.00,
            "Currency": "ZAR",
            "Reference": "ABSA-30M-MARJORIE-BINGHAM-TRUST",
            "Signers": ["General Benjii", "BW Maiden"],
        },
        {
            "name": "2.5M ZAR - Dr Li Strydom",
            "VaultId": "KORE-VLT-CF417B36-4B58",
            "AccountId": "4051895797",
            "Amount": 2500000.00,
            "Currency": "ZAR",
            "Reference": "ABSA-2_5M-DR-STRYDOM",
            "Signers": ["General Benjii", "BW Maiden"],
        },
    ]

    results = []
    for payment in payments:
        print(f"\n{'=' * 70}")
        print(f"💰 {payment['name']}")
        print(f"📊 Amount: {payment['Amount']:,.2f} {payment['Currency']}")
        print(f"🏦 Account: {payment['AccountId']}")
        print("-" * 70)

        transfer_data = {k: v for k, v in payment.items() if k != "name"}
        result = execute_transfer(transfer_data)

        result["name"] = payment["name"]
        result["amount"] = payment["Amount"]
        result["account"] = payment["AccountId"]

        if result["success"]:
            print(f"✅ SUCCESS - HTTP {result['status_code']}")
            print(f"✅ Transfer accepted by ABSA API")
        else:
            print(f"❌ FAILED")
            if "error" in result:
                print(f"❌ Error: {result['error']}")
            else:
                print(f"❌ HTTP {result.get('status_code', 'N/A')}")

        print(f"📄 Response: {result.get('response', 'N/A')[:300]}")
        results.append(result)

    print("\n" + "=" * 70)
    print("📊 EXECUTION SUMMARY")
    print("=" * 70)

    successful = [r for r in results if r["success"]]
    failed = [r for r in results if not r["success"]]

    print(f"✅ Successful: {len(successful)}")
    print(f"❌ Failed: {len(failed)}")

    total_success = sum(r["amount"] for r in successful)
    print(f"💰 Total transferred: {total_success:,.2f} ZAR")

    print("\n--- JSON RESULTS ---")
    print(
        json.dumps(
            {
                "successful": len(successful),
                "failed": len(failed),
                "total_amount": total_success,
                "results": results,
            }
        )
    )

    return 0 if len(failed) == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
