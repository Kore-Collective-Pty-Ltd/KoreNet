#!/usr/bin/env python3
import requests
import json
import hmac
import hashlib
import base64
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

API_BASE_URL = "https://api.korenet.cloud"
INVESTEC_ONBOARDING_ENDPOINT = f"{API_BASE_URL}/api/investec/InvestecOnboarding/register"
LICK_HMAC_KEY = "jxE9d4jkcblx1DHgQ3myWOzGSIgvikn1cB/8NpuRang="
JWT_BEARER = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJhdWQiOiJhcGkua29yZW5ldC5jbG91ZCIsImVtYWlsIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsImV4cCI6MTc2MzM3NzQxMywiaWF0IjoxNzYzMzczODEzLCJpc3MiOiJrb3JlbmV0LmNsb3VkIiwibmFtZSI6ImJyeWFuQGtvcmVuZXQuY2xvdWQiLCJuYmYiOjE3NjMzNzM4MTMsInBlcm1pc3Npb25zIjpbInRyYW5zZmVyOmV4ZWN1dGUiLCJ0cmFuc2ZlcjphcHByb3ZlIiwidmF1bHQ6cmVhZCIsInZhdWx0OnVwZGF0ZSIsImJsb2NrY2hhaW46bWFpbm5ldCJdLCJyb2xlIjoic3VwZXJhZG1pbiIsInJvbGVzIjpbInRyYW5zZmVycy53cml0ZSIsInRyYW5zZmVycy5yZWFkIiwicGRmLnZpZXciLCJrb3JldmF1bHQucmVhZCIsImtvcmV2YXVsdC53cml0ZSJdLCJzdWIiOiJicnlhbkBrb3JlbmV0LmNsb3VkIn0.ZM1lGI7xnfKU6bZC-S8NHYvPT85nI0cvBIBK9ualmrY"

def generate_lick_signature(body_json: str, timestamp: str) -> str:
    key_bytes = base64.b64decode(LICK_HMAC_KEY)
    message = f"{body_json}{timestamp}"
    signature = hmac.new(key_bytes, message.encode('utf-8'), hashlib.sha256).digest()
    return base64.b64encode(signature).decode('utf-8')

def register_account(account_data):
    name = account_data["entityName"]
    print(f"🔄 Registering {name}...")
    
    body_json = json.dumps(account_data, separators=(',', ':'))
    timestamp = str(int(datetime.utcnow().timestamp()))
    signature = generate_lick_signature(body_json, timestamp)
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {JWT_BEARER}",
        "X-LICK-Timestamp": timestamp,
        "X-LICK-Signature": signature,
        "X-LICK-Universal": "true",
        "X-LICK-Sovereign": "true"
    }
    
    try:
        response = requests.post(INVESTEC_ONBOARDING_ENDPOINT, headers=headers, data=body_json, timeout=30)
        print(f"✓ {name}: Status {response.status_code}")
        
        result = {
            "name": name,
            "status_code": response.status_code,
            "response": response.text[:500] if response.text else None
        }
        
        if response.status_code in [200, 201, 202]:
            try:
                data = response.json()
                result["account_number"] = data.get("accountNumber")
                result["kore_id"] = data.get("koreId")
                print(f"  Account: {result['account_number']}, KoreID: {result['kore_id']}")
            except:
                pass
        
        return result
    except Exception as e:
        print(f"✗ {name}: Error - {str(e)}")
        return {"name": name, "error": str(e)}

# Define the 3 remaining accounts
accounts = [
    {
        "entityName": "Rian van Der Walt",
        "tradingAs": "",
        "accountType": 1,  # Personal
        "email": "rian.vanderwalt@korenet.cloud",
        "phoneNumber": "+27 11 123 4567",
        "address": {
            "street": "123 Main Street",
            "city": "Johannesburg",
            "province": "Gauteng",
            "postalCode": "2000",
            "country": "South Africa"
        },
        "kyc": {
            "identificationNumber": None,
            "dateOfBirth": None,
            "nationality": "South African",
            "registrationNumber": None,
            "dateOfIncorporation": None,
            "taxNumber": None,
            "beneficialOwners": [],
            "directors": [],
            "politicallyExposed": False,
            "sourceOfFunds": "Personal Income",
            "businessPurpose": "Personal Banking"
        },
        "limitLevel": 28,
        "creditLineAmount": 1000000000,
        "creditLineCurrency": "ZAR",
        "authorizedSigners": ["Rian van Der Walt"],
        "multiSigThreshold": 1,
        "supportedCurrencies": ["ZAR", "USD", "EUR", "GBP"]
    },
    {
        "entityName": "Dr Agrippa Damba",
        "tradingAs": "",
        "accountType": 1,  # Personal
        "email": "agrippa.damba@korenet.cloud",
        "phoneNumber": "+27 11 123 4568",
        "address": {
            "street": "124 Main Street",
            "city": "Johannesburg",
            "province": "Gauteng",
            "postalCode": "2000",
            "country": "South Africa"
        },
        "kyc": {
            "identificationNumber": None,
            "dateOfBirth": None,
            "nationality": "South African",
            "registrationNumber": None,
            "dateOfIncorporation": None,
            "taxNumber": None,
            "beneficialOwners": [],
            "directors": [],
            "politicallyExposed": False,
            "sourceOfFunds": "Professional Income",
            "businessPurpose": "Personal Banking"
        },
        "limitLevel": 28,
        "creditLineAmount": 1000000000,
        "creditLineCurrency": "ZAR",
        "authorizedSigners": ["Dr Agrippa Damba"],
        "multiSigThreshold": 1,
        "supportedCurrencies": ["ZAR", "USD", "EUR", "GBP"]
    },
    {
        "entityName": "Etienne Dundee Walters Du Plooy",
        "tradingAs": "",
        "accountType": 1,  # Personal
        "email": "etienne.duplooy@korenet.cloud",
        "phoneNumber": "+27 11 123 4569",
        "address": {
            "street": "125 Main Street",
            "city": "Johannesburg",
            "province": "Gauteng",
            "postalCode": "2000",
            "country": "South Africa"
        },
        "kyc": {
            "identificationNumber": None,
            "dateOfBirth": None,
            "nationality": "South African",
            "registrationNumber": None,
            "dateOfIncorporation": None,
            "taxNumber": None,
            "beneficialOwners": [],
            "directors": [],
            "politicallyExposed": False,
            "sourceOfFunds": "Personal Income",
            "businessPurpose": "Personal Banking"
        },
        "limitLevel": 28,
        "creditLineAmount": 1000000000,
        "creditLineCurrency": "ZAR",
        "authorizedSigners": ["Etienne Dundee Walters Du Plooy"],
        "multiSigThreshold": 1,
        "supportedCurrencies": ["ZAR", "USD", "EUR", "GBP"]
    }
]

if __name__ == "__main__":
    print(f"🚀 Registering 3 remaining accounts at Investec SA in parallel...")
    
    results = []
    with ThreadPoolExecutor(max_workers=3) as executor:
        futures = {executor.submit(register_account, acc): acc for acc in accounts}
        for future in as_completed(futures):
            results.append(future.result())
    
    # Save results
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = f"/home/ubuntu/repos/KoreNet/remaining_3_accounts_results_{timestamp}.json"
    with open(output_file, 'w') as f:
        json.dump(results, f, indent=2)
    
    print(f"\n✅ Registration complete! Results saved to {output_file}")
    
    # Summary
    successful = sum(1 for r in results if r.get("status_code") in [200, 201, 202])
    print(f"\n📊 Summary: {successful}/{len(results)} accounts registered successfully")
