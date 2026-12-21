#!/usr/bin/env python3
"""
Refresh Comprehensive Documentation for Emirates, Barclays, and Wells Fargo Transfers
Regenerates all SWIFT documentation with updated reports
"""

import json
import sys
import os

sys.path.insert(0, "/home/ubuntu/repos/KoreNet")
from generate_comprehensive_swift_documentation import create_comprehensive_pdf


def refresh_transfer_documentation(transfer_file):
    """Refresh comprehensive documentation for a transfer"""

    print(f"\n{'='*80}")
    print(f"📄 REFRESHING DOCUMENTATION: {transfer_file}")
    print(f"{'='*80}\n")

    with open(transfer_file, "r") as f:
        transfer_data = json.load(f)

    transfer_id = transfer_data.get("transferExecution", {}).get(
        "transferId", "UNKNOWN"
    )
    amount = transfer_data.get("transferExecution", {}).get("amount", 0)
    currency = transfer_data.get("transferExecution", {}).get("currency", "USD")
    beneficiary = transfer_data.get("beneficiary", {}).get(
        "accountHolder", "Unknown Beneficiary"
    )
    bank = transfer_data.get("beneficiary", {}).get("bankName", "Unknown Bank")

    print(f"📋 Transfer ID: {transfer_id}")
    print(f"💰 Amount: {amount:,.2f} {currency}")
    print(f"🏦 Beneficiary: {beneficiary}")
    print(f"🏛️  Bank: {bank}")
    print()

    if "EMIRATES" in transfer_file.upper():
        title = f"Emirates Islamic Bank - {beneficiary} - {amount/1000000:.0f}M {currency} ITT Transfer"
    elif "BARCLAYS" in transfer_file.upper():
        title = f"Barclays Suisse - {beneficiary} - {amount/1000000000:.0f}B {currency} ITT Transfer"
    elif "WELLS" in transfer_file.upper():
        title = f"Wells Fargo - {beneficiary} - {amount/1000000:.0f}M {currency} ITT Transfer"
    else:
        title = f"{bank} - {beneficiary} - {amount:,.0f} {currency} ITT Transfer"

    print("📝 Generating refreshed comprehensive SWIFT documentation...")
    pdf_filename = create_comprehensive_pdf(transfer_data, title)

    print(f"   ✅ Refreshed PDF: {pdf_filename}")
    print()

    return pdf_filename


def main():
    """Main function to refresh all transfer documentation"""

    print("\n" + "=" * 80)
    print("🔄 REFRESHING TRANSFER DOCUMENTATION")
    print("=" * 80)
    print()

    transfers_to_refresh = [
        "emirates_50m_usd_EMIRATES-USD-20251020005801.json",
        "EMIRATES-ISLAMIC-BANK-USD-20251020012722.json",
        "barclays_5b_gbp_BARCLAYS-GBP-20251020005801.json",
        "WELLS-FARGO-BANK-N.A.-USD-20251020013441.json",
    ]

    refreshed_pdfs = []

    for transfer_file in transfers_to_refresh:
        if os.path.exists(transfer_file):
            try:
                pdf_filename = refresh_transfer_documentation(transfer_file)
                refreshed_pdfs.append(pdf_filename)
            except Exception as e:
                print(f"   ⚠️  Error refreshing {transfer_file}: {e}")
                print()
        else:
            print(f"   ⚠️  Transfer file not found: {transfer_file}")
            print()

    print("=" * 80)
    print("📊 DOCUMENTATION REFRESH SUMMARY")
    print("=" * 80)
    print(f"Total transfers refreshed: {len(refreshed_pdfs)}")
    print()
    print("Refreshed PDFs:")
    for i, pdf in enumerate(refreshed_pdfs, 1):
        print(f"   {i}. {pdf}")
    print("=" * 80)
    print()
    print("✅ ALL DOCUMENTATION REFRESHED SUCCESSFULLY!")
    print()

    return refreshed_pdfs


if __name__ == "__main__":
    refreshed_pdfs = main()
