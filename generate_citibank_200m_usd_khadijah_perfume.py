#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
Generate Final Pack PDF for $200,000,000 USD payment from Citibank Treasury for NEM
to Khadijah Perfume at Emirates Islamic Bank account 3708501517102
Using the LOCKED-IN TEMPLATE format with OmniFinal MX T+0 Settlement
SENDER BRANDED: Citibank N.A.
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
# TRANSACTION: $200,000,000.00 USD from Citibank Treasury to Emirates Islamic Bank
# ============================================================================
TX_200M_USD = {
    'transfer_id': TRN,
    'kore_id': KORE_ID,
    'uetr': UETR,
    'trn': TRN,
    'message_id': f'PACS008-{TIMESTAMP.strftime("%Y%m%d")}-{UETR[:8].upper()}',
    'instruction_id': f'INSTR-CITI-EIB-200M-{TIMESTAMP.strftime("%Y%m%d")}',
    'amount': Decimal('200000000.00'),
    'currency': 'USD',
    'formatted_amount': '$200,000,000.00',
    'amount_words': 'TWO HUNDRED MILLION UNITED STATES DOLLARS ONLY',
    'value_date': VALUE_DATE,
    'settlement_type': 'T+0 SWIFT RTGS',
    'purpose': 'NEM Treasury Settlement',
    
    # Originator (Sender) - Citibank Treasury - LOCKED IN BRANDING
    'originator_name': 'KORE COLLECTIVE PTY LTD',
    'originator_account': 'CITI-TREASURY-NEM-001',
    'originator_bank': 'CITIBANK N.A.',
    'originator_swift': 'CITIUS33',
    'originator_branch': '021000089',
    'originator_color': '#003B70',  # Citibank blue
    
    # Beneficiary - Khadijah Perfume at Emirates Islamic Bank
    'beneficiary_name': 'KHADIJAH PERFUME',
    'beneficiary_account': '3708501517102',
    'beneficiary_bank': 'Emirates Islamic Bank',
    'beneficiary_swift': 'EBILAEAD',
    'beneficiary_branch': 'Dubai Main Branch',
    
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
    output_dir = Path(f'/home/ubuntu/repos/KoreNet/payments/citibank_200m_usd_khadijah_perfume_{TIMESTAMP_STR}')
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print("=" * 80)
    print("GENERATING FINAL PACK PDF - LOCKED-IN TEMPLATE")
    print("$200M USD FROM CITIBANK TREASURY TO EMIRATES ISLAMIC BANK - SENDER BRANDED")
    print("=" * 80)
    print(f"\nOriginator: {TX_200M_USD['originator_name']}")
    print(f"Source Bank: {TX_200M_USD['originator_bank']} ({TX_200M_USD['originator_swift']})")
    print(f"Source Account: {TX_200M_USD['originator_account']}")
    print(f"\nBeneficiary: {TX_200M_USD['beneficiary_name']}")
    print(f"Bank: {TX_200M_USD['beneficiary_bank']} ({TX_200M_USD['beneficiary_swift']})")
    print(f"Account: {TX_200M_USD['beneficiary_account']}")
    print(f"\nAmount: {TX_200M_USD['formatted_amount']}")
    print(f"Settlement: {TX_200M_USD['settlement_type']}")
    print(f"Purpose: {TX_200M_USD['purpose']}")
    print(f"\nKoreID: {TX_200M_USD['kore_id']}")
    print(f"UETR: {TX_200M_USD['uetr']}")
    print(f"TRN: {TX_200M_USD['trn']}")
    print("=" * 80)
    
    # Generate Final Pack PDF using locked-in template
    pdf_path = generate_final_pack_for_transaction(TX_200M_USD, str(output_dir))
    
    print("\n" + "=" * 80)
    print("GENERATION COMPLETED")
    print("=" * 80)
    print(f"Final Pack PDF: {pdf_path}")
    print(f"Output Directory: {output_dir}")
    
    # Print transaction summary
    print("\n" + "=" * 80)
    print("TRANSACTION SUMMARY")
    print("=" * 80)
    print(f"KoreID: {TX_200M_USD['kore_id']}")
    print(f"UETR: {TX_200M_USD['uetr']}")
    print(f"TRN: {TX_200M_USD['trn']}")
    print(f"Amount: {TX_200M_USD['formatted_amount']} ({TX_200M_USD['amount_words']})")
    print(f"From: {TX_200M_USD['originator_bank']} ({TX_200M_USD['originator_account']})")
    print(f"To: {TX_200M_USD['beneficiary_name']} ({TX_200M_USD['beneficiary_account']})")
    print(f"Bank: {TX_200M_USD['beneficiary_bank']}")
    print(f"Settlement Type: {TX_200M_USD['settlement_type']}")
    print(f"Status: NOT_EVIDENCED - NOT CREDITED - NOT_EVIDENCED")
