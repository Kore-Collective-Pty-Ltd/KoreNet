#!/usr/bin/env python3
"""
Complete Tyme Card Funding Script
Sets vault as primary funding source, removes limits, loads 5M ZAR, and syncs
"""

import requests
import json
from datetime import datetime, timezone

CARD_ID = "44e679c7-30d4-4352-a8d0-cf8a0754f43b"
VAULT_ID = "550e8400-e29b-41d4-a716-446655440000"
AMOUNT = 5000000.00
CURRENCY = "ZAR"
API_BASE = "https://api.korenet.cloud/api"

def set_primary_funding_source():
    """Set vault as primary funding source with no limit"""
    print("=" * 80)
    print("STEP 1: Setting vault as primary funding source with no limit")
    print("=" * 80)
    
    url = f"{API_BASE}/Morrison/cards/{CARD_ID}/funding-source"
    data = {
        "vaultId": VAULT_ID,
        "isPrimary": True,
        "spendingLimit": None,  # No limit
        "dailyLimit": None,
        "monthlyLimit": None,
        "autoTopup": True,
        "autoTopupThreshold": 100000.00,
        "autoTopupAmount": 500000.00
    }
    
    try:
        response = requests.post(url, json=data, headers={"Content-Type": "application/json"})
        print(f"Status: {response.status_code}")
        print(f"Response: {response.text[:500]}")
        return response.status_code in [200, 201]
    except Exception as e:
        print(f"Error: {e}")
        return False

def load_card_funds():
    """Load 5M ZAR onto the card"""
    print("\n" + "=" * 80)
    print("STEP 2: Loading 5M ZAR onto card")
    print("=" * 80)
    
    url = f"{API_BASE}/Morrison/cards/{CARD_ID}/load"
    data = {
        "vaultId": VAULT_ID,
        "amount": AMOUNT,
        "currency": CURRENCY
    }
    
    try:
        response = requests.post(url, json=data, headers={"Content-Type": "application/json"})
        print(f"Status: {response.status_code}")
        print(f"Response: {response.text[:500]}")
        return response.status_code in [200, 201]
    except Exception as e:
        print(f"Error: {e}")
        return False

def sync_card():
    """Sync card with vault and KoreNet ecosystem"""
    print("\n" + "=" * 80)
    print("STEP 3: Syncing card with vault and KoreNet ecosystem")
    print("=" * 80)
    
    url = f"{API_BASE}/Morrison/cards/{CARD_ID}/resync"
    data = {
        "vaultId": VAULT_ID
    }
    
    try:
        response = requests.post(url, json=data, headers={"Content-Type": "application/json"})
        print(f"Status: {response.status_code}")
        print(f"Response: {response.text[:500]}")
        return response.status_code in [200, 201]
    except Exception as e:
        print(f"Error: {e}")
        return False

def verify_card_status():
    """Verify final card status"""
    print("\n" + "=" * 80)
    print("STEP 4: Verifying card status")
    print("=" * 80)
    
    url = f"{API_BASE}/Morrison/cards/{CARD_ID}"
    
    try:
        response = requests.get(url)
        print(f"Status: {response.status_code}")
        if response.status_code == 200:
            card_data = response.json()
            print(json.dumps(card_data, indent=2))
            return True
        else:
            print(f"Response: {response.text[:500]}")
            return False
    except Exception as e:
        print(f"Error: {e}")
        return False

def main():
    print("=" * 80)
    print("TYME CARD COMPLETE FUNDING WORKFLOW")
    print("=" * 80)
    print(f"Card ID: {CARD_ID}")
    print(f"Vault ID: {VAULT_ID}")
    print(f"Amount: {AMOUNT:,.2f} {CURRENCY}")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print("=" * 80)
    
    results = {
        "primary_funding_set": set_primary_funding_source(),
        "card_loaded": load_card_funds(),
        "card_synced": sync_card(),
        "status_verified": verify_card_status()
    }
    
    print("\n" + "=" * 80)
    print("FINAL RESULTS")
    print("=" * 80)
    for operation, success in results.items():
        status = "✓ SUCCESS" if success else "✗ FAILED"
        print(f"{operation}: {status}")
    print("=" * 80)
    
    return all(results.values())

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
