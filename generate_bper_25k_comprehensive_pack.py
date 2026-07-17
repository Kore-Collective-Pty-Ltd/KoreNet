#!/usr/bin/env python3
"""
Generate BPER 25K EUR Comprehensive Document Pack
"""

import json
import datetime
from generate_comprehensive_document_pack_template import (
    ComprehensiveDocumentPackGenerator,
)


def generate_bper_25k_pack():
    """Generate BPER 25K EUR comprehensive document pack"""

    transaction_data = {
        "transaction_id": "BPER-25K-EUR-STEFANO",
        "amount": 25000.00,
        "currency": "EUR",
        "bank_name": "BPER Banca",
        "swift_reference": f'BPER25K{datetime.datetime.now().strftime("%Y%m%d")}',
        "kore_id": f'10092501/bper-25k-stefano-{datetime.datetime.now().strftime("%Y%m%d")}',
        "sender_account": "KORENET-EUR-VAULT",
        "receiver_account": "BPER-STEFANO-ACCOUNT",
        "receiver_bic": "BPMOIT22XXX",
        "beneficiary_name": "Stefano Beneficiary Account",
        "beneficiary_address": "Milan, Italy",
        "remittance_info": "BPER 25K EUR Transfer to Stefano Account",
        "reference": "BPER-25K-STEFANO",
        "purpose": "EUR Transfer",
        "message_id": f'BPER25K{datetime.datetime.now().strftime("%Y%m%d%H%M")}',
        "instruction_id": f'INST25K{datetime.datetime.now().strftime("%Y%m%d%H%M")}',
        "payment_reference": f'PAY-BPER-25K-{datetime.datetime.now().strftime("%Y%m%d")}',
    }

    generator = ComprehensiveDocumentPackGenerator("BPER", transaction_data)
    filename = generator.generate_comprehensive_pack()

    print(f"✅ Generated BPER 25K EUR comprehensive document pack: {filename}")
    return filename


if __name__ == "__main__":
    generate_bper_25k_pack()
