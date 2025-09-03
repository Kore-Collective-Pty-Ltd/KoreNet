#!/usr/bin/env python3
"""
Test Morrison module card issuance integration
"""

import requests
import json
from datetime import datetime
import os

def test_morrison_card_issuance():
    """Test the complete Morrison card issuance workflow"""
    
    base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    if os.getenv("ENVIRONMENT") == "development":
        base_url = "http://localhost:8081/api"
    
    print("🧪 Testing Morrison Card Issuance Integration")
    
    vault_payload = {
        "ownerId": "ambient-morrison-connect",
        "initialBalance": 30000000.0,
        "currency": "EUR", 
        "vaultName": "Morrison Test Vault - 30M EUR",
        "multiSigThreshold": 2,
        "authorizedSigners": ["bryan-maiden", "benjii", "thabiso-mokoena"]
    }
    
    print("1. Creating test vault for Morrison cards...")
    vault_response = requests.post(f"{base_url}/vault/paylockx", json=vault_payload)
    if vault_response.status_code == 200:
        vault_data = vault_response.json()
        vault_id = vault_data["vaultId"]
        print(f"✅ Vault created: {vault_id}")
    else:
        print(f"❌ Vault creation failed: {vault_response.text}")
        return False
    
    print("2. Testing Morrison module status...")
    morrison_status = requests.get(f"{base_url}/morrison/test")
    if morrison_status.status_code == 200:
        status_data = morrison_status.json()
        print(f"✅ Morrison module active: {status_data['module']}")
        print(f"   Provider: {status_data['provider']}")
        print(f"   Supported cards: {', '.join(status_data['supportedCardTypes'])}")
    else:
        print("❌ Morrison module test failed")
        return False
    
    print("3. Issuing Kore Black card for Bryan Maiden...")
    kore_black_payload = {"cardholderName": "Bryan Maiden"}
    kore_black_response = requests.post(f"{base_url}/morrison/{vault_id}/issue-kore-black", 
                                       json=kore_black_payload)
    
    if kore_black_response.status_code == 200:
        kore_card_data = kore_black_response.json()
        bryan_card_id = kore_card_data["cardId"]
        print(f"✅ Kore Black card issued: {bryan_card_id}")
        print(f"   Cardholder: {kore_card_data['cardholderName']}")
        print(f"   Provider: {kore_card_data['provider']}")
    else:
        print(f"❌ Kore Black card issuance failed: {kore_black_response.text}")
        return False
    
    print("4. Issuing Ambient Black card for Thabiso Mokoena...")
    ambient_black_payload = {"cardholderName": "Thabiso Mokoena"}
    ambient_black_response = requests.post(f"{base_url}/morrison/{vault_id}/issue-ambient-black", 
                                          json=ambient_black_payload)
    
    if ambient_black_response.status_code == 200:
        ambient_card_data = ambient_black_response.json()
        thabiso_card_id = ambient_card_data["cardId"]
        print(f"✅ Ambient Black card issued: {thabiso_card_id}")
        print(f"   Cardholder: {ambient_card_data['cardholderName']}")
        print(f"   Provider: {ambient_card_data['provider']}")
    else:
        print(f"❌ Ambient Black card issuance failed: {ambient_black_response.text}")
        return False
    
    print("5. Retrieving issued cards from Morrison...")
    cards_response = requests.get(f"{base_url}/morrison/{vault_id}/cards")
    
    if cards_response.status_code == 200:
        cards_data = cards_response.json()
        print(f"✅ Morrison cards retrieved: {len(cards_data.get('cards', []))} cards")
    else:
        print("❌ Failed to retrieve Morrison cards")
        return False
    
    print("6. Testing card details retrieval...")
    bryan_details = requests.get(f"{base_url}/morrison/cards/{bryan_card_id}")
    thabiso_details = requests.get(f"{base_url}/morrison/cards/{thabiso_card_id}")
    
    if bryan_details.status_code == 200 and thabiso_details.status_code == 200:
        print("✅ Card details retrieved successfully")
        bryan_card = bryan_details.json()
        thabiso_card = thabiso_details.json()
        print(f"   Bryan's card: {bryan_card['cardType']} - {bryan_card['status']}")
        print(f"   Thabiso's card: {thabiso_card['cardType']} - {thabiso_card['status']}")
    else:
        print("❌ Failed to retrieve card details")
        return False
    
    print("7. Testing card issuance validation...")
    kore_validation = requests.post(f"{base_url}/morrison/{vault_id}/validate-issuance",
                                   json={"cardType": "kore_black"})
    ambient_validation = requests.post(f"{base_url}/morrison/{vault_id}/validate-issuance",
                                      json={"cardType": "ambient_black"})
    
    if kore_validation.status_code == 200 and ambient_validation.status_code == 200:
        print("✅ Card validation successful")
        print(f"   Kore Black validation: {kore_validation.json()['isValid']}")
        print(f"   Ambient Black validation: {ambient_validation.json()['isValid']}")
    else:
        print("❌ Card validation failed")
        return False
    
    print("8. Testing vault management integration...")
    vault_mgmt_response = requests.get(f"{base_url}/vault/management")
    
    if vault_mgmt_response.status_code == 200:
        print("✅ Vault management interface accessible")
        print(f"   Visit {base_url}/vault/management to view")
    else:
        print("❌ Vault management interface failed")
        return False
    
    print("9. Testing payment page integration...")
    payment_page_response = requests.get(f"{base_url}/payment/page")
    
    if payment_page_response.status_code == 200:
        print("✅ Payment page accessible")
        print(f"   Visit {base_url}/payment/page to view")
    else:
        print("❌ Payment page failed")
        return False
    
    print("10. Testing payment card listing...")
    payment_cards_response = requests.get(f"{base_url}/payment/cards")
    
    if payment_cards_response.status_code == 200:
        payment_cards = payment_cards_response.json()
        print(f"✅ Payment cards retrieved: {len(payment_cards)} cards")
        for card in payment_cards:
            print(f"   - {card['cardDescription']} (Vault: {card['vaultName']})")
    else:
        print("❌ Payment card listing failed")
        return False
    
    print("\n🎉 All Morrison integration tests passed!")
    print("\n📋 Summary:")
    print(f"   - Vault ID: {vault_id}")
    print(f"   - Bryan's Kore Black Card: {bryan_card_id}")
    print(f"   - Thabiso's Ambient Black Card: {thabiso_card_id}")
    print(f"   - Management UI: {base_url}/vault/management")
    print(f"   - Payment Page: {base_url}/payment/page")
    
    return True

if __name__ == "__main__":
    test_morrison_card_issuance()
