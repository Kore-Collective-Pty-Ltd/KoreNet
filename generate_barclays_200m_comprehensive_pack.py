#!/usr/bin/env python3
"""
Generate Barclays 200M USD Comprehensive Document Pack
"""

import json
import datetime
from generate_comprehensive_document_pack_template import (
    ComprehensiveDocumentPackGenerator,
)


def generate_barclays_200m_pack():
    """Generate Barclays 200M USD comprehensive document pack"""

    transaction_data = {
        "transaction_id": "BARCLAYS-200M-USD-DRAWDOWN",
        "amount": 200000000.00,
        "currency": "USD",
        "bank_name": "Barclays Bank PLC",
        "swift_reference": f'BARC200M{datetime.datetime.now().strftime("%Y%m%d")}',
        "kore_id": f'10092501/barclays-200m-institutional-{datetime.datetime.now().strftime("%Y%m%d")}',
        "sender_account": "KORENET-INSTITUTIONAL-VAULT",
        "receiver_account": "BARCLAYS-INSTITUTIONAL-ACCOUNT",
        "receiver_bic": "BARCGB22XXX",
        "beneficiary_name": "Barclays Bank PLC Institutional Account",
        "beneficiary_address": "London, United Kingdom",
        "remittance_info": "Barclays 200M USD Institutional Drawdown",
        "reference": "BARC-200M-DRAWDOWN",
        "purpose": "Institutional Drawdown",
        "message_id": f'BARC200M{datetime.datetime.now().strftime("%Y%m%d%H%M")}',
        "instruction_id": f'INST200M{datetime.datetime.now().strftime("%Y%m%d%H%M")}',
        "payment_reference": f'PAY-BARC-200M-{datetime.datetime.now().strftime("%Y%m%d")}',
    }

    generator = ComprehensiveDocumentPackGenerator("Barclays", transaction_data)
    filename = generator.generate_comprehensive_pack()

    print(f"✅ Generated Barclays 200M USD comprehensive document pack: {filename}")
    return filename


if __name__ == "__main__":
    generate_barclays_200m_pack()
