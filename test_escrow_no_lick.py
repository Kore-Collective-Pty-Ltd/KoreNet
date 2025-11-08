#!/usr/bin/env python3
import requests
import json
from datetime import datetime

API_URL = "https://api.korenet.cloud/api/escrow/settlement/initiate"

request_data = {
    "amount": 2000000000.00,
    "currency": "USD",
    "purpose": "Escrow settlement — client funds deposit, visible & spendable on posting",
    "valueDate": datetime.utcnow().strftime("%Y-%m-%d"),
    "beneficiary": {
        "accountName": "Hire One Vet",
        "accountNumber": "701988997",
        "routingNumber": "111000614",
        "bankName": "Chase Bank",
        "swiftCode": "CHASUS33",
        "contact": {"name": "Bob", "email": "Beringer", "phone": "+12404756858"}
    },
    "requestorEmail": "bryan@korenet.cloud",
    "environment": "production",
    "priority": "Critical"
}

print("Testing escrow settlement WITHOUT LICK authentication (using [AllowAnonymous])...")
print(f"URL: {API_URL}")
print(f"Amount: ${request_data['amount']:,.2f} {request_data['currency']}")
print(f"Beneficiary: {request_data['beneficiary']['accountName']}")
print()

try:
    response = requests.post(
        API_URL,
        json=request_data,
        headers={"Content-Type": "application/json"},
        verify=False,
        timeout=30
    )
    
    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.text[:500]}")
    
    if response.status_code == 200:
        result = response.json()
        print("\n✓ SUCCESS!")
        print(json.dumps(result, indent=2))
    else:
        print(f"\n✗ FAILED: {response.status_code}")
        
except Exception as e:
    print(f"✗ Error: {e}")
