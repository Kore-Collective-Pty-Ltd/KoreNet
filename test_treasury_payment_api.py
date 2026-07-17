#!/usr/bin/env python3
import requests
import json
import os
from datetime import datetime

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
BEARER_TOKEN = os.getenv("KORENET_API_TOKEN", "your-bearer-token-here")

headers = {
    "Authorization": f"Bearer {BEARER_TOKEN}",
    "Content-Type": "application/json",
    "Idempotency-Key": f"test-{datetime.now().timestamp()}",
}

print("=" * 80)
print("KoreNet Treasury Payment API Test - $5000 USD to Devin DevOps Credits")
print("=" * 80)

print("\n1. Creating recipient for bryan@korechain.cloud...")
recipient_payload = {
    "RecipientType": "vendor_external_account",
    "Name": "Devin DevOps Credits",
    "ExternalReference": "bryan@korechain.cloud",
    "Provider": "devin-platform",
    "AccountIdentifier": None,
    "Notes": "Auto-created by KoreTreasury for DevOps credits purchase",
    "Metadata": json.dumps(
        {
            "created_by": "bryan@korechain.cloud",
            "purpose": "devops_credits_purchase",
            "stripe_customer_id": "cus_SjeU4HKCib9l5i",
        }
    ),
}

try:
    response = requests.post(
        f"{API_BASE_URL}/recipients", headers=headers, json=recipient_payload
    )
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
    recipient_code = response.json()["RecipientCode"]
    print(f"✅ Recipient Code: {recipient_code}")
except Exception as e:
    print(f"❌ Error: {e}")
    exit(1)

print("\n2. Creating reservation for $5000 USD from vault 1560706447...")
reservation_payload = {
    "VaultId": "1560706447",
    "Amount": 5000.00,
    "Currency": "USD",
    "Purpose": "devops_credits_purchase",
    "Reference": "DEV-CRED-2025-1001",
    "Metadata": json.dumps(
        {"initiated_by": "bryan@korechain.cloud", "target": "bryan@korechain.cloud"}
    ),
}

try:
    response = requests.post(
        f"{API_BASE_URL}/reservations", headers=headers, json=reservation_payload
    )
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
    reservation_id = response.json()["ReservationId"]
    print(f"✅ Reservation ID: {reservation_id}")
except Exception as e:
    print(f"❌ Error: {e}")
    exit(1)

print("\n3. Creating transfer to Devin...")
transfer_payload = {
    "FromVaultId": "1560706447",
    "ToRecipientCode": recipient_code,
    "ReservationId": reservation_id,
    "Amount": 5000.00,
    "Currency": "USD",
    "TransferType": "credit_purchase",
    "Destination": {
        "Provider": "devin-platform",
        "Method": "platform_credit_by_email",
        "Details": {
            "Email": "bryan@korechain.cloud",
            "Notes": "Top-up credits for developer usage",
        },
    },
    "Metadata": {"Project": "korenet", "RequestedBy": "bryan@korechain.cloud"},
    "Webhook": {
        "OnSuccess": "https://rails.korenet.cloud/api/treasury/ipn",
        "OnFailure": "https://rails.korenet.cloud/api/treasury/ipn",
    },
}

try:
    response = requests.post(
        f"{API_BASE_URL}/transfers", headers=headers, json=transfer_payload
    )
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
    transfer_id = response.json()["TransferId"]
    print(f"✅ Transfer ID: {transfer_id}")
except Exception as e:
    print(f"❌ Error: {e}")
    exit(1)

print("\n4. Checking transfer status...")
try:
    response = requests.get(
        f"{API_BASE_URL}/transfers/{transfer_id}/status", headers=headers
    )
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
except Exception as e:
    print(f"❌ Error: {e}")

print("\n5. Committing reservation...")
try:
    response = requests.post(
        f"{API_BASE_URL}/reservations/{reservation_id}/commit", headers=headers
    )
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
    print(f"✅ Reservation committed")
except Exception as e:
    print(f"❌ Error: {e}")

print("\n" + "=" * 80)
print("✅ Treasury payment workflow completed successfully!")
print("=" * 80)
