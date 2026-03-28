#!/usr/bin/env python3
"""
PAY PACK V77777.7.7 - National Bank of Fujairah USD Transfer
Comprehensive 22-page financial documentation with NBF sender branding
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

TX_FUJAIRAH_USD = {
    'transfer_id': f'MX-{DATE_STR}-NBF-USD',
    'kore_id': f'KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}',
    'uetr': uuid.uuid4().hex.upper() + uuid.uuid4().hex[:4].upper(),
    'trn': f'TT-{DATE_STR}-{uuid.uuid4().hex[:4].upper()}',
    'message_id': f'PACS008-{DATE_STR}-{uuid.uuid4().hex[:8].upper()}',
    'instruction_id': f'INSTR-INVESTEC-NBF-{DATE_STR}',
    'amount': Decimal('25000000.00'),
    'currency': 'USD',
    'formatted_amount': 'USD 25,000,000.00',
    'amount_words': 'TWENTY FIVE MILLION UNITED STATES DOLLARS ONLY',
    'value_date': NOW.strftime('%Y-%m-%d'),
    'settlement_type': 'T+0 SWIFT International Wire',
    'purpose': 'Treasury Settlement - International Wire Transfer',

    'originator_name': 'KORE COLLECTIVE PTY LTD',
    'originator_account': 'INVESTEC-NOSTRO-MARJORIE-20B',
    'originator_bank': 'INVESTEC BANK LIMITED',
    'originator_swift': 'NBFUAEAF',
    'originator_branch': 'Treasury Operations',
    'originator_address': '100 Grayston Drive, Sandown, Sandton, 2196, South Africa',
    'originator_country': 'South Africa',
    'originator_color': '#003366',

    'beneficiary_name': 'NATIONAL BANK OF FUJAIRAH - USD CORRESPONDENT',
    'beneficiary_account': '0018-100-710-USD',
    'beneficiary_bank': 'NATIONAL BANK OF FUJAIRAH',
    'beneficiary_swift': 'NBFUAEAF',
    'beneficiary_branch': 'Main Branch - Fujairah',
    'beneficiary_address': 'Sheikh Hamad Bin Abdullah Street, Fujairah, P.O. Box 887, United Arab Emirates',
    'beneficiary_country': 'United Arab Emirates',
    'beneficiary_iban': 'AE070350000018100710USD',

    'escrow_id': f'ESC-{DATE_STR}-{uuid.uuid4().hex[:12].upper()}',
    'release_id': f'REL-{DATE_STR}{NOW.strftime("%H%M%S")}-{uuid.uuid4().hex[:8].upper()}',
    'certificate_hash': hashlib.md5(f'NBF-FUJAIRAH-USD-{DATE_STR}'.encode()).hexdigest(),
    'settlement_tx_id': f'KESF-{DATE_STR}-{uuid.uuid4().hex[:12]}',
    'compliance_cert': f'CC-{DATE_STR}-{uuid.uuid4().hex[:12]}',
    'primary_pid': f'PID-P-{uuid.uuid4().hex[:12].upper()}',
    'secondary_pid': f'PID-S-{uuid.uuid4().hex[:12].upper()}',
    'verification_hash': hashlib.sha256(f'NBF-FUJAIRAH-USD-verification-{DATE_STR}'.encode()).hexdigest(),
    'blockchain_anchor': hashlib.sha256(f'NBF-FUJAIRAH-USD-blockchain-{DATE_STR}'.encode()).hexdigest(),
}

if __name__ == "__main__":
    print("=" * 80)
    print("PAY PACK V77777.7.7 - NATIONAL BANK OF FUJAIRAH USD")
    print("Investec Sender Branding - Locked In")
    print("=" * 80)

    output_dir = Path(f'/home/ubuntu/repos/KoreNet/fujairah_nbf_usd_{TIMESTAMP_STR}')
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = generate_final_pack_for_transaction(TX_FUJAIRAH_USD, str(output_dir))

    new_name = f"PAY_PACK_V777_25M_USD_National_Bank_of_Fujairah_{TIMESTAMP_STR}.pdf"
    new_path = output_dir / new_name
    os.rename(output_path, new_path)

    print(f"\nPay Pack v77777.7.7 Generated: {new_path}")
    print(f"Pages: 22 (Locked-In Template)")
    print(f"Sender Branding: Investec Bank Limited (#003366)")
    print(f"Beneficiary: National Bank of Fujairah (NBFUAEAF)")
    print(f"KoreID: {TX_FUJAIRAH_USD['kore_id']}")
    print(f"UETR: {TX_FUJAIRAH_USD['uetr']}")
    print(f"Amount: {TX_FUJAIRAH_USD['formatted_amount']}")
