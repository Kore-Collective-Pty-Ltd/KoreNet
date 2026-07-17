#!/usr/bin/env python3
"""
KoreID Generation Utility for SWIFT MT103 Compliance
Implements the same logic as KoreNet Common.Fabric.Services.KoreIdService
"""

import datetime
from datetime import timezone
import random


def get_currency_hex(currency):
    """Get currency hex mapping following KoreIdService pattern"""
    currency_mappings = {
        "EUR": "978",
        "USD": "840",
        "GBP": "826",
        "ZAR": "710",
        "AED": "784",
    }

    if currency in currency_mappings:
        return currency_mappings[currency]

    bytes_data = currency.ljust(3)[:3].encode("ascii")
    return f"{bytes_data[0]:02x}{bytes_data[1]:02x}{bytes_data[2]:02x}"[:3]


def calculate_xor_checksum(currency_hex):
    """Calculate XOR checksum for currency hex"""
    return (
        int(currency_hex[0], 16) ^ int(currency_hex[1], 16) ^ int(currency_hex[2], 16)
    )


def generate_koreid_for_currency(currency, id_type="02"):
    """
    Generate KoreID in 34-character display format
    Format: DDMMYY{type}/{parent_info}-{currency_hex}{checksum}-{network_segments}-{sequence_info}
    """
    utc_now = datetime.datetime.now(timezone.utc)
    date_prefix = utc_now.strftime("%d%m%y")
    s1 = f"{date_prefix}{id_type}"

    s2 = "01140001"

    currency_hex = get_currency_hex(currency)
    checksum = calculate_xor_checksum(currency_hex)
    s3 = f"{currency_hex}{checksum:x}"

    current_network = "0a1b03e8"
    s4 = current_network[:4]
    s5 = current_network[4:]

    treasury = "0"
    parent_sequence = 1
    current_sequence = random.randint(1, 0xFFFF)
    nonce = random.randint(0, 0xFFF)
    s6 = f"{parent_sequence:04x}{treasury}{current_sequence:04x}{nonce:03x}"

    return f"{s1}/{s2}-{s3}-{s4}-{s5}-{s6}"


def generate_transaction_koreid(currency):
    """Generate transaction-specific KoreID (type 02)"""
    return generate_koreid_for_currency(currency, "02")


if __name__ == "__main__":
    currencies = ["USD", "EUR", "GBP", "ZAR"]
    for currency in currencies:
        koreid = generate_transaction_koreid(currency)
        print(f"{currency}: {koreid}")
