<<<<<<< HEAD

#!/usr/bin/env python3

import requests
import json
import sys
from datetime import datetime

def execute_hamilton_swift_transfer():
    """
    Execute Hamilton vault SWIFT MT103 transfer for 150M EUR to Denzil Thomas
    Using the specific MT103 details provided by the user
    """
    
    api_base = "https://api.korenet.cloud/api"

    
    transfer_request = {
        "vaultId": "hamilton_vault_1751987994",  # From :20: field
        "bankAccountId": "KN12NIBT60161331926819",  # From :59: field (IBAN)
        "amount": 150000000.00,  # From :32A: field (150M EUR)
        "currency": "EUR",  # From :32A: field
        "signers": ["bryan", "generalbenjii"],  # Default signers for Hamilton vault
        "swiftCode": "NIBTKNNE",  # From :53B: field
        "beneficiaryName": "DENZIL THOMAS"  # From :59: field
    }
    
    print("🏦 Executing Hamilton Vault SWIFT MT103 Transfer")
    print("=" * 60)
    print(f"📋 Transfer Reference: STRAIGHT_hamilton_vault_1751987994")
    print(f"💰 Amount: {transfer_request['amount']:,.2f} {transfer_request['currency']}")
    print(f"👤 Beneficiary: {transfer_request['beneficiaryName']}")
    print(f"🏧 IBAN: {transfer_request['bankAccountId']}")
    print(f"🌐 SWIFT Code: {transfer_request['swiftCode']}")
    print(f"📝 Reference: STRAIGHT TRANSFER - DENZIL THOMAS")
    print(f"⚡ Bank Operation: SPAY (Special Payment)")
    print(f"💳 Charge Option: SHA (Shared)")
    print("=" * 60)
    
    try:
        response = requests.post(
            f"{api_base}/api/transfer/straight-bank-transfer",
            json=transfer_request,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            print("✅ SWIFT MT103 Transfer Initiated Successfully!")
            print(f"🆔 Transfer ID: {result.get('transferId')}")
            print(f"📊 Status: {result.get('status')}")
            print(f"💰 Amount: {result.get('amount')} {result.get('currency')}")
            print(f"👤 Beneficiary: {result.get('beneficiary')}")
            print(f"🏧 Bank Account: {result.get('bankAccountId')}")
            print(f"📝 Reference: {result.get('reference')}")
            print(f"⏰ Timestamp: {result.get('timestamp')}")
            
            print("\n📄 SWIFT MT103 Message Fields:")
            print(f"   :20: STRAIGHT_hamilton_vault_1751987994")
            print(f"   :23B: SPAY")
            print(f"   :32A: 250709EUR150000000.00")
            print(f"   :50K: /{transfer_request['vaultId']}")
            print(f"   :53B: /{transfer_request['swiftCode']}")
            print(f"   :59: /{transfer_request['bankAccountId']}")
            print(f"         {transfer_request['beneficiaryName']}")
            print(f"   :70: STRAIGHT TRANSFER - DENZIL THOMAS")
            print(f"   :71A: SHA")
            
            return True
            
        else:
            print(f"❌ Transfer Failed: HTTP {response.status_code}")
            print(f"Error: {response.text}")
            return False
            
    except requests.exceptions.ConnectionError:
        print("❌ Connection Error: KoreNet API server not accessible at https://api.korenet.cloud/api")
        print("💡 Please verify the KoreNet API server is running in production mode")

        return False
        
    except Exception as e:
        print(f"❌ Unexpected Error: {str(e)}")
        return False

if __name__ == "__main__":
    success = execute_hamilton_swift_transfer()
    sys.exit(0 if success else 1)
||||||| merged common ancestors


=======
#!/usr/bin/env python3

import requests
import json
import sys
from datetime import datetime

def execute_hamilton_swift_transfer():
    """
    Execute Hamilton vault SWIFT MT103 transfer for 150M EUR to Denzil Thomas
    Using the specific MT103 details provided by the user
    """
    
    api_base = "https://api.korenet.cloud/api"
    api_base = "http://localhost:8081"
    
    transfer_request = {
        "vaultId": "hamilton_vault_1751987994",  # From :20: field
        "bankAccountId": "KN12NIBT60161331926819",  # From :59: field (IBAN)
        "amount": 150000000.00,  # From :32A: field (150M EUR)
        "currency": "EUR",  # From :32A: field
        "signers": ["bryan", "generalbenjii"],  # Default signers for Hamilton vault
        "swiftCode": "NIBTKNNE",  # From :53B: field
        "beneficiaryName": "DENZIL THOMAS"  # From :59: field
    }
    
    print("🏦 Executing Hamilton Vault SWIFT MT103 Transfer")
    print("=" * 60)
    print(f"📋 Transfer Reference: STRAIGHT_hamilton_vault_1751987994")
    print(f"💰 Amount: {transfer_request['amount']:,.2f} {transfer_request['currency']}")
    print(f"👤 Beneficiary: {transfer_request['beneficiaryName']}")
    print(f"🏧 IBAN: {transfer_request['bankAccountId']}")
    print(f"🌐 SWIFT Code: {transfer_request['swiftCode']}")
    print(f"📝 Reference: STRAIGHT TRANSFER - DENZIL THOMAS")
    print(f"⚡ Bank Operation: SPAY (Special Payment)")
    print(f"💳 Charge Option: SHA (Shared)")
    print("=" * 60)
    
    try:
        response = requests.post(
            f"{api_base}/api/transfer/straight-bank-transfer",
            json=transfer_request,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            print("✅ SWIFT MT103 Transfer Initiated Successfully!")
            print(f"🆔 Transfer ID: {result.get('transferId')}")
            print(f"📊 Status: {result.get('status')}")
            print(f"💰 Amount: {result.get('amount')} {result.get('currency')}")
            print(f"👤 Beneficiary: {result.get('beneficiary')}")
            print(f"🏧 Bank Account: {result.get('bankAccountId')}")
            print(f"📝 Reference: {result.get('reference')}")
            print(f"⏰ Timestamp: {result.get('timestamp')}")
            
            print("\n📄 SWIFT MT103 Message Fields:")
            print(f"   :20: STRAIGHT_hamilton_vault_1751987994")
            print(f"   :23B: SPAY")
            print(f"   :32A: 250709EUR150000000.00")
            print(f"   :50K: /{transfer_request['vaultId']}")
            print(f"   :53B: /{transfer_request['swiftCode']}")
            print(f"   :59: /{transfer_request['bankAccountId']}")
            print(f"         {transfer_request['beneficiaryName']}")
            print(f"   :70: STRAIGHT TRANSFER - DENZIL THOMAS")
            print(f"   :71A: SHA")
            
            return True
            
        else:
            print(f"❌ Transfer Failed: HTTP {response.status_code}")
            print(f"Error: {response.text}")
            return False
            
    except requests.exceptions.ConnectionError:
        print("❌ Connection Error: KoreNet API server not accessible at https://api.korenet.cloud/api")
        print("💡 Please verify the KoreNet API server is running in production mode")
        print("❌ Connection Error: KoreNet API server not running on localhost:8081")
        print("💡 Please start the KoreNet API server first:")
        print("   cd KoreNet.API && dotnet run")
        return False
        
    except Exception as e:
        print(f"❌ Unexpected Error: {str(e)}")
        return False

if __name__ == "__main__":
    success = execute_hamilton_swift_transfer()
    sys.exit(0 if success else 1)

#!/usr/bin/env python3

import requests
import json
import sys
from datetime import datetime

def execute_hamilton_swift_transfer():
    """
    Execute Hamilton vault SWIFT MT103 transfer for 150M EUR to Denzil Thomas
    Using the specific MT103 details provided by the user
    """
    
    import os
    api_base = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    if os.getenv("ENVIRONMENT") == "development":
        api_base = "http://localhost:8081/api"
    
    transfer_request = {
        "vaultId": "hamilton_vault_1751987994",  # From :20: field
        "bankAccountId": "KN12NIBT60161331926819",  # From :59: field (IBAN)
        "amount": 150000000.00,  # From :32A: field (150M EUR)
        "currency": "EUR",  # From :32A: field
        "signers": ["bryan", "generalbenjii"],  # Default signers for Hamilton vault
        "swiftCode": "NIBTKNNE",  # From :53B: field
        "beneficiaryName": "DENZIL THOMAS"  # From :59: field
    }
    
    print("🏦 Executing Hamilton Vault SWIFT MT103 Transfer")
    print("=" * 60)
    print(f"📋 Transfer Reference: STRAIGHT_hamilton_vault_1751987994")
    print(f"💰 Amount: {transfer_request['amount']:,.2f} {transfer_request['currency']}")
    print(f"👤 Beneficiary: {transfer_request['beneficiaryName']}")
    print(f"🏧 IBAN: {transfer_request['bankAccountId']}")
    print(f"🌐 SWIFT Code: {transfer_request['swiftCode']}")
    print(f"📝 Reference: STRAIGHT TRANSFER - DENZIL THOMAS")
    print(f"⚡ Bank Operation: SPAY (Special Payment)")
    print(f"💳 Charge Option: SHA (Shared)")
    print("=" * 60)
    
    try:
        response = requests.post(
            f"{api_base}/transfer/straight-bank-transfer",
            json=transfer_request,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            print("✅ SWIFT MT103 Transfer Initiated Successfully!")
            print(f"🆔 Transfer ID: {result.get('transferId')}")
            print(f"📊 Status: {result.get('status')}")
            print(f"💰 Amount: {result.get('amount')} {result.get('currency')}")
            print(f"👤 Beneficiary: {result.get('beneficiary')}")
            print(f"🏧 Bank Account: {result.get('bankAccountId')}")
            print(f"📝 Reference: {result.get('reference')}")
            print(f"⏰ Timestamp: {result.get('timestamp')}")
            
            print("\n📄 SWIFT MT103 Message Fields:")
            print(f"   :20: STRAIGHT_hamilton_vault_1751987994")
            print(f"   :23B: SPAY")
            print(f"   :32A: 250709EUR150000000.00")
            print(f"   :50K: /{transfer_request['vaultId']}")
            print(f"   :53B: /{transfer_request['swiftCode']}")
            print(f"   :59: /{transfer_request['bankAccountId']}")
            print(f"         {transfer_request['beneficiaryName']}")
            print(f"   :70: STRAIGHT TRANSFER - DENZIL THOMAS")
            print(f"   :71A: SHA")
            
            return True
            
        else:
            print(f"❌ Transfer Failed: HTTP {response.status_code}")
            print(f"Error: {response.text}")
            return False
            
    except requests.exceptions.ConnectionError:
        print(f"❌ Connection Error: KoreNet API server not accessible at {api_base}")
        print("💡 Please verify the KoreNet API server is running in production mode")
        return False
        
    except Exception as e:
        print(f"❌ Unexpected Error: {str(e)}")
        return False

if __name__ == "__main__":
    success = execute_hamilton_swift_transfer()
    sys.exit(0 if success else 1)
>>>>>>> 4984e1371b8b0adf83eea6d337f1914fe885cfe8
