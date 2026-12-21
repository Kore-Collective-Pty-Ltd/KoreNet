#!/usr/bin/env python3
"""
Generate all requested KIP Report Packs with enhanced structure
Produces comprehensive KIP reports for all transactions with verbose traces,
vault certificates, ledger verification, and AML compliance documentation.
"""

import os
import subprocess
import sys
from pathlib import Path
import json


def generate_all_kip_reports():
    """Generate KIP reports for all requested transactions"""

    print("🏦 KoreNet Enhanced KIP Report Pack Generator")
    print("=" * 60)
    print("Generating comprehensive KIP reports with enhanced structure:")
    print("• Receiving bank tracking and settlement details")
    print("• Full vault status with before/after balances")
    print("• Ledger entries with verifiable anchor hashes")
    print("• Verbose traces for all levels (L1-L6)")
    print("• AML compliance with reference numbers")
    print("• Lloyd's wrap information and policy copies")
    print("=" * 60)

    transaction_files = [
        ("HSBC HK", "hsbc_hk_workflow_repeat_summary_20250912_184920.json"),
        ("Stanbic Uganda", "stanbic_uganda_255m_payment_result_20250815_083524.json"),
        (
            "Equity Uganda 10M",
            "equity_uganda_release_documentation_20250912_103616.json",
        ),
        ("Wells Fargo 80M", "wells_fargo_iron_horse_20250914075102.json"),
        (
            "Citibank 749M",
            "749m_usd_nostro_transfer_comprehensive_documentation_20250910_141119.json",
        ),
        ("BFJ Consulting", "bank_specific_pdfs_summary_20250913_094206.json"),
        ("BW Maiden 1M FNB", "bw_maiden_fnb_1m_transaction_20250913_094206.json"),
        ("Marjorie 133M ABSA", "marjorie_absa_133m_zar_20250915_223159.json"),
        ("Dr LI Strydom ABSA 2M", "dr_li_strydom_absa_2m_20250917.json"),
        ("Marjorie 30M ABSA", "marjorie_absa_30m_20250917.json"),
        ("JPM Bond 980K", "jpm_bond_980000_20250917.json"),
        ("20B FNB", "20b_fnb_transaction_20250917.json"),
        ("Awanprop 1B", "awanprop_transaction_20250917.json"),
    ]

    generated_reports = []
    failed_reports = []

    for transaction_name, transaction_file in transaction_files:
        if os.path.exists(transaction_file):
            print(f"\n📄 Generating KIP Report Pack for {transaction_name}")
            print(f"   Source: {transaction_file}")

            try:
                pdf_result = subprocess.run(
                    [
                        sys.executable,
                        "generate_kip_report_pack.py",
                        "--transaction-data",
                        transaction_file,
                        "--formats",
                        "pdf",
                    ],
                    capture_output=True,
                    text=True,
                    check=True,
                )

                docx_result = subprocess.run(
                    [
                        sys.executable,
                        "generate_kip_report_pack.py",
                        "--transaction-data",
                        transaction_file,
                        "--formats",
                        "docx",
                    ],
                    capture_output=True,
                    text=True,
                    check=True,
                )

                print(f"   ✅ PDF and DOCX reports generated successfully")
                generated_reports.append(transaction_name)

            except subprocess.CalledProcessError as e:
                print(f"   ❌ Error generating report: {e}")
                print(f"   stdout: {e.stdout}")
                print(f"   stderr: {e.stderr}")
                failed_reports.append(transaction_name)

        else:
            print(f"\n⚠️  Warning: {transaction_file} not found for {transaction_name}")
            failed_reports.append(transaction_name)

    print("\n" + "=" * 60)
    print("📊 GENERATION SUMMARY")
    print("=" * 60)
    print(f"✅ Successfully generated: {len(generated_reports)} reports")
    for report in generated_reports:
        print(f"   • {report}")

    if failed_reports:
        print(f"\n❌ Failed to generate: {len(failed_reports)} reports")
        for report in failed_reports:
            print(f"   • {report}")

    print(f"\n🎉 KIP Report Pack generation complete!")
    print(f"📁 Check the current directory for generated PDF and DOCX files")
    print(f"🔐 All reports include enhanced structure with:")
    print(f"   • Comprehensive receiving bank tracking")
    print(f"   • Full vault status with balance verification")
    print(f"   • Ledger entries with anchor hashes")
    print(f"   • Verbose traces (not summaries)")
    print(f"   • AML compliance certificates")
    print(f"   • Lloyd's wrap policy information")

    return len(generated_reports), len(failed_reports)


def verify_transaction_files():
    """Verify that all transaction files have required fields"""
    print("\n🔍 Verifying transaction file structure...")

    required_fields = [
        "beneficiaries",
        "status",
        "settlement_mode",
        "vault_information",
        "settlement_details",
        "ledger_information",
        "compliance_information",
        "blockchain_anchoring",
        "lloyds_wrap_information",
        "artifacts",
    ]

    transaction_files = [
        "dr_li_strydom_absa_2m_20250917.json",
        "marjorie_absa_30m_20250917.json",
        "jpm_bond_980000_20250917.json",
        "20b_fnb_transaction_20250917.json",
        "awanprop_transaction_20250917.json",
    ]

    for transaction_file in transaction_files:
        if os.path.exists(transaction_file):
            try:
                with open(transaction_file, "r") as f:
                    data = json.load(f)

                missing_fields = []
                for field in required_fields:
                    if field not in data:
                        missing_fields.append(field)

                if missing_fields:
                    print(f"   ⚠️  {transaction_file}: Missing fields: {missing_fields}")
                else:
                    print(f"   ✅ {transaction_file}: All required fields present")

            except json.JSONDecodeError as e:
                print(f"   ❌ {transaction_file}: Invalid JSON - {e}")
        else:
            print(f"   ❌ {transaction_file}: File not found")


if __name__ == "__main__":
    print("🚀 Starting Enhanced KIP Report Pack Generation")

    verify_transaction_files()

    successful, failed = generate_all_kip_reports()

    if failed == 0:
        print("\n🎉 ALL KIP REPORT PACKS GENERATED SUCCESSFULLY!")
        sys.exit(0)
    else:
        print(f"\n⚠️  {failed} reports failed to generate - check logs for details")
        sys.exit(1)
