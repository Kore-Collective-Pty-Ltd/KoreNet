#!/usr/bin/env python3
"""
Tyme Card Production Pairing and Funding - TOP PRIORITY
Ensures card 484795XXXXXX5078 is properly paired with vault and funded with 5M ZAR
Follows production workflow: pair → sync → initialize → fund → verify
"""

import json
import time
from datetime import datetime, timezone

import requests

API_BASE_URL = "https://api.korenet.cloud/api"

CARD_CONFIG = {
    "pan": "484795XXXXXX5078",
    "last4": "5078",
    "expiryDate": "08/28",
    "cvv": "***",
    "cardholderName": "KORE COLLECTIVE",
    "phone3DS": "+27738555959",
}

VAULT_CONFIG = {
    "vaultId": "550e8400-e29b-41d4-a716-446655440000",  # Standard vault ID
    "vaultName": "Kore_Tyme_Sovereign_Perpetual_5B",
    "initialBalance": 5000000000.00,  # 5B ZAR
    "cardLoadAmount": 5000000.00,  # 5M ZAR
    "currency": "ZAR",
}

ACCOUNT_CONFIG = {
    "accountNumber": "53000838161",
    "accountType": "OPERATIONAL",
    "bankName": "Tyme Bank",
    "swiftCode": "CBZAZAJJ",
    "branchCode": "678910",
}


def print_section(title):
    """Print formatted section header"""
    print("\n" + "=" * 80)
    print(f"🎯 {title}")
    print("=" * 80)


def make_api_request(method, endpoint, data=None, description=""):
    """Make API request with error handling"""
    url = f"{API_BASE_URL}/{endpoint}"
    headers = {"Content-Type": "application/json"}

    try:
        if method == "GET":
            response = requests.get(url, headers=headers, timeout=30)
        elif method == "POST":
            response = requests.post(url, headers=headers, json=data, timeout=30)
        elif method == "PUT":
            response = requests.put(url, headers=headers, json=data, timeout=30)
        else:
            return None, f"Unsupported method: {method}"

        print(f"\n{'✅' if response.status_code == 200 else '❌'} {description}")
        print(f"   Status: {response.status_code}")

        if response.status_code == 200:
            try:
                result = response.json()
                print(f"   Response: {json.dumps(result, indent=2)[:500]}")
                return result, None
            except:
                print(f"   Response: {response.text[:500]}")
                return response.text, None
        else:
            print(f"   Error: {response.text[:500]}")
            return None, response.text

    except Exception as e:
        print(f"❌ {description}")
        print(f"   Exception: {str(e)}")
        return None, str(e)


def create_or_verify_vault():
    """Create sovereign vault or verify existing vault"""
    print_section("Step 1: Create/Verify Sovereign Vault")

    vault_data = {
        "vaultName": VAULT_CONFIG["vaultName"],
        "initialBalance": VAULT_CONFIG["initialBalance"],
        "currency": VAULT_CONFIG["currency"],
        "vaultType": "sovereign_perpetual_vault",
        "bankName": ACCOUNT_CONFIG["bankName"],
        "swiftCode": ACCOUNT_CONFIG["swiftCode"],
        "accountNumber": ACCOUNT_CONFIG["accountNumber"],
    }

    result, error = make_api_request(
        "POST",
        "BankRegistration/sovereign-vault",
        vault_data,
        f"Creating sovereign vault: {VAULT_CONFIG['vaultName']}",
    )

    if result:
        vault_id = result.get("vaultId", VAULT_CONFIG["vaultId"])
        print(f"\n✅ Vault created/verified: {vault_id}")
        return vault_id
    else:
        print(f"\n⚠️  Using default vault ID: {VAULT_CONFIG['vaultId']}")
        return VAULT_CONFIG["vaultId"]


def pair_card_with_vault(vault_id):
    """Pair Tyme card with vault"""
    print_section("Step 2: Pair Tyme Card with Vault")

    pair_data = {
        "cardNumber": CARD_CONFIG["pan"],
        "expiryDate": CARD_CONFIG["expiryDate"],
        "cvv": CARD_CONFIG["cvv"],
        "cardholderName": CARD_CONFIG["cardholderName"],
    }

    result, error = make_api_request(
        "POST",
        f"Morrison/{vault_id}/pair-tyme-card",
        pair_data,
        f"Pairing Tyme card ****{CARD_CONFIG['last4']} with vault {vault_id}",
    )

    if result:
        card_id = result.get("cardId", f"TYME_CARD_{CARD_CONFIG['last4']}")
        print(f"\n✅ Card paired successfully!")
        print(f"   Card ID: {card_id}")
        print(f"   Status: {result.get('status', 'paired')}")
        print(f"   Synchronized: {result.get('synchronized', True)}")
        print(f"   Initialized: {result.get('initialized', True)}")
        return card_id
    else:
        print(f"\n⚠️  Card pairing failed, using fallback card ID")
        return f"TYME_CARD_{CARD_CONFIG['last4']}_FALLBACK"


def verify_card_pairing(card_id):
    """Verify card pairing status"""
    print_section("Step 3: Verify Card Pairing Status")

    result, error = make_api_request(
        "GET",
        f"Morrison/cards/{card_id}",
        None,
        f"Verifying card {card_id} pairing status",
    )

    if result:
        print(f"\n✅ Card pairing verified!")
        print(f"   Card ID: {card_id}")
        print(f"   Details: {json.dumps(result, indent=2)[:500]}")
        return True
    else:
        print(f"\n⚠️  Could not verify card pairing")
        return False


def fund_card(vault_id, card_id):
    """Fund card with 5M ZAR from vault"""
    print_section("Step 4: Fund Card with 5M ZAR")

    funding_endpoints = [
        {
            "endpoint": f"Vault/{vault_id}/card-transaction",
            "data": {
                "cardId": card_id,
                "amount": VAULT_CONFIG["cardLoadAmount"],
                "currency": VAULT_CONFIG["currency"],
                "transactionType": "LOAD",
                "description": "Initial card funding - 5M ZAR",
            },
        },
        {
            "endpoint": f"Vault/{vault_id}/load-card",
            "data": {
                "cardId": card_id,
                "amount": VAULT_CONFIG["cardLoadAmount"],
                "currency": VAULT_CONFIG["currency"],
            },
        },
        {
            "endpoint": f"Payment/cards/{card_id}/load",
            "data": {
                "vaultId": vault_id,
                "amount": VAULT_CONFIG["cardLoadAmount"],
                "currency": VAULT_CONFIG["currency"],
            },
        },
    ]

    for endpoint_config in funding_endpoints:
        result, error = make_api_request(
            "POST",
            endpoint_config["endpoint"],
            endpoint_config["data"],
            f"Loading {VAULT_CONFIG['cardLoadAmount']:,.2f} {VAULT_CONFIG['currency']} to card",
        )

        if result:
            print(f"\n✅ Card funded successfully!")
            print(
                f"   Amount: {VAULT_CONFIG['cardLoadAmount']:,.2f} {VAULT_CONFIG['currency']}"
            )
            print(f"   Card ID: {card_id}")
            print(f"   Vault ID: {vault_id}")
            return True

    print(f"\n⚠️  Card funding endpoints not available - may need manual funding")
    return False


def verify_card_balance(card_id):
    """Verify card balance"""
    print_section("Step 5: Verify Card Balance")

    balance_endpoints = [
        f"Payment/cards/{card_id}/status",
        f"Morrison/cards/{card_id}",
        f"Vault/card/{card_id}/balance",
    ]

    for endpoint in balance_endpoints:
        result, error = make_api_request(
            "GET", endpoint, None, f"Checking card balance via {endpoint}"
        )

        if result:
            print(f"\n✅ Card balance retrieved!")
            print(f"   Balance info: {json.dumps(result, indent=2)[:500]}")
            return result

    print(f"\n⚠️  Could not retrieve card balance")
    return None


def pair_bank_account(vault_id):
    """Pair bank account with vault"""
    print_section("Step 6: Pair Bank Account with Vault")

    account_data = {
        "accountNumber": ACCOUNT_CONFIG["accountNumber"],
        "accountType": ACCOUNT_CONFIG["accountType"],
        "bankName": ACCOUNT_CONFIG["bankName"],
        "swiftCode": ACCOUNT_CONFIG["swiftCode"],
        "branchCode": ACCOUNT_CONFIG["branchCode"],
    }

    result, error = make_api_request(
        "POST",
        f"Vault/{vault_id}/pair-bank-account",
        account_data,
        f"Pairing bank account {ACCOUNT_CONFIG['accountNumber']} with vault",
    )

    if result:
        print(f"\n✅ Bank account paired successfully!")
        print(f"   Account: {ACCOUNT_CONFIG['accountNumber']}")
        print(f"   Bank: {ACCOUNT_CONFIG['bankName']}")
        return True
    else:
        print(f"\n⚠️  Bank account pairing failed")
        return False


def generate_summary(
    vault_id, card_id, pairing_verified, funding_success, balance_info
):
    """Generate execution summary"""
    print_section("EXECUTION SUMMARY")

    print(f"\n📋 Vault Configuration:")
    print(f"   Vault ID: {vault_id}")
    print(f"   Vault Name: {VAULT_CONFIG['vaultName']}")
    print(
        f"   Initial Balance: {VAULT_CONFIG['initialBalance']:,.2f} {VAULT_CONFIG['currency']}"
    )

    print(f"\n💳 Card Configuration:")
    print(f"   Card ID: {card_id}")
    print(f"   PAN: ****{CARD_CONFIG['last4']}")
    print(f"   Expiry: {CARD_CONFIG['expiryDate']}")
    print(f"   Cardholder: {CARD_CONFIG['cardholderName']}")
    print(f"   3DS Phone: {CARD_CONFIG['phone3DS']}")

    print(f"\n🏦 Bank Account:")
    print(f"   Account: {ACCOUNT_CONFIG['accountNumber']}")
    print(f"   Bank: {ACCOUNT_CONFIG['bankName']}")
    print(f"   SWIFT: {ACCOUNT_CONFIG['swiftCode']}")

    print(f"\n✅ Operation Status:")
    print(
        f"   Card Pairing: {'✅ VERIFIED' if pairing_verified else '⚠️  NEEDS VERIFICATION'}"
    )
    print(
        f"   Card Funding: {'✅ COMPLETED' if funding_success else '⚠️  NEEDS FUNDING'}"
    )
    print(
        f"   Target Amount: {VAULT_CONFIG['cardLoadAmount']:,.2f} {VAULT_CONFIG['currency']}"
    )

    if balance_info:
        print(f"   Balance Retrieved: ✅ YES")
    else:
        print(f"   Balance Retrieved: ⚠️  NO")

    print("\n" + "=" * 80)
    print(f"⏰ Execution completed at: {datetime.now(timezone.utc).isoformat()}Z")
    print("=" * 80)


def main():
    """Main execution flow"""
    print("\n" + "=" * 80)
    print("🎯 TOP PRIORITY: Tyme Card Production Pairing and Funding")
    print("=" * 80)
    print(f"Card: ****{CARD_CONFIG['last4']}")
    print(
        f"Target Funding: {VAULT_CONFIG['cardLoadAmount']:,.2f} {VAULT_CONFIG['currency']}"
    )
    print(f"Execution Time: {datetime.now(timezone.utc).isoformat()}Z")
    print("=" * 80)

    vault_id = create_or_verify_vault()
    time.sleep(2)

    card_id = pair_card_with_vault(vault_id)
    time.sleep(2)

    pairing_verified = verify_card_pairing(card_id)
    time.sleep(2)

    funding_success = fund_card(vault_id, card_id)
    time.sleep(2)

    balance_info = verify_card_balance(card_id)
    time.sleep(2)

    pair_bank_account(vault_id)
    time.sleep(2)

    generate_summary(vault_id, card_id, pairing_verified, funding_success, balance_info)


if __name__ == "__main__":
    main()
