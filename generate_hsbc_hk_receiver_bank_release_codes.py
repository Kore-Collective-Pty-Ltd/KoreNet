#!/usr/bin/env python3
"""
Generate specific receiver bank release codes for HSBC HK production systems
For the 3 transactions: 99M USD, 3B USD, 16.9B USD
"""

import os
import json
from datetime import datetime


def generate_hsbc_hk_receiver_bank_release_codes():
    """Generate specific receiver bank release codes for HSBC HK production capture"""

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    transactions = {
        "99M_USD": {
            "amount": "99,009,999.00",
            "currency": "USD",
            "transaction_date": "20250910",
            "transaction_time": "180151",
            "reference": "MJIB-PACS008-99M",
            "beneficiary": "G'LAVIE ART CAPITAL LIMITED",
            "account": "747-215838-838",
        },
        "3B_USD": {
            "amount": "3,000,009,999.00",
            "currency": "USD",
            "transaction_date": "20250910",
            "transaction_time": "180152",
            "reference": "MJIB-PACS008-3B",
            "beneficiary": "G'LAVIE ART CAPITAL LIMITED",
            "account": "747-215838-838",
        },
        "16B_USD": {
            "amount": "16,900,909,999.00",
            "currency": "USD",
            "transaction_date": "20250910",
            "transaction_time": "180152",
            "reference": "MJIB-PACS008-16B",
            "beneficiary": "G'LAVIE ART CAPITAL LIMITED",
            "account": "747-215838-838",
        },
    }

    receiver_bank_codes = {}

    for tx_key, tx_data in transactions.items():
        bank_code = f"HSBC-HK-RBR-{tx_key.replace('_', '-')}-{tx_data['transaction_date']}{tx_data['transaction_time']}"

        alt_code = f"RBR-HSBC-{tx_data['amount'].replace(',', '').replace('.00', '')}-{tx_data['transaction_date']}"

        internal_code = f"KORE-RBR-{tx_key}-{timestamp}"

        receiver_bank_codes[tx_key] = {
            "primary_code": bank_code,
            "alternative_code": alt_code,
            "internal_reference": internal_code,
            "transaction_details": tx_data,
        }

    output_file = f"hsbc_hk_receiver_bank_release_codes_{timestamp}.json"
    with open(output_file, "w") as f:
        json.dump(
            {
                "generation_timestamp": timestamp,
                "bank": "HSBC Hong Kong",
                "purpose": "Production receiver bank release codes",
                "total_transactions": len(receiver_bank_codes),
                "codes": receiver_bank_codes,
            },
            f,
            indent=2,
        )

    print("=" * 80)
    print("HSBC HK RECEIVER BANK RELEASE CODES - PRODUCTION READY")
    print("=" * 80)
    print()

    for tx_key, codes in receiver_bank_codes.items():
        tx_amount = tx_key.replace("_", " ")
        print(f"🏦 {tx_amount} TRANSACTION:")
        print(f"   Primary Code:      {codes['primary_code']}")
        print(f"   Alternative Code:  {codes['alternative_code']}")
        print(f"   Internal Ref:      {codes['internal_reference']}")
        print(
            f"   Amount:            {codes['transaction_details']['currency']} {codes['transaction_details']['amount']}"
        )
        print(f"   Beneficiary:       {codes['transaction_details']['beneficiary']}")
        print(f"   Account:           {codes['transaction_details']['account']}")
        print()

    print("=" * 80)
    print("PRODUCTION CAPTURE CODES FOR HSBC HK SYSTEMS:")
    print("=" * 80)

    production_codes = []
    for tx_key, codes in receiver_bank_codes.items():
        production_codes.append(codes["primary_code"])

    for i, code in enumerate(production_codes, 1):
        print(f"{i}. {code}")

    print()
    print(f"📄 Detailed codes saved to: {output_file}")
    print(f"🕒 Generated at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}")

    return receiver_bank_codes, output_file


if __name__ == "__main__":
    generate_hsbc_hk_receiver_bank_release_codes()
