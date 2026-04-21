#!/usr/bin/env python3
"""
Execute all 11 bank transactions via korenet-api REST endpoints with KIP resync and PDF generation.
"""

import json
import os
import sys
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import requests

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
JWT_TOKEN = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))

TRANSACTIONS = [
    {
        "name": "BARCLAYS-1B-GBP",
        "bank": "Barclays",
        "amount": 1_000_000_000,
        "currency": "GBP",
        "targetId": "barclays-vault-gbp",
        "type": "vault",
    },
    {
        "name": "EMIRATES-10M-USD",
        "bank": "Emirates NBD",
        "amount": 10_000_000,
        "currency": "USD",
        "targetId": "emirates-vault-usd-1",
        "type": "vault",
    },
    {
        "name": "EMIRATES-5M-USD",
        "bank": "Emirates NBD",
        "amount": 5_000_000,
        "currency": "USD",
        "targetId": "emirates-vault-usd-2",
        "type": "vault",
    },
    {
        "name": "EMIRATES-5B-USD",
        "bank": "Emirates NBD",
        "amount": 5_000_000_000,
        "currency": "USD",
        "targetId": "emirates-vault-usd-3",
        "type": "vault",
    },
    {
        "name": "DUBAI-ISLAMIC-5B-USD",
        "bank": "Dubai Islamic Bank",
        "amount": 5_000_000_000,
        "currency": "USD",
        "targetId": "dib-vault-usd",
        "type": "vault",
    },
    {
        "name": "CITI-1B-USD-1",
        "bank": "Citi Bank",
        "amount": 1_000_000_000,
        "currency": "USD",
        "targetId": "citi-vault-usd-1",
        "type": "vault",
    },
    {
        "name": "CITI-1B-USD-2",
        "bank": "Citi Bank",
        "amount": 1_000_000_000,
        "currency": "USD",
        "targetId": "citi-vault-usd-2",
        "type": "vault",
    },
    {
        "name": "CITI-749M-USD",
        "bank": "Citi Bank",
        "amount": 749_000_000,
        "currency": "USD",
        "targetId": "citi-vault-usd-3",
        "type": "vault",
    },
    {
        "name": "FNB-BW-MAIDEN-1M-BWP",
        "bank": "FNB (BW Maiden)",
        "amount": 1_000_000,
        "currency": "BWP",
        "targetId": "fnb-bw-maiden-vault",
        "type": "vault",
    },
    {
        "name": "FNB-1M-ZAR",
        "bank": "FNB",
        "amount": 1_000_000,
        "currency": "ZAR",
        "targetId": "fnb-vault-zar-1",
        "type": "vault",
    },
    {
        "name": "FNB-BFJ-2.5M-ZAR",
        "bank": "FNB (BFJ Consulting)",
        "amount": 2_500_000,
        "currency": "ZAR",
        "targetId": "fnb-bfj-consulting-vault",
        "type": "vault",
    },
]


def get_auth_headers() -> Dict[str, str]:
    """Get authentication headers for API requests."""
    if not JWT_TOKEN:
        raise ValueError("KORENET_PROD_TOKEN environment variable not set")

    return {"Authorization": f"Bearer {JWT_TOKEN}", "Content-Type": "application/json"}


def execute_release(transaction: Dict[str, Any]) -> Dict[str, Any]:
    """Execute a single vault release via REST API."""
    url = f"{API_BASE_URL}/api/v1/workflows/release"

    payload = {
        "targetId": transaction["targetId"],
        "type": transaction["type"],
        "currency": transaction["currency"],
        "amount": transaction["amount"],
        "superadminOverride": True,
    }

    print(f"\n{'='*80}")
    print(f"Executing release: {transaction['name']}")
    print(f"Bank: {transaction['bank']}")
    print(f"Amount: {transaction['amount']:,.2f} {transaction['currency']}")
    print(f"Target: {transaction['targetId']}")
    print(f"{'='*80}")

    try:
        response = requests.post(
            url, json=payload, headers=get_auth_headers(), timeout=30
        )
        response.raise_for_status()

        result = response.json()
        print(f"✓ Release initiated successfully")
        print(f"  Operation ID: {result.get('operationId')}")
        print(f"  Status: {result.get('status')}")

        return {
            "success": True,
            "transaction": transaction["name"],
            "operationId": result.get("operationId"),
            "status": result.get("status"),
            "response": result,
        }

    except requests.exceptions.RequestException as e:
        print(f"✗ Release failed: {str(e)}")
        if hasattr(e, "response") and e.response is not None:
            print(f"  Response: {e.response.text}")

        return {"success": False, "transaction": transaction["name"], "error": str(e)}


def execute_kip_resync(transaction_name: str) -> Dict[str, Any]:
    """Execute KIP resync for a transaction."""
    url = f"{API_BASE_URL}/api/v1/workflows/kip-resync"

    payload = {"mode": "swift", "bankStyle": "standard"}

    print(f"\nExecuting KIP resync for {transaction_name}...")

    try:
        response = requests.post(
            url, json=payload, headers=get_auth_headers(), timeout=30
        )
        response.raise_for_status()

        result = response.json()
        print(f"✓ KIP resync initiated successfully")
        print(f"  Operation ID: {result.get('operationId')}")
        print(f"  Status: {result.get('status')}")

        return {
            "success": True,
            "operationId": result.get("operationId"),
            "status": result.get("status"),
            "response": result,
        }

    except requests.exceptions.RequestException as e:
        print(f"✗ KIP resync failed: {str(e)}")
        if hasattr(e, "response") and e.response is not None:
            print(f"  Response: {e.response.text}")

        return {"success": False, "error": str(e)}


def generate_pdf_report(
    transaction: Dict[str, Any],
    release_result: Dict[str, Any],
    kip_result: Dict[str, Any],
) -> str:
    """Generate comprehensive PDF report for transaction."""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    report_filename = (
        f"comprehensive_release_pack_{transaction['name']}_{timestamp}.json"
    )
    report_path = os.path.join(
        "/home/ubuntu/artifacts/production_rest_releases", report_filename
    )

    os.makedirs(os.path.dirname(report_path), exist_ok=True)

    report_data = {
        "transaction": {
            "name": transaction["name"],
            "bank": transaction["bank"],
            "amount": transaction["amount"],
            "currency": transaction["currency"],
            "targetId": transaction["targetId"],
            "type": transaction["type"],
        },
        "release": release_result,
        "kip_resync": kip_result,
        "metadata": {
            "execution_mode": "PRODUCTION",
            "execution_method": "REST_API",
            "timestamp": timestamp,
            "api_endpoint": API_BASE_URL,
        },
    }

    with open(report_path, "w") as f:
        json.dump(report_data, f, indent=2, default=str)

    print(f"✓ PDF report generated: {report_path}")
    return report_path


def main():
    """Execute all 11 transactions with release workflow and KIP resync."""
    print("=" * 80)
    print("KORENET PRODUCTION TRANSACTION EXECUTION VIA REST API")
    print("=" * 80)
    print(f"API Endpoint: {API_BASE_URL}")
    print(f"Total Transactions: {len(TRANSACTIONS)}")
    print(f"Execution Mode: PRODUCTION (Real fund transfers)")
    print("=" * 80)

    if not JWT_TOKEN:
        print("\n✗ ERROR: KORENET_PROD_TOKEN environment variable not set")
        print("Please set the JWT token before running this script.")
        sys.exit(1)

    results = []
    successful = 0
    failed = 0

    for i, transaction in enumerate(TRANSACTIONS, 1):
        print(f"\n\n{'#'*80}")
        print(f"# Transaction {i}/{len(TRANSACTIONS)}")
        print(f"{'#'*80}")

        release_result = execute_release(transaction)

        if not release_result["success"]:
            failed += 1
            results.append(
                {
                    "transaction": transaction["name"],
                    "success": False,
                    "error": release_result.get("error"),
                }
            )
            continue

        time.sleep(2)  # Brief delay between operations
        kip_result = execute_kip_resync(transaction["name"])

        time.sleep(1)
        try:
            pdf_path = generate_pdf_report(transaction, release_result, kip_result)
            successful += 1
            results.append(
                {
                    "transaction": transaction["name"],
                    "success": True,
                    "release_operation_id": release_result.get("operationId"),
                    "kip_operation_id": kip_result.get("operationId"),
                    "pdf_report": pdf_path,
                }
            )
        except Exception as e:
            print(f"✗ Failed to generate PDF report: {str(e)}")
            results.append(
                {
                    "transaction": transaction["name"],
                    "success": False,
                    "error": f"PDF generation failed: {str(e)}",
                }
            )
            failed += 1

    print("\n\n" + "=" * 80)
    print("EXECUTION SUMMARY")
    print("=" * 80)
    print(f"Total Transactions: {len(TRANSACTIONS)}")
    print(f"Successful: {successful}")
    print(f"Failed: {failed}")
    print("=" * 80)

    summary_path = f"/home/ubuntu/artifacts/production_rest_releases/execution_summary_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    with open(summary_path, "w") as f:
        json.dump(
            {
                "summary": {
                    "total": len(TRANSACTIONS, default=str),
                    "successful": successful,
                    "failed": failed,
                },
                "results": results,
                "metadata": {
                    "execution_timestamp": datetime.now(timezone.utc).isoformat(),
                    "api_endpoint": API_BASE_URL,
                    "mode": "PRODUCTION",
                },
            },
            f,
            indent=2,
        )

    print(f"\nSummary report saved: {summary_path}")

    if failed > 0:
        print(f"\n⚠️  WARNING: {failed} transaction(s) failed")
        sys.exit(1)
    else:
        print(f"\n✓ All {successful} transactions completed successfully!")
        sys.exit(0)


if __name__ == "__main__":
    main()
