#!/usr/bin/env python3
"""
Execute R500,000 emergency FNB transfer via correct API endpoint
Uses AllowAnonymous endpoint with proper payload structure
"""

import requests
import json
from datetime import datetime

API_ENDPOINT = "http://korenet-korenet-api/api/Transfer/fnb-from-vault"

transfer_payload = {
    "vaultId": "INVESTEC-NOSTRO-MARJORIE-20B",
    "accountId": "63143136273",
    "amount": 500000.00,
    "currency": "ZAR",
    "reference": "EMERGENCY FUNERAL - BUDDY MOTHER",
    "signers": ["general-benjii", "bryan-maiden"],
    "beneficiaryName": "BW MAIDEN",
    "beneficiaryBank": "FIRST NATIONAL BANK",
    "branchCode": "250655"
}

def execute_transfer():
    """Execute FNB transfer"""
    
    print("=" * 80)
    print("🚨 EXECUTING R500,000 EMERGENCY FNB TRANSFER")
    print("=" * 80)
    print(f"Beneficiary: {transfer_payload['beneficiaryName']}")
    print(f"Bank: {transfer_payload['beneficiaryBank']}")
    print(f"Account: {transfer_payload['accountId']} (Branch: {transfer_payload['branchCode']})")
    print(f"Amount: {transfer_payload['currency']} {transfer_payload['amount']:,.2f}")
    print(f"Source: {transfer_payload['vaultId']}")
    print(f"Reference: {transfer_payload['reference']}")
    print(f"Signers: {', '.join(transfer_payload['signers'])}")
    print("=" * 80)
    print()
    
    headers = {
        "Content-Type": "application/json"
    }
    
    print(f"📡 Sending request to: {API_ENDPOINT}")
    print()
    
    try:
        response = requests.post(
            API_ENDPOINT,
            headers=headers,
            json=transfer_payload,
            timeout=120
        )
        
        print(f"✅ Status Code: {response.status_code}")
        print()
        
        result = None
        if response.text:
            try:
                result = response.json()
                print("📄 Response:")
                print(json.dumps(result, indent=2))
            except:
                print(f"📄 Response: {response.text}")
                result = {"raw_response": response.text}
        
        print()
        print("=" * 80)
        
        if response.status_code in [200, 201]:
            print("✅ TRANSFER SUCCESSFUL")
            return {
                "success": True,
                "status_code": response.status_code,
                "response": result,
                "transfer_details": transfer_payload
            }
        else:
            print(f"⚠️ Transfer returned status {response.status_code}")
            return {
                "success": False,
                "status_code": response.status_code,
                "response": result,
                "transfer_details": transfer_payload
            }
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return {"success": False, "error": str(e)}

if __name__ == "__main__":
    result = execute_transfer()
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    result_file = f"FNB_500K_TRANSFER_{timestamp}.json"
    with open(result_file, 'w') as f:
        json.dump(result, f, indent=2)
    
    print()
    print(f"📄 Result saved to: {result_file}")
    print("=" * 80)
    
    import sys
    sys.exit(0 if result.get("success") else 1)
