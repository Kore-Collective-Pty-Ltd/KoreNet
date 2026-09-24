#!/usr/bin/env python3
"""
Emirates Payment Configuration using Dubai Islamic Bank Account
Account details from user attachment for Urban Smart Ventures Real Estate LLC
"""

EMIRATES_BANK_CONFIG = {
    "bank_name": "Dubai Islamic Bank P.J.S.C.",
    "account_name": "Urban Smart Ventures Real Estate LLC",
    "account_number_eur": "097521185109701",
    "iban_eur": "AE07 0240 0975 2118 5109 701",
    "swift_code": "DUIBAEAD",
    "gpi_code": "DUIBAEADXXX",
    "account_signatory": "HRH Prince Saud Bin Abdulaziz AlSaud",
    "street_address": "Head Office Building 2, Al Maktoum Road, P.O. Box 1",
    "city": "Dubai",
    "state": "Dubai",
    "country": "UAE",
    "country_code": "AE",
}


def get_emirates_payment_context():
    """Get payment context for Emirates payments using Dubai Islamic Bank"""
    return {
        "sender_bic": EMIRATES_BANK_CONFIG["swift_code"],
        "ordering_customer": EMIRATES_BANK_CONFIG["account_name"],
        "ordering_account": EMIRATES_BANK_CONFIG["account_number_eur"],
        "ordering_iban": EMIRATES_BANK_CONFIG["iban_eur"],
        "sender_bank": EMIRATES_BANK_CONFIG["bank_name"],
        "sender_country": EMIRATES_BANK_CONFIG["country_code"],
        "account_signatory": EMIRATES_BANK_CONFIG["account_signatory"],
    }
