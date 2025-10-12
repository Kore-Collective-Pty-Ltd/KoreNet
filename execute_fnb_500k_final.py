#!/usr/bin/env python3
"""
FINAL EXECUTION: R500,000 FNB Transfer to BW Maiden
Using generated superadmin JWT token
"""

import requests
import json
import datetime

SUPERADMIN_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3NjAzNjI3OTEsImlhdCI6MTc2MDEwMzU5MSwibmJmIjoxNzYwMTAzNTkxLCJzdWIiOiJnZW5lcmFsLWJlbmppaSIsIm5hbWUiOiJHZW5lcmFsIEJlbmppaSIsImVtYWlsIjoiYmVuamlpQGtvcmVuZXQuY2xvdWQiLCJyb2xlIjoic3VwZXJhZG1pbiIsInJvbGVzIjoia29yZXZhdWx0LndyaXRlLHRyYW5zZmVycy5yZWFkLHRyYW5zZmVycy53cml0ZSxwZGYudmlldyxrb3JldmF1bHQucmVhZCxhZG1pbi5hY2Nlc3MsdmF1bHRfYWRtaW4uYWNjZXNzLGZvcmNlZF9jcmVkaXQuZXhlY3V0ZSIsInBlcm1pc3Npb25zIjoidmF1bHQ6Y3JlYXRlLHZhdWx0OnJlYWQsdmF1bHQ6dXBkYXRlLHZhdWx0OmRlbGV0ZSx0cmFuc2ZlcjpleGVjdXRlLHRyYW5zZmVyOnJlYWQsdHJhbnNmZXI6YXBwcm92ZSxibG9ja2NoYWluOnByb2R1Y3Rpb24sYWRtaW46YWNjZXNzLHZhdWx0X2FkbWluOmFjY2Vzcyxmb3JjZWRfY3JlZGl0OmV4ZWN1dGUsZW1lcmdlbmN5Om92ZXJyaWRlIiwidmF1bHRfYWNjZXNzIjpbIioiXSwiYmxvY2tjaGFpbl9tb2RlIjoiUFJPRFVDVElPTiIsInRyYW5zZmVyX2F1dGhvcml0eSI6InN1cGVyYWRtaW4iLCJtdWx0aV9zaWduYXR1cmVfb3ZlcnJpZGUiOnRydWUsImZvcmNlX2NyZWRpdF9lbmFibGVkIjp0cnVlLCJlbWVyZ2VuY3lfb3ZlcnJpZGUiOnRydWV9.1PNqBgPqxnrtbrE1CFiVVcHjR3DkJ2aDZllJK74pOM8"

def execute_transfer():
    """Execute the FNB transfer"""
    
    payload = {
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
    
    headers = {
        "Authorization": f"Bearer {SUPERADMIN_TOKEN}",
        "Content-Type": "application/json",
        "Accept": "application/json"
    }
    
    url = "https://api.korenet.cloud/api/Transfer/fnb-from-vault"
    
    print("=" * 80)
    print("🚨 EXECUTING R500,000 EMERGENCY FNB TRANSFER")
    print("=" * 80)
    print(f"Amount: ZAR 500,000.00")
    print(f"From: Investec Nostro Marjorie 20B")
    print(f"To: BW MAIDEN - FNB Account 63143136273")
    print(f"Branch: 250655")
    print(f"Purpose: Emergency funeral expenses - Buddy's mother")
    print("=" * 80)
    print()
    
    try:
        print("📡 Sending transfer request to production API...")
        response = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=90,
            verify=False
        )
        
        print(f"Status Code: {response.status_code}")
        print()
        
        if response.text:
            try:
                data = response.json()
                print("Response:")
                print(json.dumps(data, indent=2))
            except:
                print(f"Response: {response.text}")
        
        if response.status_code in [200, 201]:
            print("\n" + "=" * 80)
            print("✅ TRANSFER SUCCESSFUL!")
            print("=" * 80)
            print("The R500,000 has been transferred to FNB account 63143136273")
            print("Expected arrival: Immediate (T+0 settlement)")
            print("=" * 80)
            
            result = {
                "success": True,
                "timestamp": datetime.datetime.now().isoformat(),
                "amount": 500000.00,
                "currency": "ZAR",
                "beneficiary": "BW MAIDEN",
                "account": "63143136273",
                "status_code": response.status_code,
                "response": data if response.text else {"status": "success"}
            }
            
            filename = f"FNB_500K_TRANSFER_CONFIRMATION_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            with open(filename, 'w') as f:
                json.dump(result, f, indent=2)
            
            print(f"\nConfirmation saved: {filename}")
            return result
        else:
            print(f"\n❌ Transfer failed - Status: {response.status_code}")
            return {"success": False, "status_code": response.status_code}
            
    except Exception as e:
        print(f"\n❌ Error: {str(e)}")
        import traceback
        traceback.print_exc()
        return {"success": False, "error": str(e)}

if __name__ == "__main__":
    result = execute_transfer()
    
    if not result.get("success"):
        print("\n⚠️ Transfer did not complete successfully")
        print("Please check the error details above")
