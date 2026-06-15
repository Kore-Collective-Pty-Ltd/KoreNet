#!/usr/bin/env python3
"""
Issue KoreOne Global Black Card (MasterCard) for Tshepho Johnny Madisa in production
"""

import requests
import json
import os
from datetime import datetime, timezone

API_BASE_URL = "https://korecard.korenet.cloud"
JWT_TOKEN = os.getenv("JWT_TOKEN")
if not JWT_TOKEN:
    raise ValueError("JWT_TOKEN environment variable is required")

RECIPIENT = {
    "name": "Tshepho Johnny Madisa",
    "email": "johnnytshepo8@gmail.com"
}

KOREONE_BLACK_PRODUCT_ID = "KOREONE-GLOBAL-BLACK-SERIES"

def issue_physical_card(name, email):
    """Issue a physical KoreOne Global Black Card"""
    url = f"{API_BASE_URL}/v1/cards/issue/physical"
    headers = {
        "Authorization": f"Bearer {JWT_TOKEN}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "ProductId": KOREONE_BLACK_PRODUCT_ID,
        "HolderKoreId": name,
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
            "holderEmail": email,
            "issuedBy": "KoreNet Production System",
            "issuedAt": datetime.now(timezone.utc).isoformat(),
            "productionMode": "true",
            "network": "MasterCard"
        }
    }
    
    print(f"\n{'='*80}")
    print(f"Issuing KoreOne Global Black Card for: {name}")
    print(f"Email: {email}")
    print(f"{'='*80}\n")
    
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=30)
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.text}\n")
        
        if response.status_code == 200:
            data = response.json()
            return {
                "success": True,
                "data": data,
                "recipient": name,
                "email": email
            }
        else:
            return {
                "success": False,
                "error": response.text,
                "recipient": name,
                "email": email
            }
    except Exception as e:
        print(f"Error: {str(e)}")
        return {
            "success": False,
            "error": str(e),
            "recipient": name,
            "email": email
        }

def main():
    print("\n" + "="*80)
    print("KoreOne Global Black Card (MasterCard) Issuance - Tshepho Johnny Madisa")
    print("="*80 + "\n")
    
    result = issue_physical_card(RECIPIENT["name"], RECIPIENT["email"])
    
    # Save results
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    output_file = f"docs/cards/tshepho_madisa_card_issuance_{timestamp}.json"
    
    os.makedirs("docs/cards", exist_ok=True)
    
    with open(output_file, 'w') as f:
        json.dump({
            "timestamp": timestamp,
            "result": result
        }, f, indent=2)
    
    print(f"\n{'='*80}")
    print(f"Results saved to: {output_file}")
    print(f"{'='*80}\n")
    
    if result["success"]:
        print("✅ Card issued successfully!")
        if "data" in result:
            card_data = result["data"]
            print(f"\nCard ID: {card_data.get('cardKoreId', 'N/A')}")
            print(f"Last 4: {card_data.get('last4', 'N/A')}")
            print(f"Status: {card_data.get('status', 'N/A')}")
    else:
        print("❌ Card issuance failed!")
        print(f"Error: {result.get('error', 'Unknown error')}")

if __name__ == "__main__":
    main()
