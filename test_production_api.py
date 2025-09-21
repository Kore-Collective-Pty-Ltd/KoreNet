#!/usr/bin/env python3
"""
Test production API with new JWT token bypassing SSL verification
"""

import requests
import urllib3
import os

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def test_production_pairing():
    """Test production API pairing endpoint with env token"""
    
    headers = {
        'Authorization': f"Bearer {os.getenv('KORENET_BEARER_TOKEN', '')}",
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

    print("ðŸš€ Testing Production API with New JWT Token")
    print("=" * 50)
    
    try:
        print("ðŸ“¡ Sending request to production API...")
        base = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
        if os.getenv("ENVIRONMENT") == "development":
            base = "http://localhost:8081/api"
        response = requests.post(
            f'{base}/transfer/pair-bank-account',
            json=payload,
            headers=headers,
# WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
            verify=False,
            timeout=15
        )
        
        print(f"âœ… Response received!")
        print(f"   Status Code: {response.status_code}")
        print(f"   Headers: {dict(response.headers)}")
        print(f"   Body: {response.text}")
        
        if response.status_code == 200:
            print("ðŸŽ‰ SUCCESS: Authentication working!")
        elif response.status_code == 401:
            print("âŒ FAILED: Still getting authentication errors")
        else:
            print(f"âš ï¸ UNEXPECTED: Status {response.status_code}")
            
    except Exception as e:
        print(f"âŒ ERROR: Request failed - {e}")

if __name__ == "__main__":
    test_production_pairing()
