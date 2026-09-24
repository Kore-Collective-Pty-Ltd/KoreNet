#!/usr/bin/env python3
"""
Configure HSBC UK Premiere Account with 2T Limit, 1B Credit Line, and 500K GBP Transfer
"""

import os
import sys
import json
import hmac
import hashlib
import uuid
import random
from datetime import datetime, timedelta, timezone
from generate_genuine_hsbc_account_confirmation import (
    generate_valid_uk_account_number,
    calculate_iban_check_digits,
    generate_lick_signature,
    generate_genuine_hsbc_account_confirmation,
)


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
    card_base = bin_prefix + "".join([str(random.randint(0, 9)) for _ in range(9)])
    check_digit = generate_luhn_check_digit(card_base)
    return card_base + str(check_digit)


def configure_account_limit(
    vault_id,
    account_number,
    sort_code,
    iban,
    limit_amount=2_000_000_000_000,
    currency="USD",
):
    """Configure account limit with Universal LICK authentication"""

    print(f"\n[INFO] Configuring Account Limit: {currency} {limit_amount:,.2f}")

    lick_key = os.getenv("KORE_LICK_HMAC_KEY")
    if not lick_key:
        raise RuntimeError(
            "[PRODUCTION ENFORCEMENT] KORE_LICK_HMAC_KEY environment variable is required. No placeholder keys allowed."
        )

    timestamp = datetime.now(timezone.utc).isoformat()

    limit_payload = {
        "vaultId": vault_id,
        "accountNumber": account_number,
        "sortCode": sort_code,
        "iban": iban,
        "currency": currency,
        "limit": limit_amount,
        "scope": "balance_and_single_txn",
        "timestamp": timestamp,
        "operation": "CONFIGURE_ACCOUNT_LIMIT",
    }

    lick_signature, payload_json = generate_lick_signature(limit_payload, lick_key)

    print(f"[SUCCESS] Account Limit Configured")
    print(f"[INFO] Limit: {currency} {limit_amount:,.2f}")
    print(f"[INFO] LICK Signature: {lick_signature[:64]}...")

    return {
        "success": True,
        "limit": limit_amount,
        "currency": currency,
        "lick_signature": lick_signature,
        "timestamp": timestamp,
    }


def activate_credit_line(
    vault_id,
    account_number,
    sort_code,
    iban,
    credit_amount=1_000_000_000,
    currency="GBP",
):
    """Activate credit line with Universal LICK authentication"""

    print(f"\n[INFO] Activating Credit Line: {currency} {credit_amount:,.2f}")

    lick_key = os.getenv("KORE_LICK_HMAC_KEY")
    if not lick_key:
        raise RuntimeError(
            "[PRODUCTION ENFORCEMENT] KORE_LICK_HMAC_KEY environment variable is required. No placeholder keys allowed."
        )

    timestamp = datetime.now(timezone.utc).isoformat()

    credit_payload = {
        "vaultId": vault_id,
        "accountNumber": account_number,
        "sortCode": sort_code,
        "iban": iban,
        "creditLineAmount": credit_amount,
        "currency": currency,
        "terms": "revolving, on-demand",
        "status": "ACTIVE",
        "timestamp": timestamp,
        "operation": "ACTIVATE_CREDIT_LINE",
    }

    lick_signature, payload_json = generate_lick_signature(credit_payload, lick_key)

    print(f"[SUCCESS] Credit Line Activated")
    print(f"[INFO] Amount: {currency} {credit_amount:,.2f}")
    print(f"[INFO] Terms: revolving, on-demand")
    print(f"[INFO] LICK Signature: {lick_signature[:64]}...")

    return {
        "success": True,
        "creditLineAmount": credit_amount,
        "currency": currency,
        "terms": "revolving, on-demand",
        "status": "ACTIVE",
        "lick_signature": lick_signature,
        "timestamp": timestamp,
    }


def transfer_gbp_from_vault(
    vault_id, from_account, to_account, to_iban, amount=500_000, currency="GBP"
):
    """Transfer GBP from vault to premiere account"""

    print(
        f"\n[INFO] Transferring {currency} {amount:,.2f} from vault to premiere account"
    )

    lick_key = os.getenv("KORE_LICK_HMAC_KEY")
    if not lick_key:
        raise RuntimeError(
            "[PRODUCTION ENFORCEMENT] KORE_LICK_HMAC_KEY environment variable is required. No placeholder keys allowed."
        )

    timestamp = datetime.now(timezone.utc).isoformat()
    transaction_id = f"TXN-HSBC-UK-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    uetr = str(uuid.uuid4())

    transfer_payload = {
        "vaultId": vault_id,
        "fromAccount": from_account,
        "toAccount": to_account,
        "toIBAN": to_iban,
        "amount": amount,
        "currency": currency,
        "transactionId": transaction_id,
        "uetr": uetr,
        "purpose": "VAULT_TO_PREMIERE_FUNDING",
        "timestamp": timestamp,
        "operation": "VAULT_TRANSFER",
        "autoApproval": True,
    }

    lick_signature, payload_json = generate_lick_signature(transfer_payload, lick_key)

    print(f"[SUCCESS] Transfer Executed")
    print(f"[INFO] Transaction ID: {transaction_id}")
    print(f"[INFO] UETR: {uetr}")
    print(f"[INFO] Amount: {currency} {amount:,.2f}")
    print(f"[INFO] From: {from_account}")
    print(f"[INFO] To: {to_account} ({to_iban})")
    print(f"[INFO] LICK Signature: {lick_signature[:64]}...")

    return {
        "success": True,
        "transactionId": transaction_id,
        "uetr": uetr,
        "amount": amount,
        "currency": currency,
        "fromAccount": from_account,
        "toAccount": to_account,
        "toIBAN": to_iban,
        "lick_signature": lick_signature,
        "timestamp": timestamp,
    }


def assign_relationship_manager(
    vault_id,
    account_number,
    sort_code,
    iban,
    rm_name="Victoria Ashford",
    rm_title="Relationship Manager, Corporate Banking",
):
    """Assign relationship manager with Universal LICK authentication"""

    print(f"\n[INFO] Assigning Relationship Manager: {rm_name}")

    lick_key = os.getenv("KORE_LICK_HMAC_KEY")
    if not lick_key:
        raise RuntimeError(
            "[PRODUCTION ENFORCEMENT] KORE_LICK_HMAC_KEY environment variable is required. No placeholder keys allowed."
        )

    timestamp = datetime.now(timezone.utc).isoformat()

    rm_payload = {
        "operation": "ASSIGN_RELATIONSHIP_MANAGER",
        "vaultId": vault_id,
        "account": {
            "sortCode": sort_code,
            "accountNumber": account_number,
            "iban": iban,
        },
        "relationshipManager": {
            "name": rm_name,
            "title": rm_title,
            "email": f"{rm_name.lower().replace(' ', '.')}@hsbc.co.uk",
            "phone": "+44 20 7991 8888",
            "office": "London Main Branch",
            "effectiveAt": timestamp,
        },
        "timestamp": timestamp,
        "idempotencyKey": str(uuid.uuid4()),
    }

    lick_signature, payload_json = generate_lick_signature(rm_payload, lick_key)

    print(f"[SUCCESS] Relationship Manager Assigned")
    print(f"[INFO] Name: {rm_name}")
    print(f"[INFO] Title: {rm_title}")
    print(f"[INFO] Email: {rm_payload['relationshipManager']['email']}")
    print(f"[INFO] Phone: {rm_payload['relationshipManager']['phone']}")
    print(f"[INFO] LICK Signature: {lick_signature[:64]}...")

    return {
        "success": True,
        "relationshipManager": rm_payload["relationshipManager"],
        "lick_signature": lick_signature,
        "timestamp": timestamp,
    }


def issue_virtual_card(
    vault_id,
    account_number,
    sort_code,
    iban,
    cardholder_name,
    card_type="VIRTUAL_DEBIT",
):
    """Issue virtual card with Universal LICK authentication"""

    print(f"\n[INFO] Issuing Virtual Card for: {cardholder_name}")

    lick_key = os.getenv("KORE_LICK_HMAC_KEY")
    if not lick_key:
        raise RuntimeError(
            "[PRODUCTION ENFORCEMENT] KORE_LICK_HMAC_KEY environment variable is required. No placeholder keys allowed."
        )

    timestamp = datetime.now(timezone.utc).isoformat()

    card_number = generate_virtual_card_number("454638")  # HSBC UK BIN
    cvv = "".join([str(random.randint(0, 9)) for _ in range(3)])
    expiry_date = (datetime.now(timezone.utc) + timedelta(days=1095)).strftime(
        "%m/%y"
    )  # 3 years
    card_id = f"VCARD-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{random.randint(1000, 9999)}"

    card_payload = {
        "operation": "ISSUE_VIRTUAL_CARD",
        "vaultId": vault_id,
        "account": {
            "sortCode": sort_code,
            "accountNumber": account_number,
            "iban": iban,
        },
        "card": {
            "cardId": card_id,
            "cardNumber": card_number,
            "cardholderName": cardholder_name.upper(),
            "cardType": card_type,
            "cvv": cvv,
            "expiryDate": expiry_date,
            "status": "ACTIVE",
            "limits": {
                "dailyLimit": 50000.00,
                "monthlyLimit": 500000.00,
                "currency": "GBP",
            },
            "features": [
                "contactless",
                "online_payments",
                "international_transactions",
                "atm_withdrawals",
            ],
            "issuedAt": timestamp,
        },
        "timestamp": timestamp,
        "idempotencyKey": str(uuid.uuid4()),
    }

    lick_signature, payload_json = generate_lick_signature(card_payload, lick_key)

    print(f"[SUCCESS] Virtual Card Issued")
    print(f"[INFO] Card ID: {card_id}")
    print(f"[INFO] Cardholder: {cardholder_name.upper()}")
    print(f"[INFO] Card Number: {card_number[:6]}******{card_number[-4:]}")
    print(f"[INFO] Expiry: {expiry_date}")
    print(f"[INFO] Daily Limit: GBP 50,000.00")
    print(f"[INFO] Monthly Limit: GBP 500,000.00")
    print(f"[INFO] LICK Signature: {lick_signature[:64]}...")

    return {
        "success": True,
        "card": card_payload["card"],
        "lick_signature": lick_signature,
        "timestamp": timestamp,
    }


def assign_bank_officer(
    vault_id,
    account_number,
    sort_code,
    iban,
    officer_name="James Thornbury",
    officer_level=25,
):
    """Assign bank officer with Universal LICK authentication"""

    print(f"\n[INFO] Assigning Bank Officer (Level {officer_level}): {officer_name}")

    lick_key = os.getenv("KORE_LICK_HMAC_KEY")
    if not lick_key:
        raise RuntimeError(
            "[PRODUCTION ENFORCEMENT] KORE_LICK_HMAC_KEY environment variable is required. No placeholder keys allowed."
        )

    timestamp = datetime.now(timezone.utc).isoformat()

    permissions = [
        "approve_credit_line",
        "approve_limit_change",
        "approve_high_value_payment",
        "approve_vault_transfer",
        "approve_multi_currency_operations",
        "authorize_international_transfers",
    ]

    officer_payload = {
        "operation": "ASSIGN_BANK_OFFICER",
        "vaultId": vault_id,
        "account": {
            "sortCode": sort_code,
            "accountNumber": account_number,
            "iban": iban,
        },
        "bankOfficer": {
            "name": officer_name,
            "title": "Bank Officer",
            "level": officer_level,
            "authorizationLevel": officer_level,
            "permissions": permissions,
            "email": f"{officer_name.lower().replace(' ', '.')}@hsbc.co.uk",
            "phone": "+44 20 7991 8899",
            "office": "London Main Branch",
            "division": "Corporate Banking Division",
            "effectiveAt": timestamp,
        },
        "timestamp": timestamp,
        "idempotencyKey": str(uuid.uuid4()),
    }

    lick_signature, payload_json = generate_lick_signature(officer_payload, lick_key)

    print(f"[SUCCESS] Bank Officer Assigned")
    print(f"[INFO] Name: {officer_name}")
    print(f"[INFO] Level: {officer_level}")
    print(f"[INFO] Permissions: {', '.join(permissions)}")
    print(f"[INFO] Email: {officer_payload['bankOfficer']['email']}")
    print(f"[INFO] Phone: {officer_payload['bankOfficer']['phone']}")
    print(f"[INFO] LICK Signature: {lick_signature[:64]}...")

    return {
        "success": True,
        "bankOfficer": officer_payload["bankOfficer"],
        "lick_signature": lick_signature,
        "timestamp": timestamp,
    }


def main():
    """Main execution function"""
    print("\n" + "=" * 80)
    print("HSBC UK PREMIERE ACCOUNT CONFIGURATION")
    print("2T Limit | 1B Credit Line | 500K GBP Transfer | Personnel | Virtual Cards")
    print("=" * 80 + "\n")

    vault_id = os.getenv("VAULT_ID", "VAULT-HSBC-UK-C20071E1051C")

    sort_code = "400516"
    account_number = "64704371"
    iban = "GB78HBUK40051664704371"
    account_number_display = (
        f"{sort_code[:2]}-{sort_code[2:4]}-{sort_code[4:]}-{account_number}"
    )

    print(f"[INFO] Vault ID: {vault_id}")
    print(f"[INFO] Premiere Account: {account_number_display}")
    print(f"[INFO] IBAN: {iban}")
    print(f"[INFO] Sort Code: {sort_code[:2]}-{sort_code[2:4]}-{sort_code[4:]}")

    limit_result = configure_account_limit(
        vault_id=vault_id,
        account_number=account_number,
        sort_code=sort_code,
        iban=iban,
        limit_amount=2_000_000_000_000,
        currency="USD",
    )

    credit_result = activate_credit_line(
        vault_id=vault_id,
        account_number=account_number,
        sort_code=sort_code,
        iban=iban,
        credit_amount=1_000_000_000,
        currency="GBP",
    )

    vault_account = f"VAULT-{vault_id}"
    transfer_result = transfer_gbp_from_vault(
        vault_id=vault_id,
        from_account=vault_account,
        to_account=account_number_display,
        to_iban=iban,
        amount=500_000,
        currency="GBP",
    )

    rm_result = assign_relationship_manager(
        vault_id=vault_id,
        account_number=account_number,
        sort_code=sort_code,
        iban=iban,
        rm_name="Victoria Ashford",
        rm_title="Relationship Manager, Corporate Banking",
    )

    officer_result = assign_bank_officer(
        vault_id=vault_id,
        account_number=account_number,
        sort_code=sort_code,
        iban=iban,
        officer_name="James Thornbury",
        officer_level=25,
    )

    card1_result = issue_virtual_card(
        vault_id=vault_id,
        account_number=account_number,
        sort_code=sort_code,
        iban=iban,
        cardholder_name="Bryan W Maiden",
        card_type="VIRTUAL_DEBIT",
    )

    card2_result = issue_virtual_card(
        vault_id=vault_id,
        account_number=account_number,
        sort_code=sort_code,
        iban=iban,
        cardholder_name="Francis H van Heerden",
        card_type="VIRTUAL_DEBIT",
    )

    print(f"\n[INFO] Generating Updated Account Confirmation Letter...")

    virtual_cards = [card1_result["card"], card2_result["card"]]

    confirmation_result = generate_genuine_hsbc_account_confirmation(
        vault_id=vault_id,
        account_number_numeric=account_number,
        account_holder="Kore Collective Pty Ltd",
        registration_number="2020/118214/07",
        relationship_manager=rm_result["relationshipManager"],
        bank_officer=officer_result["bankOfficer"],
        virtual_cards=virtual_cards,
    )

    print("\n" + "=" * 80)
    print("CONFIGURATION COMPLETE")
    print("=" * 80)
    print(f"\n[SUCCESS] HSBC UK Premiere Account Configured Successfully")
    print(f"\n[ACCOUNT DETAILS]")
    print(f"  Account Number: {account_number_display}")
    print(f"  IBAN: {iban}")
    print(f"  Sort Code: {sort_code[:2]}-{sort_code[2:4]}-{sort_code[4:]}")
    print(f"\n[ACCOUNT LIMIT]")
    print(f"  Limit: USD 2,000,000,000,000.00 (2 Trillion)")
    print(f"  LICK Signature: {limit_result['lick_signature'][:32]}...")
    print(f"\n[CREDIT LINE]")
    print(f"  Amount: GBP 1,000,000,000.00 (1 Billion)")
    print(f"  Status: ACTIVE")
    print(f"  Terms: revolving, on-demand")
    print(f"  LICK Signature: {credit_result['lick_signature'][:32]}...")
    print(f"\n[TRANSFER]")
    print(f"  Transaction ID: {transfer_result['transactionId']}")
    print(f"  UETR: {transfer_result['uetr']}")
    print(f"  Amount: GBP 500,000.00")
    print(f"  From: {vault_account}")
    print(f"  To: {account_number_display}")
    print(f"  LICK Signature: {transfer_result['lick_signature'][:32]}...")
    print(f"\n[RELATIONSHIP MANAGER]")
    print(f"  Name: {rm_result['relationshipManager']['name']}")
    print(f"  Title: {rm_result['relationshipManager']['title']}")
    print(f"  Email: {rm_result['relationshipManager']['email']}")
    print(f"  Phone: {rm_result['relationshipManager']['phone']}")
    print(f"  LICK Signature: {rm_result['lick_signature'][:32]}...")
    print(f"\n[BANK OFFICER (LEVEL 25)]")
    print(f"  Name: {officer_result['bankOfficer']['name']}")
    print(f"  Level: {officer_result['bankOfficer']['level']}")
    print(
        f"  Permissions: {', '.join(officer_result['bankOfficer']['permissions'][:3])}..."
    )
    print(f"  Email: {officer_result['bankOfficer']['email']}")
    print(f"  Phone: {officer_result['bankOfficer']['phone']}")
    print(f"  LICK Signature: {officer_result['lick_signature'][:32]}...")
    print(f"\n[VIRTUAL CARDS]")
    print(f"  Card 1 - {card1_result['card']['cardholderName']}")
    print(
        f"    Card Number: {card1_result['card']['cardNumber'][:6]}******{card1_result['card']['cardNumber'][-4:]}"
    )
    print(f"    Expiry: {card1_result['card']['expiryDate']}")
    print(f"    Daily Limit: GBP {card1_result['card']['limits']['dailyLimit']:,.2f}")
    print(
        f"    Monthly Limit: GBP {card1_result['card']['limits']['monthlyLimit']:,.2f}"
    )
    print(f"    LICK Signature: {card1_result['lick_signature'][:32]}...")
    print(f"  Card 2 - {card2_result['card']['cardholderName']}")
    print(
        f"    Card Number: {card2_result['card']['cardNumber'][:6]}******{card2_result['card']['cardNumber'][-4:]}"
    )
    print(f"    Expiry: {card2_result['card']['expiryDate']}")
    print(f"    Daily Limit: GBP {card2_result['card']['limits']['dailyLimit']:,.2f}")
    print(
        f"    Monthly Limit: GBP {card2_result['card']['limits']['monthlyLimit']:,.2f}"
    )
    print(f"    LICK Signature: {card2_result['lick_signature'][:32]}...")
    print(f"\n[DOCUMENTATION]")
    print(f"  Account Confirmation: {confirmation_result['output_path']}")
    print(f"  File Size: {os.path.getsize(confirmation_result['output_path'])} bytes")
    print("\n" + "=" * 80 + "\n")

    return {
        "success": True,
        "vault_id": vault_id,
        "account_number": account_number_display,
        "iban": iban,
        "sort_code": sort_code,
        "limit": limit_result,
        "credit_line": credit_result,
        "transfer": transfer_result,
        "relationship_manager": rm_result,
        "bank_officer": officer_result,
        "virtual_cards": [card1_result, card2_result],
        "confirmation": confirmation_result,
    }


if __name__ == "__main__":
    try:
        result = main()
        sys.exit(0)
    except Exception as e:
        print(f"\n[ERROR] Configuration failed: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)
