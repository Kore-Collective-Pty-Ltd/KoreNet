#!/usr/bin/env python3
"""
Activate and pair all 14 KoreOne Global Black Cards to vaults
"""

import requests
import json
import os
from datetime import datetime

API_BASE_URL = "https://korecard.korenet.cloud"
JWT_TOKEN = os.getenv("JWT_TOKEN", "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJzdXBlcmFkbWluIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwicm9sZXMiOiJrb3JldmF1bHQud3JpdGUsdHJhbnNmZXJzLnJlYWQsdHJhbnNmZXJzLndyaXRlLHZhdWx0X2FkbWluOmFjY2VzcyIsImlzcyI6ImtvcmVuZXQuY2xvdWQiLCJhdWQiOiJhcGkua29yZW5ldC5jbG91ZCIsImV4cCI6MTc2MzQ2NTEzOSwiaWF0IjoxNzYzMzc4NzM5fQ.5KexTcaFv_fjt9cnXgPrLkDDtiwfiTkCl9596UyAMOQ")

# All 14 card IDs from both batches
CARD_IDS = [
    # Batch 1 (10 cards)
    "KORE-CRD-00BB7850-1321",  # Craig Ard
    "KORE-CRD-043DDE51-1B28",  # Robert Terhune
    "KORE-CRD-01994C79-1ED7",  # Guy Vandal
    "KORE-CRD-04B8F07F-1D33",  # David A Ford
    "KORE-CRD-04A67765-1B8C",  # Zaheer Sheikh
    "KORE-CRD-057A2B29-11B8",  # Brett A Riley
    "KORE-CRD-04AA6A6D-1169",  # General Benjii Nakamoto
    "KORE-CRD-028CB9E1-1AE3",  # Luke Lee
    "KORE-CRD-00FC3159-1C74",  # Lara Lavi
    "KORE-CRD-0290F97D-04B8",  # Erwin Mulder
    # Batch 2 (4 cards)
    "KORE-CRD-03A0352C-1E01",  # Thabiso M Mokoena
    "KORE-CRD-0478B321-266B",  # Eugene Joubert
    "KORE-CRD-00A0A3D0-0AEA",  # Promise Ncube
    "KORE-CRD-02ECC35E-189F",  # Lwandisa Princess Majali
]

# Use Barclays institutional vault for pairing
BARCLAYS_VAULT_ID = "BARC-INSTITUTIONAL-7C2D4E6F"

def activate_card(card_id, token):
    """Activate a card"""
    url = f"{API_BASE_URL}/v1/cards/lifecycle/activate"
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "CardKoreId": card_id
    }
    
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=30)
        response.raise_for_status()
        return {"success": True, "data": response.json()}
    except requests.exceptions.RequestException as e:
        return {"success": False, "error": str(e)}

def pair_card_to_vault(card_id, vault_id, token):
    """Pair a card to a vault as primary funding source"""
    url = f"{API_BASE_URL}/v1/cards/pairing/pair"
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "CardKoreId": card_id,
        "VaultId": vault_id,
        "IsPrimaryFunding": True
    }
    
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=30)
        response.raise_for_status()
        return {"success": True, "data": response.json()}
    except requests.exceptions.RequestException as e:
        return {"success": False, "error": str(e)}

def main():
    print("=" * 80)
    print("KoreOne Global Black Card - Activation and Vault Pairing")
    print("=" * 80)
    print()
    print(f"📋 Processing {len(CARD_IDS)} cards...")
    print(f"🏦 Pairing to vault: {BARCLAYS_VAULT_ID}")
    print()
    
    results = []
    activated = 0
    paired = 0
    failed = 0
    
    for idx, card_id in enumerate(CARD_IDS, 1):
        print(f"[{idx}/{len(CARD_IDS)}] Processing {card_id}...")
        
        # Step 1: Activate card
        print(f"  → Activating card...")
        activate_result = activate_card(card_id, JWT_TOKEN)
        
        if activate_result['success']:
            activated += 1
            print(f"  ✅ Card activated")
        else:
            print(f"  ⚠️  Activation failed: {activate_result['error']}")
        
        # Step 2: Pair to vault
        print(f"  → Pairing to vault {BARCLAYS_VAULT_ID}...")
        pair_result = pair_card_to_vault(card_id, BARCLAYS_VAULT_ID, JWT_TOKEN)
        
        if pair_result['success']:
            paired += 1
            print(f"  ✅ Card paired to vault")
        else:
            print(f"  ⚠️  Pairing failed: {pair_result['error']}")
        
        result = {
            "card_id": card_id,
            "activation": activate_result,
            "pairing": pair_result,
            "overall_success": activate_result['success'] and pair_result['success']
        }
        
        results.append(result)
        
        if not result['overall_success']:
            failed += 1
        
        print()
    
    print("=" * 80)
    print("Processing Summary")
    print("=" * 80)
    print(f"✅ Activated: {activated}/{len(CARD_IDS)}")
    print(f"✅ Paired: {paired}/{len(CARD_IDS)}")
    print(f"❌ Failed: {failed}/{len(CARD_IDS)}")
    print()
    
    if failed > 0:
        print("Failed operations:")
        for result in results:
            if not result['overall_success']:
                print(f"  • {result['card_id']}")
                if not result['activation']['success']:
                    print(f"    - Activation: {result['activation']['error']}")
                if not result['pairing']['success']:
                    print(f"    - Pairing: {result['pairing']['error']}")
    
    # Save results
    output_file = f"/home/ubuntu/repos/KoreNet/docs/cards/card_activation_pairing_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
    output_data = {
        "timestamp": datetime.utcnow().isoformat(),
        "vault_id": BARCLAYS_VAULT_ID,
        "total_cards": len(CARD_IDS),
        "activated": activated,
        "paired": paired,
        "failed": failed,
        "results": results
    }
    
    with open(output_file, 'w') as f:
        json.dump(output_data, f, indent=2)
    
    print()
    print(f"📄 Results saved to: {output_file}")
    print()
    
    if failed == 0:
        print("✅ All cards activated and paired successfully!")
    else:
        print(f"⚠️  {failed} card(s) had issues. Please review errors above.")

if __name__ == "__main__":
    main()
