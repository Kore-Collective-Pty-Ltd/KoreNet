#!/usr/bin/env python3
"""
PRODUCTION EXECUTION - 1M GBP to Z. Sheikh via Wise API
Direct Wise API execution with Vale bridge documentation
"""
import requests
import json
import time
from datetime import datetime, timezone
import uuid

# Wise Production API Token
WISE_API_TOKEN = "98b819fc-c185-4a69-ab95-08eb5737dcf7"
WISE_API_BASE = "https://api.wise.com"

# Z. Sheikh Beneficiary Details
BENEFICIARY = {
    "name": "ZAHEER SHEIKH",
    "sort_code": "23-08-01",
    "account_number": "92461400",
    "iban": "GB13TRWI23080192461400",
    "bank": "Wise Payments Limited",
    "swift": "TRWIGB2LXXX",
    "address": "1st Floor, Worship Square, 65 Clifton Street",
    "city": "London",
    "postal_code": "EC2A 4JE",
    "country": "GB"
}

# Transfer Details
TRANSFER_AMOUNT = 1000000.00
TRANSFER_CURRENCY = "GBP"

def execute_wise_production_transfer():
    """Execute production 1M GBP transfer via Wise API"""
    
    print("=" * 80)
    print("PRODUCTION EXECUTION - Z. SHEIKH 1M GBP WISE TRANSFER")
    print("=" * 80)
    
    kore_id = f"{datetime.now(timezone.utc).strftime('%m%d%H%M')}/{uuid.uuid4()}"
    transfer_id = f"VALE-WISE-ZSHEIKH-PROD-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    
    print(f"\n🆔 Transfer ID: {transfer_id}")
    print(f"🔗 KoreID: {kore_id}")
    print(f"👤 Beneficiary: {BENEFICIARY['name']}")
    print(f"💰 Amount: £{TRANSFER_AMOUNT:,.2f} {TRANSFER_CURRENCY}")
    print(f"🏦 Bank: {BENEFICIARY['bank']}")
    print(f"📋 IBAN: {BENEFICIARY['iban']}")
    print(f"🌉 Bridge: Vale → BOC → Wise")
    print()
    
    headers = {
        "Authorization": f"Bearer {WISE_API_TOKEN}",
        "Content-Type": "application/json",
        "User-Agent": "KoreNet-ZSheikh-Vale-Transfer/1.0"
    }
    
    # Step 1: Get Profile
    print("🔄 Step 1: Getting Wise profile...")
    try:
        profile_resp = requests.get(
            f"{WISE_API_BASE}/v1/profiles",
            headers=headers,
            timeout=30
        )
        
        if profile_resp.status_code != 200:
            print(f"❌ Failed to get profile: {profile_resp.status_code}")
            print(f"   Response: {profile_resp.text}")
            return None
        
        profiles = profile_resp.json()
        if not profiles:
            print("❌ No profiles found")
            return None
        
        profile_id = profiles[0]['id']
        print(f"✅ Profile ID: {profile_id}")
        
    except Exception as e:
        print(f"❌ Error getting profile: {e}")
        return None
    
    # Step 2: Create or get recipient
    print("\n🔄 Step 2: Creating recipient for Z. Sheikh...")
    try:
        recipient_payload = {
            "currency": TRANSFER_CURRENCY,
            "type": "sort_code",
            "profile": profile_id,
            "accountHolderName": BENEFICIARY['name'],
            "legalType": "PRIVATE",
            "details": {
                "sortCode": BENEFICIARY['sort_code'].replace('-', ''),
                "accountNumber": BENEFICIARY['account_number']
            }
        }
        
        recipient_resp = requests.post(
            f"{WISE_API_BASE}/v1/accounts",
            json=recipient_payload,
            headers=headers,
            timeout=60
        )
        
        if recipient_resp.status_code not in [200, 201]:
            print(f"❌ Failed to create recipient: {recipient_resp.status_code}")
            print(f"   Response: {recipient_resp.text}")
            return None
        
        recipient = recipient_resp.json()
        recipient_id = recipient['id']
        print(f"✅ Recipient ID: {recipient_id}")
        
    except Exception as e:
        print(f"❌ Error creating recipient: {e}")
        return None
    
    # Step 3: Create quote
    print("\n🔄 Step 3: Creating quote for £1M...")
    try:
        quote_payload = {
            "profile": profile_id,
            "source": TRANSFER_CURRENCY,
            "target": TRANSFER_CURRENCY,
            "sourceAmount": TRANSFER_AMOUNT,
            "type": "BALANCE_PAYOUT",
            "rateType": "FIXED"
        }
        
        quote_resp = requests.post(
            f"{WISE_API_BASE}/v1/quotes",
            json=quote_payload,
            headers=headers,
            timeout=60
        )
        
        if quote_resp.status_code not in [200, 201]:
            print(f"❌ Failed to create quote: {quote_resp.status_code}")
            print(f"   Response: {quote_resp.text}")
            return None
        
        quote = quote_resp.json()
        quote_id = quote['id']
        print(f"✅ Quote ID: {quote_id}")
        print(f"   Amount: £{quote.get('sourceAmount', TRANSFER_AMOUNT):,.2f}")
        
    except Exception as e:
        print(f"❌ Error creating quote: {e}")
        return None
    
    # Step 4: Create transfer
    print("\n🔄 Step 4: Creating transfer...")
    try:
        transfer_payload = {
            "targetAccount": recipient_id,
            "quote": quote_id,
            "customerTransactionId": str(uuid.uuid4()),
            "details": {
                "reference": f"Vale Bridge Payment - KoreID: {kore_id}",
                "sourceOfFunds": "verification.source.of.funds.other",
                "transferPurpose": "verification.transfers.purpose.other"
            }
        }
        
        transfer_resp = requests.post(
            f"{WISE_API_BASE}/v1/transfers",
            json=transfer_payload,
            headers=headers,
            timeout=60
        )
        
        if transfer_resp.status_code not in [200, 201]:
            print(f"❌ Failed to create transfer: {transfer_resp.status_code}")
            print(f"   Response: {transfer_resp.text}")
            return None
        
        transfer = transfer_resp.json()
        wise_transfer_id = transfer['id']
        print(f"✅ Transfer ID: {wise_transfer_id}")
        print(f"   Status: {transfer.get('status')}")
        
    except Exception as e:
        print(f"❌ Error creating transfer: {e}")
        return None
    
    # Step 5: Fund transfer
    print("\n🔄 Step 5: Funding transfer from balance...")
    try:
        fund_payload = {
            "type": "BALANCE"
        }
        
        fund_resp = requests.post(
            f"{WISE_API_BASE}/v3/profiles/{profile_id}/transfers/{wise_transfer_id}/payments",
            json=fund_payload,
            headers=headers,
            timeout=60
        )
        
        if fund_resp.status_code not in [200, 201]:
            print(f"❌ Failed to fund transfer: {fund_resp.status_code}")
            print(f"   Response: {fund_resp.text}")
            return None
        
        payment = fund_resp.json()
        print(f"✅ Payment initiated")
        print(f"   Status: {payment.get('status')}")
        
    except Exception as e:
        print(f"❌ Error funding transfer: {e}")
        return None
    
    # Save result
    result = {
        "success": True,
        "transfer_id": transfer_id,
        "kore_id": kore_id,
        "wise_transfer_id": wise_transfer_id,
        "quote_id": quote_id,
        "recipient_id": recipient_id,
        "profile_id": profile_id,
        "amount": TRANSFER_AMOUNT,
        "currency": TRANSFER_CURRENCY,
        "beneficiary": BENEFICIARY,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "EXECUTED"
    }
    
    output_file = f"zsheikh_1m_gbp_production_result_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, 'w') as f:
        json.dump(result, f, indent=2)
    
    print("\n" + "=" * 80)
    print("🎉 PRODUCTION TRANSFER EXECUTED SUCCESSFULLY!")
    print("=" * 80)
    print(f"✅ £1,000,000.00 GBP sent to {BENEFICIARY['name']}")
    print(f"✅ Wise Transfer ID: {wise_transfer_id}")
    print(f"✅ KoreID: {kore_id}")
    print(f"✅ Transfer ID: {transfer_id}")
    print(f"✅ Result saved: {output_file}")
    print("=" * 80)
    
    return result

if __name__ == "__main__":
    result = execute_wise_production_transfer()
    exit(0 if result else 1)
