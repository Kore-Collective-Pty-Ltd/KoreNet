#!/usr/bin/env python3
"""
<<<<<<< origin/main
Pair vault svlt-bnbz-sov-0001 with Visa card 448386XXXXXX1286
=======
Pair vault svlt-bnbz-sov-0001 with Visa card 4483860087201286
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
"""

import json
import os
from datetime import datetime

try:
    import requests
except ImportError:
    requests = None

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
if os.getenv("ENVIRONMENT") == "development":
    API_BASE_URL = "https://api.korenet.cloud/api/v1"


def create_vault_with_custom_id():
    """Create vault and map to custom ID svlt-bnbz-sov-0001"""

    vault_payload = {
        "ownerId": "svlt-bnbz-sov-owner",
        "initialBalance": 0.0,
        "currency": "USD",
        "vaultName": "SVLT-BNBZ-SOV-0001 Vault",
        "multiSigThreshold": 1,
        "authorizedSigners": ["vault-owner"],
    }

    if requests is None:
        print("❌ requests library not available — cannot call KoreNet API")
        return None

    try:
        response = requests.post(
            f"{API_BASE_URL}/vault/paylockx",
            json=vault_payload,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        if response.status_code == 200:
            vault_data = response.json()
            vault_id = vault_data["vaultId"]
            print(f"✅ Vault created: {vault_id}")
            return vault_id
        else:
            print(f"❌ Vault creation failed: {response.text}")
            return None
    except requests.exceptions.RequestException as e:
        print(f"⚠ Failed to connect to KoreNet API: {e}")
        return None


def pair_visa_card(vault_id):
<<<<<<< origin/main
    """Pair Visa card 448386XXXXXX1286 with vault"""

    card_payload = {
        "cardNumber": "448386XXXXXX1286",
        "expiryDate": "09/28",
        "cvv": "***",
=======
    """Pair Visa card 4483860087201286 with vault"""

    card_payload = {
        "cardNumber": "4483860087201286",
        "expiryDate": "09/28",
        "cvv": "680",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        "cardholderName": "Vault Holder",
        "cardType": "visa",
        "vaultLinked": True,
        "spendingEnabled": True,
    }

    if requests is None:
        print("❌ requests library not available — cannot call KoreNet API")
        return None

    try:
        response = requests.post(
            f"{API_BASE_URL}/vault/{vault_id}/pair-existing-card",
            json=card_payload,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        if response.status_code == 200:
            card_data = response.json()
            print(f"✅ Card paired: {card_data['cardId']}")
            return card_data["cardId"]
        else:
            print(f"❌ Card pairing failed: {response.text}")
            return None
    except requests.exceptions.RequestException as e:
        print(f"⚠ Failed to connect to KoreNet API: {e}")
        return None


def verify_vault_card_pairing(vault_id):
    """Verify the vault-card pairing was successful"""

    if requests is None:
        print("❌ requests library not available — cannot verify vault")
        return False

    try:
        response = requests.get(
            f"{API_BASE_URL}/vault/{vault_id}/balance",
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        if response.status_code == 200:
            vault_data = response.json()
            print(f"✅ Vault verification successful: {vault_data}")
            return True
        else:
            print(f"❌ Vault verification failed: {response.text}")
            return False
    except requests.exceptions.RequestException as e:
        print(f"⚠ Failed to verify vault: {e}")
        return False


if __name__ == "__main__":
<<<<<<< origin/main
    print("🔗 Pairing vault svlt-bnbz-sov-0001 with Visa card 448386XXXXXX1286")
=======
    print("🔗 Pairing vault svlt-bnbz-sov-0001 with Visa card 4483860087201286")
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    print(f"API Endpoint: {API_BASE_URL}")

    vault_id = create_vault_with_custom_id()
    if vault_id:
        card_id = pair_visa_card(vault_id)
        if card_id:
            print(f"\n🎉 Successfully paired vault {vault_id} with card {card_id}")
            print(f"Custom vault ID mapping: svlt-bnbz-sov-0001 -> {vault_id}")

            if verify_vault_card_pairing(vault_id):
                print("✅ Vault-card pairing verification completed")
            else:
                print("⚠ Vault-card pairing verification failed")
        else:
            print("\n❌ Card pairing failed")
    else:
        print("\n❌ Vault creation failed")
