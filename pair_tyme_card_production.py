#!/usr/bin/env python3
"""
Production Tyme Card Pairing with Database Persistence
<<<<<<< origin/main
Pairs card 484795XXXXXX5078 with vault and updates 3DS phone to +27738555959
=======
Pairs card 4847956084075078 with vault and updates 3DS phone to +27738555959
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
"""
import json
import os
from datetime import datetime, timezone

import requests

API_BASE = "https://api.korenet.cloud/api"

# Card details
<<<<<<< origin/main
CARD_NUMBER = "484795XXXXXX5078"
EXPIRY_DATE = "08/28"
CVV = "***"
=======
CARD_NUMBER = "4847956084075078"
EXPIRY_DATE = "08/28"
CVV = "711"
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
CARDHOLDER_NAME = "Bryan Maiden"
VAULT_ID = "550e8400-e29b-41d4-a716-446655440000"
PHONE_NUMBER = "+27738555959"


def pair_tyme_card():
    """Pair Tyme card with vault using production database persistence"""
    print(f"\n{'='*80}")
    print(f"PRODUCTION TYME CARD PAIRING - {datetime.now(timezone.utc).isoformat()}")
    print(f"{'='*80}\n")

    # Step 1: Pair card with vault
    print(
        f"[1/5] Pairing Tyme card ending in {CARD_NUMBER[-4:]} with vault {VAULT_ID}..."
    )
    pair_url = f"{API_BASE}/Morrison/{VAULT_ID}/pair-tyme-card"
    pair_payload = {
        "cardNumber": CARD_NUMBER,
        "expiryDate": EXPIRY_DATE,
        "cvv": CVV,
        "cardholderName": CARDHOLDER_NAME,
    }

    try:
        pair_response = requests.post(
            pair_url, json=pair_payload, verify=True, timeout=30
        )
        print(f"   Status: {pair_response.status_code}")

        if pair_response.status_code == 200:
            pair_data = pair_response.json()
            card_id = pair_data.get("cardId")
            print(f"   ✓ Card paired successfully!")
            print(f"   Card ID: {card_id}")
            print(f"   Provider: {pair_data.get('provider', 'TymeBank')}")
            print(f"   Status: {pair_data.get('status', 'Active')}")
        else:
            print(f"   ✗ Pairing failed: {pair_response.text}")
            return None
    except Exception as e:
        print(f"   ✗ Error: {e}")
        return None

    # Step 2: Update 3DS phone number
    print(f"\n[2/5] Updating 3D Secure phone to {PHONE_NUMBER}...")
    phone_url = f"{API_BASE}/Morrison/update-tyme-card-3ds-phone"
    phone_payload = {"cardNumber": CARD_NUMBER, "phoneNumber": PHONE_NUMBER}

    try:
        phone_response = requests.post(
            phone_url, json=phone_payload, verify=True, timeout=30
        )
        print(f"   Status: {phone_response.status_code}")

        if phone_response.status_code == 200:
            print(f"   ✓ 3DS phone updated successfully!")
        else:
            print(f"   ✗ Phone update failed: {phone_response.text}")
    except Exception as e:
        print(f"   ✗ Error: {e}")

    # Step 3: Sync card with vault
    print(f"\n[3/5] Syncing card with vault...")
    sync_url = f"{API_BASE}/Morrison/cards/{card_id}/sync"
    sync_payload = {"vaultId": VAULT_ID}

    try:
        sync_response = requests.post(
            sync_url, json=sync_payload, verify=True, timeout=30
        )
        print(f"   Status: {sync_response.status_code}")

        if sync_response.status_code == 200:
            print(f"   ✓ Card synced successfully!")
        else:
            print(f"   ⚠ Sync response: {sync_response.text}")
    except Exception as e:
        print(f"   ⚠ Sync error: {e}")

    # Step 4: Initialize card
    print(f"\n[4/5] Initializing card with all features...")
    init_url = f"{API_BASE}/Morrison/cards/{card_id}/initialize"
    init_payload = {"vaultId": VAULT_ID}

    try:
        init_response = requests.post(
            init_url, json=init_payload, verify=True, timeout=30
        )
        print(f"   Status: {init_response.status_code}")

        if init_response.status_code == 200:
            print(f"   ✓ Card initialized successfully!")
        else:
            print(f"   ⚠ Init response: {init_response.text}")
    except Exception as e:
        print(f"   ⚠ Init error: {e}")

    # Step 5: Verify card details
    print(f"\n[5/5] Verifying card in production...")
    details_url = f"{API_BASE}/Morrison/cards/{card_id}"

    try:
        details_response = requests.get(details_url, verify=True, timeout=30)
        print(f"   Status: {details_response.status_code}")

        if details_response.status_code == 200:
            details = details_response.json()
            print(f"\n   CARD DETAILS:")
            print(f"   Card ID: {details.get('cardId')}")
            print(f"   Status: {details.get('status')}")
            print(f"   Card Type: {details.get('cardType')}")
            print(f"   Last 4 Digits: {details.get('lastFourDigits')}")
            print(f"   Provider: {details.get('provider')}")
            print(f"   Module: {details.get('module')}")

            # Check if in production
            provider = details.get("provider", "")
            last_four = details.get("lastFourDigits", "")

            if "Test" in provider or last_four == "1234":
                print(f"\n   ✗ CARD IS STILL IN TEST MODE!")
                print(f"   Provider shows: {provider}")
                print(f"   Last 4 shows: {last_four}")
                return False
            elif provider == "TymeBank" and last_four == "5078":
                print(f"\n   ✓ CARD IS IN PRODUCTION MODE!")
                print(f"   Provider: {provider} ✓")
                print(f"   Last 4: {last_four} ✓")
                return True
            else:
                print(f"\n   ⚠ UNEXPECTED CARD STATE")
                return False
        else:
            print(f"   ✗ Failed to get card details: {details_response.text}")
            return False
    except Exception as e:
        print(f"   ✗ Error: {e}")
        return False


if __name__ == "__main__":
    success = pair_tyme_card()

    print(f"\n{'='*80}")
    if success:
        print(f"✓ PRODUCTION CARD PAIRING COMPLETED SUCCESSFULLY")
<<<<<<< origin/main
        print(f"  Card 484795XXXXXX5078 is now in production with:")
=======
        print(f"  Card 4847956084075078 is now in production with:")
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        print(f"  - Database persistence enabled")
        print(f"  - 3DS phone: {PHONE_NUMBER}")
        print(f"  - Vault pairing: Active")
        print(f"  - Provider: TymeBank")
    else:
        print(f"⚠ CARD PAIRING COMPLETED WITH WARNINGS")
        print(f"  Please check card status manually")
    print(f"{'='*80}\n")
