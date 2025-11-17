#!/usr/bin/env python3
"""
Issue KoreOne Global Black Cards (Black Series) - Batch 2
Recipients: Thabiso M Mokoena, Eugene Joubert, Promise Ncube, Lwandisa Princess Majali
"""

import requests
import json
import os
from datetime import datetime

API_BASE_URL = "https://korecard.korenet.cloud"
JWT_TOKEN = os.getenv("JWT_TOKEN", "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJzdXBlcmFkbWluIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwicm9sZXMiOiJrb3JldmF1bHQud3JpdGUsdHJhbnNmZXJzLnJlYWQsdHJhbnNmZXJzLndyaXRlLHZhdWx0X2FkbWluOmFjY2VzcyIsImlzcyI6ImtvcmVuZXQuY2xvdWQiLCJhdWQiOiJhcGkua29yZW5ldC5jbG91ZCIsImV4cCI6MTc2MzQ2NTEzOSwiaWF0IjoxNzYzMzc4NzM5fQ.5KexTcaFv_fjt9cnXgPrLkDDtiwfiTkCl9596UyAMOQ")

RECIPIENTS = [
    {"name": "Thabiso M Mokoena", "email": "thabiso.mokoena@korenet.cloud"},
    {"name": "Eugene Joubert", "email": "eugene.joubert@korenet.cloud"},
    {"name": "Promise Ncube", "email": "promise.ncube@korenet.cloud"},
    {"name": "Lwandisa Princess Majali", "email": "lwandisa.majali@korenet.cloud"}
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
            "issuedAt": datetime.utcnow().isoformat(),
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
    print("KoreOne Global Black Card (Black Series) - Production Issuance - Batch 2")
    print("=" * 80)
    print()
    print(f"📋 Issuing cards to {len(RECIPIENTS)} recipients...")
    print()
    
    results = []
    successful = 0
    failed = 0
    
    for idx, recipient in enumerate(RECIPIENTS, 1):
        print(f"[{idx}/{len(RECIPIENTS)}] Issuing card to {recipient['name']}...")
        result = issue_physical_card(recipient['name'], recipient['email'], JWT_TOKEN)
        results.append(result)
        
        if result['success']:
            successful += 1
            card_data = result['data']
            print(f"  ✅ Success! Card ID: {card_data['cardKoreId']}")
            print(f"     Last 4: {card_data['last4']}")
            print(f"     Status: {card_data['status']}")
        else:
            failed += 1
            print(f"  ❌ Failed: {result['error']}")
        print()
    
    print("=" * 80)
    print("Issuance Summary")
    print("=" * 80)
    print(f"✅ Successful: {successful}/{len(RECIPIENTS)}")
    print(f"❌ Failed: {failed}/{len(RECIPIENTS)}")
    print()
    
    if successful > 0:
        print("Successfully issued cards:")
        for result in results:
            if result['success']:
                print(f"  • {result['recipient']}: {result['data']['cardKoreId']}")
    
    if failed > 0:
        print()
        print("Failed issuances:")
        for result in results:
            if not result['success']:
                print(f"  • {result['recipient']}: {result['error']}")
    
    # Save results
    output_file = f"/home/ubuntu/repos/KoreNet/docs/cards/koreone_black_series_batch2_issuance_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
    output_data = {
        "issuance_date": datetime.utcnow().isoformat(),
        "product": "KoreOne Global Black Card (Black Series)",
        "batch": 2,
        "total_recipients": len(RECIPIENTS),
        "successful": successful,
        "failed": failed,
        "results": results
    }
    
    with open(output_file, 'w') as f:
        json.dump(output_data, f, indent=2)
    
    print()
    print(f"📄 Results saved to: {output_file}")
    print()
    
    if failed == 0:
        print("✅ All cards issued successfully!")
    else:
        print(f"⚠️  {failed} card(s) failed to issue. Please review errors above.")

if __name__ == "__main__":
    main()
