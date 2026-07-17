#!/usr/bin/env python3
"""
Link Capitec card to vault CVLT-BMBZ-PEOP-0003 with Custodian Bergman
Card: MRS M HAMMAN, 5284 9735 0366 3678, EXP 12/29
Savings Account: 1700079873
"""

import json
import os
from datetime import datetime, timezone

import requests


def pair_capitec_card_to_vault():
    """Pair Capitec card to specified vault with sync and initialization"""

    print("=" * 80)
    print("🏦 CAPITEC CARD VAULT PAIRING - CVLT-BMBZ-PEOP-0003")
    print("=" * 80)
    print()

    vault_id = "CVLT-BMBZ-PEOP-0003"
    custodian = "Bergman"

    card_details = {
        "cardNumber": "5284973503663678",
        "expiryDate": "12/29",
        "cvv": "000",  # CVV not visible in image, value pending confirmation
        "cardholderName": "MRS M HAMMAN",
        "savingsAccount": "1700079873",
        "bankName": "Capitec",
        "cardType": "capitec_debit",
    }

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")

    print("💳 Card Details:")
    print(f"   Cardholder: {card_details['cardholderName']}")
    print(f"   Card Number: ****{card_details['cardNumber'][-4:]}")
    print(f"   Expiry: {card_details['expiryDate']}")
    print(f"   Bank: {card_details['bankName']}")
    print(f"   Savings Account: {card_details['savingsAccount']}")
    print(f"   Vault ID: {vault_id}")
    print(f"   Custodian: {custodian}")
    print()

    vault_endpoints = [
        f"{api_base_url}/vault/{vault_id}/pair-card",
        f"{api_base_url}/vault/pair-existing-card",
    ]

    for endpoint in vault_endpoints:
        try:
            print(f"🚀 Attempting card pairing via: {endpoint}")

            payload = {"vaultId": vault_id, "custodian": custodian, **card_details}

            response = requests.post(
                endpoint,
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=30,
            )

            print(f"📡 Response Status: {response.status_code}")

            if response.status_code == 200:
                result = response.json()
                print("✅ Capitec Card Paired Successfully!")
                print("📋 Pairing Details:")
                print(f"   Card ID: {result.get('cardId', 'N/A')}")
                print(f"   Status: {result.get('status', 'N/A')}")
                print(f"   Vault ID: {result.get('vaultId', vault_id)}")
                print(f"   Custodian: {result.get('custodian', custodian)}")
                print(f"   Bank: {result.get('bankName', card_details['bankName'])}")
                print(f"   Synchronized: {result.get('synchronized', 'N/A')}")
                print(f"   Initialized: {result.get('initialized', 'N/A')}")
                print(f"   Timestamp: {result.get('timestamp', 'N/A')}")

                with open("capitec_card_pairing_result.json", "w") as f:
                    json.dump(
                        {
                            "vault_id": vault_id,
                            "custodian": custodian,
                            "card_details": {
                                "cardholder": card_details["cardholderName"],
                                "masked_card": f"****{card_details['cardNumber'][-4:]}",
                                "expiry": card_details["expiryDate"],
                                "bank": card_details["bankName"],
                                "savings_account": card_details["savingsAccount"],
                            },
                            "pairing_result": result,
                            "endpoint_used": endpoint,
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        },
                        f,
                        indent=2,
                    )

                print()
                print("=" * 80)
                print("🎉 CAPITEC CARD SUCCESSFULLY LINKED TO VAULT!")
                print(f"📝 Card ID: {result.get('cardId', 'N/A')}")
                print(f"🏛️ Vault: {vault_id}")
                print(f"👤 Custodian: {custodian}")
                print(f"🏦 Bank: Capitec")
                print("📊 Result saved to: capitec_card_pairing_result.json")
                print("=" * 80)

                return True

            elif response.status_code == 404:
                print(f"❌ Endpoint not found: {endpoint}")
                continue
            else:
                print(f"❌ Pairing failed with status {response.status_code}")
                try:
                    error_data = response.json()
                    print(f"Error details: {error_data}")
                except:
                    print(f"Error response: {response.text}")
                continue

        except requests.exceptions.RequestException as e:
            print(f"❌ Failed to connect to {endpoint}: {e}")
            continue

    print("\n🔄 Trying Morrison handler as fallback...")

    try:
        morrison_endpoint = f"{api_base_url}/morrison/{vault_id}/pair-capitec-card"
        print(f"🚀 Attempting via Morrison handler: {morrison_endpoint}")

        morrison_payload = {
            "cardNumber": card_details["cardNumber"],
            "expiryDate": card_details["expiryDate"],
            "cvv": card_details["cvv"],
            "cardholderName": card_details["cardholderName"],
            "savingsAccount": card_details["savingsAccount"],
            "bankName": "Capitec",
        }

        response = requests.post(
            morrison_endpoint,
            json=morrison_payload,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        print(f"📡 Morrison Response Status: {response.status_code}")

        if response.status_code == 200:
            result = response.json()
            print("✅ Capitec Card Paired via Morrison Handler!")
            print("📋 Morrison Pairing Details:")
            for key, value in result.items():
                print(f"   {key}: {value}")

            with open("capitec_card_morrison_result.json", "w") as f:
                json.dump(
                    {
                        "vault_id": vault_id,
                        "custodian": custodian,
                        "morrison_result": result,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    },
                    f,
                    indent=2,
                )

            return True
        else:
            print(f"❌ Morrison handler failed: {response.status_code}")
            try:
                error_data = response.json()
                print(f"Morrison error: {error_data}")
            except:
                print(f"Morrison error response: {response.text}")

    except Exception as e:
        print(f"❌ Morrison handler error: {e}")

    print("\n❌ All card pairing attempts failed.")
    return False


if __name__ == "__main__":
    success = pair_capitec_card_to_vault()
    exit(0 if success else 1)
