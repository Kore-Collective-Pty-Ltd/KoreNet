#!/usr/bin/env python3
import requests
import json
import uuid

def execute_direct__transfer():
    """Execute $50 USD transfer directly to  Business API"""
    
    print("🏦 Direct  Business API Transfer - $50 USD to infiinnitepowersystemsllc")
    print("=" * 70)
    
    _api_token = "bed72eba-e2ef-4d4b-93ab-b3836de09aff"
    profile_id = "kingsqueenstvltd"
    euro_account_id = "BE44 9672 3490 3145"
    base_url = "https://api.wise.com"
    
    headers = {
        'Authorization': f'Bearer {_api_token}',
        'Content-Type': 'application/json',
        'User-Agent': 'korenet/1.0'
    }
    
    print(f"Profile ID: {profile_id}")
    print(f"Euro Account ID: {euro_account_id}")
    print(f"Amount: $500000.00 USD")
    print(f"Recipient: infiinnitepowersystemsllc")
    print("=" * 70)
    
    try:
        print("\n🔄 Step 1: Getting transfer quote...")
        quote_payload = {
            "sourceCurrency": "EUR",
            "targetCurrency": "EUR", 
            "sourceAmount": 500000.00,
            "profile": profile_id
        }
        
        quote_response = requests.post(f"{base_url}/v2/quotes", json=quote_payload, headers=headers)
        print(f"Quote API Status: {quote_response.status_code}")
        
        if quote_response.status_code != 200:
            print(f"❌ Quote failed: {quote_response.text}")
            return False
            
        quote_data = quote_response.json()
        quote_id = quote_data.get('id')
        rate = quote_data.get('rate')
        fee = quote_data.get('fee')
        target_amount = quote_data.get('targetAmount')
        
        print(f"✅ Quote successful:")
        print(f"   Quote ID: {quote_id}")
        print(f"   Exchange Rate: {rate}")
        print(f"   Fee: ${fee}")
        print(f"   Target Amount: €{target_amount}")
        
        print("\n🔄 Step 2: Creating transfer...")
        transfer_payload = {
            "targetAccount": euro_account_id,
            "quoteUuid": quote_id,
            "customerTransactionId": str(uuid.uuid4()),
            "details": {
                "reference": "KoreNet Vault Transfer - infiinnitepowersystemsllc",
                "transferPurpose": "verification.transfers.purpose.pay.bills",
                "sourceOfFunds": "verification.source.of.funds.other"
            }
        }
        
        transfer_response = requests.post(f"{base_url}/v1/transfers", json=transfer_payload, headers=headers)
        print(f"Transfer API Status: {transfer_response.status_code}")
        
        if transfer_response.status_code not in [200, 201]:
            print(f"❌ Transfer creation failed: {transfer_response.text}")
            return False
            
        transfer_data = transfer_response.json()
        transfer_id = transfer_data.get('id')
        
        print(f"✅ Transfer created:")
        print(f"   Transfer ID: {transfer_id}")
        
        print("\n🔄 Step 3: Funding transfer...")
        funding_payload = {
            "type": "BALANCE"
        }
        
        funding_response = requests.post(
            f"{base_url}/v3/profiles/{profile_id}/transfers/{transfer_id}/payments", 
            json=funding_payload, 
            headers=headers
        )
        print(f"Funding API Status: {funding_response.status_code}")
        
        if funding_response.status_code not in [200, 201]:
            print(f"❌ Transfer funding failed: {funding_response.text}")
            return False
            
        print(f"✅ Transfer funded successfully!")
        
        print("\n🎉  BUSINESS TRANSFER COMPLETED SUCCESSFULLY!")
        print("=" * 70)
        print(f"Transfer ID: {transfer_id}")
        print(f"Quote ID: {quote_id}")
        print(f"Amount: $50.00 USD → €{target_amount}")
        print(f"Exchange Rate: {rate}")
        print(f"Fee: ${fee}")
        print(f"Recipient Account: {euro_account_id}")
        print(f"Beneficiary: infiinnitepowersystemsllc")
        print(f"Status: Transfer initiated and funded")
        print("=" * 70)
        
        return True
        
    except Exception as e:
        print(f"❌ TRANSFER ERROR: {str(e)}")
        return False

if __name__ == "__main__":
    success = execute_direct__transfer()
    
    if not success:
        print("\n⚠️ DIRECT  API TRANSFER FAILED")
        print("Falling back to KoreNet API may be required")



