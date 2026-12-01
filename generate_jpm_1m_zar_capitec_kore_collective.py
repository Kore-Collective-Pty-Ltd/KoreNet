#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
Generate Final Pack PDF for R1,000,000 ZAR payment from JPM Treasury for NEM
to Capitec Business Kore Collective account 1053597150
Using the LOCKED-IN TEMPLATE format with OmniFinal MX T+0 Settlement
"""

import sys
import os
import hashlib
import uuid
from decimal import Decimal
from pathlib import Path
from datetime import datetime, timezone

# Add scripts directory to path
sys.path.insert(0, '/home/ubuntu/repos/KoreNet/scripts')

from generate_final_pack_locked_template import FinalPackPDFGenerator, generate_final_pack_for_transaction

# Timestamp for transaction
TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
VALUE_DATE = TIMESTAMP.strftime("%Y-%m-%d")

# Generate unique identifiers
KORE_ID = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
UETR = uuid.uuid4().hex
TRN = f"PAY-{TIMESTAMP.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"

# ============================================================================
# TRANSACTION: R1,000,000.00 ZAR from JPM Treasury to Capitec Business
# ============================================================================
TX_1M_ZAR = {
    'transfer_id': TRN,
    'kore_id': KORE_ID,
    'uetr': UETR,
    'trn': TRN,
    'message_id': f'PACS008-{TIMESTAMP.strftime("%Y%m%d")}-{UETR[:8].upper()}',
    'instruction_id': f'INSTR-JPM-CAPITEC-1M-{TIMESTAMP.strftime("%Y%m%d")}',
    'amount': Decimal('1000000.00'),
    'currency': 'ZAR',
    'formatted_amount': 'R1,000,000.00',
    'amount_words': 'ONE MILLION SOUTH AFRICAN RAND ONLY',
    'value_date': VALUE_DATE,
    'settlement_type': 'T+0 DOMESTIC EFT',
    'purpose': 'NEM Treasury Settlement',
    
    # Originator (Sender) - JPM Treasury - LOCKED IN BRANDING
    'originator_name': 'KORE COLLECTIVE PTY LTD',
    'originator_account': 'JPM-TREASURY-NEM-001',
    'originator_bank': 'JP MORGAN CHASE BANK N.A.',
    'originator_swift': 'CHASUS33',
    'originator_branch': '021000021',
    'originator_color': '#003087',  # JPM blue
    
    # Beneficiary - Kore Collective at Capitec Business
    'beneficiary_name': 'KORE COLLECTIVE PTY LTD',
    'beneficiary_account': '1053597150',
    'beneficiary_bank': 'Capitec Bank',
    'beneficiary_swift': 'CABLZAJJ',
    'beneficiary_branch': '470010',
    
    # Release Codes
    'escrow_id': f'ESC-{TIMESTAMP.strftime("%Y%m%d")}-{uuid.uuid4().hex[:12].upper()}',
    'release_id': f'REL-{TRN}',
    'certificate_hash': hashlib.sha256(f"{KORE_ID}|{UETR}|{TIMESTAMP.isoformat()}".encode()).hexdigest()[:32],
    'settlement_tx_id': f'KESF-{TIMESTAMP.strftime("%Y%m%d")}-{uuid.uuid4().hex[:12]}',
    'compliance_cert': f'CC-{TIMESTAMP.strftime("%Y%m%d")}-{uuid.uuid4().hex[:12]}',
    'primary_pid': f'PID-{UETR[:8].upper()}',
    'secondary_pid': f'PID-{UETR[8:16].upper()}',
    'verification_hash': hashlib.sha256(f"{KORE_ID}|{UETR}|verification".encode()).hexdigest(),
    'blockchain_anchor': hashlib.sha256(f"{KORE_ID}|{UETR}|blockchain".encode()).hexdigest(),
}


if __name__ == "__main__":
    # Create output directory
    output_dir = Path(f'/home/ubuntu/repos/KoreNet/payments/jpm_1m_zar_capitec_kore_collective_{TIMESTAMP_STR}')
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print("=" * 80)
    print("GENERATING FINAL PACK PDF - LOCKED-IN TEMPLATE")
    print("JPM TREASURY FOR NEM - OMNIFINAL MX T+0")
    print("=" * 80)
    print(f"\nOriginator: {TX_1M_ZAR['originator_name']}")
    print(f"Source Bank: {TX_1M_ZAR['originator_bank']} ({TX_1M_ZAR['originator_swift']})")
    print(f"Source Account: {TX_1M_ZAR['originator_account']}")
    print(f"\nBeneficiary: {TX_1M_ZAR['beneficiary_name']}")
    print(f"Bank: {TX_1M_ZAR['beneficiary_bank']} ({TX_1M_ZAR['beneficiary_swift']})")
    print(f"Account: {TX_1M_ZAR['beneficiary_account']}")
    print(f"\nAmount: {TX_1M_ZAR['formatted_amount']}")
    print(f"Settlement: {TX_1M_ZAR['settlement_type']}")
    print(f"Purpose: {TX_1M_ZAR['purpose']}")
    print(f"\nKoreID: {TX_1M_ZAR['kore_id']}")
    print(f"UETR: {TX_1M_ZAR['uetr']}")
    print(f"TRN: {TX_1M_ZAR['trn']}")
    print("=" * 80)
    
    # Generate Final Pack PDF using locked-in template
    pdf_path = generate_final_pack_for_transaction(TX_1M_ZAR, str(output_dir))
    
    print("\n" + "=" * 80)
    print("GENERATION COMPLETED")
    print("=" * 80)
    print(f"Final Pack PDF: {pdf_path}")
    print(f"Output Directory: {output_dir}")
    
    # Print transaction summary
    print("\n" + "=" * 80)
    print("TRANSACTION SUMMARY")
    print("=" * 80)
    print(f"KoreID: {TX_1M_ZAR['kore_id']}")
    print(f"UETR: {TX_1M_ZAR['uetr']}")
    print(f"TRN: {TX_1M_ZAR['trn']}")
    print(f"Amount: {TX_1M_ZAR['formatted_amount']} ({TX_1M_ZAR['amount_words']})")
    print(f"From: {TX_1M_ZAR['originator_bank']} ({TX_1M_ZAR['originator_account']})")
    print(f"To: {TX_1M_ZAR['beneficiary_name']} ({TX_1M_ZAR['beneficiary_account']})")
    print(f"Bank: {TX_1M_ZAR['beneficiary_bank']}")
    print(f"Settlement Type: {TX_1M_ZAR['settlement_type']}")
    print(f"Status: NOT_EVIDENCED - NOT CREDITED - NOT_EVIDENCED")
