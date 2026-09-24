#!/usr/bin/env python3
"""
Sync all issued cards from JSON files to KoreCard database
"""
import json
import os
import glob
import requests
from datetime import datetime, timezone


# Environment defaults for production
if not os.getenv("KORENET_API_URL"):
    os.environ["KORENET_API_URL"] = "https://api.korenet.cloud"
if not os.getenv("ENVIRONMENT"):
    os.environ["ENVIRONMENT"] = "production"

API_BASE_URL = os.getenv("KORENET_API_URL", "http://korecard.korenet-prod.svc.cluster.local")

def load_all_card_records():
    """Load all card records from JSON files in docs/cards/"""
    cards = []
    json_files = glob.glob("/home/ubuntu/repos/KoreNet/docs/cards/*issuance*.json")
    
    for json_file in json_files:
        print(f"Loading cards from {json_file}")
        try:
            with open(json_file, 'r') as f:
                data = json.load(f)
                if 'results' in data:
                    for result in data['results']:
                        if result.get('success') and 'data' in result:
                            cards.append(result['data'])
        except Exception as e:
            print(f"Error loading {json_file}: {e}")
    
    return cards

def sync_card_to_database(card):
    """Sync a single card to KoreCard database via import endpoint"""
    try:
        response = requests.post(
            f"{API_BASE_URL}/v1/cards/import",
            json=card,
            timeout=10
        )
        
        if response.status_code in [200, 201]:
            print(f"✓ Synced card {card['cardKoreId']} for {card.get('metadata', {}).get('holderEmail', 'unknown')}")
            return True
        else:
            print(f"✗ Failed to sync card {card['cardKoreId']}: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        print(f"✗ Error syncing card {card['cardKoreId']}: {e}")
        return False

def main():
    print("=" * 80)
    print("KoreCard Database Sync")
    print("=" * 80)
    print(f"API Base URL: {API_BASE_URL}")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print()
    
    cards = load_all_card_records()
    print(f"\nFound {len(cards)} cards to sync")
    print()
    
    success_count = 0
    failed_count = 0
    
    for card in cards:
        if sync_card_to_database(card):
            success_count += 1
        else:
            failed_count += 1
    
    print()
    print("=" * 80)
    print(f"Sync Complete: {success_count} succeeded, {failed_count} failed")
    print("=" * 80)
    
    return 0 if failed_count == 0 else 1

if __name__ == "__main__":
    exit(main())
