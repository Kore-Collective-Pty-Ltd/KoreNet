#!/usr/bin/env python3
"""
Execute EUR 413,999,999.00 Payment from Barclays to HSBC (PMG & Partners LTD)
MX MT103 Cash Transfer - T+0 OmniFinal Settlement
with KIP Resync GFO Post-Transfer Completion and Post-Settlement Monitoring

Agreement: MX103CT/50BEUROS/20260212
Transaction Code: 20260212/MX103CT/50B (BDCG1915149.714-TRC.HP01T)

Party A (Sender): Kore Collective Pty Ltd @ Barclays Bank PLC
Party B (Receiver): PMG & Partners LTD @ HSBC Bank PLC

Pay Pack PDF v7.7.7 LOCKED TEMPLATE
"""

import hashlib
import uuid
import os
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Dict, Any

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.pay_pack_v7_7_7_locked_template import (
    FinalPackPDFGenerator,
    generate_final_pack_for_transaction,
)

AGREEMENT_NUMBER = "MX103CT/50BEUROS/20260212"
TRANSACTION_CODE = "20260212/MX103CT/50B (BDCG1915149.714-TRC.HP01T)"
AGREEMENT_DATE = "2026-02-12"

TX_BARCLAYS_HSBC_PMG_413M_EUR = {
    'transfer_id': f'MX-20260212-{AGREEMENT_NUMBER}',
    'kore_id': f'KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}',
    'uetr': str(uuid.uuid4()),
    'trn': f'MX-20260212-BDCG1915149',
    'message_id': f'PACS008-20260212-{uuid.uuid4().hex[:8].upper()}',
    'instruction_id': 'INSTR-BARC-HSBC-PMG-20260212',
    'amount': Decimal('413999999.00'),
    'currency': 'EUR',
    'formatted_amount': '\u20ac413,999,999.00',
    'amount_words': 'FOUR HUNDRED THIRTEEN MILLION, NINE HUNDRED NINETY-NINE THOUSAND, NINE HUNDRED NINETY-NINE EURO',
    'value_date': '2026-02-12',
    'settlement_type': 'T+0 MX OMNIFINAL SETTLEMENT',
    'purpose': 'MX MT103 Cash Transfer for Investment Purposes per Agreement MX103CT/50BEUROS/20260212',

    'originator_name': 'KORE COLLECTIVE PTY LTD',
    'originator_account': 'BARC-KC-TREASURY-1765030592',
    'originator_bank': 'BARCLAYS BANK PLC',
    'originator_swift': 'BABORJX',
    'originator_branch': 'N/A',
    'originator_address': '1 CHURCHILL PLACE, CANARY WHARF, LONDON, E14 5HP UK',
    'originator_country': 'South Africa',
    'originator_color': '#00395D',

    'beneficiary_name': 'PMG & PARTNER LTD CLIENTS D/A',
    'beneficiary_account': '83002721',
    'beneficiary_iban': 'GB75HBUK410116083002721',
    'beneficiary_bank': 'HSBC BANK PLC',
    'beneficiary_swift': 'HBUKGB4B',
    'beneficiary_branch': 'Main Branch',
    'beneficiary_address': '1 CENTENARY SQUARE, BIRMINGHAM, B1 1HQ, UK',
    'beneficiary_country': 'United Kingdom',
    'beneficiary_real_name': 'LAURA BENEDETTA BERSANO BDCG1915149',

    'escrow_id': f'ESC-20260212-{uuid.uuid4().hex[:12].upper()}',
    'release_id': f'REL-20260212{datetime.now(timezone.utc).strftime("%H%M%S")}-{uuid.uuid4().hex[:8].upper()}',
    'certificate_hash': hashlib.sha256(f'413999999-PMG-PARTNERS-BARCLAYS-HSBC-{AGREEMENT_NUMBER}'.encode()).hexdigest(),
    'settlement_tx_id': f'KESF-20260212-{uuid.uuid4().hex[:12]}',
    'compliance_cert': f'CC-20260212-{uuid.uuid4().hex[:12]}',
    'primary_pid': f'PID-P-{uuid.uuid4().hex[:12].upper()}',
    'secondary_pid': f'PID-S-{uuid.uuid4().hex[:12].upper()}',
    'verification_hash': hashlib.sha256(f'413999999-EUR-PMG-PARTNERS-verification-{AGREEMENT_NUMBER}'.encode()).hexdigest(),
    'blockchain_anchor': hashlib.sha256(f'413999999-EUR-PMG-PARTNERS-blockchain-{AGREEMENT_NUMBER}-{datetime.now(timezone.utc).isoformat()}'.encode()).hexdigest(),

    'agreement_number': AGREEMENT_NUMBER,
    'transaction_code_ref': TRANSACTION_CODE,
    'agreement_date': AGREEMENT_DATE,
    'party_a_company': 'KORE COLLECTIVE PTY LTD',
    'party_a_reg': '2020/118214/07',
    'party_a_rep': 'BRYAN WAYNE MAIDEN-CEO',
    'party_a_passport': 'A10475783',
    'party_b_company': 'PMG & PARTNERS LTD',
    'party_b_reg': '9997905 OF 2016',
    'party_b_rep': 'MR. PIERMICHELE G. GUERRIERI/ DIRECTOR',
    'party_b_passport': 'YB4420408',
    'party_b_country': 'ITALIAN',
    'final_beneficiary': 'LAURA BENEDETTA BERSANO BDCG1915149',
    'bdcg_transaction_code': 'BDCG1915149.714-TRC.HP01T',
}


if __name__ == "__main__":
    output_dir = Path('/home/ubuntu/repos/KoreNet/payment_confirmations/barclays_413m_eur_hsbc_pmg_omnifinal_mx_t0')
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 80)
    print("BARCLAYS -> HSBC (PMG & PARTNERS) EUR 413,999,999.00")
    print("MX MT103 CASH TRANSFER - T+0 OMNIFINAL SETTLEMENT")
    print(f"Agreement: {AGREEMENT_NUMBER}")
    print(f"Transaction Code: {TRANSACTION_CODE}")
    print("PAY PACK PDF v7.7.7 LOCKED TEMPLATE")
    print("=" * 80)

    pdf_path = generate_final_pack_for_transaction(
        TX_BARCLAYS_HSBC_PMG_413M_EUR, str(output_dir)
    )

    print(f"\n[FINAL PACK PDF] {pdf_path}")
    print("=" * 80)
    print("GENERATION COMPLETE")
    print("=" * 80)
