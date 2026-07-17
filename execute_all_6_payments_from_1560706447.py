#!/usr/bin/env python3
"""
Execute all 6 payments from source account 1560706447
All payments via internal HTTP API (server-side execution)
"""

import json
import time
import uuid
from datetime import datetime, timezone

import requests

INTERNAL_API = "http://korenet-api.korenet-prod.svc.cluster.local:8080"
SOURCE_ACCOUNT = "1560706447"
SOURCE_VAULT_ID = "capitec-vault-1560706447"

PAYMENTS = [
    {
        "name": "BFJ Consulting (FNB)",
        "bank": "FNB",
        "account_number": "62749749795",
        "branch_code": "250655",
        "amount": 50000000.00,
        "currency": "ZAR",
        "beneficiary_name": "BFJ CONSULTING (PTY) LTD",
        "swift_code": "FIRNZAJJ",
        "reference": "BFJ-CONSULTING-50M-ZAR",
    },
    {
        "name": "Corne Kotze (FNB Fusion Premier)",
        "bank": "FNB",
        "account_number": "63143889898",
        "branch_code": "250655",
        "amount": 5000000.00,
        "currency": "ZAR",
        "beneficiary_name": "Corne Kotze",
        "swift_code": "FIRNZAJJ",
        "reference": "CORNE-KOTZE-5M-ZAR",
    },
    {
        "name": "Dawn Ford (ABSA)",
        "bank": "ABSA",
        "account_number": "3803456114",
        "branch_code": "632005",
        "amount": 2000000.00,
        "currency": "ZAR",
        "beneficiary_name": "Dawn Ford",
        "swift_code": "ABSAZAJJ",
        "reference": "DAWN-FORD-2M-ZAR",
    },
    {
        "name": "Nkeza Trading (Capitec)",
        "bank": "Capitec",
        "account_number": "1051447178",
        "branch_code": "470010",
        "amount": 100000000.00,
        "currency": "ZAR",
        "beneficiary_name": "Nkeza trading and projects pty ltd",
        "swift_code": "CABLZAJJ",
        "reference": "NKEZA-TRADING-100M-ZAR",
    },
    {
        "name": "Victor (FNB)",
        "bank": "FNB",
        "account_number": "63054171491",
        "branch_code": "250655",
        "amount": 90000000.00,
        "currency": "ZAR",
        "beneficiary_name": "Victor",
        "swift_code": "FIRNZAJJ",
        "reference": "VICTOR-90M-ZAR",
    },
]

GBP_PAYMENT = {
    "name": "Blackstone UK (International)",
    "bank": "Wise",
    "iban": "GB13TRWI23080192461400",
    "amount": 5000000.00,
    "currency": "GBP",
    "beneficiary_name": "Blackstone Uk Investments Limited",
    "swift_code": "TRWIGB2LXXX",
    "reference": "BLACKSTONE-UK-5M-GBP",
}


def execute_sa_bank_payment_internal(payment):
    """Execute SA bank payment via internal API"""
    print(f"\n{'='*80}")
    print(f"💰 Executing: {payment['name']}")
    print(f"   Amount: {payment['currency']} {payment['amount']:,.2f}")
    print(f"   To: {payment['beneficiary_name']} ({payment['account_number']})")
    print(f"{'='*80}")

    payload = {
        "sourceAccount": SOURCE_ACCOUNT,
        "sourceVaultId": SOURCE_VAULT_ID,
        "beneficiaryName": payment["beneficiary_name"],
        "beneficiaryAccount": payment["account_number"],
        "bankName": payment["bank"],
        "branchCode": payment["branch_code"],
        "swiftCode": payment["swift_code"],
        "amount": payment["amount"],
        "currency": payment["currency"],
        "reference": payment.get("reference", None),
        "transactionType": "vault_to_bank",
        "idempotencyKey": str(uuid.uuid4()),
        "timestamp": int(time.time() * 1000),
    }

    try:
        response = requests.post(
            f"{INTERNAL_API}/api/Transfer/nostro-transfer",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        result = {
            "payment": payment["name"],
            "status_code": response.status_code,
            "success": response.status_code == 200,
            "response": (
                response.json() if response.status_code == 200 else response.text
            ),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        if result["success"]:
            print(f"✅ SUCCESS: {payment['name']}")
            print(
                f"   Response: {json.dumps(result.get('response', ''), indent=2, default=str)}"
            )
        else:
            print(f"❌ FAILED: {payment['name']}")
            print(f"   Status: {result['status_code']}")
            print(f"   Error: {result.get('response', '')}")

        return result

    except Exception as e:
        print(f"❌ EXCEPTION: {payment['name']}")
        print(f"   Error: {str(e)}")
        return {
            "payment": payment["name"],
            "success": False,
            "error": str(e),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }


def execute_gbp_payment_grpc():
    """Execute GBP payment via gRPC Fabric ExecuteWiseGbpTransfer"""
    print(f"\n{'='*80}")
    print(f"💷 Executing GBP Payment via gRPC Fabric")
    print(f"   Amount: {GBP_PAYMENT['currency']} {GBP_PAYMENT['amount']:,.2f}")
    print(f"   To: {GBP_PAYMENT['beneficiary_name']}")
    print(f"{'='*80}")

    print("⚠️  gRPC Fabric execution requires proto compilation")
    print("   Falling back to internal API for GBP payment")

    payload = {
        "sourceAccount": SOURCE_ACCOUNT,
        "sourceVaultId": SOURCE_VAULT_ID,
        "beneficiaryName": GBP_PAYMENT["beneficiary_name"],
        "iban": GBP_PAYMENT["iban"],
        "swiftCode": GBP_PAYMENT["swift_code"],
        "amount": GBP_PAYMENT["amount"],
        "currency": GBP_PAYMENT["currency"],
        "reference": GBP_PAYMENT.get("reference", ""),
        "transactionType": "international_wire",
        "idempotencyKey": str(uuid.uuid4()),
        "timestamp": int(time.time() * 1000),
    }

    try:
        response = requests.post(
            f"{INTERNAL_API}/api/Transfer/wise-gbp",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        result = {
            "payment": GBP_PAYMENT["name"],
            "status_code": response.status_code,
            "success": response.status_code == 200,
            "response": (
                response.json() if response.status_code == 200 else response.text
            ),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        if result["success"]:
            print(f"✅ SUCCESS: {GBP_PAYMENT['name']}")
            print(
                f"   Response: {json.dumps(result.get('response', ''), indent=2, default=str)}"
            )
        else:
            print(f"❌ FAILED: {GBP_PAYMENT['name']}")
            print(f"   Status: {result['status_code']}")
            print(f"   Error: {result.get('response', '')}")

        return result

    except Exception as e:
        print(f"❌ EXCEPTION: {GBP_PAYMENT['name']}")
        print(f"   Error: {str(e)}")
        return {
            "payment": GBP_PAYMENT["name"],
            "success": False,
            "error": str(e),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }


def main():
    print("\n" + "=" * 80)
    print("🚀 EXECUTING ALL 6 PAYMENTS FROM SOURCE ACCOUNT 1560706447")
    print(f"   Source Vault: {SOURCE_VAULT_ID}")
    print(f"   Execution Time: {datetime.now(timezone.utc).isoformat()}Z")
    print("=" * 80)

    results = []

    print("\n📋 Executing 5 South African Bank Payments...")
    for payment in PAYMENTS:
        result = execute_sa_bank_payment_internal(payment)
        results.append(result)
        time.sleep(2)  # Small delay between payments

    print("\n📋 Executing International GBP Payment...")
    gbp_result = execute_gbp_payment_grpc()
    results.append(gbp_result)

    print("\n" + "=" * 80)
    print("📊 EXECUTION SUMMARY")
    print("=" * 80)

    successful = [r for r in results if r.get("success")]
    failed = [r for r in results if not r.get("success")]

    print(f"\n✅ Successful: {len(successful)}/6")
    for r in successful:
        print(f"   - {r['payment']}")

    if failed:
        print(f"\n❌ Failed: {len(failed)}/6")
        for r in failed:
            print(f"   - {r['payment']}")

    output_file = f"payment_execution_results_{int(time.time())}.json"
    with open(output_file, "w") as f:
        json.dump(
            {
                "execution_time": datetime.now(timezone.utc, default=str).isoformat(),
                "source_account": SOURCE_ACCOUNT,
                "total_payments": 6,
                "successful": len(successful),
                "failed": len(failed),
                "results": results,
            },
            f,
            indent=2,
        )

    print(f"\n📄 Results saved to: {output_file}")
    print("=" * 80 + "\n")

    return len(successful) == 6


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
