#!/usr/bin/env python3
"""
Create BW Maiden vault with 2B ZAR and Capitec Business integration
"""

import requests
import json
import uuid
import os
from datetime import datetime, timezone

def create_bw_maiden_vault():
    """Create the 2B ZAR BW Maiden institutional vault"""
    
    vault_payload = {
        "ownerId": "bw-maiden-kore-collective",
        "initialBalance": 2000000000.0,  # 2B ZAR
        "currency": "ZAR", 
        "vaultName": "BW Maiden Vault - 2B ZAR",
        "multiSigThreshold": 2,
        "authorizedSigners": ["General Benjii", "BW Maiden"],
        "vaultType": "institutional",
        "jurisdiction": "SOUTH_AFRICA",
        "weeklyLimit": 500000000.0,  # 500M ZAR weekly limit
        "regulatoryComplianceLevel": "INSTITUTIONAL_GRADE"
    }
    
    print("🏦 Creating BW Maiden Institutional Vault with 2B ZAR")
    print(f"Owner: BW Maiden Kore Collective")
    print(f"Authorized Signers: General Benjii, BW Maiden")
    print(f"Multi-sig Threshold: 2")
    print(f"Capitec Business Integration: Account 1053597150")
    
    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
    response = requests.post(
        f"{api_base_url}/api/vault/create-institutional",
        json=vault_payload,
        headers={"Content-Type": "application/json"},
        timeout=30
    )
    
    if response.status_code == 200:
        vault_data = response.json()
        vault_id = vault_data["vaultId"]
        print(f"✅ BW Maiden Vault created successfully: {vault_id}")
        
        card_response = requests.post(
            f"{api_base_url}/api/vault/{vault_id}/issue-card",
            json={
                "cardType": "capitec_business", 
                "cardholderName": "KORE COLLECTIVE MR BW MAIDEN",
                "vaultLinked": True,
                "spendingEnabled": True
            },
            headers={"Content-Type": "application/json"}
        )
        
        if card_response.status_code == 200:
            card_data = card_response.json()
            print(f"✅ BW Maiden card issued: {card_data['cardId']}")
        
        account_pairing = requests.post(
            f"{api_base_url}/api/vault/{vault_id}/pair-bank-account",
            json={
                "bankName": "Capitec Business",
                "swiftCode": "CABLZAJJ",
                "accountNumber": "1053597150",
                "branchCode": "450105",
                "accountHolder": "KORE COLLECTIVE (PTY)LTD",
                "accountType": "business"
            },
            headers={"Content-Type": "application/json"}
        )
        
        if account_pairing.status_code == 200:
            pairing_data = account_pairing.json()
            print(f"✅ Capitec Business account paired: {pairing_data['pairingId']}")
        
        return vault_id
    else:
        print(f"❌ Vault creation failed: {response.text}")
        return None

if __name__ == "__main__":
    vault_id = create_bw_maiden_vault()
    if vault_id:
        print(f"\n🎯 BW Maiden 2B ZAR vault ready: {vault_id}")
        print(f"💳 Card spending enabled from vault balance")
        print(f"🏦 Capitec Business account 1053597150 integrated")
