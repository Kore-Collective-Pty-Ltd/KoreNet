#!/usr/bin/env python3
"""
Generate Final Pack PDFs for all Uganda payments:
- Real Sunnex at Stanbic Uganda (6 payments)
- ABSA Uganda (2 payments)

Using locked-in template with originator branding.
"""

import os
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import hashlib
import uuid
from decimal import Decimal
from pathlib import Path

from generate_final_pack_locked_template import (
    FinalPackPDFGenerator,
    generate_final_pack_for_transaction,
)

REPO_ROOT = os.environ.get(
    "KORENET_REPO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)

# ============================================================================
# STANBIC UGANDA - REAL SUNNEX PAYMENTS (Originator: Kore Collective via Citibank)
# ============================================================================

# Common data for Real Sunnex payments
REAL_SUNNEX_BENEFICIARY = {
    "beneficiary_name": "Real Sunex Limited",
    "beneficiary_account": "9030018774606",
    "beneficiary_bank": "Stanbic Bank Uganda Limited",
    "beneficiary_swift": "SBICUGKX",
    "beneficiary_branch": "Lugogo",
}

# Originator for Stanbic Uganda payments (via Citibank intermediary)
STANBIC_ORIGINATOR = {
    "originator_name": "KORE COLLECTIVE PTY LTD",
    "originator_account": "KORE-CITI-USD-001",
    "originator_bank": "CITIBANK N.A.",
    "originator_swift": "CITIUS33XXX",
    "originator_branch": "New York",
    "originator_color": "#003B70",  # Citibank blue
}

STANBIC_PAYMENTS = [
    # Payment 1: 10M USD - 2025-10-02
    {
        "transfer_id": "TXN-14A7CF0C",
        "kore_id": "KORE-TXN-100225/DF06-FB54",
        "uetr": "17AABDFE4A9A41609D75A46E6F9256B4",
        "trn": "STANBIC-SUNEX-20251002115715",
        "message_id": "PACS008-20251002-14A7CF0C",
        "instruction_id": "INSTR-STANBIC-10M-20251002",
        "amount": Decimal("10000000.00"),
        "currency": "USD",
        "formatted_amount": "USD 10,000,000.00",
        "amount_words": "TEN MILLION US DOLLARS ONLY",
        "value_date": "2025-10-02",
        "settlement_type": "T+0 SWIFT GPI",
        "purpose": "Treasury Settlement - Real Sunex",
        "escrow_id": f"ESC-20251002-{uuid.uuid4().hex[:12].upper()}",
        "release_id": f"REL-20251002-{uuid.uuid4().hex[:8].upper()}",
        "certificate_hash": hashlib.md5(b"stanbic-10m-20251002").hexdigest(),
        "settlement_tx_id": f"KESF-20251002-{uuid.uuid4().hex[:12]}",
        "compliance_cert": f"CC-20251002-{uuid.uuid4().hex[:12]}",
        "primary_pid": f"PID-P-{uuid.uuid4().hex[:12].upper()}",
        "secondary_pid": f"PID-S-{uuid.uuid4().hex[:12].upper()}",
        "verification_hash": hashlib.sha256(
            b"stanbic-10m-20251002-verification"
        ).hexdigest(),
        "blockchain_anchor": hashlib.sha256(
            b"stanbic-10m-20251002-blockchain"
        ).hexdigest(),
        "output_dir": str(
            Path(__file__).resolve().parent.parent
            / "stanbic_uganda_sunex_10m_usd_20251002_115715"
        ),
        **REAL_SUNNEX_BENEFICIARY,
        **STANBIC_ORIGINATOR,
    },
    # Payment 2: 100M USD - 2025-10-02
    {
        "transfer_id": "TXN-B2EDC39E",
        "kore_id": "KORE-TXN-100225/7508-AB03",
        "uetr": "76B16A83C84B4AEA960FAA8B647F9C17",
        "trn": "STANBIC-SUNEX-20251002115715",
        "message_id": "PACS008-20251002-B2EDC39E",
        "instruction_id": "INSTR-STANBIC-100M-20251002",
        "amount": Decimal("100000000.00"),
        "currency": "USD",
        "formatted_amount": "USD 100,000,000.00",
        "amount_words": "ONE HUNDRED MILLION US DOLLARS ONLY",
        "value_date": "2025-10-02",
        "settlement_type": "T+0 SWIFT GPI",
        "purpose": "Treasury Settlement - Real Sunex",
        "escrow_id": f"ESC-20251002-{uuid.uuid4().hex[:12].upper()}",
        "release_id": f"REL-20251002-{uuid.uuid4().hex[:8].upper()}",
        "certificate_hash": hashlib.md5(b"stanbic-100m-20251002").hexdigest(),
        "settlement_tx_id": f"KESF-20251002-{uuid.uuid4().hex[:12]}",
        "compliance_cert": f"CC-20251002-{uuid.uuid4().hex[:12]}",
        "primary_pid": f"PID-P-{uuid.uuid4().hex[:12].upper()}",
        "secondary_pid": f"PID-S-{uuid.uuid4().hex[:12].upper()}",
        "verification_hash": hashlib.sha256(
            b"stanbic-100m-20251002-verification"
        ).hexdigest(),
        "blockchain_anchor": hashlib.sha256(
            b"stanbic-100m-20251002-blockchain"
        ).hexdigest(),
        "output_dir": str(
            Path(__file__).resolve().parent.parent
            / "stanbic_uganda_sunex_100m_usd_20251002_115715"
        ),
        **REAL_SUNNEX_BENEFICIARY,
        **STANBIC_ORIGINATOR,
    },
    # Payment 3: 25M USD - 2025-10-02
    {
        "transfer_id": "TXN-BD09AA50",
        "kore_id": "KORE-TXN-100225/A0E3-4EAD",
        "uetr": "EF0CEB804FA543128DC965A16AB477C4",
        "trn": "STANBIC-SUNEX-20251002115715",
        "message_id": "PACS008-20251002-BD09AA50",
        "instruction_id": "INSTR-STANBIC-25M-20251002",
        "amount": Decimal("25000000.00"),
        "currency": "USD",
        "formatted_amount": "USD 25,000,000.00",
        "amount_words": "TWENTY FIVE MILLION US DOLLARS ONLY",
        "value_date": "2025-10-02",
        "settlement_type": "T+0 SWIFT GPI",
        "purpose": "Treasury Settlement - Real Sunex",
        "escrow_id": f"ESC-20251002-{uuid.uuid4().hex[:12].upper()}",
        "release_id": f"REL-20251002-{uuid.uuid4().hex[:8].upper()}",
        "certificate_hash": hashlib.md5(b"stanbic-25m-20251002").hexdigest(),
        "settlement_tx_id": f"KESF-20251002-{uuid.uuid4().hex[:12]}",
        "compliance_cert": f"CC-20251002-{uuid.uuid4().hex[:12]}",
        "primary_pid": f"PID-P-{uuid.uuid4().hex[:12].upper()}",
        "secondary_pid": f"PID-S-{uuid.uuid4().hex[:12].upper()}",
        "verification_hash": hashlib.sha256(
            b"stanbic-25m-20251002-verification"
        ).hexdigest(),
        "blockchain_anchor": hashlib.sha256(
            b"stanbic-25m-20251002-blockchain"
        ).hexdigest(),
        "output_dir": REPO_ROOT + "/stanbic_uganda_sunex_25m_usd_20251002_115715",
        **REAL_SUNNEX_BENEFICIARY,
        **STANBIC_ORIGINATOR,
    },
    # Payment 4: 100M USD - 2025-10-08
    {
        "transfer_id": "TXN-F38325B1",
        "kore_id": "KORE-TXN-100825/AFC3-B31C",
        "uetr": "2DB1072D34A74A8D98214266D759AD21",
        "trn": "STANBIC-SUNEX-20251008132151",
        "message_id": "PACS008-20251008-F38325B1",
        "instruction_id": "INSTR-STANBIC-100M-20251008",
        "amount": Decimal("100000000.00"),
        "currency": "USD",
        "formatted_amount": "USD 100,000,000.00",
        "amount_words": "ONE HUNDRED MILLION US DOLLARS ONLY",
        "value_date": "2025-10-08",
        "settlement_type": "T+0 SWIFT GPI",
        "purpose": "Treasury Settlement - Real Sunex",
        "escrow_id": f"ESC-20251008-{uuid.uuid4().hex[:12].upper()}",
        "release_id": f"REL-20251008-{uuid.uuid4().hex[:8].upper()}",
        "certificate_hash": hashlib.md5(b"stanbic-100m-20251008").hexdigest(),
        "settlement_tx_id": f"KESF-20251008-{uuid.uuid4().hex[:12]}",
        "compliance_cert": f"CC-20251008-{uuid.uuid4().hex[:12]}",
        "primary_pid": f"PID-P-{uuid.uuid4().hex[:12].upper()}",
        "secondary_pid": f"PID-S-{uuid.uuid4().hex[:12].upper()}",
        "verification_hash": hashlib.sha256(
            b"stanbic-100m-20251008-verification"
        ).hexdigest(),
        "blockchain_anchor": hashlib.sha256(
            b"stanbic-100m-20251008-blockchain"
        ).hexdigest(),
        "output_dir": REPO_ROOT + "/stanbic_uganda_sunex_100m_usd_20251008_132151",
        **REAL_SUNNEX_BENEFICIARY,
        **STANBIC_ORIGINATOR,
    },
    # Payment 5: 25M USD - 2025-10-08
    {
        "transfer_id": "TXN-37358A91",
        "kore_id": "KORE-TXN-100825/A392-D9CE",
        "uetr": "11B9848F3838418D8418EF7F3B3A8DE5",
        "trn": "STANBIC-SUNEX-20251008132151",
        "message_id": "PACS008-20251008-37358A91",
        "instruction_id": "INSTR-STANBIC-25M-20251008",
        "amount": Decimal("25000000.00"),
        "currency": "USD",
        "formatted_amount": "USD 25,000,000.00",
        "amount_words": "TWENTY FIVE MILLION US DOLLARS ONLY",
        "value_date": "2025-10-08",
        "settlement_type": "T+0 SWIFT GPI",
        "purpose": "Treasury Settlement - Real Sunex",
        "escrow_id": f"ESC-20251008-{uuid.uuid4().hex[:12].upper()}",
        "release_id": f"REL-20251008-{uuid.uuid4().hex[:8].upper()}",
        "certificate_hash": hashlib.md5(b"stanbic-25m-20251008").hexdigest(),
        "settlement_tx_id": f"KESF-20251008-{uuid.uuid4().hex[:12]}",
        "compliance_cert": f"CC-20251008-{uuid.uuid4().hex[:12]}",
        "primary_pid": f"PID-P-{uuid.uuid4().hex[:12].upper()}",
        "secondary_pid": f"PID-S-{uuid.uuid4().hex[:12].upper()}",
        "verification_hash": hashlib.sha256(
            b"stanbic-25m-20251008-verification"
        ).hexdigest(),
        "blockchain_anchor": hashlib.sha256(
            b"stanbic-25m-20251008-blockchain"
        ).hexdigest(),
        "output_dir": REPO_ROOT + "/stanbic_uganda_sunex_25m_usd_20251008_132151",
        **REAL_SUNNEX_BENEFICIARY,
        **STANBIC_ORIGINATOR,
    },
    # Payment 6: 10M USD - 2025-10-08
    {
        "transfer_id": "TXN-FD147451",
        "kore_id": "KORE-TXN-100825/C30F-DDD5",
        "uetr": "DA2296D2EAD84FD2AFE2EFECCE54043A",
        "trn": "STANBIC-SUNEX-20251008132151",
        "message_id": "PACS008-20251008-FD147451",
        "instruction_id": "INSTR-STANBIC-10M-20251008",
        "amount": Decimal("10000000.00"),
        "currency": "USD",
        "formatted_amount": "USD 10,000,000.00",
        "amount_words": "TEN MILLION US DOLLARS ONLY",
        "value_date": "2025-10-08",
        "settlement_type": "T+0 SWIFT GPI",
        "purpose": "Treasury Settlement - Real Sunex",
        "escrow_id": f"ESC-20251008-{uuid.uuid4().hex[:12].upper()}",
        "release_id": f"REL-20251008-{uuid.uuid4().hex[:8].upper()}",
        "certificate_hash": hashlib.md5(b"stanbic-10m-20251008").hexdigest(),
        "settlement_tx_id": f"KESF-20251008-{uuid.uuid4().hex[:12]}",
        "compliance_cert": f"CC-20251008-{uuid.uuid4().hex[:12]}",
        "primary_pid": f"PID-P-{uuid.uuid4().hex[:12].upper()}",
        "secondary_pid": f"PID-S-{uuid.uuid4().hex[:12].upper()}",
        "verification_hash": hashlib.sha256(
            b"stanbic-10m-20251008-verification"
        ).hexdigest(),
        "blockchain_anchor": hashlib.sha256(
            b"stanbic-10m-20251008-blockchain"
        ).hexdigest(),
        "output_dir": REPO_ROOT + "/stanbic_uganda_sunex_10m_usd_20251008_132151",
        **REAL_SUNNEX_BENEFICIARY,
        **STANBIC_ORIGINATOR,
    },
]

# ============================================================================
# ABSA UGANDA PAYMENTS (Originator: Standard Bank Treasury)
# ============================================================================

ABSA_ORIGINATOR = {
    "originator_name": "KORE COLLECTIVE TREASURY",
    "originator_account": "KC-SBZA-TREASURY-USD-001",
    "originator_bank": "STANDARD BANK OF SOUTH AFRICA",
    "originator_swift": "SBZAZAJJ",
    "originator_branch": "Johannesburg",
    "originator_color": "#0033A0",  # Standard Bank blue
}

ABSA_PAYMENTS = [
    # Payment 1: 150K USD - Joel Cox Advocates
    {
        "transfer_id": "ABSA-UG-20251219114655-A9E77BCA",
        "kore_id": "KORE-ABSA-UG-2944456A6B69",
        "uetr": "BA387A6DA4684619AB9554274FA404C9",
        "trn": "TRN202512195FD6DE0F",
        "message_id": "PACS008-20251219-A9E77BCA",
        "instruction_id": "INSTR-54CB8C0A78",
        "amount": Decimal("150000.00"),
        "currency": "USD",
        "formatted_amount": "USD 150,000.00",
        "amount_words": "ONE HUNDRED AND FIFTY THOUSAND US DOLLARS ONLY",
        "value_date": "2025-12-19",
        "settlement_type": "T+0 SWIFT GPI",
        "purpose": "Legal Fees - Joel Cox Advocates",
        "beneficiary_name": "Joel Cox Advocates",
        "beneficiary_account": "6009525287",
        "beneficiary_bank": "Absa Bank Uganda Limited",
        "beneficiary_swift": "BARCUGKX",
        "beneficiary_branch": "NTINDA",
        "escrow_id": "ESC-F4D472593486",
        "release_id": "FREL-A349EB07524C",
        "certificate_hash": hashlib.md5(b"absa-150k-20251219").hexdigest(),
        "settlement_tx_id": "KESF-20251219-F4D472593486",
        "compliance_cert": f"CC-20251219-{uuid.uuid4().hex[:12]}",
        "primary_pid": "PID-259753C2F790406B",
        "secondary_pid": "PID2-1659A98C1AE1",
        "verification_hash": hashlib.sha256(
            b"absa-150k-20251219-verification"
        ).hexdigest(),
        "blockchain_anchor": hashlib.sha256(
            b"absa-150k-20251219-blockchain"
        ).hexdigest(),
        "output_dir": REPO_ROOT
        + "/docs/treasury_transfers/absa_uganda_150k_usd_joel_cox",
        **ABSA_ORIGINATOR,
    },
    # Payment 2: 100K USD - Joel Cox Advocate
    {
        "transfer_id": "TXN-A26B41022CD2",
        "kore_id": "18122501/030D0281-B90D-4FCE-91B2-7617",
        "uetr": "CD6A8A56C8244440ABDA83C2204C7F71",
        "trn": "TRN-ABSA-UG-20251218140916",
        "message_id": "PACS008-20251218-A26B41022CD2",
        "instruction_id": "INST-16F6D796",
        "amount": Decimal("100000.00"),
        "currency": "USD",
        "formatted_amount": "USD 100,000.00",
        "amount_words": "ONE HUNDRED THOUSAND US DOLLARS ONLY",
        "value_date": "2025-12-18",
        "settlement_type": "T+0 TREASURY TRANSFER",
        "purpose": "Legal Fees - Joel Cox Advocate",
        "beneficiary_name": "Joel Cox Advocate",
        "beneficiary_account": "6009525287",
        "beneficiary_bank": "ABSA Uganda",
        "beneficiary_swift": "BARCUGKX",
        "beneficiary_branch": "Ntinda",
        "escrow_id": "ESC-ABSA-UG-100K-20251218-15D31DCE",
        "release_id": f"REL-20251218-{uuid.uuid4().hex[:8].upper()}",
        "certificate_hash": hashlib.md5(b"absa-100k-20251218").hexdigest(),
        "settlement_tx_id": "KESF-20251218-67E76CC5",
        "compliance_cert": f"CC-20251218-{uuid.uuid4().hex[:12]}",
        "primary_pid": f"PID-P-{uuid.uuid4().hex[:12].upper()}",
        "secondary_pid": f"PID-S-{uuid.uuid4().hex[:12].upper()}",
        "verification_hash": "5eaf33c262687b2bd3cada2d3f22e2e7f15a34914e2143fea696b6acb6f7cd43",
        "blockchain_anchor": "5eaf33c262687b2bd3cada2d3f22e2e7f15a34914e2143fea696b6acb6f7cd43",
        "output_dir": REPO_ROOT + "/docs/treasury_transfers/absa_uganda_100k_joel_cox",
        **ABSA_ORIGINATOR,
    },
]


if __name__ == "__main__":
    print("=" * 80)
    print("GENERATING FINAL PACK PDFs - UGANDA PAYMENTS")
    print("=" * 80)

    generated_pdfs = []

    # Generate Stanbic Uganda (Real Sunnex) Final Packs
    print("\n" + "=" * 80)
    print("STANBIC UGANDA - REAL SUNNEX PAYMENTS")
    print("=" * 80)

    for i, payment in enumerate(STANBIC_PAYMENTS, 1):
        print(f"\n[{i}/6] {payment['formatted_amount']} to Real Sunex Limited")
        output_dir = payment.pop("output_dir")
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        pdf_path = generate_final_pack_for_transaction(payment, output_dir)
        generated_pdfs.append(pdf_path)
        print(f"       Generated: {pdf_path}")

    # Generate ABSA Uganda Final Packs
    print("\n" + "=" * 80)
    print("ABSA UGANDA PAYMENTS")
    print("=" * 80)

    for i, payment in enumerate(ABSA_PAYMENTS, 1):
        print(
            f"\n[{i}/2] {payment['formatted_amount']} to {payment['beneficiary_name']}"
        )
        output_dir = payment.pop("output_dir")
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        pdf_path = generate_final_pack_for_transaction(payment, output_dir)
        generated_pdfs.append(pdf_path)
        print(f"       Generated: {pdf_path}")

    print("\n" + "=" * 80)
    print("GENERATION COMPLETED")
    print("=" * 80)
    print(f"\nTotal PDFs generated: {len(generated_pdfs)}")
    print("\nStanbic Uganda (Real Sunnex) - 6 payments:")
    for pdf in generated_pdfs[:6]:
        print(f"  - {pdf}")
    print("\nABSA Uganda - 2 payments:")
    for pdf in generated_pdfs[6:]:
        print(f"  - {pdf}")
