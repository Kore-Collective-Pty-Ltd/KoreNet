#!/usr/bin/env python3

"""

Test script to verify Capitec pairing endpoints with proper JWT authentication

"""


import jwt

import requests

import json

from datetime import datetime, timedelta, timezone


def test_new_token():
    """Test the new production token provided by user"""

    token = os.environ["KORENET_SUPERADMIN_JWT"]

    return token


def generate_test_jwt():
    """Generate a test JWT token using the server's expected configuration"""

    secret_key = os.environ["KORENET_JWT_SECRET"]

    payload = {
        "sub": "bryan@korenet.cloud",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": datetime.now(timezone.utc) + timedelta(hours=1),
        "iat": datetime.now(timezone.utc),
        "name": "Bryan Maiden",
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
    }

    token = jwt.encode(payload, secret_key, algorithm="HS256")

    return token


def test_pairing_endpoints():
    """Test the Capitec pairing endpoints with proper authentication"""

    print("🔐 Testing new production JWT token...")

    token = test_new_token()

    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    api_base_url = "https://api.korenet.cloud/api"

    print(f"🧪 Testing pairing endpoints at {api_base_url}")

    print("\n🏦 Testing bank account pairing endpoint...")

    bank_pairing_payload = {
        "vaultId": "550e8400-e29b-41d4-a716-446655440000",
        "bankAccountId": "1053597150",
        "bankName": "Capitec Business",
        "swiftCode": "CABLZAJJ",
        "accountNumber": "1053597150",
        "branchCode": "470010",
        "accountHolder": "KORE COLLECTIVE (PTY)LTD",
        "accountType": "business",
    }

    try:

        response = requests.post(
            f"{api_base_url}/api/transfer/pair-bank-account",
            json=bank_pairing_payload,
            headers=headers,
            timeout=30,
        )

        print(f"   Status: {response.status_code}")

        print(f"   Headers: {dict(response.headers)}")

        print(f"   Body: {response.text}")

        if response.status_code == 200:

            print("✅ Bank account pairing endpoint is working!")

        elif response.status_code == 401:

            print("❌ Authentication still failing")

        elif response.status_code == 404:

            print("❌ Endpoint not found")

        else:

            print(f"⚠️ Unexpected response: {response.status_code}")

    except Exception as e:

        print(f"❌ Request failed: {e}")

    print("\n💳 Testing card pairing endpoint...")

    card_pairing_payload = {
        "cardNumber": "4916000013075456",
        "expiryDate": "12/27",
        "cvv": "123",
        "cardholderName": "KORE COLLECTIVE (PTY)LTD",
        "cardType": "visa",
        "vaultLinked": True,
        "spendingEnabled": True,
    }

    try:

        response = requests.post(
            f"{api_base_url}/api/vault/KV-MASTER-EUR-500B/pair-existing-card",
            json=card_pairing_payload,
            headers=headers,
            timeout=30,
        )

        print(f"   Status: {response.status_code}")

        print(f"   Headers: {dict(response.headers)}")

        print(f"   Body: {response.text}")

        if response.status_code == 200:

            print("✅ Card pairing endpoint is working!")

        elif response.status_code == 401:

            print("❌ Authentication still failing")

        elif response.status_code == 404:

            print("❌ Endpoint not found")

        else:

            print(f"⚠️ Unexpected response: {response.status_code}")

    except Exception as e:

        print(f"❌ Request failed: {e}")


if __name__ == "__main__":

    print("🚀 KoreNet Pairing Authentication Test")

    print("=" * 50)

    test_pairing_endpoints()
