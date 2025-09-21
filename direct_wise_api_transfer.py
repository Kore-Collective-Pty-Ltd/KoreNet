<<<<<<< HEAD
#!/usr/bin/env python3
import requests
import json
import uuid

def execute_direct_wise_transfer():
    """Execute $50 USD transfer directly to Wise Business API"""
    
    print("🏦 Direct Wise Business API Transfer - $50 USD to infiinnitepowersystemsllc")
    print("=" * 70)
    
    wise_api_token = "9f6cefc1-4302-4d6c-b52e-274fb2337250"
    profile_id = "Infinitepowersystemsllc"
    euro_account_id = "458148146692943"
    base_url = "https://api.wise.com"
    
    headers = {
        'Authorization': f'Bearer {wise_api_token}',
        'Content-Type': 'application/json',
        'User-Agent': 'korenet/1.0'
    }
    
    print(f"Profile ID: {profile_id}")
    print(f"Euro Account ID: {euro_account_id}")
    print(f"Amount: $50.00 USD")
    print(f"Recipient: infiinnitepowersystemsllc")
    print("=" * 70)
    
    try:
        print("\n🔄 Step 1: Getting transfer quote...")
        quote_payload = {
            "sourceCurrency": "USD",
            "targetCurrency": "EUR", 
            "sourceAmount": 50.00,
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
        
        print("\n🎉 WISE BUSINESS TRANSFER COMPLETED SUCCESSFULLY!")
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
    success = execute_direct_wise_transfer()
    
    if not success:
        print("\n⚠️ DIRECT WISE API TRANSFER FAILED")
        print("Falling back to KoreNet API may be required")
||||||| merged common ancestors

=======
#!/usr/bin/env python3
import requests
import json
import uuid

def execute_direct_wise_transfer():
    """Execute $50 USD transfer directly to Wise Business API"""
    
    print("🏦 Direct Wise Business API Transfer - $50 USD to infiinnitepowersystemsllc")
    print("=" * 70)
    
    wise_api_token = "9f6cefc1-4302-4d6c-b52e-274fb2337250"
    profile_id = "Infinitepowersystemsllc"
    euro_account_id = "458148146692943"
    base_url = "https://api.wise.com"
    
    headers = {
        'Authorization': f'Bearer {wise_api_token}',
        'Content-Type': 'application/json',
        'User-Agent': 'korenet/1.0'
    }
    
    print(f"Profile ID: {profile_id}")
    print(f"Euro Account ID: {euro_account_id}")
    print(f"Amount: $50.00 USD")
    print(f"Recipient: infiinnitepowersystemsllc")
    print("=" * 70)
    
    try:
        print("\n🔄 Step 1: Getting transfer quote...")
        quote_payload = {
            "sourceCurrency": "USD",
            "targetCurrency": "EUR", 
            "sourceAmount": 50.00,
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
        
        print("\n🎉 WISE BUSINESS TRANSFER COMPLETED SUCCESSFULLY!")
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
    success = execute_direct_wise_transfer()
    
    if not success:
        print("\n⚠️ DIRECT WISE API TRANSFER FAILED")
        print("Falling back to KoreNet API may be required")

#!/usr/bin/env python3
import requests
import json
import uuid
import os

def execute_direct_wise_transfer():
    """Execute $50 USD transfer directly to Wise Business API"""
    
    print("🏦 Direct Wise Business API Transfer - $50 USD to infiinnitepowersystemsllc")
    print("=" * 70)
    
    wise_api_token = os.getenv("WiseBusiness__ApiToken") or os.getenv("WISE_BUSINESS_API_TOKEN") or ""
    profile_id = os.getenv("WiseBusiness__ProfileId") or os.getenv("WISE_BUSINESS_PROFILE_ID") or "Infinitepowersystemsllc"
    euro_account_id = os.getenv("WISE_EURO_ACCOUNT_ID", "458148146692943")
    base_url = os.getenv("WISE_API_BASE_URL", "https://api.wise.com")
    
    if not wise_api_token:
        print("❌ Missing Wise API token in env (WiseBusiness__ApiToken or WISE_BUSINESS_API_TOKEN)")
        return False
    
    headers = {
        'Authorization': f'Bearer {wise_api_token}',
        'Content-Type': 'application/json',
        'User-Agent': 'korenet/1.0'
    }
    
    print(f"Profile ID: {profile_id}")
    print(f"Euro Account ID: {euro_account_id}")
    print(f"Amount: $50.00 USD")
    print(f"Recipient: infiinnitepowersystemsllc")
    print("=" * 70)
    
    try:
        print("\n🔄 Step 1: Getting transfer quote...")
        quote_payload = {
            "sourceCurrency": "USD",
            "targetCurrency": "EUR", 
            "sourceAmount": 50.00,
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
        
        print("\n🎉 WISE BUSINESS TRANSFER COMPLETED SUCCESSFULLY!")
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
    success = execute_direct_wise_transfer()
    
    if not success:
        print("\n⚠️ DIRECT WISE API TRANSFER FAILED")
        print("Falling back to KoreNet API may be required")
>>>>>>> 4984e1371b8b0adf83eea6d337f1914fe885cfe8
