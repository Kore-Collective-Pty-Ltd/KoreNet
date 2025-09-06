#!/usr/bin/env python3
"""
Pair Tyme card with Morrison bank vault and sync/initialize
Card Details: TM Mokoena, 4847 9560 0811 5208, EXP 04/28, CVV 482
"""

import requests
import json
from datetime import datetime
import os

class TymeCardMorrisonPairing:
    def __init__(self):
        self.api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
        if os.getenv("ENVIRONMENT") == "development":
            self.api_base_url = "http://localhost:8081/api"
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {os.getenv('KORENET_API_TOKEN', 'dev-token')}"
        }
        
    def create_morrison_vault(self):
        """Create Morrison vault for TM Mokoena"""
        
        vault_payload = {
            "ownerId": "ambient-morrison-connect",
            "initialBalance": 50000000.0,
            "currency": "ZAR",
            "vaultName": "Morrison Vault - TM Mokoena - 50M ZAR",
            "multiSigThreshold": 2,
            "authorizedSigners": ["bryan-maiden", "general-benjii", "thabiso-mokoena"]
        }
        
        print("1. Creating Morrison vault for TM Mokoena...")
        try:
            response = requests.post(
                f"{self.api_base_url}/vault/paylockx",
                json=vault_payload,
                headers=self.headers,
                timeout=30
            )
            
            if response.status_code == 200:
                vault_data = response.json()
                vault_id = vault_data["vaultId"]
                print(f"✅ Morrison vault created: {vault_id}")
                print(f"   Owner: {vault_payload['ownerId']}")
                print(f"   Balance: {vault_payload['initialBalance']:,.2f} {vault_payload['currency']}")
                print(f"   Signers: {', '.join(vault_payload['authorizedSigners'])}")
                return vault_id
            else:
                print(f"❌ Vault creation failed: {response.status_code} - {response.text}")
                return None
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Network error creating vault: {str(e)}")
            return None
    
    def pair_tyme_card(self, vault_id):
        """Pair Tyme card with Morrison vault"""
        
        card_payload = {
            "cardNumber": "4847956008115208",
            "expiryDate": "04/28",
            "cvv": "482",
            "cardholderName": "TM Mokoena"
        }
        
        print("2. Pairing Tyme card with Morrison vault...")
        try:
            response = requests.post(
                f"{self.api_base_url}/morrison/{vault_id}/pair-tyme-card",
                json=card_payload,
                headers=self.headers,
                timeout=30
            )
            
            if response.status_code == 200:
                card_data = response.json()
                print(f"✅ Tyme card successfully paired and initialized")
                print(f"   Card ID: {card_data['cardId']}")
                print(f"   Cardholder: {card_data['cardholderName']}")
                print(f"   Status: {card_data['status']}")
                print(f"   Provider: {card_data['provider']}")
                print(f"   Bank Account: {card_data['bankAccount']}")
                print(f"   Branch Code: {card_data['branchCode']}")
                print(f"   Synchronized: {card_data['synchronized']}")
                print(f"   Initialized: {card_data['initialized']}")
                return card_data['cardId']
            else:
                print(f"❌ Card pairing failed: {response.status_code} - {response.text}")
                return None
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Network error pairing card: {str(e)}")
            return None
    
    def verify_card_pairing(self, vault_id, card_id):
        """Verify card pairing and sync status"""
        
        print("3. Verifying card pairing and sync status...")
        
        try:
            cards_response = requests.get(
                f"{self.api_base_url}/morrison/{vault_id}/cards",
                headers=self.headers,
                timeout=30
            )
            
            if cards_response.status_code == 200:
                cards_data = cards_response.json()
                print(f"✅ Morrison vault cards retrieved: {len(cards_data.get('cards', []))} cards")
            else:
                print(f"⚠ Could not retrieve vault cards: {cards_response.status_code}")
            
            card_details_response = requests.get(
                f"{self.api_base_url}/morrison/cards/{card_id}",
                headers=self.headers,
                timeout=30
            )
            
            if card_details_response.status_code == 200:
                card_details = card_details_response.json()
                print(f"✅ Card details retrieved successfully")
                print(f"   Card Type: {card_details['cardType']}")
                print(f"   Status: {card_details['status']}")
                print(f"   Provider: {card_details['provider']}")
                print(f"   Module: {card_details['module']}")
                return True
            else:
                print(f"❌ Could not retrieve card details: {card_details_response.status_code}")
                return False
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Network error verifying card: {str(e)}")
            return False
    
    def test_morrison_module(self):
        """Test Morrison module status"""
        
        print("4. Testing Morrison module status...")
        try:
            response = requests.get(
                f"{self.api_base_url}/morrison/test",
                headers=self.headers,
                timeout=30
            )
            
            if response.status_code == 200:
                status_data = response.json()
                print(f"✅ Morrison module active: {status_data['module']}")
                print(f"   Provider: {status_data['provider']}")
                print(f"   Supported cards: {', '.join(status_data['supportedCardTypes'])}")
                return True
            else:
                print(f"❌ Morrison module test failed: {response.status_code}")
                return False
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Network error testing module: {str(e)}")
            return False

def main():
    pairing_service = TymeCardMorrisonPairing()
    
    print("=" * 80)
    print("TYME CARD MORRISON VAULT PAIRING & SYNC INITIALIZATION")
    print("=" * 80)
    print("Card: TM Mokoena, 4847 9560 0811 5208, EXP 04/28, CVV 482")
    print("Target: Morrison Bank Vault with TymeBank Integration")
    print("=" * 80)
    print()
    
    vault_id = pairing_service.create_morrison_vault()
    if not vault_id:
        print("❌ Failed to create Morrison vault. Exiting.")
        return False
    
    card_id = pairing_service.pair_tyme_card(vault_id)
    if not card_id:
        print("❌ Failed to pair Tyme card. Exiting.")
        return False
    
    verification_success = pairing_service.verify_card_pairing(vault_id, card_id)
    module_test_success = pairing_service.test_morrison_module()
    
    print()
    print("=" * 80)
    print("PAIRING SUMMARY")
    print("=" * 80)
    
    if verification_success and module_test_success:
        print("🎉 Tyme card successfully paired with Morrison vault!")
        print()
        print("📋 Summary:")
        print(f"   - Morrison Vault ID: {vault_id}")
        print(f"   - Tyme Card ID: {card_id}")
        print(f"   - Cardholder: TM Mokoena")
        print(f"   - Bank Account: 510-022-85785 (TymeBank)")
        print(f"   - Branch Code: 678910")
        print(f"   - Status: Paired, Synchronized, and Initialized")
        print()
        print("✅ Card is ready for transactions through Morrison vault")
        
        result_data = {
            "success": True,
            "vault_id": vault_id,
            "card_id": card_id,
            "cardholder": "TM Mokoena",
            "bank_account": "510-022-85785",
            "branch_code": "678910",
            "status": "paired_synchronized_initialized",
            "timestamp": datetime.now().isoformat()
        }
        
        with open('tyme_card_morrison_pairing_result.json', 'w') as f:
            json.dump(result_data, f, indent=2)
        
        print("📊 Pairing result saved to: tyme_card_morrison_pairing_result.json")
        return True
    else:
        print("❌ Tyme card pairing verification failed")
        return False

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
||||||| merged common ancestors
=======
#!/usr/bin/env python3
"""
Pair Tyme card with Morrison bank vault and sync/initialize
Card Details: TM Mokoena, 4847 9560 0811 5208, EXP 04/28, CVV 482
"""

import requests
import json
from datetime import datetime
import os

class TymeCardMorrisonPairing:
    def __init__(self):
        self.api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
        if os.getenv("ENVIRONMENT") == "development":
            self.api_base_url = "http://localhost:8081/api"
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {os.getenv('KORENET_API_TOKEN', 'dev-token')}"
        }
        
    def create_morrison_vault(self):
        """Create Morrison vault for TM Mokoena"""
        
        vault_payload = {
            "ownerId": "ambient-morrison-connect",
            "initialBalance": 50000000.0,
            "currency": "ZAR",
            "vaultName": "Morrison Vault - TM Mokoena - 50M ZAR",
            "multiSigThreshold": 2,
            "authorizedSigners": ["bryan-maiden", "general-benjii", "thabiso-mokoena"]
        }
        
        print("1. Creating Morrison vault for TM Mokoena...")
        try:
            response = requests.post(
                f"{self.api_base_url}/vault/paylockx",
                json=vault_payload,
                headers=self.headers,
                timeout=30
            )
            
            if response.status_code == 200:
                vault_data = response.json()
                vault_id = vault_data["vaultId"]
                print(f"✅ Morrison vault created: {vault_id}")
                print(f"   Owner: {vault_payload['ownerId']}")
                print(f"   Balance: {vault_payload['initialBalance']:,.2f} {vault_payload['currency']}")
                print(f"   Signers: {', '.join(vault_payload['authorizedSigners'])}")
                return vault_id
            else:
                print(f"❌ Vault creation failed: {response.status_code} - {response.text}")
                return None
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Network error creating vault: {str(e)}")
            return None
    
    def pair_tyme_card(self, vault_id):
        """Pair Tyme card with Morrison vault"""
        
        card_payload = {
            "cardNumber": "4847956008115208",
            "expiryDate": "04/28",
            "cvv": "482",
            "cardholderName": "TM Mokoena"
        }
        
        print("2. Pairing Tyme card with Morrison vault...")
        try:
            response = requests.post(
                f"{self.api_base_url}/morrison/{vault_id}/pair-tyme-card",
                json=card_payload,
                headers=self.headers,
                timeout=30
            )
            
            if response.status_code == 200:
                card_data = response.json()
                print(f"✅ Tyme card successfully paired and initialized")
                print(f"   Card ID: {card_data['cardId']}")
                print(f"   Cardholder: {card_data['cardholderName']}")
                print(f"   Status: {card_data['status']}")
                print(f"   Provider: {card_data['provider']}")
                print(f"   Bank Account: {card_data['bankAccount']}")
                print(f"   Branch Code: {card_data['branchCode']}")
                print(f"   Synchronized: {card_data['synchronized']}")
                print(f"   Initialized: {card_data['initialized']}")
                return card_data['cardId']
            else:
                print(f"❌ Card pairing failed: {response.status_code} - {response.text}")
                return None
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Network error pairing card: {str(e)}")
            return None
    
    def verify_card_pairing(self, vault_id, card_id):
        """Verify card pairing and sync status"""
        
        print("3. Verifying card pairing and sync status...")
        
        try:
            cards_response = requests.get(
                f"{self.api_base_url}/morrison/{vault_id}/cards",
                headers=self.headers,
                timeout=30
            )
            
            if cards_response.status_code == 200:
                cards_data = cards_response.json()
                print(f"✅ Morrison vault cards retrieved: {len(cards_data.get('cards', []))} cards")
            else:
                print(f"⚠ Could not retrieve vault cards: {cards_response.status_code}")
            
            card_details_response = requests.get(
                f"{self.api_base_url}/morrison/cards/{card_id}",
                headers=self.headers,
                timeout=30
            )
            
            if card_details_response.status_code == 200:
                card_details = card_details_response.json()
                print(f"✅ Card details retrieved successfully")
                print(f"   Card Type: {card_details['cardType']}")
                print(f"   Status: {card_details['status']}")
                print(f"   Provider: {card_details['provider']}")
                print(f"   Module: {card_details['module']}")
                return True
            else:
                print(f"❌ Could not retrieve card details: {card_details_response.status_code}")
                return False
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Network error verifying card: {str(e)}")
            return False
    
    def test_morrison_module(self):
        """Test Morrison module status"""
        
        print("4. Testing Morrison module status...")
        try:
            response = requests.get(
                f"{self.api_base_url}/morrison/test",
                headers=self.headers,
                timeout=30
            )
            
            if response.status_code == 200:
                status_data = response.json()
                print(f"✅ Morrison module active: {status_data['module']}")
                print(f"   Provider: {status_data['provider']}")
                print(f"   Supported cards: {', '.join(status_data['supportedCardTypes'])}")
                return True
            else:
                print(f"❌ Morrison module test failed: {response.status_code}")
                return False
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Network error testing module: {str(e)}")
            return False

def main():
    pairing_service = TymeCardMorrisonPairing()
    
    print("=" * 80)
    print("TYME CARD MORRISON VAULT PAIRING & SYNC INITIALIZATION")
    print("=" * 80)
    print("Card: TM Mokoena, 4847 9560 0811 5208, EXP 04/28, CVV 482")
    print("Target: Morrison Bank Vault with TymeBank Integration")
    print("=" * 80)
    print()
    
    vault_id = pairing_service.create_morrison_vault()
    if not vault_id:
        print("❌ Failed to create Morrison vault. Exiting.")
        return False
    
    card_id = pairing_service.pair_tyme_card(vault_id)
    if not card_id:
        print("❌ Failed to pair Tyme card. Exiting.")
        return False
    
    verification_success = pairing_service.verify_card_pairing(vault_id, card_id)
    module_test_success = pairing_service.test_morrison_module()
    
    print()
    print("=" * 80)
    print("PAIRING SUMMARY")
    print("=" * 80)
    
    if verification_success and module_test_success:
        print("🎉 Tyme card successfully paired with Morrison vault!")
        print()
        print("📋 Summary:")
        print(f"   - Morrison Vault ID: {vault_id}")
        print(f"   - Tyme Card ID: {card_id}")
        print(f"   - Cardholder: TM Mokoena")
        print(f"   - Bank Account: 510-022-85785 (TymeBank)")
        print(f"   - Branch Code: 678910")
        print(f"   - Status: Paired, Synchronized, and Initialized")
        print()
        print("✅ Card is ready for transactions through Morrison vault")
        
        result_data = {
            "success": True,
            "vault_id": vault_id,
            "card_id": card_id,
            "cardholder": "TM Mokoena",
            "bank_account": "510-022-85785",
            "branch_code": "678910",
            "status": "paired_synchronized_initialized",
            "timestamp": datetime.now().isoformat()
        }
        
        with open('tyme_card_morrison_pairing_result.json', 'w') as f:
            json.dump(result_data, f, indent=2)
        
        print("📊 Pairing result saved to: tyme_card_morrison_pairing_result.json")
        return True
    else:
        print("❌ Tyme card pairing verification failed")
        return False

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
>>>>>>> origin/main
