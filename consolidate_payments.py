#!/usr/bin/env python3
"""
Consolidate All Available Payment Data from KoreNet Sources
Temporary script for data analysis and consolidation
"""

import json
import os
import re
from datetime import datetime, timezone


def parse_amount(amount_str):
    """Parse amount string handling various formats"""
    if isinstance(amount_str, (int, float)):
        return float(amount_str)
    if not amount_str:
        return 0.0

    amount_clean = re.sub(
        r"[A-Z]{3,4}\s*", "", str(amount_str)
    )  # Remove currency codes
    amount_clean = re.sub(r"[,\s]", "", amount_clean)  # Remove commas and spaces

    try:
        return float(amount_clean)
    except:
        return 0.0


def main():
    """Consolidate all available payment data"""
    print("🔍 COMPREHENSIVE KORENET PAYMENT CONSOLIDATION")
    print("=" * 60)

    payment_files = [
        "transactions-2025-07-08.json",
        "last-2-days-payments-report.json",
        "comprehensive-transaction-report-2025-07-08.json",
        "korenet_payment_execution_results.json",
        "yesterday-transactions-report.json",
    ]

    all_payments = []
    sources_loaded = []

    for file_path in payment_files:
        if os.path.exists(file_path):
            try:
                with open(file_path, "r") as f:
                    data = json.load(f)

                payments = []
                if isinstance(data, dict):
                    payments = data.get(
                        "payments", data.get("transactions", data.get("results", []))
                    )
                    if "payment_summary" in data:
                        payments.extend(data["payment_summary"])
                elif isinstance(data, list):
                    payments = data

                if payments:
                    all_payments.extend(payments)
                    sources_loaded.append(f"{file_path}: {len(payments)} payments")
                    print(f"✅ Loaded {len(payments)} payments from {file_path}")
                else:
                    print(f"⚠️ No payments found in {file_path}")

            except Exception as e:
                print(f"❌ Error loading {file_path}: {e}")
        else:
            print(f"❌ File not found: {file_path}")

    print(f"\n📊 CONSOLIDATION SUMMARY:")
    print(f"Total payments loaded: {len(all_payments)}")
    print(f"Sources: {len(sources_loaded)}")

    unique_payments = []
    seen_ids = set()
    currencies = {}

    for payment in all_payments:
        payment_id = (
            payment.get("pid")
            or payment.get("id")
            or payment.get("transactionHash")
            or payment.get("hash")
            or payment.get("transaction_id")
            or payment.get("transaction_hash")
        )

        if payment_id and payment_id not in seen_ids:
            seen_ids.add(payment_id)
            unique_payments.append(payment)
        elif not payment_id:
            unique_payments.append(payment)

        currency = payment.get("currency", payment.get("ccy", "Unknown"))
        amount = parse_amount(payment.get("amount", 0))

        if currency not in currencies:
            currencies[currency] = {"count": 0, "total": 0}
        currencies[currency]["count"] += 1
        currencies[currency]["total"] += amount

    print(f"Unique payments: {len(unique_payments)}")
    print(f"\n💰 BY CURRENCY:")
    for currency, data in currencies.items():
        print(f'  {currency}: {data["count"]} payments, {data["total"]:,.2f} total')

    output = {
        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        "total_payments": len(unique_payments),
        "unique_payments": len(unique_payments),
        "sources_loaded": sources_loaded,
        "currency_summary": currencies,
        "payments": unique_payments,
    }

    with open("consolidated_all_payments.json", "w") as f:
        json.dump(output, f, indent=2)

    print(f"\n💾 Consolidated results saved to: consolidated_all_payments.json")

    print(f"\n📋 DETAILED PAYMENT BREAKDOWN:")
    payment_types = {}
    for payment in unique_payments:
        ptype = payment.get("type", "Unknown")
        if ptype not in payment_types:
            payment_types[ptype] = 0
        payment_types[ptype] += 1

    for ptype, count in payment_types.items():
        print(f"  {ptype}: {count} payments")

    print(f"\n📄 SAMPLE PAYMENTS:")
    for i, payment in enumerate(unique_payments[:5]):
        print(f'  {i+1}. ID: {payment.get("id", payment.get("pid", "N/A"))}')
        print(f'     Type: {payment.get("type", "N/A")}')
        print(
            f'     Amount: {payment.get("currency", "")} {payment.get("amount", "N/A")}'
        )
        print(
            f'     Recipient: {payment.get("recipient", payment.get("beneficiaryName", "N/A"))}'
        )
        print(f'     Status: {payment.get("status", "N/A")}')
        print(f'     Date: {payment.get("timestamp", payment.get("valueDate", "N/A"))}')
        print()

    print(f"\n🎯 COMPREHENSIVE PAYMENT CONSOLIDATION COMPLETE")
    print(f"   Total unique payments: {len(unique_payments)}")
    print(f"   Sources processed: {len(sources_loaded)}")

    return unique_payments, currencies


if __name__ == "__main__":
    main()
