#!/usr/bin/env python3

import json
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from kip_pack.pack_builder import PaymentContext, build_kip_pack


def main():
    """Generate comprehensive KIP report packs for sample payment data."""

    sample_file = "sample_payments.json"
    if not os.path.exists(sample_file):
        print(f"Error: {sample_file} not found")
        return 1

    with open(sample_file, "r") as f:
        payments = json.load(f)

    print(f"Loaded {len(payments)} sample payments for KIP pack generation")

    output_dir = "kip_reports"
    os.makedirs(output_dir, exist_ok=True)

    results = {"count": 0, "skipped": 0, "packs": []}

    for i, payment in enumerate(payments):
        print(f"\nProcessing payment {i+1}/{len(payments)}: {payment['pid']}")

        try:
            ctx = PaymentContext(
                pid=payment["pid"],
                uetr=payment["uetr"],
                trn=payment["trn"],
                amount=payment["amount"],
                ccy=payment["currency"],
                value_date=datetime.strptime(payment["valueDate"], "%Y-%m-%d"),
                sender_bank_bic=payment["senderBic"],
                receiver_bank_bic=payment["receiverBic"],
                ordering_customer=payment["orderingCustomer"],
                beneficiary_name=payment["beneficiaryName"],
                beneficiary_account=payment["beneficiaryAccount"],
                kore_id=payment["koreId"],
                mode=payment["message_format"],
                beneficiary_country=payment["beneficiaryCountry"],
                bank_style="hsbc_hk",  # Use HSBC HK styling as default
            )

            print(f"  - Amount: {payment['currency']} {payment['amount']:,.2f}")
            print(f"  - Beneficiary: {payment['beneficiaryName']}")
            print(f"  - Message Format: {payment['message_format'].upper()}")

            pack_files = build_kip_pack(ctx, output_dir, layout="full")

            print(f"  ✓ Generated individual comprehensive KIP pack:")
            actual_files = []
            for file_path in pack_files:
                if os.path.exists(file_path):
                    file_size = os.path.getsize(file_path)
                    print(f"    - {os.path.basename(file_path)} ({file_size:,} bytes)")
                    actual_files.append(file_path)
                else:
                    print(f"    - {os.path.basename(file_path)} (not found)")

            results["packs"].append(
                {
                    "pid": payment["pid"],
                    "uetr": payment["uetr"],
                    "trn": payment["trn"],
                    "amount": f"{payment['currency']} {payment['amount']:,.2f}",
                    "beneficiary": payment["beneficiaryName"],
                    "paths": actual_files,
                    "status": "success",
                    "files_generated": len(actual_files),
                }
            )
            results["count"] += 1

        except Exception as e:
            print(f"  ✗ Error generating pack for {payment['pid']}: {e}")
            results["packs"].append(
                {
                    "pid": payment.get("pid", "unknown"),
                    "error": str(e),
                    "status": "error",
                }
            )

    index_path = os.path.join(
        output_dir,
        f"sample_kip_generation_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
    )
    with open(index_path, "w") as f:
        json.dump(results, f, indent=2)

    print(f"\n🎉 KIP pack generation completed!")
    print(f"   - Successfully generated: {results['count']} comprehensive KIP packs")
    print(f"   - Output directory: {output_dir}")
    print(f"   - Results index: {index_path}")

    print(f"\n📁 Generated files in {output_dir}:")
    for file_path in sorted(Path(output_dir).glob("*")):
        if file_path.is_file():
            file_size = file_path.stat().st_size
            print(f"   - {file_path.name} ({file_size:,} bytes)")

    return 0


if __name__ == "__main__":
    sys.exit(main())
