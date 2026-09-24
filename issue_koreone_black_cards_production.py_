#!/usr/bin/env python3
"""
Issue KoreOne Global Black Card (Black Series) to 10 recipients in production

Recipients:
1. Craig Ard
2. Robert Terhune
3. Guy Vandal
4. David A Ford
5. Zaheer Sheikh
6. Brett A Riley
7. General Benjii Nakamoto
8. Luke Lee
9. Lara Lavi
10. Erwin Mulder
"""

import requests
import json
import os
import sys
from datetime import datetime, timezone

API_BASE_URL = os.getenv("KORENET_API_URL", "https://korecard.korenet.cloud")
JWT_TOKEN = os.getenv("KORENET_PROD_TOKEN")

RECIPIENTS = [
    {"name": "Craig Ard", "email": "craig.ard@spartanglobal.com"},
    {"name": "Robert Terhune", "email": "robert.terhune@korenet.cloud"},
    {"name": "Guy Vandal", "email": "guy.vandal@korenet.cloud"},
    {"name": "David A Ford", "email": "david.ford@korenet.cloud"},
    {"name": "Zaheer Sheikh", "email": "zaheer.sheikh@korenet.cloud"},
    {"name": "Brett A Riley", "email": "brett.riley@korenet.cloud"},
    {"name": "General Benjii Nakamoto", "email": "benjii@korenet.cloud"},
    {"name": "Luke Lee", "email": "luke.lee@korenet.cloud"},
    {"name": "Lara Lavi", "email": "lara.lavi@korenet.cloud"},
    {"name": "Erwin Mulder", "email": "erwin.mulder@korenet.cloud"}
]

KOREONE_BLACK_PRODUCT_ID = "KOREONE-GLOBAL-BLACK-SERIES"

def issue_physical_card(recipient_name, recipient_email, token):
    """Issue a KoreOne Global Black Card (Physical) to a recipient"""
    
    url = f"{API_BASE_URL}/v1/cards/issue/physical"
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "productId": KOREONE_BLACK_PRODUCT_ID,
        "holderKoreId": recipient_name,
        "shippingAddress": {
            "line1": "KoreNet Headquarters",
            "line2": "Suite 100",
            "city": "Cape Town",
            "state": "Western Cape",
            "postalCode": "8001",
            "country": "ZA"
        },
        "currency": "USD",
        "metadata": {
            "cardSeries": "Black Series",
            "cardProduct": "KoreOne Global Black",
            "holderEmail": recipient_email,
            "issuedBy": "KoreNet Production System",
            "issuedAt": datetime.now(timezone.utc).isoformat(),
            "productionMode": "true"
        }
    }
    
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=30)
        response.raise_for_status()
        return {"success": True, "data": response.json(), "recipient": recipient_name}
    except requests.exceptions.RequestException as e:
        return {"success": False, "error": str(e), "recipient": recipient_name}

def main():
    print("=" * 80)
    print("KoreOne Global Black Card (Black Series) - Production Issuance")
    print("=" * 80)
    print()
    
    if not JWT_TOKEN:
        print("❌ Error: KORENET_PROD_TOKEN environment variable not set")
        print("Please set the JWT token for production API access")
        sys.exit(1)
    
    print(f"📋 Issuing cards to {len(RECIPIENTS)} recipients...")
    print()
    
    results = []
    
    for idx, recipient in enumerate(RECIPIENTS, 1):
        print(f"[{idx}/{len(RECIPIENTS)}] Issuing card to {recipient['name']}...")
        
        result = issue_physical_card(recipient['name'], recipient['email'], JWT_TOKEN)
        results.append(result)
        
        if result['success']:
            card_data = result['data']
            print(f"  ✅ Success! Card ID: {card_data.get('cardKoreId', 'N/A')}")
            print(f"     Last 4: {card_data.get('last4', 'N/A')}")
            print(f"     Status: {card_data.get('status', 'N/A')}")
        else:
            print(f"  ❌ Failed: {result['error']}")
        
        print()
    
    print("=" * 80)
    print("Issuance Summary")
    print("=" * 80)
    
    successful = [r for r in results if r['success']]
    failed = [r for r in results if not r['success']]
    
    print(f"✅ Successful: {len(successful)}/{len(RECIPIENTS)}")
    print(f"❌ Failed: {len(failed)}/{len(RECIPIENTS)}")
    print()
    
    if successful:
        print("Successfully issued cards:")
        for result in successful:
            card_data = result['data']
            print(f"  • {result['recipient']}: {card_data.get('cardKoreId', 'N/A')}")
        print()
    
    if failed:
        print("Failed issuances:")
        for result in failed:
            print(f"  • {result['recipient']}: {result['error']}")
        print()
    
    output_file = f"/home/ubuntu/repos/KoreNet/docs/cards/koreone_black_series_issuance_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    os.makedirs(os.path.dirname(output_file), exist_ok=True)
    
    with open(output_file, 'w') as f:
        json.dump({
            "issuance_date": datetime.now(timezone.utc).isoformat(),
            "product": "KoreOne Global Black Card (Black Series)",
            "total_recipients": len(RECIPIENTS),
            "successful": len(successful),
            "failed": len(failed),
            "results": results
        }, f, indent=2)
    
    print(f"📄 Results saved to: {output_file}")
    print()
    
    if failed:
        sys.exit(1)
    else:
        print("✅ All cards issued successfully!")
        sys.exit(0)

if __name__ == "__main__":
    main()
