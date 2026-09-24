#!/usr/bin/env python3
"""
Generate Comprehensive 80M USD Wells Fargo KIP Documentation Package
Using KoreCollective template and existing KoreNet infrastructure
"""

import os
import sys
import datetime
import uuid
from dataclasses import dataclass

sys.path.append("/home/ubuntu/repos/KoreNet")

from kip_pack.pack_builder import build_kip_pack, PaymentContext


def generate_wells_fargo_80m_comprehensive():
    """Generate comprehensive 80M USD Wells Fargo documentation using KoreNet KIP system"""

    print("🚀 GENERATING 80M USD WELLS FARGO COMPREHENSIVE KIP DOCUMENTATION")
    print("=" * 80)

    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    kore_id = f"KORE-TXN-WF80M-{str(uuid.uuid4())[:8].upper()}"
    uetr = str(uuid.uuid4())
    pid = f"PID-WF80M-{timestamp}-{str(uuid.uuid4())[:8].upper()}"
    trn = f"WF-80M-{timestamp}"

    print(f"KoreID: {kore_id}")
    print(f"UETR: {uetr}")
    print(f"PID: {pid}")
    print(f"TRN: {trn}")
    print("=" * 80)

    context = PaymentContext(
        pid=pid,
        uetr=uetr,
        trn=trn,
        amount=80000000.00,  # 80M USD
        ccy="USD",
        value_date=datetime.datetime.now(),
        sender_bank_bic="WFBIUS6S",  # Wells Fargo SWIFT code
        receiver_bank_bic="CHASUS33",  # Chase Bank SWIFT code (example destination)
        ordering_customer="WELLS-FARGO-INSTITUTIONAL-VAULT-10B-USD\nAccount: 1560706447\nWells Fargo Bank N.A.\nSalt Lake City, UT",
        beneficiary_name="IRON HORSE INTL",
        beneficiary_account="1560706448",
        kore_id=kore_id,
        mode="swift",  # Use SWIFT MT103 mode
        beneficiary_country="US",  # International transfer
        bank_style="korecollective",  # Use KoreCollective template
    )

    output_dir = f"Wells_Fargo_80M_Comprehensive_{timestamp}"
    os.makedirs(output_dir, exist_ok=True)

    print(f"📁 Output Directory: {output_dir}")
    print("🔄 Generating comprehensive KIP documentation package...")

    try:
        result = build_kip_pack(context, output_dir, layout="full")

        print("\n" + "=" * 80)
        print("✅ WELLS FARGO 80M USD COMPREHENSIVE DOCUMENTATION GENERATED!")
        print("=" * 80)
        print(f"📄 JSON Report: {result['json']}")
        print(f"📄 CSV Report: {result['csv']}")
        print(f"📄 PDF Report: {result['pdf']}")
        print(f"📄 DOCX Report: {result['docx']}")
        print("=" * 80)

        print("📋 TRANSFER SUMMARY:")
        print(f"   Amount: USD {context.amount:,.2f}")
        print(f"   From: Wells Fargo ({context.sender_bank_bic})")
        print(f"   To: {context.beneficiary_name} ({context.receiver_bank_bic})")
        print(f"   Account: {context.beneficiary_account}")
        print(f"   KoreID: {context.kore_id}")
        print(f"   UETR: {context.uetr}")
        print(f"   PID: {context.pid}")
        print(f"   TRN: {context.trn}")
        print("=" * 80)

        print("📦 DOCUMENTATION COMPONENTS INCLUDED:")
        print("   ✅ KIP Transaction Report Pack")
        print("   ✅ SWIFT MT103 Confirmation with ACK requests")
        print("   ✅ Deep Ledger Traces (Levels 3-5)")
        print("   ✅ Hummingbird & SniffSniff Traces")
        print("   ✅ Bank Verifiable Ledgers")
        print("   ✅ Compliance Certificates")
        print("   ✅ PID & UETR Tracking")
        print("   ✅ Wells Fargo Reference")
        print("   ✅ From/To Account Details")
        print("   ✅ OTT (One Time Token)")
        print("   ✅ SWIFT Tracker")
        print("   ✅ Digital Signatures & Notarization")
        print("   ✅ KoreCollective Letterhead Template")
        print("=" * 80)

        return {
            "success": True,
            "files": result,
            "context": context,
            "output_dir": output_dir,
        }

    except Exception as e:
        print(f"❌ Error generating documentation: {str(e)}")
        import traceback

        traceback.print_exc()
        return {"success": False, "error": str(e)}


def main():
    """Main execution function"""
    result = generate_wells_fargo_80m_comprehensive()

    if result["success"]:
        print(
            f"\n🎉 SUCCESS! Wells Fargo 80M USD comprehensive documentation generated."
        )
        print(f"📁 Check the output directory: {result['output_dir']}")
        print(f"📄 Main PDF: {result['files']['pdf']}")
    else:
        print(f"\n❌ FAILED! Error: {result['error']}")
        return 1

    return 0


if __name__ == "__main__":
    exit(main())
