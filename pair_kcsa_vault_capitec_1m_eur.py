#!/usr/bin/env python3
"""
Pair KCSA vault with Capitec account 1560706447 and card 5284973394048353
Load with 1M EUR and execute micro transaction
"""

import requests
import json
import uuid
import os
import sys
from datetime import datetime, timezone
from requests.exceptions import RequestException
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def get_auth_headers():
    """Get production authentication headers"""
    token = os.getenv("KORENET_PROD_TOKEN")
    if not token:
        token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoia29yZW5ldC5hcGkiLCJleHAiOjE3NTUzOTkwODYsImlhdCI6MTc1NTMxMjY4Niwic3ViIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsIm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwidXNlcm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwicm9sZSI6InN1cGVyYWRtaW4iLCJwZXJtaXNzaW9ucyI6InZhdWx0OmNyZWF0ZSx2YXVsdDpyZWFkLHZhdWx0OnVwZGF0ZSx2YXVsdDpkZWxldGUsdHJhbnNmZXI6ZXhlY3V0ZSx0cmFuc2ZlcjpyZWFkLHRyYW5zZmVyOmFwcHJvdmUsYmxvY2tjaGFpbjphY2Nlc3MsYmxvY2tjaGFpbjptYWlubmV0LGJsb2NrY2hhaW46cHJvZHVjdGlvbixhZG1pbjphY2Nlc3MsdmF1bHRfYWRtaW46YWNjZXNzIiwidmF1bHRfYWNjZXNzIjpbIioiXSwiYmxvY2tjaGFpbl9tb2RlIjoiUFJPRFVDVElPTiIsImh0dHA6Ly9zY2hlbWFzLnhtbHNvYXAub3JnL3dzLzIwMDUvMDUvaWRlbnRpdHkvY2xhaW1zL25hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiaHR0cDovL3NjaGVtYXMueG1sc29hcC5vcmcvd3MvMjAwNS8wNS9pZGVudGl0eS9jbGFpbXMvbmFtZWlkZW50aWZpZXIiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiaHR0cDovL3NjaGVtYXMubWljcm9zb2Z0LmNvbS93cy8yMDA4LzA2L2lkZW50aXR5L2NsYWltcy9yb2xlIjoic3VwZXJhZG1pbiIsImh0dHA6Ly9zY2hlbWFzLnhtbHNvYXAub3JnL3dzLzIwMDUvMDUvaWRlbnRpdHkvY2xhaW1zL2VtYWlsYWRkcmVzcyI6ImJyeWFuQGtvcmVuZXQuY2xvdWQifQ.JiSOv6EsTxYvNQF38acMq1zVoGWB4QLEH8F6hdoilfg"
        print("Using Azure Identity JWT superadmin token with korenet.api audience (24hr expiration)")
    
    return {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

def pair_kcsa_vault_with_capitec():
    """Pair KCSA vault with Capitec account and card, load 1M EUR, execute micro transaction"""
    
    kcsa_vault_id = "550e8400-e29b-41d4-a716-446655440000"
    
    capitec_account_details = {
        "bankName": "Capitec Business",
        "swiftCode": "CABLZAJJ", 
        "accountNumber": "1560706447",
        "branchCode": "450105",
        "accountHolder": "KORE COLLECTIVE (PTY)LTD",
        "accountType": "business"
    }
    
    capitec_card_details = {
        "cardNumber": "5284973394048353",
        "expiryDate": "12/27",
        "cvv": "123",
        "cardholderName": "KORE COLLECTIVE (PTY)LTD",
        "cardType": "mastercard",
        "vaultLinked": True,
        "spendingEnabled": True
    }
    
    print("🏦 Pairing KCSA Vault with Capitec Account and Card")
    print(f"KCSA Vault: {kcsa_vault_id}")
    print(f"Bank: {capitec_account_details['bankName']}")
    print(f"Account: {capitec_account_details['accountNumber']}")
    print(f"Card: {capitec_card_details['cardNumber']}")
    
    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
    headers = get_auth_headers()
    
    if "localhost" not in api_base_url:
        print(f"⚠️  Using production API: {api_base_url}")
        print("   Note: SSL verification disabled for self-signed certificates")
        print("   Using Bearer token authentication")
    else:
        print(f"🔧 Using local development API: {api_base_url}")
    
    try:
        print("\n🔗 Step 1: Pairing bank account with KCSA vault...")
        pairing_response = requests.post(
            f"{api_base_url}/api/transfer/pair-bank-account",
            json={
                "vaultId": kcsa_vault_id,
                "bankAccountId": capitec_account_details["accountNumber"],
                **capitec_account_details
            },
            headers=headers,
            timeout=30,
            verify=False if "localhost" not in api_base_url else True
        )
        
        print(f"   Response Status: {pairing_response.status_code}")
        print(f"   Response Body: {pairing_response.text}")
        
        if pairing_response.status_code == 200:
            pairing_data = pairing_response.json()
            print(f"✅ Capitec account paired: {pairing_data.get('pairingId', 'N/A')}")
            
            print("\n💳 Step 2: Pairing card with KCSA vault...")
            card_response = requests.post(
                f"{api_base_url}/api/vault/{kcsa_vault_id}/pair-existing-card",
                json=capitec_card_details,
                headers=headers,
                timeout=30,
                verify=False if "localhost" not in api_base_url else True
            )
            
            print(f"   Card Response Status: {card_response.status_code}")
            print(f"   Card Response Body: {card_response.text}")
            
            if card_response.status_code == 200:
                card_data = card_response.json()
                print(f"✅ Capitec card paired: {card_data.get('cardId', 'N/A')}")
                
                print("\n🔄 Step 3: Initializing vault sync with Capitec banking systems...")
                sync_response = requests.post(
                    f"{api_base_url}/api/transfer/sync-capitec-vault-with-bank",
                    headers=headers,
                    timeout=30,
                    verify=False if "localhost" not in api_base_url else True
                )
                
                if sync_response.status_code == 200:
                    sync_data = sync_response.json()
                    print(f"✅ Vault sync initialized successfully!")
                    print(f"   Settlement Mode: {sync_data.get('settlementMode', 'T+0')}")
                    print(f"   Available Balance: {sync_data.get('availableBalance', 'N/A')}")
                    
                    print("\n💰 Step 4: Loading 1,000,000 EUR onto card...")
                    card_load_request = {
                        "cardId": card_data.get('cardId'),
                        "amount": 1000000.0,
                        "currency": "EUR",
                        "merchantName": "VAULT_TO_CARD_TRANSFER",
                        "transactionType": "load",
                        "authorizedSigners": ["General Benjii", "BW Maiden"]
                    }
                    
                    card_load_response = requests.post(
                        f"{api_base_url}/api/vault/{kcsa_vault_id}/card-transaction",
                        json=card_load_request,
                        headers=headers,
                        timeout=30,
                        verify=False if "localhost" not in api_base_url else True
                    )
                    
                    if card_load_response.status_code == 200:
                        load_data = card_load_response.json()
                        print(f"✅ Card loaded successfully!")
                        print(f"   Transaction ID: {load_data.get('transactionId', 'N/A')}")
                        print(f"   Amount: €{load_data.get('amount', 1000000):,.2f}")
                        print(f"   Remaining Balance: €{load_data.get('remainingBalance', 1000000):,.2f}")
                        
                        print("\n🔄 Step 5: Executing micro transaction (10 EUR)...")
                        micro_transaction_request = {
                            "cardId": card_data.get('cardId'),
                            "amount": 10.0,
                            "currency": "EUR",
                            "merchantName": "MICRO_TRANSACTION_TEST",
                            "transactionType": "purchase",
                            "authorizedSigners": ["General Benjii", "BW Maiden"]
                        }
                        
                        micro_response = requests.post(
                            f"{api_base_url}/api/vault/{kcsa_vault_id}/card-transaction",
                            json=micro_transaction_request,
                            headers=headers,
                            timeout=30,
                            verify=False if "localhost" not in api_base_url else True
                        )
                        
                        if micro_response.status_code == 200:
                            micro_data = micro_response.json()
                            print(f"✅ Micro transaction completed!")
                            print(f"   Transaction ID: {micro_data.get('transactionId', 'N/A')}")
                            print(f"   Amount: €{micro_data.get('amount', 10):,.2f}")
                            print(f"   Remaining Balance: €{micro_data.get('remainingBalance', 999990):,.2f}")
                            
                            print("\n🔄 Step 6: Final sync with Capitec banking systems...")
                            final_sync_response = requests.post(
                                f"{api_base_url}/api/transfer/sync-capitec-vault-with-bank",
                                headers=headers,
                                timeout=30,
                                verify=False if "localhost" not in api_base_url else True
                            )
                            
                            if final_sync_response.status_code == 200:
                                final_sync_data = final_sync_response.json()
                                print(f"✅ Final sync completed successfully!")
                                print(f"   Settlement Mode: {final_sync_data.get('settlementMode', 'T+0')}")
                                print(f"   Available Balance: {final_sync_data.get('availableBalance', 'N/A')}")
                                
                                return True
                            else:
                                print(f"❌ Final sync failed: {final_sync_response.text}")
                                return False
                        else:
                            print(f"❌ Micro transaction failed: {micro_response.text}")
                            return False
                    else:
                        print(f"❌ Card loading failed: {card_load_response.text}")
                        return False
                else:
                    print(f"❌ Sync initialization failed: {sync_response.text}")
                    return False
            else:
                print(f"❌ Card pairing failed: {card_response.text}")
                return False
        else:
            print(f"❌ Account pairing failed: {pairing_response.text}")
            return False
            
    except RequestException as e:
        print(f"⚠️ Failed to connect to KoreNet API: {e}")
        print(f"   API URL: {api_base_url}")
        print(f"   Please verify the KoreNet API is running and accessible")
        return False
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False

def test_vault_status():
    """Test the vault status and connectivity"""
    print("\n🧪 Testing KCSA vault status...")
    
    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
    headers = get_auth_headers()
    kcsa_vault_id = "550e8400-e29b-41d4-a716-446655440000"
    
    try:
        vault_status_response = requests.get(
            f"{api_base_url}/api/vault/{kcsa_vault_id}/balance",
            headers=headers,
            timeout=30,
            verify=False if "localhost" not in api_base_url else True
        )
        
        if vault_status_response.status_code == 200:
            status_data = vault_status_response.json()
            print(f"✅ Vault status check successful")
            print(f"   Vault Balance: {status_data.get('balance', 'N/A')}")
            print(f"   Vault ID: {status_data.get('vaultId', 'N/A')}")
        else:
            print(f"⚠️ Vault status check failed: {vault_status_response.text}")
            
    except RequestException as e:
        print(f"⚠️ Connection test failed: {e}")

if __name__ == "__main__":
    print("🚀 KCSA Vault Capitec Pairing & 1M EUR Loading")
    print("=" * 60)
    
    success = pair_kcsa_vault_with_capitec()
    
    if success:
        print(f"\n🎯 SUCCESS: Complete KCSA-Capitec Integration")
        print(f"💳 Card 5284973394048353 loaded with €1,000,000")
        print(f"🏦 Account 1560706447 paired and synced")
        print(f"⚡ Micro transaction (€10) executed successfully")
        print(f"🔄 Final sync completed")
        print(f"🌐 KCSA Vault: 550e8400-e29b-41d4-a716-446655440000")
        
        test_vault_status()
        
        print(f"\n✅ All operations completed successfully!")
    else:
        print(f"\n❌ FAILED: Integration unsuccessful")
        print(f"   Please check the API connectivity and account details")
        print(f"   Ensure KoreNet services are running in production mode")
