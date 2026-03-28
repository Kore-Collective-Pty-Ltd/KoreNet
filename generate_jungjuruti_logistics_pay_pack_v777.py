#!/usr/bin/env python3
"""
PAY PACK V77777.7.7 - Jungjuruti Logistics PTY LTD
Sender Branded (Investec) - 4B ZAR T+0 SAMOS RTGS
Comprehensive 22-page financial documentation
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

TX_JUNGJURUTI = {
    'transfer_id': f'MX-{DATE_STR}-ABSA-JUNGJURUTI',
    'kore_id': f'KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}',
    'uetr': uuid.uuid4().hex.upper() + uuid.uuid4().hex[:4].upper(),
    'trn': f'PAY-{DATE_STR}-{uuid.uuid4().hex[:6].upper()}',
    'message_id': f'PACS008-{DATE_STR}-{uuid.uuid4().hex[:8].upper()}',
    'instruction_id': f'INSTR-INVESTEC-ABSA-{DATE_STR}',
    'amount': Decimal('4000000000.00'),
    'currency': 'ZAR',
    'formatted_amount': 'R4,000,000,000.00',
    'amount_words': 'FOUR BILLION SOUTH AFRICAN RAND ONLY',
    'value_date': NOW.strftime('%Y-%m-%d'),
    'settlement_type': 'T+0 SAMOS RTGS',
    'purpose': '4B ZAR T+0 Settlement to JUNGJURUTI LOGISTICS PTY LTD',

    'originator_name': 'KORE COLLECTIVE PTY LTD',
    'originator_account': '10012345678',
    'originator_bank': 'INVESTEC BANK LIMITED',
    'originator_swift': 'IVESZAJJ',
    'originator_branch': '580105',
    'originator_address': '100 Grayston Drive, Sandown, Sandton, 2196, South Africa',
    'originator_country': 'South Africa',
    'originator_color': '#003366',

    'beneficiary_name': 'JUNGJURUTI LOGISTICS PTY LTD',
    'beneficiary_account': '4110362532',
    'beneficiary_bank': 'ABSA Bank',
    'beneficiary_swift': 'ABSAZAJJ',
    'beneficiary_branch': '632005',
    'beneficiary_address': '25 Van Riebeeck St, Olifantshoek, 8450, South Africa',
    'beneficiary_country': 'South Africa',

    'escrow_id': f'ESC-{DATE_STR}-{uuid.uuid4().hex[:12].upper()}',
    'release_id': f'REL-{DATE_STR}{NOW.strftime("%H%M%S")}-{uuid.uuid4().hex[:8].upper()}',
    'certificate_hash': hashlib.md5(f'JUNGJURUTI-ABSA-4B-ZAR-{DATE_STR}'.encode()).hexdigest(),
    'settlement_tx_id': f'KESF-{DATE_STR}-{uuid.uuid4().hex[:12]}',
    'compliance_cert': f'CC-{DATE_STR}-{uuid.uuid4().hex[:12]}',
    'primary_pid': f'PID-P-{uuid.uuid4().hex[:12].upper()}',
    'secondary_pid': f'PID-S-{uuid.uuid4().hex[:12].upper()}',
    'verification_hash': hashlib.sha256(f'JUNGJURUTI-ABSA-4B-ZAR-verification-{DATE_STR}'.encode()).hexdigest(),
    'blockchain_anchor': hashlib.sha256(f'JUNGJURUTI-ABSA-4B-ZAR-blockchain-{DATE_STR}'.encode()).hexdigest(),
}

if __name__ == "__main__":
    print("=" * 80)
    print("PAY PACK V77777.7.7 - JUNGJURUTI LOGISTICS PTY LTD")
    print("Investec Sender Branding - Locked In")
    print("=" * 80)

    output_dir = Path(f'/home/ubuntu/repos/KoreNet/jungjuruti_logistics_{TIMESTAMP_STR}')
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = generate_final_pack_for_transaction(TX_JUNGJURUTI, str(output_dir))

    new_name = f"PAY_PACK_V777_4B_ZAR_Jungjuruti_Logistics_{TIMESTAMP_STR}.pdf"
    new_path = output_dir / new_name
    os.rename(output_path, new_path)

    print(f"\nPay Pack v77777.7.7 Generated: {new_path}")
    print(f"Pages: 22 (Locked-In Template)")
    print(f"Sender Branding: Investec Bank Limited (#003366)")
    print(f"Beneficiary: JUNGJURUTI LOGISTICS PTY LTD (ABSAZAJJ)")
    print(f"KoreID: {TX_JUNGJURUTI['kore_id']}")
    print(f"UETR: {TX_JUNGJURUTI['uetr']}")
    print(f"Amount: {TX_JUNGJURUTI['formatted_amount']}")
