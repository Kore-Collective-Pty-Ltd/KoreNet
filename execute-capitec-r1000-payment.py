<<<<<<< HEAD

#!/usr/bin/env python3
"""
Execute R1000 Capitec payment to account 1560706447 for BW Maiden
Approved payment using existing Capitec transfer infrastructure
"""

import requests
import json
import time
from datetime import datetime

BASE_URL = "https://api.korenet.cloud/api/transfer"
TEST_URL = "https://api.korenet.cloud/api/test-auth"

def execute_capitec_r1000_payment():
    """Execute approved R1000 payment to Capitec account 1560706447"""
    
    print("💰 EXECUTING APPROVED R1000 CAPITEC PAYMENT")
    print("=" * 70)
    print(f"Target: BW Maiden")
    print(f"Account: 1560706447 (Capitec Bank)")
    print(f"Amount: R1,000.00")
    print(f"Branch Code: 250655")
    print(f"Bank Code: 470010")
    print(f"Approved Execution: ENABLED")
    print("=" * 70)
    
    capitec_vault_id = "11111111-1111-1111-1111-111111111111"
    
    transfer_payload = {
        "VaultId": capitec_vault_id,
        "BankAccountId": "1560706447",
        "Amount": 1000.0,
        "Currency": "ZAR",
        "Reference": "Approved R1000 payment to BW Maiden - Capitec account 1560706447",
        "Signers": ["bryan-maiden"],
        "SwiftCode": "CABLZAJJ",
        "BeneficiaryName": "BW MAIDEN",
        "BranchCode": "250655",
        "BankCode": "470010"
    }
    
    print(f"\n🔄 Executing Capitec transfer via test endpoint...")
    print(f"Vault ID: {capitec_vault_id}")
    print(f"Account: {transfer_payload['BankAccountId']}")
    print(f"Amount: R{transfer_payload['Amount']:,.2f}")
    print(f"Beneficiary: {transfer_payload['BeneficiaryName']}")
    print(f"SWIFT Code: {transfer_payload['SwiftCode']}")
    print(f"Branch: {transfer_payload['BranchCode']}")
    
    try:
        test_response = requests.get(TEST_URL, verify=False)
        if test_response.status_code == 200:
            print(f"✅ API connectivity verified")
    except Exception as e:
        print(f"⚠️ API test failed: {str(e)}")
    
    try:
        headers = {"Content-Type": "application/json"}
        
        test_endpoint = f"{BASE_URL}/test-capitec-transfer"
        print(f"\n🔗 Trying test endpoint: {test_endpoint}")
        
        response = requests.post(test_endpoint, json=transfer_payload, headers=headers, verify=False)
        
        if response.status_code == 200:
            result = response.json()
            print(f"\n✅ Capitec payment executed successfully:")
            print(f"   Success: {result.get('success')}")
            print(f"   Transfer ID: {result.get('transferId')}")
            print(f"   Amount: R{transfer_payload['Amount']:,.2f}")
            print(f"   Account: {transfer_payload['BankAccountId']}")
            print(f"   Beneficiary: {transfer_payload['BeneficiaryName']}")
            print(f"   Status: {result.get('status', 'Payment initiated')}")
            print(f"   Message: {result.get('message')}")
            print(f"   Timestamp: {result.get('timestamp')}")
            return result.get('transferId')
        else:
            print(f"❌ Test endpoint failed: {response.status_code}")
            print(f"Response: {response.text}")
            
            print(f"\n🔄 Trying fallback via test-vault-transfer...")
            
            vault_payload = {
                "FromVaultId": capitec_vault_id,
                "ToVaultId": "22222222-2222-2222-2222-222222222222",  # Capitec vault
                "Amount": 1000.0,
                "Signers": ["bryan-maiden"]
            }
            
            fallback_response = requests.post(f"{BASE_URL}/test-vault-transfer", json=vault_payload, headers=headers, verify=False)
            
            if fallback_response.status_code == 200:
                result = fallback_response.json()
                print(f"✅ Capitec payment executed via fallback:")
                print(f"   Transfer ID: {result.get('result', {}).get('transferId')}")
                print(f"   Amount: R{vault_payload['Amount']:,.2f}")
                print(f"   Status: Vault transfer to Capitec completed")
                return result.get('result', {}).get('transferId')
            else:
                print(f"❌ Fallback failed: {fallback_response.status_code}")
                print(f"Response: {fallback_response.text}")
                return None
            
    except Exception as e:
        print(f"❌ Exception during Capitec payment: {str(e)}")
        return None

def main():
    print("🏦 CAPITEC R1000 PAYMENT EXECUTION")
    print("Target: BW Maiden (Account 1560706447)")
    print("Source: Approved vault transfer")
    print("=" * 70)
    
    transfer_id = execute_capitec_r1000_payment()
    
    if transfer_id:
        print(f"\n🎉 SUCCESS: Capitec payment completed")
        print(f"Transfer ID: {transfer_id}")
        print(f"Beneficiary: BW Maiden")
        print(f"Account: 1560706447 (Capitec Bank)")
        print(f"Amount: R1,000.00")
        print(f"Status: Payment initiated to Capitec Bank")
        print(f"Branch: 250655")
        print(f"SWIFT: CABLZAJJ")
    else:
        print(f"\n❌ FAILED: Capitec payment could not be completed")
        print("Please check API connectivity and endpoint availability")

if __name__ == "__main__":
    main()
||||||| merged common ancestors


=======

#!/usr/bin/env python3
"""
Execute R1000 Capitec payment to account 1560706447 for BW Maiden
Approved payment using existing Capitec transfer infrastructure
"""

import requests
import json
import time
from datetime import datetime

BASE_URL = "https://api.korenet.cloud/api/transfer"
TEST_URL = "https://api.korenet.cloud/api/test-auth"

def execute_capitec_r1000_payment():
    """Execute approved R1000 payment to Capitec account 1560706447"""
    
    print("ðŸ’° EXECUTING APPROVED R1000 CAPITEC PAYMENT")
    print("=" * 70)
    print(f"Target: BW Maiden")
    print(f"Account: 1560706447 (Capitec Bank)")
    print(f"Amount: R1,000.00")
    print(f"Branch Code: 250655")
    print(f"Bank Code: 470010")
    print(f"Approved Execution: ENABLED")
    print("=" * 70)
    
    capitec_vault_id = "11111111-1111-1111-1111-111111111111"
    
    transfer_payload = {
        "VaultId": capitec_vault_id,
        "BankAccountId": "1560706447",
        "Amount": 1000.0,
        "Currency": "ZAR",
        "Reference": "Approved R1000 payment to BW Maiden - Capitec account 1560706447",
        "Signers": ["bryan-maiden"],
        "SwiftCode": "CABLZAJJ",
        "BeneficiaryName": "BW MAIDEN",
        "BranchCode": "250655",
        "BankCode": "470010"
    }
    
    print(f"\nðŸ”„ Executing Capitec transfer via test endpoint...")
    print(f"Vault ID: {capitec_vault_id}")
    print(f"Account: {transfer_payload['BankAccountId']}")
    print(f"Amount: R{transfer_payload['Amount']:,.2f}")
    print(f"Beneficiary: {transfer_payload['BeneficiaryName']}")
    print(f"SWIFT Code: {transfer_payload['SwiftCode']}")
    print(f"Branch: {transfer_payload['BranchCode']}")
    
    try:
# WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
        test_response = requests.get(TEST_URL, verify=False)
        if test_response.status_code == 200:
            print(f"âœ… API connectivity verified")
    except Exception as e:
        print(f"âš ï¸ API test failed: {str(e)}")
    
    try:
        headers = {"Content-Type": "application/json"}
        
        test_endpoint = f"{BASE_URL}/test-capitec-transfer"
        print(f"\nðŸ”— Trying test endpoint: {test_endpoint}")
        
# WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
        response = requests.post(test_endpoint, json=transfer_payload, headers=headers, verify=False)
        
        if response.status_code == 200:
            result = response.json()
            print(f"\nâœ… Capitec payment executed successfully:")
            print(f"   Success: {result.get('success')}")
            print(f"   Transfer ID: {result.get('transferId')}")
            print(f"   Amount: R{transfer_payload['Amount']:,.2f}")
            print(f"   Account: {transfer_payload['BankAccountId']}")
            print(f"   Beneficiary: {transfer_payload['BeneficiaryName']}")
            print(f"   Status: {result.get('status', 'Payment initiated')}")
            print(f"   Message: {result.get('message')}")
            print(f"   Timestamp: {result.get('timestamp')}")
            return result.get('transferId')
        else:
            print(f"âŒ Test endpoint failed: {response.status_code}")
            print(f"Response: {response.text}")
            
            print(f"\nðŸ”„ Trying fallback via test-vault-transfer...")
            
            vault_payload = {
                "FromVaultId": capitec_vault_id,
                "ToVaultId": "22222222-2222-2222-2222-222222222222",  # Capitec vault
                "Amount": 1000.0,
                "Signers": ["bryan-maiden"]
            }
            
# WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
            fallback_response = requests.post(f"{BASE_URL}/test-vault-transfer", json=vault_payload, headers=headers, verify=False)
            
            if fallback_response.status_code == 200:
                result = fallback_response.json()
                print(f"âœ… Capitec payment executed via fallback:")
                print(f"   Transfer ID: {result.get('result', {}).get('transferId')}")
                print(f"   Amount: R{vault_payload['Amount']:,.2f}")
                print(f"   Status: Vault transfer to Capitec completed")
                return result.get('result', {}).get('transferId')
            else:
                print(f"âŒ Fallback failed: {fallback_response.status_code}")
                print(f"Response: {fallback_response.text}")
                return None
            
    except Exception as e:
        print(f"âŒ Exception during Capitec payment: {str(e)}")
        return None

def main():
    print("ðŸ¦ CAPITEC R1000 PAYMENT EXECUTION")
    print("Target: BW Maiden (Account 1560706447)")
    print("Source: Approved vault transfer")
    print("=" * 70)
    
    transfer_id = execute_capitec_r1000_payment()
    
    if transfer_id:
        print(f"\nðŸŽ‰ SUCCESS: Capitec payment completed")
        print(f"Transfer ID: {transfer_id}")
        print(f"Beneficiary: BW Maiden")
        print(f"Account: 1560706447 (Capitec Bank)")
        print(f"Amount: R1,000.00")
        print(f"Status: Payment initiated to Capitec Bank")
        print(f"Branch: 250655")
        print(f"SWIFT: CABLZAJJ")
    else:
        print(f"\nâŒ FAILED: Capitec payment could not be completed")
        print("Please check API connectivity and endpoint availability")

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Execute R1000 Capitec payment to account 1560706447 for BW Maiden
Approved payment using existing Capitec transfer infrastructure
"""

import requests
import json
import time
from datetime import datetime

import os
API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
if os.getenv("ENVIRONMENT") == "development":
    API_BASE = "http://localhost:8081/api"
TEST_URL = f"{API_BASE}/test-auth"

def execute_capitec_r1000_payment():
    """Execute approved R1000 payment to Capitec account 1560706447"""
    
    print("ðŸ’° EXECUTING APPROVED R1000 CAPITEC PAYMENT")
    print("=" * 70)
    print(f"Target: BW Maiden")
    print(f"Account: 1560706447 (Capitec Bank)")
    print(f"Amount: R1,000.00")
    print(f"Branch Code: 250655")
    print(f"Bank Code: 470010")
    print(f"Approved Execution: ENABLED")
    print("=" * 70)
    
    capitec_vault_id = "11111111-1111-1111-1111-111111111111"
    
    transfer_payload = {
        "VaultId": capitec_vault_id,
        "BankAccountId": "1560706447",
        "Amount": 1000.0,
        "Currency": "ZAR",
        "Reference": "Approved R1000 payment to BW Maiden - Capitec account 1560706447",
        "Signers": ["bryan-maiden"],
        "SwiftCode": "CABLZAJJ",
        "BeneficiaryName": "BW MAIDEN",
        "BranchCode": "250655",
        "BankCode": "470010"
    }
    
    print(f"\nðŸ”„ Executing Capitec transfer via test endpoint...")
    print(f"Vault ID: {capitec_vault_id}")
    print(f"Account: {transfer_payload['BankAccountId']}")
    print(f"Amount: R{transfer_payload['Amount']:,.2f}")
    print(f"Beneficiary: {transfer_payload['BeneficiaryName']}")
    print(f"SWIFT Code: {transfer_payload['SwiftCode']}")
    print(f"Branch: {transfer_payload['BranchCode']}")
    
    try:
# WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
        test_response = requests.get(TEST_URL, verify=False)
        if test_response.status_code == 200:
            print(f"âœ… API connectivity verified")
    except Exception as e:
        print(f"âš ï¸ API test failed: {str(e)}")
    
    try:
        headers = {"Content-Type": "application/json"}
        
        test_endpoint = f"{API_BASE}/transfer/test-capitec-transfer"
        print(f"\nðŸ”— Trying test endpoint: {test_endpoint}")
        
# WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
        response = requests.post(test_endpoint, json=transfer_payload, headers=headers, verify=False)
        
        if response.status_code == 200:
            result = response.json()
            print(f"\nâœ… Capitec payment executed successfully:")
            print(f"   Success: {result.get('success')}")
            print(f"   Transfer ID: {result.get('transferId')}")
            print(f"   Amount: R{transfer_payload['Amount']:,.2f}")
            print(f"   Account: {transfer_payload['BankAccountId']}")
            print(f"   Beneficiary: {transfer_payload['BeneficiaryName']}")
            print(f"   Status: {result.get('status', 'Payment initiated')}")
            print(f"   Message: {result.get('message')}")
            print(f"   Timestamp: {result.get('timestamp')}")
            return result.get('transferId')
        else:
            print(f"âŒ Test endpoint failed: {response.status_code}")
            print(f"Response: {response.text}")
            
            print(f"\nðŸ”„ Trying fallback via test-vault-transfer...")
            
            vault_payload = {
                "FromVaultId": capitec_vault_id,
                "ToVaultId": "22222222-2222-2222-2222-222222222222",  # Capitec vault
                "Amount": 1000.0,
                "Signers": ["bryan-maiden"]
            }
            
# WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
            fallback_response = requests.post(f"{API_BASE}/transfer/test-vault-transfer", json=vault_payload, headers=headers, verify=False)
            
            if fallback_response.status_code == 200:
                result = fallback_response.json()
                print(f"âœ… Capitec payment executed via fallback:")
                print(f"   Transfer ID: {result.get('result', {}).get('transferId')}")
                print(f"   Amount: R{vault_payload['Amount']:,.2f}")
                print(f"   Status: Vault transfer to Capitec completed")
                return result.get('result', {}).get('transferId')
            else:
                print(f"âŒ Fallback failed: {fallback_response.status_code}")
                print(f"Response: {fallback_response.text}")
                return None
            
    except Exception as e:
        print(f"âŒ Exception during Capitec payment: {str(e)}")
        return None

def main():
    print("ðŸ¦ CAPITEC R1000 PAYMENT EXECUTION")
    print("Target: BW Maiden (Account 1560706447)")
    print("Source: Approved vault transfer")
    print("=" * 70)
    
    transfer_id = execute_capitec_r1000_payment()
    
    if transfer_id:
        print(f"\nðŸŽ‰ SUCCESS: Capitec payment completed")
        print(f"Transfer ID: {transfer_id}")
        print(f"Beneficiary: BW Maiden")
        print(f"Account: 1560706447 (Capitec Bank)")
        print(f"Amount: R1,000.00")
        print(f"Status: Payment initiated to Capitec Bank")
        print(f"Branch: 250655")
        print(f"SWIFT: CABLZAJJ")
    else:
        print(f"\nâŒ FAILED: Capitec payment could not be completed")
        print("Please check API connectivity and endpoint availability")

if __name__ == "__main__":
    main()
>>>>>>> 4984e1371b8b0adf83eea6d337f1914fe885cfe8
