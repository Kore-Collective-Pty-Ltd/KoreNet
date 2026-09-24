#!/usr/bin/env python3
"""
Issue KoreOne Global Black Cards (MasterCard) - Batch 3
Recipients: Petrus Prinsloo, Manny Portes, Kore Collective Staff
"""

import requests
import json
import os
from datetime import datetime, timezone

API_BASE_URL = "https://korecard.korenet.cloud"
JWT_TOKEN = os.getenv("JWT_TOKEN")
if not JWT_TOKEN:
    raise ValueError("JWT_TOKEN environment variable is required")

RECIPIENTS = [
    {"name": "Petrus Prinsloo", "email": "petrus.prinsloo@korenet.cloud"},
    {"name": "Manny Portes", "email": "manny.portes@korenet.cloud"},
    {"name": "Kore Collective Staff", "email": "staff@korecollective.co.za"}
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
            "issuedAt": datetime.now(timezone.utc).isoformat(),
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
    print("KoreOne Global Black Card (MasterCard) - Batch 3 Issuance")
    print("=" * 80)
    print()
    print(f"📋 Issuing {len(RECIPIENTS)} cards...")
    print()
    
    results = []
    issued = 0
    failed = 0
    
    for idx, recipient in enumerate(RECIPIENTS, 1):
        print(f"[{idx}/{len(RECIPIENTS)}] Issuing card for {recipient['name']}...")
        
        result = issue_physical_card(recipient['name'], recipient['email'], JWT_TOKEN)
        
        if result['success']:
            card_data = result['data']
            issued += 1
            print(f"  ✅ Success! Card ID: {card_data['cardKoreId']}")
            print(f"     Last 4: {card_data['last4']}")
            print(f"     Network: {card_data['network']}")
            print(f"     Status: {card_data['status']}")
        else:
            failed += 1
            print(f"  ❌ Failed: {result['error']}")
        
        results.append({
            "recipient": recipient['name'],
            "email": recipient['email'],
            "result": result
        })
        print()
    
    print("=" * 80)
    print("Issuance Summary")
    print("=" * 80)
    print(f"✅ Issued: {issued}/{len(RECIPIENTS)}")
    print(f"❌ Failed: {failed}/{len(RECIPIENTS)}")
    print()
    
    # Save results
    output_file = f"/home/ubuntu/repos/KoreNet/docs/cards/koreone_black_series_batch3_issuance_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    output_data = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "batch": "Batch 3",
        "total_cards": len(RECIPIENTS),
        "issued": issued,
        "failed": failed,
        "results": results
    }
    
    with open(output_file, 'w') as f:
        json.dump(output_data, f, indent=2)
    
    print(f"📄 Results saved to: {output_file}")
    print()
    
    if failed == 0:
        print("✅ All cards issued successfully!")
    else:
        print(f"⚠️  {failed} card(s) failed. Please review errors above.")

if __name__ == "__main__":
    main()
