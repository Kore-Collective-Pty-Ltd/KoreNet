#!/usr/bin/env python3
"""
PAY PACK V77777.7.7 - 4B ZAR to R. Loader at ABSA
Comprehensive 23-page financial documentation with ABSA sender branding

Transaction:
- Amount: ZAR 4,000,000,000.00 (4 Billion South African Rand)
- Source: Kore Collective Pty Ltd - ABSA Treasury
- Beneficiary: R. Loader at ABSA Bank
- Settlement: T+0 SARB RTGS
- Clearing: ON-US (Internal ABSA)
- Documentation: Pay Pack PDF v77777.7.7 Sender Branded (ABSA)
- Template: 23-page locked-in format with KoreNation Crest and Seal
"""
import hashlib
import uuid
import sys
import os
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, '/home/ubuntu/repos/KoreNet/scripts')
from pay_pack_v7_7_7_locked_template import FinalPackPDFGenerator, generate_final_pack_for_transaction

NOW = datetime.now(timezone.utc)
DATE_STR = NOW.strftime('%Y%m%d')
TIMESTAMP_STR = NOW.strftime('%Y%m%d_%H%M%S')

# ABSA corporate branding color (ABSA Red)
ABSA_COLOR = '#AF0010'

TX_4B_ZAR_R_LOADER_ABSA = {
    'transfer_id': f'MX-{DATE_STR}-ABSA-4B-RLOADER',
    'kore_id': f'KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}',
    'uetr': str(uuid.uuid4()),
    'trn': f'TT-{DATE_STR}-{uuid.uuid4().hex[:4].upper()}',
    'message_id': f'PACS008-{DATE_STR}-{uuid.uuid4().hex[:8].upper()}',
    'instruction_id': f'INSTR-ABSA-ABSA-4B-RLOADER-{DATE_STR}',
    'amount': Decimal('4000000000.00'),
    'currency': 'ZAR',
    'formatted_amount': 'ZAR 4,000,000,000.00',
    'amount_words': 'FOUR BILLION SOUTH AFRICAN RAND ONLY',
    'value_date': NOW.strftime('%Y-%m-%d'),
    'settlement_type': 'T+0 SARB RTGS',
    'purpose': 'Treasury Settlement - 4B ZAR Allocation to R. Loader',

    # Originator (Sender) - ABSA BRANDING LOCKED IN
    'originator_name': 'KORE COLLECTIVE PTY LTD',
    'originator_account': 'KC-ABSA-TREASURY-001',
    'originator_bank': 'ABSA BANK LIMITED',
    'originator_swift': 'ABSAZAJJ',
    'originator_branch': '632005',
    'originator_address': 'ABSA Towers West, 15 Troye Street, Johannesburg, 2001, South Africa',
    'originator_country': 'South Africa',
    'originator_color': ABSA_COLOR,

    # Beneficiary - R. Loader at ABSA
    'beneficiary_name': 'R. LOADER',
    'beneficiary_account': 'ABSA-R-LOADER',
    'beneficiary_bank': 'ABSA Bank',
    'beneficiary_swift': 'ABSAZAJJ',
    'beneficiary_branch': '632005',
    'beneficiary_address': 'ABSA Towers, 160 Main Street, Johannesburg, South Africa',
    'beneficiary_country': 'South Africa',
    'beneficiary_account_type': 'Cheque Account',

    # Release Codes and Hashes
    'escrow_id': f'ESC-{DATE_STR}-{uuid.uuid4().hex[:12].upper()}',
    'release_id': f'REL-{DATE_STR}{NOW.strftime("%H%M%S")}-{uuid.uuid4().hex[:8].upper()}',
    'certificate_hash': hashlib.md5(f'ABSA-4B-ZAR-RLOADER-{DATE_STR}'.encode()).hexdigest(),
    'settlement_tx_id': f'KESF-{DATE_STR}-{uuid.uuid4().hex[:12]}',
    'compliance_cert': f'CC-{DATE_STR}-{uuid.uuid4().hex[:12]}',
    'primary_pid': f'PID-P-{uuid.uuid4().hex[:12].upper()}',
    'secondary_pid': f'PID-S-{uuid.uuid4().hex[:12].upper()}',
    'verification_hash': hashlib.sha256(f'ABSA-4B-ZAR-RLOADER-verification-{DATE_STR}'.encode()).hexdigest(),
    'blockchain_anchor': hashlib.sha256(f'ABSA-4B-ZAR-RLOADER-blockchain-{DATE_STR}'.encode()).hexdigest(),
}

if __name__ == "__main__":
    print("=" * 80)
    print("PAY PACK V77777.7.7 - 4B ZAR TO R. LOADER AT ABSA")
    print("ABSA Sender Branding - Locked In")
    print("=" * 80)

    output_dir = Path(f'/home/ubuntu/repos/KoreNet/pay_pack_v777_4b_zar_r_loader_absa_{TIMESTAMP_STR}')
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = generate_final_pack_for_transaction(TX_4B_ZAR_R_LOADER_ABSA, str(output_dir))

    new_name = f"PAY_PACK_V777_4B_ZAR_R_Loader_ABSA_Sender_Branded_{TIMESTAMP_STR}.pdf"
    new_path = output_dir / new_name
    os.rename(output_path, new_path)

    print(f"\nPay Pack v77777.7.7 Generated: {new_path}")
    print(f"Pages: 23 (Locked-In Template)")
    print(f"Sender Branding: ABSA Bank Limited ({ABSA_COLOR})")
    print(f"Beneficiary: R. Loader at ABSA (ABSAZAJJ)")
    print(f"Amount: {TX_4B_ZAR_R_LOADER_ABSA['formatted_amount']}")
    print(f"KoreID: {TX_4B_ZAR_R_LOADER_ABSA['kore_id']}")
    print(f"UETR: {TX_4B_ZAR_R_LOADER_ABSA['uetr']}")
    print(f"Settlement: {TX_4B_ZAR_R_LOADER_ABSA['settlement_type']}")
    print(f"Clearing: ON-US (Internal ABSA)")
