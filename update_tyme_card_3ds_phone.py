#!/usr/bin/env python3
"""
Update 3D Secure phone number for Tyme card ending in 5078
TOP PRIORITY: Change phone to +27738555959 and resync card
"""

import json
import os
from datetime import datetime

import requests

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
HEADERS = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {os.getenv('KORENET_API_TOKEN', 'dev-token')}",
}

CARD_NUMBER = "484795XXXXXX5078"
LAST_4 = "5078"
NEW_PHONE = "+27738555959"

VAULT_ID = "550e8400-e29b-41d4-a716-446655440000"


def update_3ds_phone():
    """Update 3D Secure phone number for Tyme card"""
    print("=" * 80)
    print("🔐 Updating 3D Secure Phone Number for Tyme Card")
    print("=" * 80)
    print(f"Card (last 4): ****{LAST_4}")
    print(f"New Phone: {NEW_PHONE}")
    print(f"Timestamp: {datetime.now().isoformat()}")
    print()

    payload = {
        "cardNumber": CARD_NUMBER,
        "last4Digits": LAST_4,
        "phoneNumber": NEW_PHONE,
    }

    try:
        response = requests.post(
            f"{API_BASE_URL}/Morrison/cards/update-3ds-phone",
            json=payload,
            headers=HEADERS,
            timeout=30,
        )

        if response.status_code == 200:
            result = response.json()
            print("✅ 3D Secure phone number updated successfully!")
            print(f"📋 Card ID: {result.get('cardId')}")
            print(f"📞 Phone: {result.get('phoneNumber')}")
            print(f"✓ Status: {result.get('status')}")
            print(f"🏦 Provider: {result.get('provider')}")
            print(f"⏰ Updated: {result.get('updatedAt')}")
            return result.get("cardId")
        else:
            print(f"❌ Failed to update phone: HTTP {response.status_code}")
            print(f"Response: {response.text}")
            return None

    except Exception as e:
        print(f"❌ Error updating phone: {str(e)}")
        return None


def resync_card(card_id):
    """Resync Tyme card with vault after phone update"""
    print()
    print("=" * 80)
    print("🔄 Resyncing Tyme Card with Vault")
    print("=" * 80)
    print(f"Card ID: {card_id}")
    print(f"Vault ID: {VAULT_ID}")
    print()

    payload = {"vaultId": VAULT_ID}

    try:
        response = requests.post(
            f"{API_BASE_URL}/Morrison/cards/{card_id}/resync",
            json=payload,
            headers=HEADERS,
            timeout=30,
        )

        if response.status_code == 200:
            result = response.json()
            print("✅ Card resynced successfully!")
            print(f"📋 Card ID: {result.get('cardId')}")
            print(f"🏦 Vault ID: {result.get('vaultId')}")
            print(f"✓ Synchronized: {result.get('synchronized')}")
            print(f"✓ Initialized: {result.get('initialized')}")
            print(f"✓ Status: {result.get('status')}")
            print(f"⏰ Resynced: {result.get('resyncedAt')}")
            return True
        else:
            print(f"❌ Failed to resync card: HTTP {response.status_code}")
            print(f"Response: {response.text}")
            return False

    except Exception as e:
        print(f"❌ Error resyncing card: {str(e)}")
        return False


def main():
    """Main execution"""
    print("\n" + "=" * 80)
    print("🎯 TOP PRIORITY: Tyme Card 3D Secure Phone Update")
    print("=" * 80)
    print(f"API Base URL: {API_BASE_URL}")
    print(f"Execution Time: {datetime.now().isoformat()}")
    print()

    card_id = update_3ds_phone()

    if card_id:
        resync_success = resync_card(card_id)

        if resync_success:
            print()
            print("=" * 80)
            print("✅ ALL OPERATIONS COMPLETED SUCCESSFULLY")
            print("=" * 80)
            print(f"✓ 3D Secure phone updated to: {NEW_PHONE}")
            print(f"✓ Card resynced with vault: {VAULT_ID}")
            print(f"✓ Card ID: {card_id}")
            print("=" * 80)
        else:
            print()
            print("⚠️ Phone updated but resync failed")
    else:
        print()
        print("❌ Failed to update 3D Secure phone number")
        print("Note: API endpoint may need to be deployed first")


if __name__ == "__main__":
    main()
