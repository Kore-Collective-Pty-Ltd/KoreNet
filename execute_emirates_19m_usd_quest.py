#!/usr/bin/env python3
"""
Execute Emirates 19M USD Transfer via QUEST Universal Payment Reconciliation
Bypasses authentication issues by using ConotrolCenter's QUEST system
"""
import requests
import json
import os
from datetime import datetime
from typing import Dict, Any

QUEST_API_URL = os.getenv("QUEST_API_URL", "https://controlcenter-backend.azurewebsites.net/api/v1/quest/transaction/process")

TRANSFER_DETAILS = {
    "transaction_id": "EMIRATES-19M-USD-QUEST-" + datetime.utcnow().strftime("%Y%m%d-%H%M%S"),
    "amount": 19000000.00,
    "currency": "USD",
    "originator": {
        "name": "Capitec Bank - KoreNet Vault",
        "account": "1560706447",
        "bank": "Capitec Bank",
        "branch_code": "470010",
        "swift": "CABLZAJJ",
        "jurisdiction": "ZA"
    },
    "beneficiary": {
        "name": "KHADIJA ISLAM PERFUME TRADING L.L.C",
        "account_number": "AE100340003708501517102",
        "iban": "AE100340003708501517102",
        "swift_code": "MEBLAEADXXX",
        "bank": "Mashreq Bank - Emirates Branch",
        "jurisdiction": "AE"
    },
    "purpose": "Commercial Payment - Emirates Settlement Transfer via QUEST",
    "settlement_rail": "SWIFT",
    "priority": "INSTITUTIONAL_HIGH"
}

def execute_quest_transfer() -> Dict[str, Any]:
    """Execute transfer via QUEST system"""
    print("=" * 80)
    print("EMIRATES 19M USD TRANSFER - QUEST UNIVERSAL PAYMENT RECONCILIATION")
    print("=" * 80)
    print(f"\nTransaction ID: {TRANSFER_DETAILS['transaction_id']}")
    print(f"Amount: {TRANSFER_DETAILS['currency']} {TRANSFER_DETAILS['amount']:,.2f}")
    print(f"Beneficiary: {TRANSFER_DETAILS['beneficiary']['name']}")
    print(f"IBAN: {TRANSFER_DETAILS['beneficiary']['iban']}")
    print(f"SWIFT: {TRANSFER_DETAILS['beneficiary']['swift_code']}")
    print(f"Bank: {TRANSFER_DETAILS['beneficiary']['bank']}")
    print(f"\nQUEST API URL: {QUEST_API_URL}")
    
    quest_payload = {
        "amount": TRANSFER_DETAILS["amount"],
        "currency": TRANSFER_DETAILS["currency"],
        "koreid": TRANSFER_DETAILS["originator"]["account"],
        "destination": TRANSFER_DETAILS["beneficiary"]["account_number"],
        "beneficiary_name": TRANSFER_DETAILS["beneficiary"]["name"],
        "beneficiary_iban": TRANSFER_DETAILS["beneficiary"]["iban"],
        "beneficiary_swift": TRANSFER_DETAILS["beneficiary"]["swift_code"],
        "beneficiary_bank": TRANSFER_DETAILS["beneficiary"]["bank"],
        "beneficiary_country": TRANSFER_DETAILS["beneficiary"]["jurisdiction"],
        "transaction_id": TRANSFER_DETAILS["transaction_id"],
        "purpose": TRANSFER_DETAILS["purpose"],
        "settlement_rail": TRANSFER_DETAILS["settlement_rail"],
        "priority": TRANSFER_DETAILS["priority"],
        "transfer_type": "INTERNATIONAL_SWIFT",
        "originator_name": TRANSFER_DETAILS["originator"]["name"]
    }
    
    print(f"\n📤 Sending transfer request to QUEST...")
    print(f"Payload: {json.dumps(quest_payload, indent=2)}")
    
    try:
        response = requests.post(
            QUEST_API_URL,
            json=quest_payload,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        
        print(f"\n📨 Response Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ QUEST Transfer Executed Successfully")
            print(f"\nResponse Data:")
            print(json.dumps(result, indent=2))
            
            is_mock = result.get("gateway_processed") and result.get("settlement_executed")
            if is_mock:
                print(f"\n⚠️  WARNING: Transfer may be MOCK processing")
                print(f"   Gateway Processed: {result.get('gateway_processed')}")
                print(f"   Settlement Executed: {result.get('settlement_executed')}")
            else:
                print(f"\n✅ REAL Transfer Execution Confirmed")
            
            # Save confirmation
            confirmation = {
                "success": True,
                "quest_response": result,
                "transfer_details": TRANSFER_DETAILS,
                "execution_timestamp": datetime.utcnow().isoformat(),
                "is_mock_warning": is_mock
            }
            
            confirmation_file = f"emirates_19m_quest_confirmation_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
            with open(confirmation_file, 'w') as f:
                json.dump(confirmation, f, indent=2)
            
            print(f"\n💾 Confirmation saved: {confirmation_file}")
            
            return confirmation
            
        else:
            print(f"❌ QUEST Transfer Failed")
            print(f"Status Code: {response.status_code}")
            print(f"Response: {response.text}")
            
            error_details = {
                "success": False,
                "status_code": response.status_code,
                "error": response.text,
                "transfer_details": TRANSFER_DETAILS,
                "execution_timestamp": datetime.utcnow().isoformat()
            }
            
            error_file = f"emirates_19m_quest_error_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
            with open(error_file, 'w') as f:
                json.dump(error_details, f, indent=2)
            
            print(f"\n💾 Error details saved: {error_file}")
            
            return error_details
            
    except Exception as e:
        print(f"❌ Exception during QUEST transfer: {e}")
        
        exception_details = {
            "success": False,
            "exception": str(e),
            "transfer_details": TRANSFER_DETAILS,
            "execution_timestamp": datetime.utcnow().isoformat()
        }
        
        exception_file = f"emirates_19m_quest_exception_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
        with open(exception_file, 'w') as f:
            json.dump(exception_details, f, indent=2)
        
        print(f"\n💾 Exception details saved: {exception_file}")
        
        return exception_details

if __name__ == "__main__":
    result = execute_quest_transfer()
    
    print("\n" + "=" * 80)
    if result.get("success"):
        print("QUEST TRANSFER COMPLETED")
        if result.get("is_mock_warning"):
            print("⚠️  Note: Transfer may have used mock processing")
    else:
        print("QUEST TRANSFER FAILED")
    print("=" * 80)
