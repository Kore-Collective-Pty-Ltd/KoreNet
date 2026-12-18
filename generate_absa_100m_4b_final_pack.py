#!/usr/bin/env python3
"""
Generate Final Pack PDFs for R100M and R4B ZAR payments to ABSA 4110362532
Using the LOCKED-IN TEMPLATE format

This script uses the comprehensive locked-in template from:
/home/ubuntu/repos/KoreNet/scripts/generate_final_pack_locked_template.py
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

# Timestamp for both transactions
TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
VALUE_DATE = TIMESTAMP.strftime("%Y-%m-%d")

def num_to_words(n):
    """Convert number to words for ZAR amounts"""
    ones = ['', 'ONE', 'TWO', 'THREE', 'FOUR', 'FIVE', 'SIX', 'SEVEN', 'EIGHT', 'NINE',
            'TEN', 'ELEVEN', 'TWELVE', 'THIRTEEN', 'FOURTEEN', 'FIFTEEN', 'SIXTEEN',
            'SEVENTEEN', 'EIGHTEEN', 'NINETEEN']
    tens = ['', '', 'TWENTY', 'THIRTY', 'FORTY', 'FIFTY', 'SIXTY', 'SEVENTY', 'EIGHTY', 'NINETY']
    
    if n == 100000000:
        return "ONE HUNDRED MILLION SOUTH AFRICAN RAND ONLY"
    elif n == 4000000000:
        return "FOUR BILLION SOUTH AFRICAN RAND ONLY"
    return f"{n} SOUTH AFRICAN RAND ONLY"

# ============================================================================
# TRANSACTION 1: R100,000,000.00 (100M ZAR) to ABSA
# ============================================================================
KORE_ID_100M = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
UETR_100M = uuid.uuid4().hex
TRN_100M = f"PAY-{TIMESTAMP.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"

TX_100M_ABSA = {
    'transfer_id': TRN_100M,
    'kore_id': KORE_ID_100M,
    'uetr': UETR_100M,
    'trn': TRN_100M,
    'message_id': f'PACS008-{TIMESTAMP.strftime("%Y%m%d")}-{UETR_100M[:8].upper()}',
    'instruction_id': f'INSTR-INVESTEC-ABSA-100M-{TIMESTAMP.strftime("%Y%m%d")}',
    'amount': Decimal('100000000.00'),
    'currency': 'ZAR',
    'formatted_amount': 'R100,000,000.00',
    'amount_words': 'ONE HUNDRED MILLION SOUTH AFRICAN RAND ONLY',
    'value_date': VALUE_DATE,
    'settlement_type': 'T+0 SAMOS RTGS',
    'purpose': 'Treasury Settlement - Sovereign Transfer',
    
    # Originator (Sender) - Investec Nostro Marjorie - LOCKED IN BRANDING
    'originator_name': 'KORE COLLECTIVE PTY LTD',
    'originator_account': '10012345678',
    'originator_bank': 'INVESTEC BANK LIMITED',
    'originator_swift': 'IVESZAJJ',
    'originator_branch': '580105',
    'originator_color': '#003366',  # Investec blue
    
    # Beneficiary - ABSA
    'beneficiary_name': 'ABSA BANK LIMITED',
    'beneficiary_account': '4110362532',
    'beneficiary_bank': 'ABSA Bank',
    'beneficiary_swift': 'ABSAZAJJ',
    'beneficiary_branch': '632005',
    
    # Release Codes
    'escrow_id': f'ESC-{TIMESTAMP.strftime("%Y%m%d")}-{uuid.uuid4().hex[:12].upper()}',
    'release_id': f'REL-{TRN_100M}',
    'certificate_hash': hashlib.sha256(f"{KORE_ID_100M}|{UETR_100M}|{TIMESTAMP.isoformat()}".encode()).hexdigest()[:32],
    'settlement_tx_id': f'KESF-{TIMESTAMP.strftime("%Y%m%d")}-{uuid.uuid4().hex[:12]}',
    'compliance_cert': f'CC-{TIMESTAMP.strftime("%Y%m%d")}-{uuid.uuid4().hex[:12]}',
    'primary_pid': f'PID-{UETR_100M[:8].upper()}',
    'secondary_pid': f'PID-{UETR_100M[8:16].upper()}',
    'verification_hash': hashlib.sha256(f"{KORE_ID_100M}|{UETR_100M}|verification".encode()).hexdigest(),
    'blockchain_anchor': hashlib.sha256(f"{KORE_ID_100M}|{UETR_100M}|blockchain".encode()).hexdigest(),
}

# ============================================================================
# TRANSACTION 2: R4,000,000,000.00 (4B ZAR) to ABSA
# ============================================================================
KORE_ID_4B = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
UETR_4B = uuid.uuid4().hex
TRN_4B = f"PAY-{TIMESTAMP.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"

TX_4B_ABSA = {
    'transfer_id': TRN_4B,
    'kore_id': KORE_ID_4B,
    'uetr': UETR_4B,
    'trn': TRN_4B,
    'message_id': f'PACS008-{TIMESTAMP.strftime("%Y%m%d")}-{UETR_4B[:8].upper()}',
    'instruction_id': f'INSTR-INVESTEC-ABSA-4B-{TIMESTAMP.strftime("%Y%m%d")}',
    'amount': Decimal('4000000000.00'),
    'currency': 'ZAR',
    'formatted_amount': 'R4,000,000,000.00',
    'amount_words': 'FOUR BILLION SOUTH AFRICAN RAND ONLY',
    'value_date': VALUE_DATE,
    'settlement_type': 'T+0 SAMOS RTGS',
    'purpose': 'Treasury Settlement - Sovereign Transfer',
    
    # Originator (Sender) - Investec Nostro Marjorie - LOCKED IN BRANDING
    'originator_name': 'KORE COLLECTIVE PTY LTD',
    'originator_account': '10012345678',
    'originator_bank': 'INVESTEC BANK LIMITED',
    'originator_swift': 'IVESZAJJ',
    'originator_branch': '580105',
    'originator_color': '#003366',  # Investec blue
    
    # Beneficiary - ABSA
    'beneficiary_name': 'ABSA BANK LIMITED',
    'beneficiary_account': '4110362532',
    'beneficiary_bank': 'ABSA Bank',
    'beneficiary_swift': 'ABSAZAJJ',
    'beneficiary_branch': '632005',
    
    # Release Codes
    'escrow_id': f'ESC-{TIMESTAMP.strftime("%Y%m%d")}-{uuid.uuid4().hex[:12].upper()}',
    'release_id': f'REL-{TRN_4B}',
    'certificate_hash': hashlib.sha256(f"{KORE_ID_4B}|{UETR_4B}|{TIMESTAMP.isoformat()}".encode()).hexdigest()[:32],
    'settlement_tx_id': f'KESF-{TIMESTAMP.strftime("%Y%m%d")}-{uuid.uuid4().hex[:12]}',
    'compliance_cert': f'CC-{TIMESTAMP.strftime("%Y%m%d")}-{uuid.uuid4().hex[:12]}',
    'primary_pid': f'PID-{UETR_4B[:8].upper()}',
    'secondary_pid': f'PID-{UETR_4B[8:16].upper()}',
    'verification_hash': hashlib.sha256(f"{KORE_ID_4B}|{UETR_4B}|verification".encode()).hexdigest(),
    'blockchain_anchor': hashlib.sha256(f"{KORE_ID_4B}|{UETR_4B}|blockchain".encode()).hexdigest(),
}


if __name__ == "__main__":
    # Create output directories
    output_dir_100m = Path(f'/home/ubuntu/repos/KoreNet/payments/absa_100m_{TIMESTAMP_STR}')
    output_dir_100m.mkdir(parents=True, exist_ok=True)
    
    output_dir_4b = Path(f'/home/ubuntu/repos/KoreNet/payments/absa_4b_{TIMESTAMP_STR}')
    output_dir_4b.mkdir(parents=True, exist_ok=True)
    
    print("=" * 80)
    print("GENERATING FINAL PACK PDFs - LOCKED-IN TEMPLATE")
    print("=" * 80)
    
    # ========================================================================
    # TRANSACTION 1: R100M to ABSA
    # ========================================================================
    print("\n" + "=" * 80)
    print("[1] R100,000,000.00 (100M ZAR) to ABSA 4110362532")
    print("=" * 80)
    print(f"Beneficiary: {TX_100M_ABSA['beneficiary_name']}")
    print(f"Account: {TX_100M_ABSA['beneficiary_account']} ({TX_100M_ABSA['beneficiary_bank']})")
    print(f"Amount: {TX_100M_ABSA['formatted_amount']}")
    print(f"KoreID: {TX_100M_ABSA['kore_id']}")
    print(f"UETR: {TX_100M_ABSA['uetr']}")
    print(f"TRN: {TX_100M_ABSA['trn']}")
    
    pdf_100m = generate_final_pack_for_transaction(TX_100M_ABSA, str(output_dir_100m))
    print(f"Final Pack PDF: {pdf_100m}")
    
    # ========================================================================
    # TRANSACTION 2: R4B to ABSA
    # ========================================================================
    print("\n" + "=" * 80)
    print("[2] R4,000,000,000.00 (4B ZAR) to ABSA 4110362532")
    print("=" * 80)
    print(f"Beneficiary: {TX_4B_ABSA['beneficiary_name']}")
    print(f"Account: {TX_4B_ABSA['beneficiary_account']} ({TX_4B_ABSA['beneficiary_bank']})")
    print(f"Amount: {TX_4B_ABSA['formatted_amount']}")
    print(f"KoreID: {TX_4B_ABSA['kore_id']}")
    print(f"UETR: {TX_4B_ABSA['uetr']}")
    print(f"TRN: {TX_4B_ABSA['trn']}")
    
    pdf_4b = generate_final_pack_for_transaction(TX_4B_ABSA, str(output_dir_4b))
    print(f"Final Pack PDF: {pdf_4b}")
    
    print("\n" + "=" * 80)
    print("GENERATION COMPLETED")
    print("=" * 80)
    print(f"\n[1] R100M Final Pack: {pdf_100m}")
    print(f"[2] R4B Final Pack:   {pdf_4b}")
    
    # Print summary
    print("\n" + "=" * 80)
    print("TRANSACTION SUMMARY")
    print("=" * 80)
    print(f"\nTransaction 1 (R100M):")
    print(f"  KoreID: {TX_100M_ABSA['kore_id']}")
    print(f"  UETR: {TX_100M_ABSA['uetr']}")
    print(f"  TRN: {TX_100M_ABSA['trn']}")
    print(f"  Output: {output_dir_100m}")
    
    print(f"\nTransaction 2 (R4B):")
    print(f"  KoreID: {TX_4B_ABSA['kore_id']}")
    print(f"  UETR: {TX_4B_ABSA['uetr']}")
    print(f"  TRN: {TX_4B_ABSA['trn']}")
    print(f"  Output: {output_dir_4b}")
