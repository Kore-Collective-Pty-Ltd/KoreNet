<<<<<<< HEAD
#!/usr/bin/env python3
"""
Execute $150M USD FIToFI Customer Credit Transfer
Real settlement between KORENETVXXX and CHASUS33XXX
"""

import requests
import json
import datetime
from decimal import Decimal

KORENET_API_BASE = "https://api.korenet.cloud/api"
SETTLEMENT_ENDPOINT = f"{KORENET_API_BASE}/api/transfer/vault-to-bank"

SETTLEMENT_DATA = {
    "messageId": "KORENET-SETTLEMENT-20250812",
    "instructionId": "KORE-INF01-150MUSD",
    "amount": 150000000.00,  # $150M USD
    "currency": "USD",
    "debtorBIC": "KORENETVXXX",
    "creditorBIC": "CHASUS33XXX",
    "creationDateTime": "2025-08-12T14:05:00Z",
    "priority": "HIGH",
    "settlementRail": "SWIFT"
}

def execute_settlement():
    """Execute the real $150M USD settlement"""
    print("🚨 EXECUTING REAL $150M USD SETTLEMENT 🚨")
    print(f"From: {SETTLEMENT_DATA['debtorBIC']}")
    print(f"To: {SETTLEMENT_DATA['creditorBIC']}")
    print(f"Amount: ${SETTLEMENT_DATA['amount']:,.2f} {SETTLEMENT_DATA['currency']}")
    print(f"Message ID: {SETTLEMENT_DATA['messageId']}")
    print(f"Instruction ID: {SETTLEMENT_DATA['instructionId']}")
    print("-" * 60)
    
    settlement_request = {
        "transferKoreId": f"KORE-{datetime.datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
        "amount": SETTLEMENT_DATA["amount"],
        "currency": SETTLEMENT_DATA["currency"],
        "beneficiaryName": "Chase Bank USA",
        "beneficiaryAccount": "INSTITUTIONAL-SETTLEMENT",
        "beneficiaryBIC": SETTLEMENT_DATA["creditorBIC"],
        "reference": SETTLEMENT_DATA["instructionId"],
        "priority": SETTLEMENT_DATA["priority"],
        "settlementRail": SETTLEMENT_DATA["settlementRail"],
        "messageId": SETTLEMENT_DATA["messageId"]
    }
    
    try:
        print("Sending settlement request to KoreNet API...")
        response = requests.post(
            SETTLEMENT_ENDPOINT,
            json=settlement_request,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        
        print(f"Response Status: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ SETTLEMENT INITIATED SUCCESSFULLY")
            print(f"Settlement KoreID: {result.get('settlementKoreId', 'N/A')}")
            print(f"MT103 Reference: {result.get('mt103Reference', 'N/A')}")
            print(f"Status: {result.get('status', 'N/A')}")
            print(f"Estimated Completion: {result.get('estimatedCompletion', 'N/A')}")
            return result
        else:
            print(f"❌ SETTLEMENT FAILED - HTTP {response.status_code}")
            print(f"Response: {response.text}")
            return None
            
    except requests.exceptions.RequestException as e:
        print(f"❌ CONNECTION ERROR: {e}")
        return None
    except Exception as e:
        print(f"❌ UNEXPECTED ERROR: {e}")
        return None

if __name__ == "__main__":
    result = execute_settlement()
    if result:
        print("\n🎯 REAL $150M USD SETTLEMENT EXECUTION COMPLETE")
        print("Settlement processing through SWIFT network...")
    else:
        print("\n💥 SETTLEMENT EXECUTION FAILED")
        print("Please check KoreNet API logs for details")
||||||| merged common ancestors
=======
#!/usr/bin/env python3
"""
Execute $150M USD FIToFI Customer Credit Transfer
Real settlement between KORENETVXXX and CHASUS33XXX
"""

import requests
import json
import datetime
from decimal import Decimal

import os
KORENET_API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
if os.getenv("ENVIRONMENT") == "development":
    KORENET_API_BASE = "http://localhost:8081/api"
SETTLEMENT_ENDPOINT = f"{KORENET_API_BASE}/transfer/vault-to-bank"

SETTLEMENT_DATA = {
    "messageId": "KORENET-SETTLEMENT-20250812",
    "instructionId": "KORE-INF01-150MUSD",
    "amount": 150000000.00,  # $150M USD
    "currency": "USD",
    "debtorBIC": "KORENETVXXX",
    "creditorBIC": "CHASUS33XXX",
    "creationDateTime": "2025-08-12T14:05:00Z",
    "priority": "HIGH",
    "settlementRail": "SWIFT"
}

def execute_settlement():
    """Execute the real $150M USD settlement"""
    print("🚨 EXECUTING REAL $150M USD SETTLEMENT 🚨")
    print(f"From: {SETTLEMENT_DATA['debtorBIC']}")
    print(f"To: {SETTLEMENT_DATA['creditorBIC']}")
    print(f"Amount: ${SETTLEMENT_DATA['amount']:,.2f} {SETTLEMENT_DATA['currency']}")
    print(f"Message ID: {SETTLEMENT_DATA['messageId']}")
    print(f"Instruction ID: {SETTLEMENT_DATA['instructionId']}")
    print("-" * 60)
    
    settlement_request = {
        "transferKoreId": f"KORE-{datetime.datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
        "amount": SETTLEMENT_DATA["amount"],
        "currency": SETTLEMENT_DATA["currency"],
        "beneficiaryName": "Chase Bank USA",
        "beneficiaryAccount": "INSTITUTIONAL-SETTLEMENT",
        "beneficiaryBIC": SETTLEMENT_DATA["creditorBIC"],
        "reference": SETTLEMENT_DATA["instructionId"],
        "priority": SETTLEMENT_DATA["priority"],
        "settlementRail": SETTLEMENT_DATA["settlementRail"],
        "messageId": SETTLEMENT_DATA["messageId"]
    }
    
    try:
        print("Sending settlement request to KoreNet API...")
        response = requests.post(
            SETTLEMENT_ENDPOINT,
            json=settlement_request,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        
        print(f"Response Status: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ SETTLEMENT INITIATED SUCCESSFULLY")
            print(f"Settlement KoreID: {result.get('settlementKoreId', 'N/A')}")
            print(f"MT103 Reference: {result.get('mt103Reference', 'N/A')}")
            print(f"Status: {result.get('status', 'N/A')}")
            print(f"Estimated Completion: {result.get('estimatedCompletion', 'N/A')}")
            return result
        else:
            print(f"❌ SETTLEMENT FAILED - HTTP {response.status_code}")
            print(f"Response: {response.text}")
            return None
            
    except requests.exceptions.RequestException as e:
        print(f"❌ CONNECTION ERROR: {e}")
        return None
    except Exception as e:
        print(f"❌ UNEXPECTED ERROR: {e}")
        return None

if __name__ == "__main__":
    result = execute_settlement()
    if result:
        print("\n🎯 REAL $150M USD SETTLEMENT EXECUTION COMPLETE")
        print("Settlement processing through SWIFT network...")
    else:
        print("\n💥 SETTLEMENT EXECUTION FAILED")
        print("Please check KoreNet API logs for details")
>>>>>>> origin/main
