#!/usr/bin/env python3
import json
import os
import sys
from datetime import datetime, timezone

import requests

# Configuration
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
JWT_BEARER_TOKEN = os.getenv("JWT_BEARER")

if not JWT_BEARER_TOKEN:
    print("ERROR: JWT_BEARER environment variable not set")
    sys.exit(1)

HEADERS = {
    "Authorization": f"Bearer {JWT_BEARER_TOKEN}",
    "Content-Type": "application/json",
}


def mask_email(email):
    """Mask email for logs"""
    if "@" in email:
        local, domain = email.split("@")
        return f"{local[:2]}***@{domain}"
    return "***"


def test_recipient_creation():
    """Step 1: Create recipient for bryan@korechain.cloud"""
    print("\n=== STEP 1: Creating Treasury Recipient ===")

    recipient_data = {
        "type": "vendor_external_account",
        "name": "Devin DevOps Credits",
        "externalReference": "bryan@korechain.cloud",
        "accountDetails": json.dumps(
            {
                "provider": "devin-platform",
                "account_identifier": None,
                "notes": "Auto-created by KoreTreasury for Devin credits",
            }
        ),
        "kyc": json.dumps({"status": "pending", "documents": []}),
        "metadata": json.dumps(
            {
                "created_by": "bryan@korenet.cloud",
                "purpose": "devops_credits_purchase",
                "amount": 5000.00,
                "currency": "USD",
            }
        ),
    }

    try:
        # Try to get existing recipient first
        get_url = f"{API_BASE_URL}/treasury/recipients?external_reference=bryan@korechain.cloud"
        print(f"GET {get_url}")
        response = requests.get(get_url, headers=HEADERS, verify=True, timeout=10)

        if response.status_code == 200:
            recipient = response.json()
            print(f"✅ Recipient already exists: {recipient.get('recipientCode')}")
            return recipient

        # Create new recipient
        post_url = f"{API_BASE_URL}/treasury/recipients"
        print(f"POST {post_url}")
        response = requests.post(
            post_url, headers=HEADERS, json=recipient_data, verify=True, timeout=10
        )

        if response.status_code in [200, 201]:
            recipient = response.json()
            print(f"✅ Recipient created: {recipient.get('recipientCode')}")
            print(f"   Name: {recipient.get('name')}")
            print(
                f"   External Ref: {mask_email(recipient.get('externalReference', ''))}"
            )
            return recipient
        else:
            print(f"❌ Failed to create recipient: HTTP {response.status_code}")
            print(f"   Response: {response.text}")
            return None

    except Exception as e:
        print(f"❌ Exception during recipient creation: {e}")
        return None


def test_reservation_creation():
    """Step 2: Create reservation for $5000 USD from vault 1560706447"""
    print("\n=== STEP 2: Creating Treasury Reservation ===")

    reservation_data = {
        "vaultId": "1560706447",
        "amount": 5000.00,
        "currency": "USD",
        "purpose": "devops_credits_purchase",
        "reference": f"DEVIN-CRED-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}",
        "metadata": json.dumps(
            {
                "initiated_by": "bryan@korenet.cloud",
                "target": "devin@provider.example",
                "vault_owner": "BW Maiden",
                "bank": "Capitec",
            }
        ),
    }

    try:
        url = f"{API_BASE_URL}/treasury/reservations"
        print(f"POST {url}")
        response = requests.post(
            url, headers=HEADERS, json=reservation_data, verify=True, timeout=10
        )

        if response.status_code in [200, 201]:
            reservation = response.json()
            print(f"✅ Reservation created: {reservation.get('reservationId')}")
            print(f"   Vault ID: ***{reservation.get('vaultId', '')[-4:]}")
            print(
                f"   Amount: ${reservation.get('amount')} {reservation.get('currency')}"
            )
            print(f"   Status: {reservation.get('status')}")
            return reservation
        else:
            print(f"❌ Failed to create reservation: HTTP {response.status_code}")
            print(f"   Response: {response.text}")
            return None

    except Exception as e:
        print(f"❌ Exception during reservation creation: {e}")
        return None


def test_transfer_creation(recipient_code, reservation_id):
    """Step 3: Create transfer to Devin platform"""
    print("\n=== STEP 3: Creating Treasury Transfer ===")

    transfer_data = {
        "fromVaultId": "1560706447",
        "toRecipientCode": recipient_code,
        "reservationId": reservation_id,
        "amount": 5000.00,
        "currency": "USD",
        "transferType": "credit_purchase",
        "destination": {
            "provider": "devin-platform",
            "method": "platform_credit_by_email",
            "details": {
                "email": "bryan@korechain.cloud",
                "notes": "Top-up Devin DevOps credits for KoreNet development",
            },
        },
        "metadata": {
            "project": "korenet",
            "requested_by": "bryan@korenet.cloud",
            "stripe_customer": "cus_SjeU4HKCib9l5i",
        },
        "webhook": {
            "onSuccess": "https://rails.korenet.cloud/api/treasury/ipn",
            "onFailure": "https://rails.korenet.cloud/api/treasury/ipn",
        },
    }

    try:
        url = f"{API_BASE_URL}/treasury/transfers"
        print(f"POST {url}")
        response = requests.post(
            url, headers=HEADERS, json=transfer_data, verify=True, timeout=10
        )

        if response.status_code in [200, 201]:
            transfer = response.json()
            print(f"✅ Transfer created: {transfer.get('transferId')}")
            print(f"   Status: {transfer.get('status')}")
            print(f"   Amount: ${transfer.get('amount')} {transfer.get('currency')}")
            print(f"   From Vault: ***{transfer.get('fromVaultId', '')[-4:]}")
            print(f"   To Recipient: {transfer.get('toRecipientCode')}")
            print(f"   Provider Reference: {transfer.get('providerReference')}")
            return transfer
        else:
            print(f"❌ Failed to create transfer: HTTP {response.status_code}")
            print(f"   Response: {response.text}")
            return None

    except Exception as e:
        print(f"❌ Exception during transfer creation: {e}")
        return None


def test_reservation_commit(reservation_id):
    """Step 4: Commit reservation after successful transfer"""
    print("\n=== STEP 4: Committing Reservation ===")

    try:
        url = f"{API_BASE_URL}/treasury/reservations/{reservation_id}/commit"
        print(f"POST {url}")
        response = requests.post(url, headers=HEADERS, verify=True, timeout=10)

        if response.status_code == 200:
            reservation = response.json()
            print(f"✅ Reservation committed: {reservation.get('reservationId')}")
            print(f"   Status: {reservation.get('status')}")
            return reservation
        else:
            print(f"❌ Failed to commit reservation: HTTP {response.status_code}")
            print(f"   Response: {response.text}")
            return None

    except Exception as e:
        print(f"❌ Exception during reservation commit: {e}")
        return None


def main():
    print("=== Treasury Payment Workflow: $5000 USD to Devin DevOps Credits ===")
    print(f"API Base URL: {API_BASE_URL}")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")

    # Step 1: Create recipient
    recipient = test_recipient_creation()
    if not recipient:
        print("\n❌ WORKFLOW FAILED: Could not create recipient")
        sys.exit(1)

    recipient_code = recipient.get("recipientCode")

    # Step 2: Create reservation
    reservation = test_reservation_creation()
    if not reservation:
        print("\n❌ WORKFLOW FAILED: Could not create reservation")
        sys.exit(1)

    reservation_id = reservation.get("reservationId")

    # Step 3: Create transfer
    transfer = test_transfer_creation(recipient_code, reservation_id)
    if not transfer:
        print("\n❌ WORKFLOW FAILED: Could not create transfer")
        sys.exit(1)

    # Step 4: Commit reservation
    committed = test_reservation_commit(reservation_id)
    if not committed:
        print("\n❌ WORKFLOW FAILED: Could not commit reservation")
        sys.exit(1)

    print("\n" + "=" * 70)
    print("✅ WORKFLOW COMPLETED SUCCESSFULLY")
    print("=" * 70)
    print(f"Recipient Code: {recipient_code}")
    print(f"Reservation ID: {reservation_id}")
    print(f"Transfer ID: {transfer.get('transferId')}")
    print(f"Amount: $5000.00 USD")
    print(f"From Vault: ***{reservation.get('vaultId', '')[-4:]}")
    print(f"Status: {transfer.get('status')}")
    print("=" * 70)


if __name__ == "__main__":
    main()
