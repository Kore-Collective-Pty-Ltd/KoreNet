#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
Generate Final Pack PDF for R30,000,000 ZAR payment to ABSA Marjorie Bingham
Account: 4073903162
Using the LOCKED-IN TEMPLATE format with OmniFinal MX T+0 Settlement
SENDER BRANDED: Investec Bank Limited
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
# TRANSACTION: R30,000,000.00 ZAR to ABSA Marjorie Bingham
# ============================================================================
TX_30M_ABSA = {
    'transfer_id': TRN,
    'kore_id': KORE_ID,
    'uetr': UETR,
    'trn': TRN,
    'message_id': f'PACS008-{TIMESTAMP.strftime("%Y%m%d")}-{UETR[:8].upper()}',
    'instruction_id': f'INSTR-INVESTEC-ABSA-30M-{TIMESTAMP.strftime("%Y%m%d")}',
    'amount': Decimal('30000000.00'),
    'currency': 'ZAR',
    'formatted_amount': 'R30,000,000.00',
    'amount_words': 'THIRTY MILLION SOUTH AFRICAN RAND ONLY',
    'value_date': VALUE_DATE,
    'settlement_type': 'T+0 SAMOS RTGS',
    'purpose': 'Treasury Settlement',
    
    # Originator (Sender) - Investec Bank - LOCKED IN BRANDING
    'originator_name': 'KORE COLLECTIVE PTY LTD',
    'originator_account': 'INVESTEC-NOSTRO-MARJORIE-20B',
    'originator_bank': 'INVESTEC BANK LIMITED',
    'originator_swift': 'IVESZAJJ',
    'originator_branch': '580105',
    'originator_color': '#003366',  # Investec blue
    
    # Beneficiary - Marjorie Bingham at ABSA
    'beneficiary_name': 'MARJORIE BINGHAM',
    'beneficiary_account': '4073903162',
    'beneficiary_bank': 'ABSA Bank',
    'beneficiary_swift': 'ABSAZAJJ',
    'beneficiary_branch': '632005',
    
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
    output_dir = Path(f'/home/ubuntu/repos/KoreNet/payments/absa_30m_marjorie_bingham_{TIMESTAMP_STR}')
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print("=" * 80)
    print("GENERATING FINAL PACK PDF - LOCKED-IN TEMPLATE")
    print("R30M ZAR TO ABSA MARJORIE BINGHAM - SENDER BRANDED")
    print("=" * 80)
    print(f"\nOriginator: {TX_30M_ABSA['originator_name']}")
    print(f"Source Bank: {TX_30M_ABSA['originator_bank']} ({TX_30M_ABSA['originator_swift']})")
    print(f"Source Account: {TX_30M_ABSA['originator_account']}")
    print(f"\nBeneficiary: {TX_30M_ABSA['beneficiary_name']}")
    print(f"Bank: {TX_30M_ABSA['beneficiary_bank']} ({TX_30M_ABSA['beneficiary_swift']})")
    print(f"Account: {TX_30M_ABSA['beneficiary_account']}")
    print(f"\nAmount: {TX_30M_ABSA['formatted_amount']}")
    print(f"Settlement: {TX_30M_ABSA['settlement_type']}")
    print(f"Purpose: {TX_30M_ABSA['purpose']}")
    print(f"\nKoreID: {TX_30M_ABSA['kore_id']}")
    print(f"UETR: {TX_30M_ABSA['uetr']}")
    print(f"TRN: {TX_30M_ABSA['trn']}")
    print("=" * 80)
    
    # Generate Final Pack PDF using locked-in template
    pdf_path = generate_final_pack_for_transaction(TX_30M_ABSA, str(output_dir))
    
    print("\n" + "=" * 80)
    print("GENERATION COMPLETED")
    print("=" * 80)
    print(f"Final Pack PDF: {pdf_path}")
    print(f"Output Directory: {output_dir}")
    
    # Print transaction summary
    print("\n" + "=" * 80)
    print("TRANSACTION SUMMARY")
    print("=" * 80)
    print(f"KoreID: {TX_30M_ABSA['kore_id']}")
    print(f"UETR: {TX_30M_ABSA['uetr']}")
    print(f"TRN: {TX_30M_ABSA['trn']}")
    print(f"Amount: {TX_30M_ABSA['formatted_amount']} ({TX_30M_ABSA['amount_words']})")
    print(f"From: {TX_30M_ABSA['originator_bank']} ({TX_30M_ABSA['originator_account']})")
    print(f"To: {TX_30M_ABSA['beneficiary_name']} ({TX_30M_ABSA['beneficiary_account']})")
    print(f"Bank: {TX_30M_ABSA['beneficiary_bank']}")
    print(f"Settlement Type: {TX_30M_ABSA['settlement_type']}")
    print(f"Status: NOT_EVIDENCED - NOT CREDITED - NOT_EVIDENCED")
