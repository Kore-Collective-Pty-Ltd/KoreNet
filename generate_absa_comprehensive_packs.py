#!/usr/bin/env python3
"""
Generate ABSA Comprehensive Document Packs (2M, 1.7M, 30M, 133M ZAR)
"""

import json
import datetime
from generate_comprehensive_document_pack_template import (
    ComprehensiveDocumentPackGenerator,
)


def generate_absa_packs():
    """Generate ABSA 2M, 1.7M, 30M, 133M ZAR comprehensive document packs"""

    absa_transactions = [
        {
            "transaction_id": "ABSA-2M-ZAR-TRUST",
            "amount": 2000000.00,
            "currency": "ZAR",
            "bank_name": "ABSA Bank",
            "swift_reference": f'ABSA2M{datetime.datetime.now().strftime("%Y%m%d")}',
            "kore_id": f'10092501/absa-2m-trust-{datetime.datetime.now().strftime("%Y%m%d")}',
            "sender_account": "KORENET-RESERVE-VAULT",
            "receiver_account": "ABSA-TRUST-ACCOUNT",
            "receiver_bic": "ABSAZAJJXXX",
            "beneficiary_name": "ABSA Bank Trust Account",
            "beneficiary_address": "Johannesburg, South Africa",
            "remittance_info": "ABSA 2M ZAR Trust Account Transfer",
            "reference": "ABSA-2M-TRUST",
            "purpose": "Trust Account Transfer",
            "message_id": f'ABSA2M{datetime.datetime.now().strftime("%Y%m%d%H%M")}',
            "instruction_id": f'INST2M{datetime.datetime.now().strftime("%Y%m%d%H%M")}',
            "payment_reference": f'PAY-ABSA-2M-{datetime.datetime.now().strftime("%Y%m%d")}',
        },
        {
            "transaction_id": "ABSA-1.7M-ZAR-AUTO",
            "amount": 1700000.00,
            "currency": "ZAR",
            "bank_name": "ABSA Bank",
            "swift_reference": f'ABSA17M{datetime.datetime.now().strftime("%Y%m%d")}',
            "kore_id": f'10092501/absa-1-7m-auto-{datetime.datetime.now().strftime("%Y%m%d")}',
            "sender_account": "KORENET-RESERVE-VAULT",
            "receiver_account": "ABSA-AUTO-1.7M",
            "receiver_bic": "ABSAZAJJXXX",
            "beneficiary_name": "ABSA Automated Processing Recipient",
            "beneficiary_address": "Johannesburg, South Africa",
            "remittance_info": "ABSA 1.7M ZAR Automated Processing Transfer",
            "reference": "ABSA-1.7M-AUTO",
            "purpose": "Automated Processing Transfer",
            "message_id": f'ABSA17M{datetime.datetime.now().strftime("%Y%m%d%H%M")}',
            "instruction_id": f'INST17M{datetime.datetime.now().strftime("%Y%m%d%H%M")}',
            "payment_reference": f'PAY-ABSA-1.7M-{datetime.datetime.now().strftime("%Y%m%d")}',
        },
        {
            "transaction_id": "ABSA-30M-ZAR-TRUST",
            "amount": 30000000.00,
            "currency": "ZAR",
            "bank_name": "ABSA Bank",
            "swift_reference": f'ABSA30M{datetime.datetime.now().strftime("%Y%m%d")}',
            "kore_id": f'20250820/absa-trust-marjorie-{datetime.datetime.now().strftime("%Y%m%d")}',
            "sender_account": "KORENET-RESERVE-VAULT",
            "receiver_account": "4073903162",
            "receiver_bic": "ABSAZAJJXXX",
            "beneficiary_name": "MARJORIE BINGHAM ATTORNEYS",
            "beneficiary_address": "Cape Town, South Africa",
            "remittance_info": "ABSA 30M ZAR Trust Account Payment - Marjorie Bingham Attorneys",
            "reference": "ABSA-TRUST-30M",
            "purpose": "Attorney Trust Account Payment",
            "message_id": f'ABSA30M{datetime.datetime.now().strftime("%Y%m%d%H%M")}',
            "instruction_id": f'INST30M{datetime.datetime.now().strftime("%Y%m%d%H%M")}',
            "payment_reference": f'PAY-ABSA-30M-{datetime.datetime.now().strftime("%Y%m%d")}',
        },
        {
            "transaction_id": "ABSA-133M-ZAR-TRUST",
            "amount": 133000000.00,
            "currency": "ZAR",
            "bank_name": "ABSA Bank",
            "swift_reference": f'ABSA133M{datetime.datetime.now().strftime("%Y%m%d")}',
            "kore_id": f'10092501/absa-133m-trust-{datetime.datetime.now().strftime("%Y%m%d")}',
            "sender_account": "KORENET-RESERVE-VAULT",
            "receiver_account": "4073903162",
            "receiver_bic": "ABSAZAJJXXX",
            "beneficiary_name": "MARJORIE BINGHAM ATTORNEYS",
            "beneficiary_address": "Cape Town, South Africa",
            "remittance_info": "ABSA 133M ZAR Trust Account Settlement - Marjorie Bingham Attorneys",
            "reference": "ABSA-TRUST-133M",
            "purpose": "Attorney Trust Account Settlement",
            "message_id": f'ABSA133M{datetime.datetime.now().strftime("%Y%m%d%H%M")}',
            "instruction_id": f'INST133M{datetime.datetime.now().strftime("%Y%m%d%H%M")}',
            "payment_reference": f'PAY-ABSA-133M-{datetime.datetime.now().strftime("%Y%m%d")}',
        },
    ]

    generated_files = []

    for transaction_data in absa_transactions:
        generator = ComprehensiveDocumentPackGenerator("ABSA", transaction_data)
        filename = generator.generate_comprehensive_pack()
        generated_files.append(filename)
        print(
            f"✅ Generated ABSA {transaction_data['amount']/1000000:.1f}M ZAR comprehensive document pack: {filename}"
        )

    print(f"✅ Generated all 4 ABSA transactions (2M, 1.7M, 30M, 133M ZAR)")
    return generated_files


if __name__ == "__main__":
    generate_absa_packs()
