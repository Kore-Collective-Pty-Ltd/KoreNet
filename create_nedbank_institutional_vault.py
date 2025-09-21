<<<<<<< HEAD
#!/usr/bin/env python3

import requests
import json
import sys
from datetime import datetime

LOCAL_URL = "http://korenet-fabric-data:5001"

PRODUCTION_URL = "https://api.korenet.cloud"

def create_nedbank_institutional_vault():
    """Create a 500M ZAR institutional vault for Nedbank"""
    
    vault_payload = {
        "custodianId": "nedbank-institutional-custodian@korenet.vip",
        "vaultAmount": 500000000.0,
        "vaultType": "institutional",
        "weeklyLimit": 500000000.0,
        "authorizedSigners": ["Bryan Maiden", "General Benjii"],
        "multiSignatureThreshold": 2,
        "swiftCode": "NEDSZAJJ",
        "bankName": "Nedbank Limited",
        "currency": "ZAR"
    }
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": "Bearer kn_RFx2upECtAATRzecabk4RTDFg5SIH6oavr5cQjebFc"
    }
    
    print("🏦 Creating Nedbank institutional vault for 500M ZAR...")
    print(f"📋 Payload: {json.dumps(vault_payload, indent=2)}")
    
    try:
        print(f"\n🔄 Attempting local API call to {LOCAL_URL}...")
        response = requests.post(
            f"{LOCAL_URL}/api/institutionalvault/nedbank/create-institutional-vault",
            json=vault_payload,
            headers=headers,
            verify=False,
            timeout=30
        )
        
        print(f"📊 Local API Response Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ Nedbank institutional vault created successfully!")
            print(f"📋 Vault Details:")
            print(f"   🆔 Vault ID: {result.get('vaultId', 'N/A')}")
            print(f"   💰 Amount: {result.get('vaultAmount', 'N/A')} {result.get('currency', 'ZAR')}")
            print(f"   🏦 Bank: {result.get('bankName', 'N/A')}")
            print(f"   🌍 Country: {result.get('country', 'N/A')}")
            print(f"   📞 SWIFT: {result.get('swiftCode', 'N/A')}")
            print(f"   👥 Signers: {result.get('authorizedSigners', [])}")
            print(f"   🔐 Multi-sig Threshold: {result.get('multiSignatureThreshold', 'N/A')}")
            print(f"   📊 Weekly Limit: {result.get('weeklyTransferLimit', 'N/A')}")
            print(f"   🔗 Vaulted: {result.get('vaulted', 'N/A')}")
            print(f"   ✅ Status: {result.get('status', 'N/A')}")
            return result
        else:
            print(f"❌ Local API failed: {response.status_code}")
            print(f"📄 Response: {response.text}")
            
    except Exception as e:
        print(f"❌ Local API error: {str(e)}")
    
    try:
        print(f"\n🔄 Attempting production API call to {PRODUCTION_URL}...")
        response = requests.post(
            f"{PRODUCTION_URL}/api/institutionalvault/nedbank/create-institutional-vault",
            json=vault_payload,
            headers=headers,
            timeout=30
        )
        
        print(f"📊 Production API Response Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ Nedbank institutional vault created successfully!")
            print(f"📋 Vault Details:")
            print(f"   🆔 Vault ID: {result.get('vaultId', 'N/A')}")
            print(f"   💰 Amount: {result.get('vaultAmount', 'N/A')} {result.get('currency', 'ZAR')}")
            print(f"   🏦 Bank: {result.get('bankName', 'N/A')}")
            print(f"   🌍 Country: {result.get('country', 'N/A')}")
            print(f"   📞 SWIFT: {result.get('swiftCode', 'N/A')}")
            print(f"   👥 Signers: {result.get('authorizedSigners', [])}")
            print(f"   🔐 Multi-sig Threshold: {result.get('multiSignatureThreshold', 'N/A')}")
            print(f"   📊 Weekly Limit: {result.get('weeklyTransferLimit', 'N/A')}")
            print(f"   🔗 Vaulted: {result.get('vaulted', 'N/A')}")
            print(f"   ✅ Status: {result.get('status', 'N/A')}")
            return result
        else:
            print(f"❌ Production API failed: {response.status_code}")
            print(f"📄 Response: {response.text}")
            
    except Exception as e:
        print(f"❌ Production API error: {str(e)}")
    
    return None

def main():
    print("🚀 Nedbank Institutional Vault Creation")
    print("=" * 50)
    
    result = create_nedbank_institutional_vault()
    
    if result:
        print("\n🎉 SUCCESS: Nedbank institutional vault created!")
        print(f"📅 Created at: {datetime.now().isoformat()}")
        
        with open("nedbank_institutional_vault_result.json", "w") as f:
            json.dump({
                "timestamp": datetime.now().isoformat(),
                "vault_creation_result": result,
                "status": "success"
            }, f, indent=2)
        
        print("💾 Result saved to nedbank_institutional_vault_result.json")
        return 0
    else:
        print("\n❌ FAILED: Could not create Nedbank institutional vault")
        print("🔧 Check API connectivity and authentication")
        return 1

if __name__ == "__main__":
    sys.exit(main())
=======
﻿#!/usr/bin/env python3

import requests
import json
import sys
from datetime import datetime

LOCAL_URL = "http://korenet-fabric-data:5001"
LOCAL_URL = "https://localhost:5001"
PRODUCTION_URL = "https://api.korenet.cloud"

def create_nedbank_institutional_vault():
    """Create a 500M ZAR institutional vault for Nedbank"""
    
    vault_payload = {
        "custodianId": "nedbank-institutional-custodian@korenet.vip",
        "vaultAmount": 500000000.0,
        "vaultType": "institutional",
        "weeklyLimit": 500000000.0,
        "authorizedSigners": ["Bryan Maiden", "General Benjii"],
        "multiSignatureThreshold": 2,
        "swiftCode": "NEDSZAJJ",
        "bankName": "Nedbank Limited",
        "currency": "ZAR"
    }
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": "Bearer kn_RFx2upECtAATRzecabk4RTDFg5SIH6oavr5cQjebFc"
    }
    
    print("ðŸ¦ Creating Nedbank institutional vault for 500M ZAR...")
    print(f"ðŸ“‹ Payload: {json.dumps(vault_payload, indent=2)}")
    
    try:
        print(f"\nðŸ”„ Attempting local API call to {LOCAL_URL}...")
        response = requests.post(
            f"{LOCAL_URL}/api/institutionalvault/nedbank/create-institutional-vault",
            json=vault_payload,
            headers=headers,
# WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
            verify=False,
            timeout=30
        )
        
        print(f"ðŸ“Š Local API Response Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("âœ… Nedbank institutional vault created successfully!")
            print(f"ðŸ“‹ Vault Details:")
            print(f"   ðŸ†” Vault ID: {result.get('vaultId', 'N/A')}")
            print(f"   ðŸ’° Amount: {result.get('vaultAmount', 'N/A')} {result.get('currency', 'ZAR')}")
            print(f"   ðŸ¦ Bank: {result.get('bankName', 'N/A')}")
            print(f"   ðŸŒ Country: {result.get('country', 'N/A')}")
            print(f"   ðŸ“ž SWIFT: {result.get('swiftCode', 'N/A')}")
            print(f"   ðŸ‘¥ Signers: {result.get('authorizedSigners', [])}")
            print(f"   ðŸ” Multi-sig Threshold: {result.get('multiSignatureThreshold', 'N/A')}")
            print(f"   ðŸ“Š Weekly Limit: {result.get('weeklyTransferLimit', 'N/A')}")
            print(f"   ðŸ”— Vaulted: {result.get('vaulted', 'N/A')}")
            print(f"   âœ… Status: {result.get('status', 'N/A')}")
            return result
        else:
            print(f"âŒ Local API failed: {response.status_code}")
            print(f"ðŸ“„ Response: {response.text}")
            
    except Exception as e:
        print(f"âŒ Local API error: {str(e)}")
    
    try:
        print(f"\nðŸ”„ Attempting production API call to {PRODUCTION_URL}...")
        response = requests.post(
            f"{PRODUCTION_URL}/api/institutionalvault/nedbank/create-institutional-vault",
            json=vault_payload,
            headers=headers,
            timeout=30
        )
        
        print(f"ðŸ“Š Production API Response Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("âœ… Nedbank institutional vault created successfully!")
            print(f"ðŸ“‹ Vault Details:")
            print(f"   ðŸ†” Vault ID: {result.get('vaultId', 'N/A')}")
            print(f"   ðŸ’° Amount: {result.get('vaultAmount', 'N/A')} {result.get('currency', 'ZAR')}")
            print(f"   ðŸ¦ Bank: {result.get('bankName', 'N/A')}")
            print(f"   ðŸŒ Country: {result.get('country', 'N/A')}")
            print(f"   ðŸ“ž SWIFT: {result.get('swiftCode', 'N/A')}")
            print(f"   ðŸ‘¥ Signers: {result.get('authorizedSigners', [])}")
            print(f"   ðŸ” Multi-sig Threshold: {result.get('multiSignatureThreshold', 'N/A')}")
            print(f"   ðŸ“Š Weekly Limit: {result.get('weeklyTransferLimit', 'N/A')}")
            print(f"   ðŸ”— Vaulted: {result.get('vaulted', 'N/A')}")
            print(f"   âœ… Status: {result.get('status', 'N/A')}")
            return result
        else:
            print(f"âŒ Production API failed: {response.status_code}")
            print(f"ðŸ“„ Response: {response.text}")
            
    except Exception as e:
        print(f"âŒ Production API error: {str(e)}")
    
    return None

def main():
    print("ðŸš€ Nedbank Institutional Vault Creation")
    print("=" * 50)
    
    result = create_nedbank_institutional_vault()
    
    if result:
        print("\nðŸŽ‰ SUCCESS: Nedbank institutional vault created!")
        print(f"ðŸ“… Created at: {datetime.now().isoformat()}")
        
        with open("nedbank_institutional_vault_result.json", "w") as f:
            json.dump({
                "timestamp": datetime.now().isoformat(),
                "vault_creation_result": result,
                "status": "success"
            }, f, indent=2)
        
        print("ðŸ’¾ Result saved to nedbank_institutional_vault_result.json")
        return 0
    else:
        print("\nâŒ FAILED: Could not create Nedbank institutional vault")
        print("ðŸ”§ Check API connectivity and authentication")
        return 1

if __name__ == "__main__":
    sys.exit(main())
>>>>>>> 4984e1371b8b0adf83eea6d337f1914fe885cfe8
