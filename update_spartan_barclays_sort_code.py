#!/usr/bin/env python3
"""
Update Spartan Global Barclays account with Churchill Place sort code and recalculated IBAN.

Updates:
- Sort code: 200000 → 201806 (20-18-06 - Barclays Churchill Place Corporate Banking)
- IBAN: GB20BARC20000042622661 → GB15BARC20180642622661 (recalculated with mod-97)
- Account number: 42622661 (unchanged)
- Status: PROVISIONAL - pending Barclays RM confirmation
"""

import os
import sys
import requests
import json
from datetime import datetime

# Configuration
API_URL = "https://api.korenet.cloud/api/VaultPairing/pair-and-initialize"
VAULT_ID = "BARC-INSTITUTIONAL-7C2D4E6F"
NEW_SORT_CODE = "201806"
NEW_IBAN = "GB15BARC20180642622661"
ACCOUNT_NUMBER = "42622661"

JWT_TOKEN = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")

if not JWT_TOKEN:
    print("ERROR: JWT token not found in environment")
    print("Please set: export KORENET_PROD_TOKEN=<your-token>")
    sys.exit(1)

def update_account_details():
    """Update Spartan Global Barclays account with new sort code and IBAN"""
    print(f"\n{'='*80}")
    print(f"Updating Spartan Global Barclays Account - Sort Code & IBAN")
    print(f"{'='*80}\n")
    
    print(f"📋 Previous Details:")
    print(f"   Sort Code: 200000 (20-00-00) - Barclays Head Office (placeholder)")
    print(f"   IBAN: GB20BARC20000042622661 (INVALID)")
    
    print(f"\n📋 Updated Details:")
    print(f"   Sort Code: {NEW_SORT_CODE} (20-18-06) - Barclays Churchill Place Corporate Banking")
    print(f"   IBAN: {NEW_IBAN} (VALID)")
    print(f"   Account Number: {ACCOUNT_NUMBER}")
    print(f"   Status: PROVISIONAL - Pending Barclays RM confirmation\n")
    
    payload = {
        "vaultId": VAULT_ID,
        "bankName": "Barclays Plc London",
        "swiftCode": "BARCGB22",
        "routingNumber": NEW_SORT_CODE,
        "accountNumber": ACCOUNT_NUMBER,
        "iban": NEW_IBAN,
        "authorizedSigners": ["Craig Ard", "Spartan Global Inc"],
        "jurisdiction": "Barclays",
        "enableStp": True,
        "enableEscrow": True,
        "enableLedgerSync": True,
        "enableUniversalSettlement": True,
        "enableBlockchain": True,
        "enableRouter": True,
        "enableKoreNow": True,
        "enableKoreNation": True,
        "enableOrchestrator": True,
        "enableOracle": True,
        "enableSettlement": True,
        "enableTreasury": True,
        "enableGovernance": True,
        "enableCompliance": True,
        "enableAiMl": True,
        "enableMilitaryGrade": True
    }
    
    headers = {
        "Authorization": f"Bearer {JWT_TOKEN}",
        "Content-Type": "application/json"
    }
    
    try:
        print(f"📡 Calling API: {API_URL}")
        print(f"🔐 Authentication: JWT Bearer")
        print(f"🏦 Vault: {VAULT_ID}\n")
        
        response = requests.post(API_URL, json=payload, headers=headers, timeout=30)
        
        print(f"📊 Response Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Account updated successfully!")
            print(f"\n📋 Updated Account Details:")
            print(json.dumps(result, indent=2))
            return result
        else:
            print(f"❌ API Error: {response.status_code}")
            print(f"Response: {response.text}")
            return None
            
    except Exception as ex:
        print(f"❌ Error updating account: {ex}")
        return None

if __name__ == "__main__":
    result = update_account_details()
    
    if result:
        print(f"\n{'='*80}")
        print(f"✅ Spartan Global Barclays account updated successfully")
        print(f"{'='*80}")
        sys.exit(0)
    else:
        print(f"\n{'='*80}")
        print(f"❌ Failed to update account - manual database update required")
        print(f"{'='*80}")
        sys.exit(1)
