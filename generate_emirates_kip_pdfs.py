#!/usr/bin/env python3
"""
Generate PDF versions of Emirates KIP packs using the kip_pack module
"""

import json
import os
from datetime import datetime, timezone
from kip_pack.pack_builder import PaymentContext, build_kip_pack


def generate_kip_pdf_for_transfer(transfer_data, output_dir="emirates_kip_pdfs"):
    """Generate KIP PDF pack for a single transfer"""
    os.makedirs(output_dir, exist_ok=True)

    transfer_id = transfer_data["id"]
    amount = transfer_data["amount"]
    currency = transfer_data["currency"]
    kore_id = transfer_data["kore_id"]
    uetr = transfer_data["uetr"]

    if "ZAR" in transfer_id:
        description = f"9B ZAR to USD Conversion - {transfer_data['description']}"
        ordering_customer = "KORE COLLECTIVE PTY LTD\nZAR to USD Conversion\n9,000,000,000.00 ZAR at rate 18.5"
    else:
        description = transfer_data["description"]
        ordering_customer = "KORE COLLECTIVE PTY LTD\nEmergency Transfer Settlement\nEntry-to-Entry Settlement"

    ctx = PaymentContext(
        pid=transfer_data["transfer_id"],
        uetr=uetr,
        trn=f"TRN-{transfer_data['transfer_id']}",
        amount=amount,
        ccy=currency,
        value_date=datetime.strptime("2025-10-01", "%Y-%m-%d"),
        sender_bank_bic="KORECTZAXXX",
        receiver_bank_bic="MEBLAEADXXX",
        ordering_customer=ordering_customer,
        beneficiary_name="KHADIJA ISLAM PERFUME TRADING L.L.C",
        beneficiary_account="3708501517102",
        kore_id=kore_id,
        mode="swift",
        beneficiary_country="AE",
        bank_style="korecollective",
    )

    print(f"\n🔄 Generating KIP PDF pack for {transfer_id}...")
    print(f"   Amount: {currency} {amount:,.2f}")
    print(f"   KoreID: {kore_id}")
    print(f"   UETR: {uetr}")

    result = build_kip_pack(ctx, output_dir, layout="full")

    print(f"✅ Generated PDF: {result['pdf']}")

    return result


def main():
    summary_file = "emirates_comprehensive_settlement_output/execution_summary_20251001_224017.json"

    with open(summary_file, "r") as f:
        summary = json.load(f)

    print("=" * 80)
    print("EMIRATES KIP PDF PACK GENERATOR")
    print("=" * 80)
    print(f"Total transfers: {summary['total_transfers']}")
    print(f"Total amount: USD {summary['total_amount_usd']:,.2f}")
    print("=" * 80)

    output_dir = "emirates_kip_pdfs"
    generated_pdfs = []

    for transfer in summary["transfers"]:
        result = generate_kip_pdf_for_transfer(transfer, output_dir)
        generated_pdfs.append(
            {
                "transfer_id": transfer["id"],
                "pdf_path": result["pdf"],
                "json_path": result["json"],
                "csv_path": result["csv"],
                "docx_path": result.get("docx", ""),
            }
        )

    print("\n" + "=" * 80)
    print("📊 PDF GENERATION COMPLETE")
    print("=" * 80)
    print(f"Total PDFs generated: {len(generated_pdfs)}")
    for pdf_info in generated_pdfs:
        print(f"\n📄 {pdf_info['transfer_id']}:")
        print(f"   PDF:  {pdf_info['pdf_path']}")
        print(f"   JSON: {pdf_info['json_path']}")
        print(f"   CSV:  {pdf_info['csv_path']}")
        if pdf_info["docx_path"]:
            print(f"   DOCX: {pdf_info['docx_path']}")
    print("=" * 80)

    summary_output = {
        "generation_timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        "source_summary": summary_file,
        "output_directory": output_dir,
        "total_pdfs": len(generated_pdfs),
        "generated_files": generated_pdfs,
    }

    summary_path = os.path.join(output_dir, "pdf_generation_summary.json")
    with open(summary_path, "w") as f:
        json.dump(summary_output, f, indent=2)

    print(f"\n📋 Summary saved: {summary_path}\n")

    return generated_pdfs


if __name__ == "__main__":
    main()
