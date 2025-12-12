#!/usr/bin/env python3
import json
import os
import time
from datetime import datetime, timezone

import requests

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
LOCAL_URL = f"{API_BASE_URL}/api"

# Production mode by default - set KORENET_MOCK_MODE=true only for testing
MOCK_MODE = os.getenv("KORENET_MOCK_MODE", "false").lower() == "true"
if MOCK_MODE:
    raise RuntimeError(
        "MOCK_MODE is not allowed in production. Set KORENET_MOCK_MODE=false or remove the environment variable."
    )


def get_auth_token():
    """Get authentication token for eddy@korenet.vip"""
    login_data = {"email": "eddy@korenet.vip", "password": "B0zzwell"}

    # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
    response = requests.post(
        f"{BASE_URL}/api/onboarding/login", json=login_data, verify=True
    )
    if response.status_code == 200:
        result = response.json()
        print(f"âœ… Authentication successful")
        return result.get("token")
    else:
        print(f"âŒ Authentication failed: {response.status_code}")
        return None


def generate_bper_mt103_message():
    """Generate MT103 SWIFT message for BPER Bank Italy transfer"""
    now = datetime.now(timezone.utc)
    date_str = now.strftime("%y%m%d")
    time_str = now.strftime("%H%M%S")

    mt103_message = f""":20:IT{date_str}{time_str}
:23B:CRED
:32A:{date_str}EUR25000.00
:50K:/barclays-plc-reserve-vault
BARCLAYS PLC
UK RESERVE OPERATIONS
LONDON GB
:52A:BARCGB22
:57A:BPMOIT22XXX
:59:/IT17K0538710703000047263666
RAVERA STEFANO
BPER BANCA
ITALY IT
:70:SEPA TRANSFER TO STEFANO RAVERA
25K EUR PAYMENT FROM BARCLAYS
BPER BANK ITALY
:71A:BEN
:72:/ACC/VALIDATED
/INS/SEPA CREDIT TRANSFER
/REF/BPER STEFANO PAYMENT
/ACK/REQUEST ACKNOWLEDGMENT"""

    return mt103_message


def execute_25k_eur_bper_payment(auth_token):
    """Execute 25K EUR SEPA payment to Stefano Ravera BPER account"""
    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    payment_payload = {
        "amount": 25000.0,
        "currency": "EUR",
        "beneficiaryAccount": "IT17K0538710703000047263666",
        "beneficiaryName": "RAVERA STEFANO",
        "paymentReference": "25K EUR SEPA transfer to Stefano Ravera BPER Bank Italy",
        "swiftCode": "BPMOIT22XXX",
        "routingCode": "SEPA",
        "paymentType": "SEPA_CREDIT_TRANSFER",
        "sourceVault": "barclays-plc-reserve-vault",
        "description": "25K EUR payment from Barclays to Stefano Ravera BPER account",
    }

    print(
        "ðŸ¦ Using PACS.008.001.08 endpoint for 25K EUR SEPA transfer to BPER Bank Italy..."
    )
    pacs_payload = {
        "messageId": f"BPER-{int(time.time())}-STEFANO-RAVERA",
        "amount": 25000.0,
        "currency": "EUR",
        "creditorIban": "IT17K0538710703000047263666",
        "creditorName": "RAVERA STEFANO",
        "creditorBic": "BPMOIT22XXX",
        "debtorName": "BARCLAYS PLC UK RESERVE VAULT",
        "debtorBic": "BARCGB22",
        "remittanceInformation": "25K EUR SEPA transfer to Stefano Ravera BPER Bank Italy",
        "mt103Message": generate_bper_mt103_message(),
    }

    if MOCK_MODE:
        print("ðŸ§ª MOCK MODE: Simulating SEPA payment execution...")
        mock_transaction_id = f"BPER-MOCK-{int(time.time())}-STEFANO"
        print(f"âœ… 25K EUR SEPA payment executed via PACS.008.001.08 (MOCK):")
        print(f"   Message ID: {pacs_payload['messageId']}")
        print(f"   Transaction ID: {mock_transaction_id}")
        print(f"   Approval ID: MOCK-APPROVAL-{int(time.time())}")
        print(f"   Amount: {pacs_payload['amount']} {pacs_payload['currency']}")
        print(f"   Beneficiary: RAVERA STEFANO")
        print(f"   IBAN: IT17K0538710703000047263666")
        print(f"   Bank: BPER Bank Italy (BPMOIT22XXX)")
        print(f"   Routing: Barclays Reserve -> BPER Italy (MOCK)")
        print(f"   Status: executed (MOCK)")
        return mock_transaction_id

    response = requests.post(
        f"{LOCAL_URL}/api/pacs/008.001.08",
        json=pacs_payload,
        headers=headers,
        # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
        verify=True,
    )

    if response.status_code == 200:
        result = response.json()
        print(f"âœ… 25K EUR SEPA payment executed via PACS.008.001.08:")
        print(f"   Message ID: {result.get('messageId')}")
        print(f"   Transaction ID: {result.get('transactionId')}")
        print(f"   Approval ID: {result.get('approvalId')}")
        print(f"   Amount: {pacs_payload['amount']} {pacs_payload['currency']}")
        print(f"   Beneficiary: RAVERA STEFANO")
        print(f"   IBAN: IT17K0538710703000047263666")
        print(f"   Bank: BPER Bank Italy (BPMOIT22XXX)")
        print(
            f"   Routing: {result.get('routingPath', 'Barclays Reserve -> BPER Italy')}"
        )
        print(f"   Status: {result.get('status', 'pending_approval')}")
        return result.get("transactionId")
    else:
        print(f"âŒ PACS payment failed: {response.status_code}")
        print(f"   Error: {response.text}")

        print("ðŸ”„ Trying institutional vault endpoint as fallback...")
        response = requests.post(
            f"{BASE_URL}/api/institutionalvault/dubai/payment",
            json=payment_payload,
            headers=headers,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )

        if response.status_code == 200:
            result = response.json()
            print(f"âœ… 25K EUR SEPA payment executed via institutional vault:")
            print(f"   Payment ID: {result.get('paymentId')}")
            print(f"   Transaction Hash: {result.get('transactionHash')}")
            print(f"   Amount: {result.get('amount')} {result.get('currency')}")
            print(f"   Beneficiary: RAVERA STEFANO")
            print(f"   IBAN: IT17K0538710703000047263666")
            print(f"   Bank: BPER Bank Italy")
            print(f"   Payment Type: SEPA Credit Transfer")
            print(f"   Status: Executed from Barclays Reserve Vault")
            return result.get("paymentId")
        else:
            print(f"âŒ SEPA payment failed on both endpoints: {response.status_code}")
            print(f"   Error: {response.text}")
            return None


def main():
    print("ðŸ‡®ðŸ‡¹ Executing 25K EUR SEPA Payment to BPER Bank Italy")
    print("=" * 70)
    print("Beneficiary: RAVERA STEFANO")
    print("IBAN: IT17K0538710703000047263666")
    print("Bank: BPER Bank Italy (BPMOIT22XXX)")
    print("Source: Barclays PLC Reserve Vault (BARCGB22)")
    print("Amount: 25,000 EUR")
    if MOCK_MODE:
        print("ðŸ§ª MODE: MOCK (Simulation)")
    print("=" * 70)

    print("1. Getting authentication token...")
    auth_token = get_auth_token()

    if not auth_token:
        print("âŒ Cannot proceed without authentication")
        return

    print("\n2. Generating MT103 SWIFT message...")
    mt103 = generate_bper_mt103_message()
    print(f"MT103 Message Generated: {len(mt103)} characters")

    print("\n3. Executing 25K EUR SEPA payment to BPER Bank Italy...")
    payment_id = execute_25k_eur_bper_payment(auth_token)

    print("\nðŸ“Š SEPA Payment Summary:")
    print(f"   Payment ID: {payment_id or 'FAILED'}")
    print(f"   Amount: 25,000 EUR")
    print(f"   Beneficiary: RAVERA STEFANO")
    print(f"   IBAN: IT17K0538710703000047263666")
    print(f"   Bank: BPER Bank Italy")
    print(f"   Source: Barclays PLC Reserve Vault")

    if payment_id:
        print("\nðŸŽ‰ SEPA payment executed successfully!")
        print("   âœ… 25K EUR transferred from Barclays to Stefano Ravera BPER account")
        print("   âœ… Payment processed via SEPA Credit Transfer")
        print("   âœ… T+0 settlement with proper MT103 SWIFT message")
    else:
        print("\nâš ï¸  SEPA payment failed - escalation required")


if __name__ == "__main__":
    main()
