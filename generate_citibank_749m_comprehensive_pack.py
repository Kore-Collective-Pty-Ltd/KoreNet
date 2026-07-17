#!/usr/bin/env python3
"""
Generate Citibank 749M USD Comprehensive Document Pack
"""

import json
import datetime
from generate_comprehensive_document_pack_template import (
    ComprehensiveDocumentPackGenerator,
)


def generate_citibank_749m_pack():
    """Generate Citibank 749M USD comprehensive document pack"""

    transaction_data = {
        "transaction_id": "CITIBANK-749M-USD-TRANSFER",
        "amount": 749000000.00,
        "currency": "USD",
        "bank_name": "Citibank N.A.",
        "swift_reference": f'CITI749M{datetime.datetime.now().strftime("%Y%m%d")}',
        "kore_id": f'16072503/03112345-citibank-na-{datetime.datetime.now().strftime("%Y%m%d")}-institutional',
        "sender_account": "CITIBANK-INSTITUTIONAL-VAULT",
        "receiver_account": "3200708998",
        "receiver_bic": "CITIUS33",
        "beneficiary_name": "EMPRESA TEJEDA MONTILLA, SRL",
        "beneficiary_address": "8750 DORAL BLVD, MIAMI, FLORIDA 33178, UNITED STATES",
        "remittance_info": "Citibank 749M USD Transfer to EMPRESA TEJEDA MONTILLA, SRL",
        "reference": "CITI-749M-TRANSFER",
        "purpose": "Commercial Transfer",
        "message_id": f'CITI749M{datetime.datetime.now().strftime("%Y%m%d%H%M")}',
        "instruction_id": f'INST749M{datetime.datetime.now().strftime("%Y%m%d%H%M")}',
        "payment_reference": f'PAY-CITI-749M-{datetime.datetime.now().strftime("%Y%m%d")}',
    }

    generator = ComprehensiveDocumentPackGenerator("Citibank", transaction_data)
    filename = generator.generate_comprehensive_pack()

    print(f"✅ Generated Citibank 749M USD comprehensive document pack: {filename}")
    return filename


if __name__ == "__main__":
    generate_citibank_749m_pack()
