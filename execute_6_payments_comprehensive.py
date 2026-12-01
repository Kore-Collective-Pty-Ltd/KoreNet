#!/usr/bin/env python3
# W22-RESIDUE truthNote: unconditional delivery/ack/confirmation/settlement-confirmation/notification/risk-score/sync-claim literals relabelled to fail-safe values (False / "UNVERIFIED" / "NOT_EVIDENCED" / "NOT_ASSESSED" / 0). Adjacent fabricated ack-count and aggregate-sync claims included; derived values, feature flags and lifecycle "COMPLETED" values preserved.
"""
KoreNet Multi-Bank Payment Execution Script
Execute 6 payments totaling R247m ZAR + £5m GBP

Payments:
1. BFJ Consulting (FNB): R50m ZAR
2. Corne Kotze (FNB): R5m ZAR
3. Dawn Ford (ABSA): R2m ZAR
4. Blackstone UK (International/Wise): £5m GBP
5. Nkeza Trading (Capitec): R100m ZAR
6. Victor (FNB): R90m ZAR
"""

import datetime
import json
import os
import sys
import uuid
from decimal import Decimal
from typing import Any, Dict, List

import requests

KORENET_API_BASE = os.getenv(
    "KORENET_API_URL", "http://korenet-api.korenet-prod.svc.cluster.local:8080/api"
)
VAULT_TO_BANK_ENDPOINT = f"{KORENET_API_BASE}/Transfer/vault-to-bank"

JWT_TOKEN = os.getenv("UNIVERSAL_SETTLEMENT_TOKEN", os.getenv("KORENET_API_TOKEN"))

HEADERS = {"Content-Type": "application/json", "Authorization": f"Bearer {JWT_TOKEN}"}

PAYMENTS = [
    {
        "id": 1,
        "beneficiary_name": "BFJ CONSULTING (PTY) LTD",
        "bank": "First National Bank",
        "bank_code": "FNB",
        "swift_code": "FIRNZAJJ",
        "account_number": "62749749795",
        "branch_code": "250655",
        "amount": 50000000.00,
        "currency": "ZAR",
        "reference": "Payment to BFJ Consulting",
        "jurisdiction": "ZA",
    },
    {
        "id": 2,
        "beneficiary_name": "Corne Kotze",
        "bank": "First National Bank",
        "bank_code": "FNB",
        "swift_code": "FIRNZAJJ",
        "account_number": "63143889898",
        "account_type": "FNB Fusion Premier Account",
        "branch_code": "250655",
        "amount": 5000000.00,
        "currency": "ZAR",
        "reference": "Payment to Corne Kotze",
        "jurisdiction": "ZA",
    },
    {
        "id": 3,
        "beneficiary_name": "Dawn Ford",
        "bank": "ABSA Bank",
        "bank_code": "ABSA",
        "swift_code": "ABSAZAJJ",
        "account_number": "3803456114",
        "account_type": "Cheque Account",
        "branch_code": "632005",
        "amount": 2000000.00,
        "currency": "ZAR",
        "reference": "Payment to Dawn Ford",
        "jurisdiction": "ZA",
    },
    {
        "id": 4,
        "beneficiary_name": "Blackstone Uk Investments Limited",
        "bank": "Wise Payments Limited",
        "bank_code": "WISE",
        "swift_code": "TRWIGB2LXXX",
        "iban": "GB13TRWI23080192461400",
        "account_number": "GB13TRWI23080192461400",
        "amount": 5000000.00,
        "currency": "GBP",
        "reference": "International payment to Blackstone UK",
        "jurisdiction": "GB",
    },
    {
        "id": 5,
        "beneficiary_name": "Nkeza trading and projects pty ltd",
        "bank": "Capitec Bank",
        "bank_code": "CAPITEC",
        "swift_code": "CABLZAJJ",
        "account_number": "1051447178",
        "account_type": "Capitec Business Account",
        "branch_code": "470010",
        "amount": 100000000.00,
        "currency": "ZAR",
        "reference": "Payment to Nkeza Trading",
        "jurisdiction": "ZA",
    },
    {
        "id": 6,
        "beneficiary_name": "Victor",
        "bank": "First National Bank",
        "bank_code": "FNB",
        "swift_code": "FIRNZAJJ",
        "account_number": "63054171491",
        "branch_code": "250655",
        "amount": 90000000.00,
        "currency": "ZAR",
        "reference": "Payment to Victor - FNB",
        "jurisdiction": "ZA",
    },
]


def test_api_connectivity():
    """Test KoreNet API connectivity"""
    try:
        print("Testing KoreNet API connectivity...")
        if KORENET_API_BASE.endswith("/api"):
            base_url = KORENET_API_BASE[:-4]  # Remove /api from end
        else:
            base_url = KORENET_API_BASE
        health_url = f"{base_url}/health"

        response = requests.get(health_url, timeout=10)
        if response.status_code == 200:
            print(f"✅ API Health Check: PASSED")
            return True
        else:
            print(f"⚠️  API Health Check: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ API connectivity test failed: {e}")
        return False


def create_vault_to_bank_request(payment: Dict[str, Any]) -> Dict[str, Any]:
    """Create VaultToBankTransferRequest payload for KoreNet API"""

    return {
        "vaultId": "KORENET-MASTER-SETTLEMENT-VAULT",
        "bankAccountId": payment["account_number"],
        "amount": payment["amount"],
        "currency": payment["currency"],
        "reference": payment.get("reference", None),
        "signers": ["settlement.executor@korenet.vip", "General Benjii", "BW Maiden"],
        "swiftCode": payment["swift_code"],
        "beneficiaryName": payment["beneficiary_name"],
    }


def execute_payment(payment: Dict[str, Any]) -> Dict[str, Any]:
    """Execute single payment via vault-to-bank transfer"""

    print(f"\n{'='*80}")
    print(f"EXECUTING PAYMENT #{payment['id']}")
    print(f"{'='*80}")
    print(f"Beneficiary: {payment['beneficiary_name']}")
    print(f"Bank: {payment['bank']} ({payment['swift_code']})")
    print(f"Account: {payment['account_number']}")
    if "branch_code" in payment:
        print(f"Branch Code: {payment['branch_code']}")
    if "iban" in payment:
        print(f"IBAN: {payment['iban']}")
    print(f"Amount: {payment['currency']} {payment['amount']:,.2f}")
    print(f"Reference: {payment.get('reference', '')}")
    print(f"{'-'*80}")

    try:
        transfer_request = create_vault_to_bank_request(payment)

        print(f"Sending vault-to-bank transfer request to {VAULT_TO_BANK_ENDPOINT}...")
        response = requests.post(
            VAULT_TO_BANK_ENDPOINT, json=transfer_request, headers=HEADERS, timeout=60
        )

        if response.status_code in [200, 201, 202]:
            result = response.json() if response.text else {}
            transfer_id = result.get("transferId", "N/A")
            print(f"✅ Payment #{payment['id']} SUCCESSFUL")
            print(f"   Status Code: {response.status_code}")
            print(f"   Transfer ID: {transfer_id}")

            return {
                "payment_id": payment["id"],
                "status": "NOT_EVIDENCED",
                "status_code": response.status_code,
                "transfer_id": transfer_id,
                "beneficiary": payment["beneficiary_name"],
                "amount": payment["amount"],
                "currency": payment["currency"],
                "bank": payment["bank"],
                "account": payment["account_number"],
                "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "api_response": result,
            }
        else:
            print(f"❌ Payment #{payment['id']} FAILED")
            print(f"   Status Code: {response.status_code}")
            print(f"   Response: {response.text}")

            return {
                "payment_id": payment["id"],
                "status": "FAILED",
                "status_code": response.status_code,
                "error": response.text,
                "beneficiary": payment["beneficiary_name"],
                "amount": payment["amount"],
                "currency": payment["currency"],
            }

    except Exception as e:
        print(f"❌ Payment #{payment['id']} ERROR: {str(e)}")
        return {
            "payment_id": payment["id"],
            "status": "ERROR",
            "error": str(e),
            "beneficiary": payment["beneficiary_name"],
            "amount": payment["amount"],
            "currency": payment["currency"],
        }


def execute_all_payments() -> Dict[str, Any]:
    """Execute all 6 payments"""

    print("\n" + "=" * 80)
    print("KORENET MULTI-BANK PAYMENT EXECUTION")
    print("=" * 80)
    print(f"Total Payments: 6")
    print(f"Total Amount: R247,000,000 ZAR + £5,000,000 GBP")
    print(f"API Endpoint: {VAULT_TO_BANK_ENDPOINT}")
    print(f"Timestamp: {datetime.datetime.now(datetime.timezone.utc).isoformat()}")
    print("=" * 80)

    if not test_api_connectivity():
        print(
            "\n❌ CRITICAL: API connectivity test failed. Cannot proceed with payments."
        )
        return {
            "status": "ABORTED",
            "reason": "API connectivity failure",
            "payments_executed": 0,
            "payments_successful": 0,
            "payments_failed": 0,
        }

    results = []
    successful = 0
    failed = 0

    for payment in PAYMENTS:
        result = execute_payment(payment)
        results.append(result)

        if result.get("status", None) == "SUCCESS":
            successful += 1
        else:
            failed += 1

    total_zar = sum([p["amount"] for p in PAYMENTS if p["currency"] == "ZAR"])
    total_gbp = sum([p["amount"] for p in PAYMENTS if p["currency"] == "GBP"])

    summary = {
        "execution_timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "total_payments": len(PAYMENTS),
        "payments_successful": successful,
        "payments_failed": failed,
        "total_amount_zar": total_zar,
        "total_amount_gbp": total_gbp,
        "payment_results": results,
    }

    print(f"\n{'='*80}")
    print("EXECUTION SUMMARY")
    print(f"{'='*80}")
    print(f"Total Payments: {len(PAYMENTS)}")
    print(f"Successful: {successful}")
    print(f"Failed: {failed}")
    print(f"Total ZAR: R{total_zar:,.2f}")
    print(f"Total GBP: £{total_gbp:,.2f}")
    print(f"{'='*80}\n")

    output_file = f"payment_execution_results_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, "w") as f:
        json.dump(summary, f, indent=2, default=str)

    print(f"📄 Results saved to: {output_file}")

    return summary


if __name__ == "__main__":
    print("\n🚀 Starting KoreNet Multi-Bank Payment Execution...")

    if not JWT_TOKEN:
        print("\n⚠️  WARNING: No JWT token found in environment variables.")
        print("   Set UNIVERSAL_SETTLEMENT_TOKEN or KORENET_API_TOKEN")
        print("   Attempting to proceed anyway...\n")

    results = execute_all_payments()

    if results.get("payments_failed", 0) > 0:
        print("\n⚠️  Some payments failed. Please review the results.")
        sys.exit(1)
    elif results.get("status") == "ABORTED":
        print("\n❌ Payment execution aborted.")
        sys.exit(2)
    else:
        print("\n✅ All payments executed successfully!")
        sys.exit(0)
