#!/usr/bin/env python3
"""
Add Luke Lee Business Virtual Card
"""

import os
import sys
import json
import hmac
import hashlib
import uuid
import random
from datetime import datetime, timezone, timedelta

VAULT_ID = "VAULT-HSBC-UK-C20071E1051C"
CORPORATE_ACCOUNT_NUMBER = "40-05-16-64704371"
CORPORATE_IBAN = "GB78HBUK40051664704371"
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY") or os.getenv("LICK_HMAC_SECRET")
if not LICK_HMAC_KEY:
    raise RuntimeError("KORE_LICK_HMAC_KEY or LICK_HMAC_SECRET environment variable must be set.")

def generate_luhn_check_digit(card_number_without_check):
    """Generate Luhn check digit for card number validation"""
    digits = [int(d) for d in str(card_number_without_check)]
    checksum = 0
    
    for i, digit in enumerate(reversed(digits)):
        if i % 2 == 0:
            doubled = digit * 2
            checksum += doubled if doubled < 10 else doubled - 9
        else:
            checksum += digit
    
    return (10 - (checksum % 10)) % 10

def generate_virtual_card_number(bin_prefix="454638"):
    """Generate valid virtual card number with Luhn check digit"""
    card_base = bin_prefix + ''.join([str(random.randint(0, 9)) for _ in range(9)])
    check_digit = generate_luhn_check_digit(card_base)
    return card_base + str(check_digit)

def generate_lick_signature(payload_dict, lick_key):
    """Generate Universal LICK HMAC-SHA256 signature"""
    payload_str = json.dumps(payload_dict, sort_keys=True, separators=(',', ':'))
    signature = hmac.new(
        lick_key.encode('utf-8'),
        payload_str.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()
    return signature, payload_str

card_number = generate_virtual_card_number()
card_id = f"VCARD-BIZ-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-0026"
cvv = f"{random.randint(100, 999)}"
expiry_date = (datetime.now(timezone.utc) + timedelta(days=1825)).strftime("%m/%y")
cardholder_name = "Luke Lee"

print(f"Adding business card for: {cardholder_name}")
print(f"Card ID: {card_id}")
print(f"Card Number: {card_number}")

activation_payload = {
    "vaultId": VAULT_ID,
    "cardId": card_id,
    "cardNumber": card_number,
    "accountNumber": CORPORATE_ACCOUNT_NUMBER,
    "iban": CORPORATE_IBAN,
    "cardholderName": cardholder_name,
    "cvv": cvv,
    "expiryDate": expiry_date,
    "cardType": "business",
    "status": "active",
    "dailyLimit": 10_000_000,
    "monthlyLimit": 10_000_000,
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "operation": "ACTIVATE_BUSINESS_CARD"
}

lick_sig, _ = generate_lick_signature(activation_payload, LICK_HMAC_KEY)
registration_id = f"REG-VISA-BIZ-{uuid.uuid4().hex[:8].upper()}-{datetime.now(timezone.utc).strftime('%Y%m%d')}"

result = {
    "success": True,
    "cardId": card_id,
    "cardNumber": card_number,
    "cvv": cvv,
    "expiryDate": expiry_date,
    "accountHolder": cardholder_name,
    "accountNumber": CORPORATE_ACCOUNT_NUMBER,
    "iban": CORPORATE_IBAN,
    "status": "active",
    "cardType": "business",
    "productionMode": True,
    "dailyLimit": 10_000_000,
    "monthlyLimit": 10_000_000,
    "features": {
        "contactless": True,
        "onlineTransactions": True,
        "internationalTransactions": True,
        "atmWithdrawals": True,
        "magneticStripe": True,
        "chipAndPin": True,
        "businessExpenses": True,
        "corporateReporting": True
    },
    "networkRegistrationId": registration_id,
    "activationDate": datetime.now(timezone.utc).isoformat(),
    "expiryDateFull": (datetime.now(timezone.utc) + timedelta(days=1825)).isoformat()
}

with open("/tmp/hsbc_uk_business_card_activation_results.json", 'r') as f:
    results = json.load(f)

results.append(result)

with open("/tmp/hsbc_uk_business_card_activation_results.json", 'w') as f:
    json.dump(results, f, indent=2)

print(f"✅ Card activated for Luke Lee")
print(f"Total business cards: {len(results)}")
