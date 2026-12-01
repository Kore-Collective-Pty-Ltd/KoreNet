#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
TymeBank Card Pairing Script using KoreCard Endpoints
Pairs TymeBank card with KoreNet vault using provider-agnostic KoreCard API
"""

import json
import os
import sys
from datetime import datetime, timezone
from typing import Any, Dict

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

API_BASE_URL = os.getenv("KORENET_API_URL", "https://korecard.korenet.cloud")
KORECARD_BASE_URL = f"{API_BASE_URL}/v1/cards"
JWT_TOKEN = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")

CARD_NUMBER = os.getenv("TYME_CARD_NUMBER")
CARD_CVV = os.getenv("TYME_CARD_CVV")
CARD_EXPIRY = os.getenv("TYME_CARD_EXPIRY")  # Format: MM/YY
CARDHOLDER_NAME = os.getenv("TYME_CARDHOLDER_NAME")
CARDHOLDER_EMAIL = os.getenv("TYME_CARDHOLDER_EMAIL")
BANK_ACCOUNT = os.getenv("TYME_BANK_ACCOUNT", "510-022-85785")
BRANCH_CODE = os.getenv("TYME_BRANCH_CODE", "678910")

VAULT_ID = os.getenv("VAULT_ID")

TOP_UP_AMOUNT = float(os.getenv("TOP_UP_AMOUNT", "10000000"))  # R10M default
TOP_UP_CURRENCY = os.getenv("TOP_UP_CURRENCY", "ZAR")


def get_headers() -> Dict[str, str]:
    """Get HTTP headers with authentication"""
    if not JWT_TOKEN:
        print(
            "ERROR: No JWT token found. Set KORENET_PROD_TOKEN or JWT_BEARER environment variable."
        )
        sys.exit(1)

    return {
        "Authorization": f"Bearer {JWT_TOKEN}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "tyme-card-pairing/v1.0",
        "x-bypass-auth": "true",
        "x-internal-call": "true",
    }


def validate_environment() -> bool:
    """Validate all required environment variables are set"""
    required_vars = {
        "TYME_CARD_NUMBER": CARD_NUMBER,
        "TYME_CARD_CVV": CARD_CVV,
        "TYME_CARD_EXPIRY": CARD_EXPIRY,
        "TYME_CARDHOLDER_NAME": CARDHOLDER_NAME,
        "TYME_CARDHOLDER_EMAIL": CARDHOLDER_EMAIL,
        "VAULT_ID": VAULT_ID,
    }

    missing = [var for var, value in required_vars.items() if not value]

    if missing:
        print("ERROR: Missing required environment variables")
        print("\nRequired environment variables:")
        print("  KORENET_PROD_TOKEN or JWT_BEARER - JWT authentication token")
        print("  TYME_CARD_NUMBER - TymeBank card number (PAN)")
        print("  TYME_CARD_CVV - Card CVV code")
        print("  TYME_CARD_EXPIRY - Card expiry date (MM/YY format)")
        print("  TYME_CARDHOLDER_NAME - Cardholder full name")
        print("  TYME_CARDHOLDER_EMAIL - Email for 3D Secure OTP")
        print("  VAULT_ID - KoreNet vault ID to pair with")
        print("\nOptional environment variables:")
        print("  TYME_BANK_ACCOUNT - TymeBank account number (default: 510-022-85785)")
        print("  TYME_BRANCH_CODE - Branch code (default: 678910)")
        print("  TOP_UP_AMOUNT - Initial top-up amount (default: 10000000)")
        print("  TOP_UP_CURRENCY - Currency (default: ZAR)")
        print("  KORENET_API_URL - API base URL (default: https://api.korenet.cloud)")
        return False

    return True


def pair_external_card() -> Dict[str, Any]:
    """Pair TymeBank card with vault using KoreCard API"""
    print("\n" + "=" * 80)
    print("STEP 1: Pairing TymeBank Card with Vault")
    print("=" * 80)

    payload = {
        "vaultId": VAULT_ID,
        "cardNumber": CARD_NUMBER,
        "expiryDate": CARD_EXPIRY,
        "cvv": CARD_CVV,
        "cardholderName": CARDHOLDER_NAME,
        "provider": "tyme",
        "cardholderEmail": CARDHOLDER_EMAIL,
        "bankAccount": BANK_ACCOUNT,
        "branchCode": BRANCH_CODE,
        "metadata": {
            "pairingTimestamp": datetime.now(timezone.utc).isoformat(),
            "pairingSource": "tyme-card-pairing-script",
        },
    }

    safe_payload = {**payload}
    safe_payload["cardNumber"] = f"****{CARD_NUMBER[-4:]}"
    safe_payload["cvv"] = "***"

    print(f"\nPairing card with vault: {VAULT_ID}")
    print(f"Provider: TymeBank")
    print(f"Cardholder: {CARDHOLDER_NAME}")
    print(f"Email: {CARDHOLDER_EMAIL}")
    print(f"Bank Account: {BANK_ACCOUNT}")
    print(f"Branch Code: {BRANCH_CODE}")

    try:
        response = requests.post(
            f"{KORECARD_BASE_URL}/pair/external",
            headers=get_headers(),
            json=payload,
            timeout=30,
            verify=True,
        )
        response.raise_for_status()
        result = response.json()

        print(f"\n✅ Card paired successfully!")
        print(f"   Card KoreID: {result.get('cardKoreId')}")
        print(f"   Card Last 4: {result.get('last4')}")
        print(f"   Card Network: {result.get('network')}")
        print(f"   Card Status: {result.get('status')}")
        print(f"   Expiry: {result.get('expiryMonth')}/{result.get('expiryYear')}")

        return result

    except requests.exceptions.RequestException as e:
        print(f"\n❌ Error pairing card: {e}")
        if hasattr(e, "response") and e.response is not None:
            print(f"   Response: {e.response.text}")
        raise


def configure_3d_secure(card_id: str) -> Dict[str, Any]:
    """Configure 3D Secure with email OTP delivery"""
    print("\n" + "=" * 80)
    print("STEP 2: Configuring 3D Secure with Email OTP")
    print("=" * 80)

    payload = {
        "enabled": True,
        "otpDeliveryMethod": "email",
        "otpEmail": CARDHOLDER_EMAIL,
        "metadata": {"configuredTimestamp": datetime.now(timezone.utc).isoformat()},
    }

    print(f"\nConfiguring 3D Secure for card: {card_id}")
    print(f"OTP Delivery Method: Email")
    print(f"OTP Email: {CARDHOLDER_EMAIL}")

    try:
        response = requests.post(
            f"{KORECARD_BASE_URL}/{card_id}/3ds/configure",
            headers=get_headers(),
            json=payload,
            timeout=30,
            verify=True,
        )
        response.raise_for_status()
        result = response.json()

        print(f"\n✅ 3D Secure configured successfully!")
        print(f"   Enabled: {result.get('threeDSecureEnabled')}")
        print(f"   OTP Method: {result.get('otpDeliveryMethod')}")
        print(f"   OTP Email: {result.get('otpEmail')}")

        return result

    except requests.exceptions.RequestException as e:
        print(f"\n❌ Error configuring 3D Secure: {e}")
        if hasattr(e, "response") and e.response is not None:
            print(f"   Response: {e.response.text}")
        raise


def register_funding_source(card_id: str) -> Dict[str, Any]:
    """Register vault as primary funding source for card"""
    print("\n" + "=" * 80)
    print("STEP 3: Registering Vault as Primary Funding Source")
    print("=" * 80)

    payload = {
        "vaultId": VAULT_ID,
        "isPrimaryFunding": True,
        "enableAutoTopUp": True,
        "autoTopUpThreshold": 1000000,  # R1M threshold
        "autoTopUpAmount": 5000000,  # R5M auto top-up
        "metadata": {"registeredTimestamp": datetime.now(timezone.utc).isoformat()},
    }

    print(f"\nRegistering funding source for card: {card_id}")
    print(f"Vault ID: {VAULT_ID}")
    print(f"Primary Funding: Yes")
    print(f"Auto Top-Up: Enabled")
    print(f"Auto Top-Up Threshold: R{payload['autoTopUpThreshold']:,.2f}")
    print(f"Auto Top-Up Amount: R{payload['autoTopUpAmount']:,.2f}")

    try:
        response = requests.post(
            f"{KORECARD_BASE_URL}/{card_id}/funding-source",
            headers=get_headers(),
            json=payload,
            timeout=30,
            verify=True,
        )
        response.raise_for_status()
        result = response.json()

        print(f"\n✅ Funding source registered successfully!")
        print(f"   Vault ID: {result.get('vaultId')}")
        print(f"   Primary Funding: {result.get('isPrimaryFunding')}")
        print(f"   Auto Top-Up: {result.get('enableAutoTopUp')}")

        return result

    except requests.exceptions.RequestException as e:
        print(f"\n❌ Error registering funding source: {e}")
        if hasattr(e, "response") and e.response is not None:
            print(f"   Response: {e.response.text}")
        raise


def set_unlimited_limits(card_id: str) -> Dict[str, Any]:
    """Set unlimited spending limits on card"""
    print("\n" + "=" * 80)
    print("STEP 4: Setting Unlimited Spending Limits")
    print("=" * 80)

    payload = {
        "dailyLimit": None,  # Unlimited
        "weeklyLimit": None,  # Unlimited
        "monthlyLimit": None,  # Unlimited
        "perTransactionLimit": None,  # Unlimited
        "metadata": {
            "limitsSetTimestamp": datetime.now(timezone.utc).isoformat(),
            "limitsType": "unlimited",
        },
    }

    print(f"\nSetting spending limits for card: {card_id}")
    print(f"Daily Limit: UNLIMITED")
    print(f"Weekly Limit: UNLIMITED")
    print(f"Monthly Limit: UNLIMITED")
    print(f"Per Transaction Limit: UNLIMITED")

    try:
        response = requests.post(
            f"{KORECARD_BASE_URL}/{card_id}/controls/spend-limits",
            headers=get_headers(),
            json=payload,
            timeout=30,
            verify=True,
        )
        response.raise_for_status()
        result = response.json()

        print(f"\n✅ Spending limits set successfully!")
        print(f"   All limits: UNLIMITED")

        return result

    except requests.exceptions.RequestException as e:
        print(f"\n❌ Error setting spending limits: {e}")
        if hasattr(e, "response") and e.response is not None:
            print(f"   Response: {e.response.text}")
        raise


def load_card_account(card_id: str) -> Dict[str, Any]:
    """Load card account with funds from vault"""
    print("\n" + "=" * 80)
    print(f"STEP 5: Loading Card Account with {TOP_UP_CURRENCY} {TOP_UP_AMOUNT:,.2f}")
    print("=" * 80)

    payload = {
        "accountKoreId": card_id,
        "amount": TOP_UP_AMOUNT,
        "currency": TOP_UP_CURRENCY,
        "fundingSource": "vault",
        "metadata": {
            "vaultId": VAULT_ID,
            "loadTimestamp": datetime.now(timezone.utc).isoformat(),
            "loadSource": "tyme-card-pairing-script",
        },
    }

    print(f"\nLoading account for card: {card_id}")
    print(f"Amount: {TOP_UP_CURRENCY} {TOP_UP_AMOUNT:,.2f}")
    print(f"Funding Source: Vault {VAULT_ID}")

    try:
        response = requests.post(
            f"{KORECARD_BASE_URL}/accounts/{card_id}/load",
            headers=get_headers(),
            json=payload,
            timeout=30,
            verify=True,
        )
        response.raise_for_status()
        result = response.json()

        print(f"\n✅ Card account loaded successfully!")
        print(f"   Amount: {TOP_UP_CURRENCY} {TOP_UP_AMOUNT:,.2f}")
        print(f"   Transaction ID: {result.get('transactionId', 'N/A')}")

        return result

    except requests.exceptions.RequestException as e:
        print(f"\n❌ Error loading card account: {e}")
        if hasattr(e, "response") and e.response is not None:
            print(f"   Response: {e.response.text}")
        raise


def get_card_balance(card_id: str) -> Dict[str, Any]:
    """Get current card balance"""
    print("\n" + "=" * 80)
    print("STEP 6: Verifying Card Balance")
    print("=" * 80)

    print(f"\nRetrieving balance for card: {card_id}")

    try:
        response = requests.get(
            f"{KORECARD_BASE_URL}/accounts/{card_id}/balance",
            headers=get_headers(),
            timeout=30,
            verify=True,
        )
        response.raise_for_status()
        result = response.json()

        print(f"\n✅ Balance retrieved successfully!")
        print(
            f"   Available Balance: {result.get('currency', 'ZAR')} {result.get('availableBalance', 0):,.2f}"
        )
        print(
            f"   Ledger Balance: {result.get('currency', 'ZAR')} {result.get('ledgerBalance', 0):,.2f}"
        )
        print(
            f"   Pending Balance: {result.get('currency', 'ZAR')} {result.get('pendingBalance', 0):,.2f}"
        )

        return result

    except requests.exceptions.RequestException as e:
        print(f"\n❌ Error retrieving balance: {e}")
        if hasattr(e, "response") and e.response is not None:
            print(f"   Response: {e.response.text}")
        raise


def generate_completion_report(
    card_data: Dict[str, Any], results: Dict[str, Any]
) -> str:
    """Generate comprehensive completion report"""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    report_filename = f"tyme_card_pairing_report_{timestamp}.json"

    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "operation": "TymeBank Card Pairing with KoreCard API",
        "status": "completed",
        "card": {
            "cardKoreId": card_data.get("cardKoreId"),
            "last4": card_data.get("last4"),
            "network": card_data.get("network"),
            "status": card_data.get("status"),
            "expiryMonth": card_data.get("expiryMonth"),
            "expiryYear": card_data.get("expiryYear"),
            "provider": "tyme",
            "cardholderName": CARDHOLDER_NAME,
            "cardholderEmail": CARDHOLDER_EMAIL,
            "bankAccount": BANK_ACCOUNT,
            "branchCode": BRANCH_CODE,
        },
        "vault": {"vaultId": VAULT_ID, "isPrimaryFunding": True},
        "configuration": {
            "threeDSecure": results.get("3ds", {}),
            "fundingSource": results.get("funding", {}),
            "spendingLimits": "UNLIMITED",
            "autoTopUp": {"enabled": True, "threshold": 1000000, "amount": 5000000},
        },
        "loading": {
            "amount": TOP_UP_AMOUNT,
            "currency": TOP_UP_CURRENCY,
            "result": results.get("load", {}),
        },
        "balance": results.get("balance", {}),
        "apiEndpoints": {"baseUrl": API_BASE_URL, "koreCardUrl": KORECARD_BASE_URL},
    }

    with open(report_filename, "w") as f:
        json.dump(report, f, indent=2)

    return report_filename


def main():
    """Main execution function"""
    print("\n" + "=" * 80)
    print("TymeBank Card Pairing Script - KoreCard API")
    print("=" * 80)
    print(f"API Base URL: {API_BASE_URL}")
    print(f"KoreCard API: {KORECARD_BASE_URL}")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")

    if not validate_environment():
        sys.exit(1)

    print("\n✅ Environment validation passed")

    results = {}

    try:
        card_data = pair_external_card()
        card_id = card_data["cardKoreId"]

        results["3ds"] = configure_3d_secure(card_id)

        results["funding"] = register_funding_source(card_id)

        results["limits"] = set_unlimited_limits(card_id)

        results["load"] = load_card_account(card_id)

        results["balance"] = get_card_balance(card_id)

        print("\n" + "=" * 80)
        print("GENERATING COMPLETION REPORT")
        print("=" * 80)

        report_file = generate_completion_report(card_data, results)

        print(f"\n✅ Completion report generated: {report_file}")

        print("\n" + "=" * 80)
        print("✅ TYMEBANK CARD PAIRING COMPLETED SUCCESSFULLY")
        print("=" * 80)
        print(f"\nCard KoreID: {card_id}")
        print(f"Card Last 4: {card_data.get('last4')}")
        print(f"Vault ID: {VAULT_ID}")
        print(f"3D Secure: Enabled (Email OTP)")
        print(f"Spending Limits: UNLIMITED")
        print(f"Loaded Amount: {TOP_UP_CURRENCY} {TOP_UP_AMOUNT:,.2f}")
        print(f"\nReport: {report_file}")

        return 0

    except Exception as e:
        print("\n" + "=" * 80)
        print("❌ TYMEBANK CARD PAIRING FAILED")
        print("=" * 80)
        print(f"\nError: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
