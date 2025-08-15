#!/usr/bin/env python3
"""
Test production API with new JWT token bypassing SSL verification
"""

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def test_production_pairing():
    """Test production API pairing endpoint with new JWT token"""
    
    headers = {
        'Authorization': 'Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3NTUzNzI0MjEsImlhdCI6MTc1NTI4NjAyMSwic3ViIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsIm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwidXNlcm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwicm9sZSI6InN1cGVyYWRtaW4iLCJwZXJtaXNzaW9ucyI6WyJ2YXVsdDpjcmVhdGUiLCJ2YXVsdDpyZWFkIiwidmF1bHQ6dXBkYXRlIiwidmF1bHQ6ZGVsZXRlIiwidHJhbnNmZXI6ZXhlY3V0ZSIsInRyYW5zZmVyOnJlYWQiLCJ0cmFuc2ZlcjphcHByb3ZlIiwiYmxvY2tjaGFpbjphY2Nlc3MiLCJibG9ja2NoYWluOm1haW5uZXQiLCJibG9ja2NoYWluOnByb2R1Y3Rpb24iLCJhZG1pbjphY2Nlc3MiLCJ2YXVsdF9hZG1pbjphY2Nlc3MiXSwidmF1bHRfYWNjZXNzIjpbIioiXSwiYmxvY2tjaGFpbl9tb2RlIjoiUFJPRFVDVElPTiJ9.jwwn76cTcQQbZk_SYvgUBMIneeip6w444NbYzQnZgfs',
        'Content-Type': 'application/json'
    }

    payload = {
        'vaultId': '550e8400-e29b-41d4-a716-446655440000',
        'bankAccountId': '1053597150',
        'bankName': 'Capitec Business',
        'swiftCode': 'CABLZAJJ',
        'accountNumber': '1053597150',
        'branchCode': '450105',
        'accountHolder': 'KORE COLLECTIVE (PTY)LTD',
        'accountType': 'business'
    }

    print("🚀 Testing Production API with New JWT Token")
    print("=" * 50)
    
    try:
        print("📡 Sending request to production API...")
        response = requests.post(
            'https://api.korenet.cloud/api/transfer/pair-bank-account',
            json=payload,
            headers=headers,
            verify=False,  # Bypass SSL verification for self-signed certs
            timeout=15
        )
        
        print(f"✅ Response received!")
        print(f"   Status Code: {response.status_code}")
        print(f"   Headers: {dict(response.headers)}")
        print(f"   Body: {response.text}")
        
        if response.status_code == 200:
            print("🎉 SUCCESS: Authentication working!")
        elif response.status_code == 401:
            print("❌ FAILED: Still getting authentication errors")
        else:
            print(f"⚠️ UNEXPECTED: Status {response.status_code}")
            
    except Exception as e:
        print(f"❌ ERROR: Request failed - {e}")

if __name__ == "__main__":
    test_production_pairing()
