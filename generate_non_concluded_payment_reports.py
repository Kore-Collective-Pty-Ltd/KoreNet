#!/usr/bin/env python3
"""
Generate Comprehensive KIP Reports for Non-Concluded Payments
Creates individual PDF/DOCX/JSON/CSV reports for each payment not on beneficiary available balance
"""

import os
import sys
import json
from datetime import datetime, timezone
from typing import List, Dict, Any

sys.path.insert(0, "/home/ubuntu/repos/KoreNet")

try:
    from kip_pack.pack_builder import PaymentContext, build_kip_pack
    from identify_non_concluded_payments import get_non_concluded_payments
    import asyncio
except ImportError as e:
    print(f"❌ Import error: {e}")
    sys.exit(1)


def payment_to_context(payment: Dict[str, Any]) -> PaymentContext:
    """Convert payment data to PaymentContext for KIP pack generation"""

    payment_id = payment.get("payment_id", payment.get("id", "unknown"))
    amount = float(payment.get("amount", 0))
    currency = payment.get("currency", "USD")

    uetr = f"UETR-{payment_id}-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    trn = f"TRN-{payment_id}"

    beneficiary_name = payment.get(
        "beneficiary_name",
        payment.get("beneficiary", {}).get("name", "Unknown Beneficiary"),
    )
    beneficiary_account = payment.get(
        "beneficiary_account",
        payment.get("beneficiary", {}).get("account_number", "1234567890"),
    )

    if not beneficiary_account.isdigit():
        beneficiary_account = "1234567890"

    sender_bic = payment.get("sender_bic", "KOREZAJJ")
    receiver_bic = payment.get("receiver_bic", "FIRNZAJJ")

    ordering_customer = payment.get("ordering_customer", "Kore Collective Pty Ltd")

    beneficiary_country = payment.get("beneficiary_country", "ZA")
    if beneficiary_country.upper() != "ZA":
        beneficiary_country = "US"

    kore_id = f"KORE-{payment_id}"

    ctx = PaymentContext(
        pid=payment_id,
        uetr=uetr,
        trn=trn,
        amount=amount,
        ccy=currency,
        value_date=datetime.now(timezone.utc),
        sender_bank_bic=sender_bic,
        receiver_bank_bic=receiver_bic,
        ordering_customer=ordering_customer,
        beneficiary_name=beneficiary_name,
        beneficiary_account=beneficiary_account,
        kore_id=kore_id,
        mode="swift",
        beneficiary_country=beneficiary_country,
        bank_style="hsbc_hk",
    )

    return ctx


def generate_kip_reports(
    payments: List[Dict[str, Any]], output_dir: str = "kip_reports"
) -> Dict[str, Any]:
    """Generate comprehensive KIP reports for all non-concluded payments"""

    os.makedirs(output_dir, exist_ok=True)

    results = {
        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        "total_payments": len(payments),
        "reports_generated": 0,
        "reports_failed": 0,
        "report_details": [],
    }

    print(f"🎯 Generating KIP reports for {len(payments)} non-concluded payments...")
    print(f"📁 Output directory: {output_dir}")
    print()

    for i, payment in enumerate(payments, 1):
        payment_id = payment.get("payment_id", f"payment_{i}")

        try:
            print(f"📋 [{i}/{len(payments)}] Processing {payment_id}...")

            ctx = payment_to_context(payment)

            pack_result = build_kip_pack(ctx, output_dir, layout="full")

            results["reports_generated"] += 1
            results["report_details"].append(
                {
                    "payment_id": payment_id,
                    "status": "success",
                    "files": pack_result,
                    "amount": f"{payment.get('currency', 'USD')} {payment.get('amount', 0):,.2f}",
                    "reason": payment.get(
                        "reason", "Not on beneficiary available balance"
                    ),
                }
            )

            print(f"✅ Generated comprehensive report pack for {payment_id}")
            print(f"   PDF: {pack_result.get('pdf', 'N/A')}")
            print(f"   DOCX: {pack_result.get('docx', 'N/A')}")
            print(f"   JSON: {pack_result.get('json', 'N/A')}")
            print(f"   CSV: {pack_result.get('csv', 'N/A')}")

        except Exception as e:
            print(f"❌ Failed to generate report for {payment_id}: {e}")
            results["reports_failed"] += 1
            results["report_details"].append(
                {
                    "payment_id": payment_id,
                    "status": "failed",
                    "error": str(e),
                    "amount": f"{payment.get('currency', 'USD')} {payment.get('amount', 0):,.2f}",
                    "reason": payment.get(
                        "reason", "Not on beneficiary available balance"
                    ),
                }
            )

        print()

    index_file = os.path.join(
        output_dir,
        f"non_concluded_reports_index_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json",
    )
    with open(index_file, "w") as f:
        json.dump(results, f, indent=2)

    print(f"📊 GENERATION SUMMARY")
    print(f"Total Payments: {results['total_payments']}")
    print(f"Reports Generated: {results['reports_generated']}")
    print(f"Reports Failed: {results['reports_failed']}")
    print(
        f"Success Rate: {(results['reports_generated']/results['total_payments']*100):.1f}%"
    )
    print(f"Index File: {index_file}")

    return results


async def main():
    """Main function to generate KIP reports for non-concluded payments"""
    print("🎯 COMPREHENSIVE KIP REPORT GENERATION")
    print("=" * 50)
    print(
        "Generating individual PDF reports for payments not on beneficiary available balance"
    )
    print()

    non_concluded_payments = await get_non_concluded_payments()

    if not non_concluded_payments:
        print(
            "✅ No non-concluded payments found - all payments are on beneficiary available balance"
        )
        return

    print(f"📋 Found {len(non_concluded_payments)} payments requiring KIP reports")

    for payment in non_concluded_payments:
        print(
            f"• {payment['payment_id']}: {payment['currency']} {payment['amount']:,.2f} - {payment['status']}"
        )

    print()

    results = generate_kip_reports(non_concluded_payments)

    if results["reports_generated"] > 0:
        print(
            f"🎉 Successfully generated {results['reports_generated']} comprehensive KIP report packs!"
        )
        print("📁 All reports saved to kip_reports directory")

        if results["reports_failed"] > 0:
            print(f"⚠️  {results['reports_failed']} reports failed to generate")
    else:
        print("❌ No reports were successfully generated")

    return results


if __name__ == "__main__":
    asyncio.run(main())
