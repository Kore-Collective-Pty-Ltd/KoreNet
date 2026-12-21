#!/usr/bin/env python3
"""
Generate FNB 20B ZAR Comprehensive Document Pack
"""

import json
import datetime
from generate_comprehensive_document_pack_template import (
    ComprehensiveDocumentPackGenerator,
)


def generate_fnb_20b_pack():
    """Generate FNB 20B ZAR comprehensive document pack"""

    try:
        with open("priority_fnb_20b_final_results.json", "r") as f:
            results = json.load(f)
    except FileNotFoundError:
        results = {}

    transaction_data = {
        "transaction_id": "FNB-20B-ZAR-PRIORITY",
        "amount": 20000000000.00,
        "currency": "ZAR",
        "bank_name": "First National Bank",
        "swift_reference": f'FNB20B{datetime.datetime.now().strftime("%Y%m%d")}',
        "kore_id": results.get("priority_vault", {}).get(
            "koreId", "10092501/fnb-za-20b-priority-vault"
        ),
        "sender_account": "KORENET-PRIORITY-VAULT",
        "receiver_account": "FNB-PRIORITY-ACCOUNT",
        "receiver_bic": "FIRNZAJJXXX",
        "beneficiary_name": "First National Bank Priority Account",
        "beneficiary_address": "Johannesburg, South Africa",
        "remittance_info": "FNB 20B ZAR Priority Vault Release",
        "reference": "FNB-20B-PRIORITY-RELEASE",
        "purpose": "Priority Vault Fund Release",
        "message_id": f'FNB20B{datetime.datetime.now().strftime("%Y%m%d%H%M")}',
        "instruction_id": f'INST{datetime.datetime.now().strftime("%Y%m%d%H%M")}',
        "payment_reference": f'PAY-FNB-20B-{datetime.datetime.now().strftime("%Y%m%d")}',
    }

    generator = ComprehensiveDocumentPackGenerator("FNB", transaction_data)
    filename = generator.generate_comprehensive_pack()

    print(f"✅ Generated FNB 20B ZAR comprehensive document pack: {filename}")
    return filename


if __name__ == "__main__":
    generate_fnb_20b_pack()
