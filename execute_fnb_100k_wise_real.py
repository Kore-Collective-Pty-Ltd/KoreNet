#!/usr/bin/env python3
"""
Execute REAL 100K ZAR transfer to FNB via Wise API
This uses actual Wise Business API credentials from Azure Key Vault
"""

import os
import json
import uuid
import requests
from datetime import datetime, timezone

# Load credentials from env file
with open('/tmp/wise_creds.env', 'r') as f:
    for line in f:
        if '=' in line:
            key, value = line.strip().split('=', 1)
            os.environ[key] = value

WISE_API_TOKEN = os.environ.get('WISE_API_TOKEN', '')
WISE_PROFILE_ID = os.environ.get('WISE_PROFILE_ID', '')

# Payment details - FNB 100K ZAR
BENEFICIARY = "Ambient Morrison Connect"
ACCOUNT = "63137403232"
BANK = "First National Bank"
SWIFT = "FIRNZAJJ"
BRANCH_CODE = "250655"
AMOUNT = 100000
CURRENCY = "ZAR"

# Wise API base URL (production)
WISE_API_URL = "https://api.transferwise.com"

def main():
    print("=" * 80)
    print("REAL 100K ZAR FNB TRANSFER VIA WISE API")
    print("=" * 80)
    
    now = datetime.now(timezone.utc)
    transfer_id = f"WISE-FNB-100K-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
    
    print(f"\nTransfer ID: {transfer_id}")
    print(f"Amount: {CURRENCY} {AMOUNT:,.2f}")
    print(f"Beneficiary: {BENEFICIARY}")
    print(f"Account: {ACCOUNT}")
    print(f"Bank: {BANK} ({SWIFT})")
    print(f"Branch Code: {BRANCH_CODE}")
    
    print(f"\nWise API Token: {WISE_API_TOKEN[:20]}...")
    print(f"Wise Profile ID: {WISE_PROFILE_ID}")
    
    headers = {
        "Authorization": f"Bearer {WISE_API_TOKEN}",
        "Content-Type": "application/json"
    }
    
    # Step 1: Get profiles to find the correct profile ID
    print("\n" + "=" * 60)
    print("Step 1: Getting Wise profiles...")
    print("=" * 60)
    
    try:
        profiles_response = requests.get(
            f"{WISE_API_URL}/v1/profiles",
            headers=headers,
            timeout=30
        )
        print(f"Profiles response status: {profiles_response.status_code}")
        print(f"Profiles response: {profiles_response.text[:500]}")
        
        if profiles_response.status_code == 200:
            profiles = profiles_response.json()
            if profiles:
                # Use the first business profile or personal profile
                profile_id = None
                for p in profiles:
                    if p.get('type') == 'business':
                        profile_id = p['id']
                        print(f"Using business profile: {profile_id}")
                        break
                if not profile_id and profiles:
                    profile_id = profiles[0]['id']
                    print(f"Using profile: {profile_id}")
            else:
                print("No profiles found")
                profile_id = None
        else:
            print(f"Failed to get profiles: {profiles_response.text}")
            profile_id = None
            
    except Exception as e:
        print(f"Error getting profiles: {e}")
        profile_id = None
    
    if not profile_id:
        print("\nCannot proceed without a valid profile ID")
        return None
    
    # Step 2: Create a quote for ZAR transfer
    print("\n" + "=" * 60)
    print("Step 2: Creating quote for ZAR transfer...")
    print("=" * 60)
    
    quote_payload = {
        "sourceCurrency": "ZAR",
        "targetCurrency": "ZAR",
        "sourceAmount": AMOUNT,
        "profile": profile_id,
        "payOut": "BANK_TRANSFER"
    }
    
    try:
        quote_response = requests.post(
            f"{WISE_API_URL}/v2/quotes",
            headers=headers,
            json=quote_payload,
            timeout=30
        )
        print(f"Quote response status: {quote_response.status_code}")
        print(f"Quote response: {quote_response.text[:500]}")
        
        if quote_response.status_code in [200, 201]:
            quote = quote_response.json()
            quote_id = quote.get('id')
            print(f"Quote ID: {quote_id}")
        else:
            print(f"Failed to create quote: {quote_response.text}")
            quote_id = None
            
    except Exception as e:
        print(f"Error creating quote: {e}")
        quote_id = None
    
    if not quote_id:
        print("\nCannot proceed without a valid quote")
        return None
    
    # Step 3: Create recipient account
    print("\n" + "=" * 60)
    print("Step 3: Creating recipient account...")
    print("=" * 60)
    
    recipient_payload = {
        "currency": "ZAR",
        "type": "southafrica",
        "profile": profile_id,
        "accountHolderName": BENEFICIARY,
        "details": {
            "legalType": "BUSINESS",
            "accountNumber": ACCOUNT,
            "swiftCode": SWIFT
        }
    }
    
    try:
        recipient_response = requests.post(
            f"{WISE_API_URL}/v1/accounts",
            headers=headers,
            json=recipient_payload,
            timeout=30
        )
        print(f"Recipient response status: {recipient_response.status_code}")
        print(f"Recipient response: {recipient_response.text[:500]}")
        
        if recipient_response.status_code in [200, 201]:
            recipient = recipient_response.json()
            recipient_id = recipient.get('id')
            print(f"Recipient ID: {recipient_id}")
        else:
            print(f"Failed to create recipient: {recipient_response.text}")
            recipient_id = None
            
    except Exception as e:
        print(f"Error creating recipient: {e}")
        recipient_id = None
    
    if not recipient_id:
        print("\nCannot proceed without a valid recipient")
        return None
    
    # Step 4: Create transfer
    print("\n" + "=" * 60)
    print("Step 4: Creating transfer...")
    print("=" * 60)
    
    transfer_payload = {
        "targetAccount": recipient_id,
        "quoteUuid": quote_id,
        "customerTransactionId": transfer_id,
        "details": {
            "reference": f"KORENET-FNB-100K/{transfer_id[:20]}",
            "transferPurpose": "verification.transfers.purpose.pay.bills",
            "sourceOfFunds": "verification.source.of.funds.other"
        }
    }
    
    try:
        transfer_response = requests.post(
            f"{WISE_API_URL}/v1/transfers",
            headers=headers,
            json=transfer_payload,
            timeout=30
        )
        print(f"Transfer response status: {transfer_response.status_code}")
        print(f"Transfer response: {transfer_response.text}")
        
        if transfer_response.status_code in [200, 201]:
            transfer = transfer_response.json()
            wise_transfer_id = transfer.get('id')
            print(f"\n*** TRANSFER CREATED ***")
            print(f"Wise Transfer ID: {wise_transfer_id}")
            print(f"Status: {transfer.get('status')}")
            
            # Save result
            result = {
                "success": True,
                "transfer_id": transfer_id,
                "wise_transfer_id": wise_transfer_id,
                "status": transfer.get('status'),
                "amount": AMOUNT,
                "currency": CURRENCY,
                "beneficiary": BENEFICIARY,
                "account": ACCOUNT,
                "bank": BANK,
                "timestamp": now.isoformat(),
                "wise_response": transfer
            }
            
            with open(f"fnb_100k_output/wise_real_transfer_{now.strftime('%Y%m%d_%H%M%S')}.json", 'w') as f:
                json.dump(result, f, indent=2)
            
            return result
        else:
            print(f"Failed to create transfer: {transfer_response.text}")
            return None
            
    except Exception as e:
        print(f"Error creating transfer: {e}")
        return None

if __name__ == "__main__":
    import os
    os.makedirs("fnb_100k_output", exist_ok=True)
    result = main()
    if result:
        print("\n" + "=" * 80)
        print("TRANSFER CREATED SUCCESSFULLY")
        print("=" * 80)
    else:
        print("\n" + "=" * 80)
        print("TRANSFER FAILED - See errors above")
        print("=" * 80)
