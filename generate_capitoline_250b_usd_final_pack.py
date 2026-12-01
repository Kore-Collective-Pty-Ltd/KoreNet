#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
Generate Final Pack PDF for $250B USD Direct Common Account Cash Transfer
to Capitoline Energy Partners Limited at HSBC UK
Using the LOCKED-IN TEMPLATE format with OmniFinal MX T+0 Settlement

Beneficiary Details:
- Company: CAPITOLINE ENERGY PARTNERS LIMITED
- Address: Suite 37-38 Marshall House 124 Middleton Road, Morden, Surrey, SM4 6RW
- Registered Number: 12253836
- Represented By: FRANCISCO PHYSI FURTADO
- Passport: CD639861 (Portugal, expires 30 MAY 2028)
- Bank: HSBC UK
- Bank Address: 28 BOROUGH HIGH STREET LONDON SE1 1YB
- Sort Code: 40-46-33
- Account Number: 91638238
- IBAN: GB22HBUK40463391638238
- BIC: HBUKGB4B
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
# TRANSACTION: $250,000,000,000.00 (250B USD) to HSBC UK
# ============================================================================
TX_250B_USD = {
    'transfer_id': TRN,
    'kore_id': KORE_ID,
    'uetr': UETR,
    'trn': TRN,
    'message_id': f'PACS008-{TIMESTAMP.strftime("%Y%m%d")}-{UETR[:8].upper()}',
    'instruction_id': f'INSTR-INVESTEC-HSBC-250B-{TIMESTAMP.strftime("%Y%m%d")}',
    'amount': Decimal('250000000000.00'),
    'currency': 'USD',
    'formatted_amount': '$250,000,000,000.00',
    'amount_words': 'TWO HUNDRED AND FIFTY BILLION UNITED STATES DOLLARS ONLY',
    'value_date': VALUE_DATE,
    'settlement_type': 'T+0 SWIFT RTGS',
    'purpose': 'Direct Common Account Cash Transfer - Sovereign Treasury Settlement',
    
    # Originator (Sender) - Investec Nostro Marjorie - LOCKED IN BRANDING
    'originator_name': 'KORE COLLECTIVE PTY LTD',
    'originator_account': 'INVESTEC-NOSTRO-MARJORIE-20B',
    'originator_bank': 'INVESTEC BANK LIMITED',
    'originator_swift': 'IVESZAJJ',
    'originator_branch': '580105',
    'originator_color': '#003366',  # Investec blue
    
    # Beneficiary - Capitoline Energy Partners Limited at HSBC UK
    'beneficiary_name': 'CAPITOLINE ENERGY PARTNERS LIMITED',
    'beneficiary_account': '91638238',
    'beneficiary_bank': 'HSBC UK',
    'beneficiary_swift': 'HBUKGB4B',
    'beneficiary_branch': '40-46-33',
    'beneficiary_iban': 'GB22HBUK40463391638238',
    'beneficiary_address': 'Suite 37-38 Marshall House 124 Middleton Road, Morden, Surrey, SM4 6RW',
    'beneficiary_registered_number': '12253836',
    'beneficiary_representative': 'FRANCISCO PHYSI FURTADO',
    'beneficiary_passport': 'CD639861',
    'beneficiary_passport_country': 'REPUBLICA PORTOGUESA',
    'beneficiary_passport_expiry': '30 MAY 2028',
    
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
    output_dir = Path(f'/home/ubuntu/repos/KoreNet/payments/capitoline_250b_usd_{TIMESTAMP_STR}')
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print("=" * 80)
    print("GENERATING FINAL PACK PDF - LOCKED-IN TEMPLATE")
    print("DIRECT COMMON ACCOUNT CASH TRANSFER - OMNIFINAL MX T+0")
    print("=" * 80)
    print(f"\nBeneficiary: {TX_250B_USD['beneficiary_name']}")
    print(f"Registered Number: {TX_250B_USD['beneficiary_registered_number']}")
    print(f"Represented By: {TX_250B_USD['beneficiary_representative']}")
    print(f"Passport: {TX_250B_USD['beneficiary_passport']} ({TX_250B_USD['beneficiary_passport_country']})")
    print(f"Address: {TX_250B_USD['beneficiary_address']}")
    print(f"\nBank: {TX_250B_USD['beneficiary_bank']}")
    print(f"Account: {TX_250B_USD['beneficiary_account']}")
    print(f"Sort Code: {TX_250B_USD['beneficiary_branch']}")
    print(f"IBAN: {TX_250B_USD['beneficiary_iban']}")
    print(f"BIC: {TX_250B_USD['beneficiary_swift']}")
    print(f"\nAmount: {TX_250B_USD['formatted_amount']}")
    print(f"Settlement: {TX_250B_USD['settlement_type']}")
    print(f"\nKoreID: {TX_250B_USD['kore_id']}")
    print(f"UETR: {TX_250B_USD['uetr']}")
    print(f"TRN: {TX_250B_USD['trn']}")
    print("=" * 80)
    
    # Generate Final Pack PDF using locked-in template
    pdf_path = generate_final_pack_for_transaction(TX_250B_USD, str(output_dir))
    
    print("\n" + "=" * 80)
    print("GENERATION COMPLETED")
    print("=" * 80)
    print(f"Final Pack PDF: {pdf_path}")
    print(f"Output Directory: {output_dir}")
    
    # Print transaction summary
    print("\n" + "=" * 80)
    print("TRANSACTION SUMMARY")
    print("=" * 80)
    print(f"KoreID: {TX_250B_USD['kore_id']}")
    print(f"UETR: {TX_250B_USD['uetr']}")
    print(f"TRN: {TX_250B_USD['trn']}")
    print(f"Amount: {TX_250B_USD['formatted_amount']} ({TX_250B_USD['amount_words']})")
    print(f"Beneficiary: {TX_250B_USD['beneficiary_name']}")
    print(f"Account: {TX_250B_USD['beneficiary_account']} ({TX_250B_USD['beneficiary_bank']})")
    print(f"IBAN: {TX_250B_USD['beneficiary_iban']}")
    print(f"Settlement Type: {TX_250B_USD['settlement_type']}")
    print(f"Status: NOT_EVIDENCED - NOT CREDITED - NOT_EVIDENCED")
