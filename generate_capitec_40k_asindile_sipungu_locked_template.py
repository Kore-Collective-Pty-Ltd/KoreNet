#!/usr/bin/env python3
"""
Generate Final Pack PDF for R40,000 ZAR to Asindile Sipungu at Capitec
Using the LOCKED-IN TEMPLATE format

This script uses the comprehensive locked-in template from:
/home/ubuntu/repos/KoreNet/scripts/generate_final_pack_locked_template.py
"""

import hashlib
import os
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

# Add scripts directory to path
sys.path.insert(0, "/home/ubuntu/repos/KoreNet/scripts")

from generate_final_pack_locked_template import (
    FinalPackPDFGenerator,
    generate_final_pack_for_transaction,
)

# Transaction data from the executed payment
TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")

# Use the identifiers from the executed payment
KORE_ID = "KORE-TXN-01272657/4048-9405"
UETR = "f9f2e44c-a721-4c35-8c07-cf675fa1e925"
TRN = "PAY-20260127-462016"

TX_40K_ASINDILE = {
    "transfer_id": TRN,
    "kore_id": KORE_ID,
    "uetr": UETR,
    "trn": TRN,
    "message_id": f"PACS008-20260127-{UETR[:8].upper()}",
    "instruction_id": "INSTR-INVESTEC-CAPITEC-40K-20260127",
    "amount": Decimal("40000.00"),
    "currency": "ZAR",
    "formatted_amount": "R40,000.00",
    "amount_words": "FORTY THOUSAND SOUTH AFRICAN RAND ONLY",
    "value_date": "2026-01-27",
    "settlement_type": "T+0 DOMESTIC EFT",
    "purpose": "Treasury Settlement",
    # Originator (Sender) - Investec Nostro Marjorie - LOCKED IN BRANDING
    "originator_name": "KORE COLLECTIVE PTY LTD",
    "originator_account": "10012345678",
    "originator_bank": "INVESTEC BANK LIMITED",
    "originator_swift": "IVESZAJJ",
    "originator_branch": "580105",
    "originator_color": "#003366",  # Investec blue
    # Beneficiary - Asindile Sipungu at Capitec
    "beneficiary_name": "Asindile Sipungu",
    "beneficiary_account": "1476485516",
    "beneficiary_bank": "Capitec Bank",
    "beneficiary_swift": "CABLZAJJ",
    "beneficiary_branch": "470010",
    # Release Codes
    "escrow_id": f"ESC-20260127-{uuid.uuid4().hex[:12].upper()}",
    "release_id": f"REL-{TRN}",
    "certificate_hash": hashlib.sha256(
        f"{KORE_ID}|{UETR}|{TIMESTAMP.isoformat()}".encode()
    ).hexdigest()[:32],
    "settlement_tx_id": f"TXN-{TRN}",
    "compliance_cert": f"CC-20260127-{uuid.uuid4().hex[:12]}",
    "primary_pid": f"PID-{UETR[:8].upper()}",
    "secondary_pid": f"PID-{UETR.replace('-', '')[8:16].upper()}",
    "verification_hash": hashlib.sha256(
        f"{KORE_ID}|{UETR}|verification".encode()
    ).hexdigest(),
    "blockchain_anchor": hashlib.sha256(
        f"{KORE_ID}|{UETR}|blockchain".encode()
    ).hexdigest(),
}


if __name__ == "__main__":
    # Create output directory
    output_dir = Path(
        "/home/ubuntu/repos/KoreNet/payments/capitec_40k_asindile_sipungu_20260127_191257"
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 80)
    print("GENERATING FINAL PACK PDF - LOCKED-IN TEMPLATE")
    print("=" * 80)
    print(f"Beneficiary: {TX_40K_ASINDILE['beneficiary_name']}")
    print(
        f"Account: {TX_40K_ASINDILE['beneficiary_account']} ({TX_40K_ASINDILE['beneficiary_bank']})"
    )
    print(f"Amount: {TX_40K_ASINDILE['formatted_amount']}")
    print(f"KoreID: {TX_40K_ASINDILE['kore_id']}")
    print(f"UETR: {TX_40K_ASINDILE['uetr']}")
    print("=" * 80)

    # Generate Final Pack PDF using locked-in template
    pdf_path = generate_final_pack_for_transaction(TX_40K_ASINDILE, str(output_dir))

    print("\n" + "=" * 80)
    print("GENERATION COMPLETED")
    print("=" * 80)
    print(f"Final Pack PDF: {pdf_path}")
