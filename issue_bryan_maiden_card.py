#!/usr/bin/env python3
"""
Issue KoreOne Global Black Card (MasterCard) for Bryan W Maiden
"""

import requests
import json
import os
from datetime import datetime

API_BASE_URL = "https://korecard.korenet.cloud"
JWT_TOKEN = os.getenv("JWT_TOKEN", "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJzdXBlcmFkbWluIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwicm9sZXMiOiJrb3JldmF1bHQud3JpdGUsdHJhbnNmZXJzLnJlYWQsdHJhbnNmZXJzLndyaXRlLHZhdWx0X2FkbWluOmFjY2VzcyIsImlzcyI6ImtvcmVuZXQuY2xvdWQiLCJhdWQiOiJhcGkua29yZW5ldC5jbG91ZCIsImV4cCI6MTc2MzQ2NTEzOSwiaWF0IjoxNzYzMzc4NzM5fQ.5KexTcaFv_fjt9cnXgPrLkDDtiwfiTkCl9596UyAMOQ")

KOREONE_BLACK_PRODUCT_ID = "KOREONE-GLOBAL-BLACK-SERIES"

def issue_physical_card(recipient_name, recipient_email, token):
    """Issue a KoreOne Global Black Card (Physical) to a recipient"""
    
    url = f"{API_BASE_URL}/v1/cards/issue/physical"
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "ProductId": KOREONE_BLACK_PRODUCT_ID,
        "HolderKoreId": recipient_name,
        "ShippingAddress": {
            "Line1": "KoreNet Headquarters",
            "Line2": "Suite 100",
            "City": "Cape Town",
            "State": "Western Cape",
            "PostalCode": "8001",
            "Country": "ZA"
        },
        "Metadata": {
            "cardSeries": "Black Series",
            "cardProduct": "KoreOne Global Black",
            "holderEmail": recipient_email,
            "issuedBy": "KoreNet Production System",
            "issuedAt": datetime.utcnow().isoformat(),
            "productionMode": "true",
            "network": "MasterCard"
        }
    }
    
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=30)
        response.raise_for_status()
        return {"success": True, "data": response.json()}
    except requests.exceptions.RequestException as e:
        return {"success": False, "error": str(e)}

def main():
    print("=" * 80)
    print("KoreOne Global Black Card (MasterCard) - Bryan W Maiden")
    print("=" * 80)
    print()
    
    recipient_name = "Bryan W Maiden"
    recipient_email = "bryan@korenet.cloud"
    
    print(f"Issuing card to {recipient_name}...")
    result = issue_physical_card(recipient_name, recipient_email, JWT_TOKEN)
    
    if result['success']:
        card_data = result['data']
        print(f"✅ Success! Card ID: {card_data['cardKoreId']}")
        print(f"   Last 4: {card_data['last4']}")
        print(f"   Network: {card_data['network']}")
        print(f"   Status: {card_data['status']}")
        
        # Save result
        output_file = f"/home/ubuntu/repos/KoreNet/docs/cards/bryan_maiden_card_issuance_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
        with open(output_file, 'w') as f:
            json.dump(result, f, indent=2)
        
        print()
        print(f"📄 Results saved to: {output_file}")
        print()
        print("✅ Card issued successfully!")
    else:
        print(f"❌ Failed: {result['error']}")

if __name__ == "__main__":
    main()
