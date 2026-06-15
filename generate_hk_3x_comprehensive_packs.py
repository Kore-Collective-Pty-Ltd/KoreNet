#!/usr/bin/env python3
"""
Generate HK 3x Transactions Totaling 20B USD Comprehensive Document Packs
"""

import json
import datetime
from generate_comprehensive_document_pack_template import (
    ComprehensiveDocumentPackGenerator,
)


def generate_hk_3x_packs():
    """Generate HK 3x transactions totaling 20B USD"""

    hk_transactions = [
        {
            "transaction_id": "HSBC-HK-8B-USD-001",
            "amount": 8000000000.00,
            "currency": "USD",
            "bank_name": "HSBC Hong Kong",
            "swift_reference": f'HSBCHK8B{datetime.datetime.now().strftime("%Y%m%d")}',
            "kore_id": f'10092501/hsbc-hk-8b-institutional-{datetime.datetime.now().strftime("%Y%m%d")}',
            "sender_account": "HSBC-HK-INSTITUTIONAL-VAULT",
            "receiver_account": "HSBC-HK-8B-ACCOUNT",
            "receiver_bic": "HSBCHKHHXXX",
            "beneficiary_name": "HSBC Hong Kong Institutional Account",
            "beneficiary_address": "Hong Kong",
            "remittance_info": "HSBC HK 8B USD Institutional Transfer",
            "reference": "HSBC-HK-8B-INST",
            "purpose": "Institutional Vault Transfer",
            "message_id": f'HSBCHK8B{datetime.datetime.now().strftime("%Y%m%d%H%M")}',
            "instruction_id": f'INST8B{datetime.datetime.now().strftime("%Y%m%d%H%M")}',
            "payment_reference": f'PAY-HSBC-HK-8B-{datetime.datetime.now().strftime("%Y%m%d")}',
        },
        {
            "transaction_id": "HSBC-HK-7B-USD-002",
            "amount": 7000000000.00,
            "currency": "USD",
            "bank_name": "HSBC Hong Kong",
            "swift_reference": f'HSBCHK7B{datetime.datetime.now().strftime("%Y%m%d")}',
            "kore_id": f'10092501/hsbc-hk-7b-institutional-{datetime.datetime.now().strftime("%Y%m%d")}',
            "sender_account": "HSBC-HK-INSTITUTIONAL-VAULT",
            "receiver_account": "HSBC-HK-7B-ACCOUNT",
            "receiver_bic": "HSBCHKHHXXX",
            "beneficiary_name": "HSBC Hong Kong Institutional Account",
            "beneficiary_address": "Hong Kong",
            "remittance_info": "HSBC HK 7B USD Institutional Transfer",
            "reference": "HSBC-HK-7B-INST",
            "purpose": "Institutional Vault Transfer",
            "message_id": f'HSBCHK7B{datetime.datetime.now().strftime("%Y%m%d%H%M")}',
            "instruction_id": f'INST7B{datetime.datetime.now().strftime("%Y%m%d%H%M")}',
            "payment_reference": f'PAY-HSBC-HK-7B-{datetime.datetime.now().strftime("%Y%m%d")}',
        },
        {
            "transaction_id": "HSBC-HK-5B-USD-003",
            "amount": 5000000000.00,
            "currency": "USD",
            "bank_name": "HSBC Hong Kong",
            "swift_reference": f'HSBCHK5B{datetime.datetime.now().strftime("%Y%m%d")}',
            "kore_id": f'10092501/hsbc-hk-5b-institutional-{datetime.datetime.now().strftime("%Y%m%d")}',
            "sender_account": "HSBC-HK-INSTITUTIONAL-VAULT",
            "receiver_account": "HSBC-HK-5B-ACCOUNT",
            "receiver_bic": "HSBCHKHHXXX",
            "beneficiary_name": "HSBC Hong Kong Institutional Account",
            "beneficiary_address": "Hong Kong",
            "remittance_info": "HSBC HK 5B USD Institutional Transfer",
            "reference": "HSBC-HK-5B-INST",
            "purpose": "Institutional Vault Transfer",
            "message_id": f'HSBCHK5B{datetime.datetime.now().strftime("%Y%m%d%H%M")}',
            "instruction_id": f'INST5B{datetime.datetime.now().strftime("%Y%m%d%H%M")}',
            "payment_reference": f'PAY-HSBC-HK-5B-{datetime.datetime.now().strftime("%Y%m%d")}',
        },
    ]

    generated_files = []

    for transaction_data in hk_transactions:
        generator = ComprehensiveDocumentPackGenerator(
            "HSBC_Hong_Kong", transaction_data
        )
        filename = generator.generate_comprehensive_pack()
        generated_files.append(filename)
        print(
            f"✅ Generated HSBC HK {transaction_data['amount']/1000000000:.0f}B USD comprehensive document pack: {filename}"
        )

    print(f"✅ Generated all 3 HSBC HK transactions totaling 20B USD")
    return generated_files


if __name__ == "__main__":
    generate_hk_3x_packs()
