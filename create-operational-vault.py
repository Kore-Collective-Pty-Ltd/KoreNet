#!/usr/bin/env python3
"""
Create operational vault with 30M EUR and issue cards
"""

import requests
import json
from datetime import datetime, timezone
import os
API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
if os.getenv("ENVIRONMENT") == "development":
    API_BASE = "http://localhost:8081/api"

def create_operational_vault():
    """Create the 30M EUR operational vault"""
    
    vault_payload = {
        "ownerId": "ambient-morrison-connect",
        "initialBalance": 30000000.0,
        "currency": "EUR", 
        "vaultName": "Operational Vault - 30M EUR",
        "multiSigThreshold": 2,
        "authorizedSigners": ["bryan-maiden", "benjii", "thabiso-mokoena"]
    }
    
    print("🏦 Creating Operational Vault with 30M EUR")
    print(f"Owner: Ambient Morrison Connect")
    print(f"Authorized Signers: Bryan Maiden, Benjii, Thabiso Mokoena")
    print(f"Multi-sig Threshold: 2")
    
    response = requests.post(
        f"{API_BASE}/vault/paylockx",
        json=vault_payload,
        headers={"Content-Type": "application/json"}
    )
    
    if response.status_code == 200:
        vault_data = response.json()
        vault_id = vault_data["vaultId"]
        print(f"✅ Vault created successfully: {vault_id}")
        
        bryan_card = requests.post(
            f"{API_BASE}/vault/{vault_id}/issue-card",
            json={"cardType": "kore_black", "cardholderName": "Bryan Maiden"},
            headers={"Content-Type": "application/json"}
        )
        
        if bryan_card.status_code == 200:
            print(f"✅ Kore Black card issued for Bryan: {bryan_card.json()['cardId']}")
        
        thabiso_card = requests.post(
            f"{API_BASE}/vault/{vault_id}/issue-card",
            json={"cardType": "ambient_black", "cardholderName": "Thabiso Mokoena"},
            headers={"Content-Type": "application/json"}
        )
        
        if thabiso_card.status_code == 200:
            print(f"✅ Ambient Black card issued for Thabiso: {thabiso_card.json()['cardId']}")
        
        wallet_pairing = requests.post(
            f"{API_BASE}/vault/{vault_id}/pair-wallet",
            json={"walletAddress": "TGvyfkQvEaXUCA7C8gMT4VShV35zAWkXrg", "walletType": "TRC20"},
            headers={"Content-Type": "application/json"}
        )
        
        if wallet_pairing.status_code == 200:
            print(f"✅ TRC20 wallet paired: {wallet_pairing.json()['pairingId']}")
        
        return vault_id
    else:
        print(f"❌ Vault creation failed: {response.text}")
        return None

if __name__ == "__main__":
    vault_id = create_operational_vault()
    if vault_id:
        print(f"\n🎯 Operational vault ready: {vault_id}")
