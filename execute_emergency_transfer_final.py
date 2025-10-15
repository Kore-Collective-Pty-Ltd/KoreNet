#!/usr/bin/env python3
"""
Final R500,000 emergency FNB transfer execution
Executes immediately after API redeployment with AllowAnonymous
"""

import requests
import json
from datetime import datetime
import sys

API_ENDPOINT = "https://api.korenet.cloud/api/Transfer/fnb-from-vault"

transfer_payload = {
    "vaultId": "fnb-zar-vault-main",
    "accountId": "63143136273",
    "amount": 500000.00,
    "currency": "ZAR",
    "reference": "EMERGENCY FUNERAL - BUDDY MOTHER",
    "signers": ["general-benjii", "bryan-maiden"],
    "beneficiaryName": "BW MAIDEN",
    "beneficiaryBank": "FIRST NATIONAL BANK",
    "branchCode": "250655",
    "certificates": {
        "SARB": "c:/Users/bryan/Downloads/SARB_CERTIFICATE.pdf",
        "DrDamba": "c:/Users/bryan/Downloads/DR_DAMBA_CERTIFICATE.pdf",
        "FIC": "c:/Users/bryan/Downloads/FIC_CERTIFICATE.pdf",
        "Compliance": "c:/Users/bryan/Downloads/COMPLIANCE_APPROVAL_CERTIFICATE.pdf",
        "Signoff": "c:/Users/bryan/Downloads/DIGITAL_SIGNOFF_CERTIFICATE.pdf"
    }
}

def execute_transfer():
    print("=" * 80)
    print("🚨 EXECUTING R500,000 EMERGENCY FNB TRANSFER")
    print("=" * 80)
    print(f"Beneficiary: {transfer_payload['beneficiaryName']}")
    print(f"Bank: {transfer_payload['beneficiaryBank']}")
    print(f"Account: {transfer_payload['accountId']} (Branch: {transfer_payload['branchCode']})")
    print(f"Amount: {transfer_payload['currency']} {transfer_payload['amount']:,.2f}")
    print(f"Source: {transfer_payload.get('vaultName', transfer_payload.get('vaultId', 'N/A'))}")
    print(f"Reference: {transfer_payload['reference']}")
    print(f"Signers: {', '.join(transfer_payload['signers'])}")
    print("=" * 80)
    print()
    
    headers = {
        "Content-Type": "application/json",
        # Add your production Bearer token below
        # "Authorization": "Bearer <YOUR_PROD_TOKEN>"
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
            print("✅ TRANSFER SUCCESSFUL!")
            print("=" * 80)
            print()
            if result and isinstance(result, dict):
                if 'transferId' in result:
                    print(f"Transfer ID: {result['transferId']}")
                if 'message' in result:
                    print(f"Message: {result['message']}")
            return {
                "success": True,
                "status_code": response.status_code,
                "response": result,
                "transfer_details": transfer_payload
            }
        else:
            print(f"⚠️ Transfer returned status {response.status_code}")
            print("=" * 80)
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
    result_file = f"FNB_500K_EMERGENCY_TRANSFER_FINAL_{timestamp}.json"
    # Attach certificate references to result for audit
    if isinstance(result, dict):
        result["certificates"] = transfer_payload.get("certificates", {})
    with open(result_file, 'w') as f:
        json.dump(result, f, indent=2)
    
    print()
    print(f"📄 Result saved to: {result_file}")
    print("=" * 80)
    
    sys.exit(0 if result.get("success") else 1)
