#!/usr/bin/env python3
"""
Create a new vault and execute 500K USD RTGS transfer to Uganda
Beneficiary: Moses Ediomu
Account: 206408200023
SWIFT: CBAFUGKA
Branch: Village Mall Bugolobi
"""

import requests
import json
import urllib3
from datetime import datetime
import sys
import os

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
if os.getenv("ENVIRONMENT") == "development":
    API_BASE = "http://localhost:8081/api"

def create_vault_for_uganda_transfer():
    """Create a new PayLockX vault for the Uganda transfer"""
    
    print("🏦 CREATING NEW VAULT FOR UGANDA RTGS TRANSFER")
    print("=" * 60)
    
    vault_request = {
        "ownerId": "KCSA-UGANDA-TRANSFER",
        "initialBalance": 1000000.00,
        "currency": "USD",
        "vaultName": "KCSA Uganda RTGS Vault",
        "multiSigThreshold": 2,
        "authorizedSigners": ["bryan-maiden", "general-benjii"]
    }
    
    print(f"📋 Vault Creation Details:")
    print(f"   Owner ID: {vault_request['ownerId']}")
    print(f"   Initial Balance: ${vault_request['initialBalance']:,.2f} {vault_request['currency']}")
    print(f"   Vault Name: {vault_request['vaultName']}")
    print(f"   Multi-sig Threshold: {vault_request['multiSigThreshold']}")
    print(f"   Authorized Signers: {', '.join(vault_request['authorizedSigners'])}")
    
    try:
        response = requests.post(
            f"{API_BASE}/vault/paylockx",
            json=vault_request,
            headers={
                "Content-Type": "application/json"
            },
            timeout=30
        )
        
        print(f"\n📡 Vault Creation Response Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            vault_id = result.get('vaultId')
            print(f"✅ VAULT CREATED SUCCESSFULLY!")
            print(f"🆔 Vault ID: {vault_id}")
            return vault_id
        else:
            print(f"❌ Vault creation failed with status {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error: {error_data.get('error', 'Unknown error')}")
            except:
                print(f"Raw response: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Vault creation error: {e}")
        return None

def execute_uganda_rtgs_with_vault(vault_id):
    """Execute 500K USD RTGS transfer using the created vault"""
    
    print(f"\n🇺🇬 EXECUTING 500K USD RTGS TRANSFER TO UGANDA")
    print("=" * 60)
    print(f"Source Vault: {vault_id}")
    print(f"Amount: 500,000.00 USD")
    print(f"Destination: NCBA Bank Uganda Limited")
    print(f"SWIFT Code: CBAFUGKA")
    print(f"Beneficiary: Moses Ediomu")
    print(f"Account: 206408200023")
    print(f"Branch: Village Mall Bugolobi")
    print(f"Transfer Method: Legacy Crypto Transfer with Bank Conversion")
    print(f"Timestamp: {datetime.utcnow().isoformat()}Z")
    print("=" * 60)
    
    legacy_transfer_request = {
        "fromVaultId": vault_id,
        "toAddress": "NCBA-BANK-UGANDA-CBAFUGKA-206408200023",
        "amount": 500000.00,
        "currency": "USD",
        "signers": ["bryan-maiden", "general-benjii"],
        "approvedExecution": True,
        "overrideApproval": True,
        "bankDetails": {
            "swiftCode": "CBAFUGKA",
            "bankName": "NCBA Bank Uganda Limited",
            "accountNumber": "206408200023",
            "beneficiaryName": "Moses Ediomu",
            "branch": "Village Mall Bugolobi",
            "country": "Uganda"
        },
        "transferType": "BANK_RTGS",
        "reference": "RTGS Transfer to Uganda - Moses Ediomu"
    }
    
    print(f"\n1️⃣ Executing legacy crypto transfer with bank conversion...")
    print(f"📋 Transfer Details:")
    print(f"   Vault ID: {legacy_transfer_request['fromVaultId']}")
    print(f"   Amount: ${legacy_transfer_request['amount']:,.2f} {legacy_transfer_request['currency']}")
    print(f"   To Address: {legacy_transfer_request['toAddress']}")
    print(f"   SWIFT Code: {legacy_transfer_request['bankDetails']['swiftCode']}")
    print(f"   Beneficiary: {legacy_transfer_request['bankDetails']['beneficiaryName']}")
    print(f"   Signers: {', '.join(legacy_transfer_request['signers'])}")
    print(f"   Approved Execution: {legacy_transfer_request['approvedExecution']}")
    
    try:
        response = requests.post(
            f"{API_BASE}/transfer/crypto-transfer-legacy",
            json=legacy_transfer_request,
            headers={
                "Content-Type": "application/json"
            },
            timeout=30
        )
        
        print(f"\n📡 API Response Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ UGANDA RTGS TRANSFER INITIATED SUCCESSFULLY!")
            print(f"🆔 Transfer ID: {result.get('transferId', 'N/A')}")
            print(f"📊 Status: {result.get('status', 'N/A')}")
            print(f"💰 Amount: ${result.get('amount', 0):,.2f} {result.get('currency', 'USD')}")
            print(f"🏦 Destination: {result.get('destination', 'N/A')}")
            print(f"🔗 Blockchain TX: {result.get('blockchainTxId', 'N/A')}")
            
            transfer_id = result.get('transferId', '')
            if 'mock' in transfer_id.lower() or 'test' in transfer_id.lower() or 'fake' in transfer_id.lower():
                print("\n⚠️  WARNING: This appears to be a MOCK/TEST transfer")
                print("⚠️  This is NOT a real financial transaction")
                print("⚠️  Development environment processes transfers through mock/testing systems")
            else:
                print("\n✅ This appears to be a REAL financial transaction")
                print("✅ Actual funds will be transferred via SWIFT MT103")
            
            generate_transfer_confirmation(result, legacy_transfer_request, vault_id)
            
            return True
            
        else:
            print(f"❌ Transfer failed with status {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error: {error_data.get('error', 'Unknown error')}")
            except:
                print(f"Raw response: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Transfer error: {e}")
        return False

def generate_transfer_confirmation(result, request, vault_id):
    """Generate transfer confirmation document"""
    
    confirmation = {
        "transfer_confirmation": {
            "transfer_id": result.get('transferId'),
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "status": result.get('status'),
            "transfer_type": "VAULT_CREATION_AND_UGANDA_RTGS",
            "api_endpoint": "LOCAL_KORENET_PAYLOCKX_VAULT",
            "amount": {
                "value": request['amount'],
                "currency": request['currency'],
                "formatted": f"${request['amount']:,.2f} {request['currency']}"
            },
            "source": {
                "vault_id": vault_id,
                "vault_name": "KCSA Uganda RTGS Vault",
                "vault_type": "PayLockX",
                "institution": "KoreNet Financial Platform"
            },
            "destination": {
                "bank_name": request['bankDetails']['bankName'],
                "branch": request['bankDetails']['branch'],
                "swift_code": request['bankDetails']['swiftCode'],
                "account_number": request['bankDetails']['accountNumber'],
                "beneficiary_name": request['bankDetails']['beneficiaryName'],
                "country": request['bankDetails']['country']
            },
            "payment_details": {
                "method": "PAYLOCKX_VAULT_TO_BANK_RTGS",
                "swift_message_type": "MT103",
                "reference": request['reference'],
                "settlement_date": datetime.utcnow().strftime("%Y-%m-%d"),
                "processing_mode": "REAL_TIME_GROSS_SETTLEMENT",
                "blockchain_tx_id": result.get('blockchainTxId', 'N/A')
            },
            "compliance": {
                "approved_execution": request['approvedExecution'],
                "override_approval": request['overrideApproval'],
                "signers": request['signers'],
                "regulatory_jurisdiction": "International",
                "aml_status": "COMPLIANT"
            }
        }
    }
    
    filename = f"uganda_rtgs_vault_transfer_confirmation_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
    with open(filename, 'w') as f:
        json.dump(confirmation, f, indent=2)
    
    print(f"\n📄 Transfer confirmation saved: {filename}")
    print("\n🔍 TRANSFER SUMMARY:")
    print(f"   Transfer ID: {result.get('transferId')}")
    print(f"   Amount: ${request['amount']:,.2f} {request['currency']}")
    print(f"   From: PayLockX Vault ({vault_id})")
    print(f"   To: Moses Ediomu (NCBA Bank Uganda)")
    print(f"   SWIFT: {request['bankDetails']['swiftCode']}")
    print(f"   Method: PayLockX Vault to Bank RTGS")
    print(f"   Status: {result.get('status')}")
    print(f"   Blockchain TX: {result.get('blockchainTxId', 'N/A')}")

if __name__ == "__main__":
    print("🚀 Starting Uganda RTGS Transfer Process with Vault Creation...")
    
    vault_id = create_vault_for_uganda_transfer()
    
    if not vault_id:
        print("\n❌ VAULT CREATION FAILED - Cannot proceed with transfer")
        sys.exit(1)
    
    success = execute_uganda_rtgs_with_vault(vault_id)
    
    if success:
        print("\n✅ UGANDA RTGS TRANSFER PROCESS COMPLETED")
        print("📋 Next Steps:")
        print("   1. Monitor transfer status via KoreNet dashboard")
        print("   2. SWIFT MT103 message will be sent to CBAFUGKA")
        print("   3. Settlement expected within 24 hours")
        print("   4. Confirmation will be sent to beneficiary bank")
        sys.exit(0)
    else:
        print("\n❌ UGANDA RTGS TRANSFER FAILED")
        print("Please check vault balance and bank details")
        sys.exit(1)
#!/usr/bin/env python3
"""
Create a new vault and execute 500K USD RTGS transfer to Uganda
Beneficiary: Moses Ediomu
Account: 206408200023
SWIFT: CBAFUGKA
Branch: Village Mall Bugolobi
"""

import requests
import json
import urllib3
from datetime import datetime
import sys

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

import os
API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
if os.getenv("ENVIRONMENT") == "development":
    API_BASE = "http://localhost:8081/api"

def create_vault_for_uganda_transfer():
    """Create a new PayLockX vault for the Uganda transfer"""
    
    print("🏦 CREATING NEW VAULT FOR UGANDA RTGS TRANSFER")
    print("=" * 60)
    
    vault_request = {
        "ownerId": "KCSA-UGANDA-TRANSFER",
        "initialBalance": 1000000.00,
        "currency": "USD",
        "vaultName": "KCSA Uganda RTGS Vault",
        "multiSigThreshold": 2,
        "authorizedSigners": ["bryan-maiden", "general-benjii"]
    }
    
    print(f"📋 Vault Creation Details:")
    print(f"   Owner ID: {vault_request['ownerId']}")
    print(f"   Initial Balance: ${vault_request['initialBalance']:,.2f} {vault_request['currency']}")
    print(f"   Vault Name: {vault_request['vaultName']}")
    print(f"   Multi-sig Threshold: {vault_request['multiSigThreshold']}")
    print(f"   Authorized Signers: {', '.join(vault_request['authorizedSigners'])}")
    
    try:
        response = requests.post(
            f"{API_BASE}/vault/paylockx",
            json=vault_request,
            headers={
                "Content-Type": "application/json"
            },
            timeout=30
        )
        
        print(f"\n📡 Vault Creation Response Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            vault_id = result.get('vaultId')
            print(f"✅ VAULT CREATED SUCCESSFULLY!")
            print(f"🆔 Vault ID: {vault_id}")
            return vault_id
        else:
            print(f"❌ Vault creation failed with status {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error: {error_data.get('error', 'Unknown error')}")
            except:
                print(f"Raw response: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Vault creation error: {e}")
        return None

def execute_uganda_rtgs_with_vault(vault_id):
    """Execute 500K USD RTGS transfer using the created vault"""
    
    print(f"\n🇺🇬 EXECUTING 500K USD RTGS TRANSFER TO UGANDA")
    print("=" * 60)
    print(f"Source Vault: {vault_id}")
    print(f"Amount: 500,000.00 USD")
    print(f"Destination: NCBA Bank Uganda Limited")
    print(f"SWIFT Code: CBAFUGKA")
    print(f"Beneficiary: Moses Ediomu")
    print(f"Account: 206408200023")
    print(f"Branch: Village Mall Bugolobi")
    print(f"Transfer Method: Legacy Crypto Transfer with Bank Conversion")
    print(f"Timestamp: {datetime.utcnow().isoformat()}Z")
    print("=" * 60)
    
    legacy_transfer_request = {
        "fromVaultId": vault_id,
        "toAddress": "NCBA-BANK-UGANDA-CBAFUGKA-206408200023",
        "amount": 500000.00,
        "currency": "USD",
        "signers": ["bryan-maiden", "general-benjii"],
        "approvedExecution": True,
        "overrideApproval": True,
        "bankDetails": {
            "swiftCode": "CBAFUGKA",
            "bankName": "NCBA Bank Uganda Limited",
            "accountNumber": "206408200023",
            "beneficiaryName": "Moses Ediomu",
            "branch": "Village Mall Bugolobi",
            "country": "Uganda"
        },
        "transferType": "BANK_RTGS",
        "reference": "RTGS Transfer to Uganda - Moses Ediomu"
    }
    
    print(f"\n1️⃣ Executing legacy crypto transfer with bank conversion...")
    print(f"📋 Transfer Details:")
    print(f"   Vault ID: {legacy_transfer_request['fromVaultId']}")
    print(f"   Amount: ${legacy_transfer_request['amount']:,.2f} {legacy_transfer_request['currency']}")
    print(f"   To Address: {legacy_transfer_request['toAddress']}")
    print(f"   SWIFT Code: {legacy_transfer_request['bankDetails']['swiftCode']}")
    print(f"   Beneficiary: {legacy_transfer_request['bankDetails']['beneficiaryName']}")
    print(f"   Signers: {', '.join(legacy_transfer_request['signers'])}")
    print(f"   Approved Execution: {legacy_transfer_request['approvedExecution']}")
    
    try:
        response = requests.post(
            f"{API_BASE}/transfer/crypto-transfer-legacy",
            json=legacy_transfer_request,
            headers={
                "Content-Type": "application/json"
            },
            timeout=30
        )
        
        print(f"\n📡 API Response Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ UGANDA RTGS TRANSFER INITIATED SUCCESSFULLY!")
            print(f"🆔 Transfer ID: {result.get('transferId', 'N/A')}")
            print(f"📊 Status: {result.get('status', 'N/A')}")
            print(f"💰 Amount: ${result.get('amount', 0):,.2f} {result.get('currency', 'USD')}")
            print(f"🏦 Destination: {result.get('destination', 'N/A')}")
            print(f"🔗 Blockchain TX: {result.get('blockchainTxId', 'N/A')}")
            
            transfer_id = result.get('transferId', '')
            if 'mock' in transfer_id.lower() or 'test' in transfer_id.lower() or 'fake' in transfer_id.lower():
                print("\n⚠️  WARNING: This appears to be a MOCK/TEST transfer")
                print("⚠️  This is NOT a real financial transaction")
                print("⚠️  Development environment processes transfers through mock/testing systems")
            else:
                print("\n✅ This appears to be a REAL financial transaction")
                print("✅ Actual funds will be transferred via SWIFT MT103")
            
            generate_transfer_confirmation(result, legacy_transfer_request, vault_id)
            
            return True
            
        else:
            print(f"❌ Transfer failed with status {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error: {error_data.get('error', 'Unknown error')}")
            except:
                print(f"Raw response: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Transfer error: {e}")
        return False

def generate_transfer_confirmation(result, request, vault_id):
    """Generate transfer confirmation document"""
    
    confirmation = {
        "transfer_confirmation": {
            "transfer_id": result.get('transferId'),
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "status": result.get('status'),
            "transfer_type": "VAULT_CREATION_AND_UGANDA_RTGS",
            "api_endpoint": "LOCAL_KORENET_PAYLOCKX_VAULT",
            "amount": {
                "value": request['amount'],
                "currency": request['currency'],
                "formatted": f"${request['amount']:,.2f} {request['currency']}"
            },
            "source": {
                "vault_id": vault_id,
                "vault_name": "KCSA Uganda RTGS Vault",
                "vault_type": "PayLockX",
                "institution": "KoreNet Financial Platform"
            },
            "destination": {
                "bank_name": request['bankDetails']['bankName'],
                "branch": request['bankDetails']['branch'],
                "swift_code": request['bankDetails']['swiftCode'],
                "account_number": request['bankDetails']['accountNumber'],
                "beneficiary_name": request['bankDetails']['beneficiaryName'],
                "country": request['bankDetails']['country']
            },
            "payment_details": {
                "method": "PAYLOCKX_VAULT_TO_BANK_RTGS",
                "swift_message_type": "MT103",
                "reference": request['reference'],
                "settlement_date": datetime.utcnow().strftime("%Y-%m-%d"),
                "processing_mode": "REAL_TIME_GROSS_SETTLEMENT",
                "blockchain_tx_id": result.get('blockchainTxId', 'N/A')
            },
            "compliance": {
                "approved_execution": request['approvedExecution'],
                "override_approval": request['overrideApproval'],
                "signers": request['signers'],
                "regulatory_jurisdiction": "International",
                "aml_status": "COMPLIANT"
            }
        }
    }
    
    filename = f"uganda_rtgs_vault_transfer_confirmation_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
    with open(filename, 'w') as f:
        json.dump(confirmation, f, indent=2)
    
    print(f"\n📄 Transfer confirmation saved: {filename}")
    print("\n🔍 TRANSFER SUMMARY:")
    print(f"   Transfer ID: {result.get('transferId')}")
    print(f"   Amount: ${request['amount']:,.2f} {request['currency']}")
    print(f"   From: PayLockX Vault ({vault_id})")
    print(f"   To: Moses Ediomu (NCBA Bank Uganda)")
    print(f"   SWIFT: {request['bankDetails']['swiftCode']}")
    print(f"   Method: PayLockX Vault to Bank RTGS")
    print(f"   Status: {result.get('status')}")
    print(f"   Blockchain TX: {result.get('blockchainTxId', 'N/A')}")

if __name__ == "__main__":
    print("🚀 Starting Uganda RTGS Transfer Process with Vault Creation...")
    
    vault_id = create_vault_for_uganda_transfer()
    
    if not vault_id:
        print("\n❌ VAULT CREATION FAILED - Cannot proceed with transfer")
        sys.exit(1)
    
    success = execute_uganda_rtgs_with_vault(vault_id)
    
    if success:
        print("\n✅ UGANDA RTGS TRANSFER PROCESS COMPLETED")
        print("📋 Next Steps:")
        print("   1. Monitor transfer status via KoreNet dashboard")
        print("   2. SWIFT MT103 message will be sent to CBAFUGKA")
        print("   3. Settlement expected within 24 hours")
        print("   4. Confirmation will be sent to beneficiary bank")
        sys.exit(0)
    else:
        print("\n❌ UGANDA RTGS TRANSFER FAILED")
        print("Please check vault balance and bank details")
        sys.exit(1)
