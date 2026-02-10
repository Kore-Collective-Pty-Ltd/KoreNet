#!/usr/bin/env python3
"""
Register Aloysius Christopher Obinna Grandson at Investec
"""

import os
import sys
import json
import requests
import hmac
import hashlib
from datetime import datetime, timezone

KORENET_API_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
INVESTEC_ONBOARDING_ENDPOINT = f"{KORENET_API_URL}/api/investec/InvestecOnboarding/register"
JWT_BEARER = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3NTY5NzM5ODIsImlhdCI6MTc1NjgwMTE4Miwic3ViIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsIm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwidXNlcm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwicm9sZSI6InN1cGVyYWRtaW4iLCJyb2xlcyI6InRyYW5zZmVycy5yZWFkLHRyYW5zZmVycy53cml0ZSxrb3JldmF1bHQud3JpdGUiLCJwZXJtaXNzaW9ucyI6InZhdWx0OmNyZWF0ZSx2YXVsdDpyZWFkLHZhdWx0OnVwZGF0ZSx2YXVsdDpkZWxldGUsdHJhbnNmZXI6ZXhlY3V0ZSx0cmFuc2ZlcjpyZWFkLHRyYW5zZmVyOmFwcHJvdmUsYmxvY2tjaGFpbjphY2Nlc3MsYmxvY2tjaGFpbjptYWlubmV0LGJsb2NrY2hhaW46cHJvZHVjdGlvbixhZG1pbjphY2Nlc3MsdmF1bHRfYWRtaW46YWNjZXNzIiwidmF1bHRfYWNjZXNzIjpbIioiXSwiYmxvY2tjaGFpbl9tb2RlIjoiUFJPRFVDVElPTiJ9.-uEyEFkh8GBBYFmGP_Tbst-oPUP2o63n6aZR4tnlT0Y"
LICK_HMAC_KEY = "jxE9d4jkcblx1DHgQ3myWOzGSIgvikn1cB/8NpuRang="

def generate_lick_signature(method, path, body_json, timestamp):
    """Generate LICK HMAC-SHA256 signature"""
    message = f"{method}|{path}|{body_json}|{timestamp}"
    key_bytes = hashlib.sha256(LICK_HMAC_KEY.encode()).digest()
    signature = hmac.new(key_bytes, message.encode(), hashlib.sha256).hexdigest()
    return signature

def main():
    """Register Aloysius Christopher Obinna Grandson"""
    print("=" * 80)
    print("REGISTERING ALOYSIUS CHRISTOPHER OBINNA GRANDSON AT INVESTEC")
    print("=" * 80)
    print(f"API Endpoint: {INVESTEC_ONBOARDING_ENDPOINT}")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print("=" * 80)
    
    payload = {
        "entityName": "Aloysius Christopher Obinna Grandson",
        "tradingAs": "",
        "accountType": 1,  # Personal
        "email": "aloysius.grandson@korenet.cloud",
        "phoneNumber": "+27 11 123 4567",
        "address": {
            "street": "123 Main Street",
            "city": "Johannesburg",
            "province": "Gauteng",
            "postalCode": "2000",
            "country": "South Africa"
        },
        "kyc": {
            "passportNumber": "A13350216",
            "identificationNumber": None,
            "dateOfBirth": None,
            "nationality": "Nigerian",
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
        "authorizedSigners": ["Aloysius Christopher Obinna Grandson"],
        "multiSigThreshold": 1,
        "supportedCurrencies": ["ZAR", "USD", "EUR", "GBP"]
    }
    
    timestamp = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    body_json = json.dumps(payload, separators=(',', ':'))
    path = "/api/investec/InvestecOnboarding/register"
    signature = generate_lick_signature("POST", path, body_json, timestamp)
    
    headers = {
        "Authorization": f"Bearer {JWT_BEARER}",
        "Content-Type": "application/json",
        "X-LICK-Timestamp": timestamp,
        "X-LICK-Signature": signature,
        "X-LICK-Universal": "true",
        "X-LICK-Sovereign": "true"
    }
    
    print("\nRegistering account...")
    try:
        response = requests.post(
            INVESTEC_ONBOARDING_ENDPOINT,
            json=payload,
            headers=headers,
            timeout=30
        )
        
        if response.status_code in [200, 201, 202]:
            result = response.json()
            print(f"\n✓ Registration successful!")
            print(f"  Account Number: {result.get('accountNumber', 'N/A')}")
            print(f"  KoreID: {result.get('koreId', 'N/A')}")
            print(f"  Account ID: {result.get('accountId', 'N/A')}")
            print(f"  Bank: {result.get('bankName', 'Investec Bank Limited')}")
            
            timestamp_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            output_file = f"/home/ubuntu/repos/KoreNet/aloysius_grandson_registration_{timestamp_str}.json"
            with open(output_file, 'w') as f:
                json.dump({
                    "entity": "Aloysius Christopher Obinna Grandson",
                    "type": "Personal",
                    "region": "ZA",
                    "success": True,
                    "result": result
                }, f, indent=2)
            
            print(f"\nResults saved to: {output_file}")
            print("=" * 80)
            return 0
        else:
            print(f"\n✗ Registration failed: {response.status_code}")
            print(f"  Response: {response.text}")
            return 1
    except Exception as e:
        print(f"\n✗ Exception: {str(e)}")
        return 1

if __name__ == "__main__":
    sys.exit(main())
