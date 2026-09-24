#!/usr/bin/env python3
"""
Generate FNB BW Maiden 85M ZAR Comprehensive Document Pack
"""

import json
import datetime
from generate_comprehensive_document_pack_template import (
    ComprehensiveDocumentPackGenerator,
)


def generate_bw_maiden_fnb_85m_pack():
    """Generate FNB BW Maiden 85M ZAR comprehensive document pack"""

    transaction_data = {
        "transaction_id": "FNB-BW-MAIDEN-85M-ZAR",
        "amount": 85000000.00,
        "currency": "ZAR",
        "bank_name": "First National Bank",
        "swift_reference": f'FNB85M{datetime.datetime.now().strftime("%Y%m%d")}',
        "kore_id": f'10092501/fnb-bw-maiden-85m-{datetime.datetime.now().strftime("%Y%m%d")}',
        "sender_account": "KORENET-ZAR-VAULT",
        "receiver_account": "63143136273",
        "receiver_bic": "FIRNZAJJ",
        "beneficiary_name": "BW MAIDEN",
        "beneficiary_address": "South Africa",
        "remittance_info": "FNB BW Maiden 85M ZAR Transfer",
        "reference": "FNB-BW-MAIDEN-85M",
        "purpose": "Individual Transfer",
        "message_id": f'FNB85M{datetime.datetime.now().strftime("%Y%m%d%H%M")}',
        "instruction_id": f'INST85M{datetime.datetime.now().strftime("%Y%m%d%H%M")}',
        "payment_reference": f'PAY-FNB-BW-MAIDEN-85M-{datetime.datetime.now().strftime("%Y%m%d")}',
    }

    generator = ComprehensiveDocumentPackGenerator("FNB", transaction_data)
    filename = generator.generate_comprehensive_pack()

    print(f"✅ Generated FNB BW Maiden 85M ZAR comprehensive document pack: {filename}")
    return filename


if __name__ == "__main__":
    generate_bw_maiden_fnb_85m_pack()
