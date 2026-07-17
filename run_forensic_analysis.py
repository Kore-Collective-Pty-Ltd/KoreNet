#!/usr/bin/env python3
"""
KoreNet Forensic Analysis Runner
Executes comprehensive forensic dossier generation using existing payment data
"""

import os
import sys
import json
from datetime import datetime
from forensic_dossier_generator import ForensicDossierGenerator


def main():
    print("🚨 KoreNet Forensic Analysis System")
    print("=" * 60)
    print("⚖️ Generating Comprehensive Forensic Dossier")
    print("=" * 60)

    generator = ForensicDossierGenerator()

    data_files = [
        "/home/ubuntu/repos/KoreNet/korenet_payment_execution_results.json",
        "/home/ubuntu/repos/KoreNet/comprehensive-transaction-report-2025-07-08.json",
        "/home/ubuntu/repos/KoreNet/transactions-2025-07-08.json",
    ]

    additional_files = [
        "/home/ubuntu/repos/KoreNet/last-2-days-payments-report.json",
        "/home/ubuntu/repos/KoreNet/yesterday-transactions-report.json",
    ]

    existing_files = []
    for file_path in data_files + additional_files:
        if os.path.exists(file_path):
            existing_files.append(file_path)
            print(f"✅ Found data file: {os.path.basename(file_path)}")
        else:
            print(f"⚠️ Missing file: {os.path.basename(file_path)}")

    if not existing_files:
        print("❌ No payment data files found!")
        print("📋 Please ensure Sentinel/KoreLedger export files are available")
        return 1

    rollback_timestamp = "2025-07-09T00:00:00Z"
    generator.set_rollback_timestamp(rollback_timestamp)

    print(f"\n📊 Loading payment data from {len(existing_files)} files...")
    generator.load_sentinel_data(existing_files)

    if not generator.transactions:
        print("❌ No transactions loaded from data files!")
        return 1

    print(f"✅ Loaded {len(generator.transactions)} transactions for analysis")

    print("\n🔍 Generating forensic analysis...")
    dossier = generator.generate_comprehensive_dossier()

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"forensic_dossier_comprehensive_{timestamp}.json"
    filepath = generator.save_dossier(dossier, filename)

    if filepath:
        print(f"\n✅ Forensic dossier generation complete!")
        print(f"📄 File: {filepath}")
        print(f"📊 Transactions analyzed: {len(generator.transactions)}")
        print(f"⚖️ Ready for regulatory escalation to SARB and Federal Reserve")

        summary = dossier["executive_summary"]
        print(f"\n📋 Executive Summary:")
        print(f"   Total transactions: {summary['total_transactions_analyzed']}")
        print(f"   Pre-rollback: {summary['pre_rollback_transactions']}")
        print(f"   Post-rollback: {summary['post_rollback_transactions']}")
        print(
            f"   Mirror creation detected: {summary['forensic_indicators']['mirror_creation_detected']}"
        )
        print(
            f"   Trading activity detected: {summary['forensic_indicators']['trading_activity_detected']}"
        )
        print(
            f"   Diversion detected: {summary['forensic_indicators']['unauthorized_diversion_detected']}"
        )
        print(
            f"   Compliance flags: {summary['forensic_indicators']['compliance_flags_raised']}"
        )

        financial = summary["financial_exposure"]
        print(f"\n💰 Financial Exposure:")
        print(f"   Total USD volume: ${financial['total_usd_volume']:,.2f}")
        print(f"   Total ZAR volume: R{financial['total_zar_volume']:,.2f}")

        return 0
    else:
        print("❌ Failed to generate forensic dossier!")
        return 1


if __name__ == "__main__":
    sys.exit(main())
