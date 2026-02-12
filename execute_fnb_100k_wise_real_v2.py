#!/usr/bin/env python3
"""
Execute REAL 100K ZAR transfer to FNB via Wise API - v2
Fixed customerTransactionId format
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
    print("REAL 100K ZAR FNB TRANSFER VIA WISE API - v2")
    print("=" * 80)
    
    now = datetime.now(timezone.utc)
    # Use UUID format for customerTransactionId (Wise requires UUID)
    customer_tx_id = str(uuid.uuid4())
    
    print(f"\nCustomer Transaction ID: {customer_tx_id}")
    print(f"Amount: {CURRENCY} {AMOUNT:,.2f}")
    print(f"Beneficiary: {BENEFICIARY}")
    print(f"Account: {ACCOUNT}")
    print(f"Bank: {BANK} ({SWIFT})")
    
    headers = {
        "Authorization": f"Bearer {WISE_API_TOKEN}",
        "Content-Type": "application/json"
    }
    
    # Use the profile ID we found
    profile_id = 70201339  # Business profile from previous run
    recipient_id = 1276893708  # Recipient we created
    
    print(f"\nUsing Profile ID: {profile_id}")
    print(f"Using Recipient ID: {recipient_id}")
    
    # Step 1: Create a new quote
    print("\n" + "=" * 60)
    print("Step 1: Creating quote for ZAR transfer...")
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
        
        if quote_response.status_code in [200, 201]:
            quote = quote_response.json()
            quote_id = quote.get('id')
            print(f"Quote ID: {quote_id}")
            print(f"Fee: {quote.get('paymentOptions', [{}])[0].get('fee', {})}")
        else:
            print(f"Failed to create quote: {quote_response.text}")
            return None
            
    except Exception as e:
        print(f"Error creating quote: {e}")
        return None
    
    # Step 2: Create transfer with UUID format
    print("\n" + "=" * 60)
    print("Step 2: Creating transfer...")
    print("=" * 60)
    
    transfer_payload = {
        "targetAccount": recipient_id,
        "quoteUuid": quote_id,
        "customerTransactionId": customer_tx_id,
        "details": {
            "reference": "KORENET FNB 100K",
            "transferPurpose": "verification.transfers.purpose.pay.bills",
            "sourceOfFunds": "verification.source.of.funds.other"
        }
    }
    
    print(f"Transfer payload: {json.dumps(transfer_payload, indent=2)}")
    
    try:
        transfer_response = requests.post(
            f"{WISE_API_URL}/v1/transfers",
            headers=headers,
            json=transfer_payload,
            timeout=30
        )
        print(f"\nTransfer response status: {transfer_response.status_code}")
        print(f"Transfer response: {transfer_response.text}")
        
        if transfer_response.status_code in [200, 201]:
            transfer = transfer_response.json()
            wise_transfer_id = transfer.get('id')
            print(f"\n*** TRANSFER CREATED ***")
            print(f"Wise Transfer ID: {wise_transfer_id}")
            print(f"Status: {transfer.get('status')}")
            
            # Step 3: Fund the transfer (if balance available)
            print("\n" + "=" * 60)
            print("Step 3: Funding the transfer...")
            print("=" * 60)
            
            fund_payload = {
                "type": "BALANCE"
            }
            
            fund_response = requests.post(
                f"{WISE_API_URL}/v3/profiles/{profile_id}/transfers/{wise_transfer_id}/payments",
                headers=headers,
                json=fund_payload,
                timeout=30
            )
            print(f"Fund response status: {fund_response.status_code}")
            print(f"Fund response: {fund_response.text}")
            
            # Save result
            result = {
                "success": True,
                "customer_transaction_id": customer_tx_id,
                "wise_transfer_id": wise_transfer_id,
                "status": transfer.get('status'),
                "amount": AMOUNT,
                "currency": CURRENCY,
                "beneficiary": BENEFICIARY,
                "account": ACCOUNT,
                "bank": BANK,
                "timestamp": now.isoformat(),
                "wise_response": transfer,
                "fund_response": fund_response.json() if fund_response.status_code in [200, 201] else fund_response.text
            }
            
            os.makedirs("fnb_100k_output", exist_ok=True)
            with open(f"fnb_100k_output/wise_real_transfer_{now.strftime('%Y%m%d_%H%M%S')}.json", 'w') as f:
                json.dump(result, f, indent=2)
            
            print(f"\nResult saved to fnb_100k_output/wise_real_transfer_{now.strftime('%Y%m%d_%H%M%S')}.json")
            
            return result
        else:
            print(f"Failed to create transfer: {transfer_response.text}")
            return None
            
    except Exception as e:
        print(f"Error creating transfer: {e}")
        return None

if __name__ == "__main__":
    result = main()
    if result:
        print("\n" + "=" * 80)
        print("TRANSFER CREATED SUCCESSFULLY")
        print("=" * 80)
    else:
        print("\n" + "=" * 80)
        print("TRANSFER FAILED - See errors above")
        print("=" * 80)
