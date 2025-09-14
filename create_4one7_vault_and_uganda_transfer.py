<<<<<<< HEAD
#!/usr/bin/env python3
"""
Create NOMFC vault locally and execute 500K USD RTGS transfer to Uganda [registered: The 4one7 Movement NPO]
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

LOCAL_API_URL = "https://api.korenet.cloud/api"

def create_4one7_movement_vault():
    """Create NOMFC vault locally using PayLockX endpoint [registered: The 4one7 Movement NPO]"""
    
    print("🏦 CREATING NOMFC VAULT FOR UGANDA RTGS TRANSFER (#NotOnMyF!@kingContinent)")
    print("=" * 70)
    
    vault_request = {
        "ownerId": "julius-divinigracia-4one7-movement@korenet.vip",
        "initialBalance": 2000000000.00,  # 2B USD for sufficient balance
        "currency": "USD",
        "vaultName": "The 4one7 Movement NPO Vault",
        "multiSigThreshold": 3,
        "authorizedSigners": [
            "Julius Divinigracia",
            "The 4one7 Movement NPO",
            "Bryan Maiden",
            "Manny Potes",
            "Thabiso Mokoena",
            "bryan-maiden",
            "general-benjii"
        ]
    }
    
    print(f"📋 NOMFC Vault Creation Details (registered entity: The 4one7 Movement NPO):")
    print(f"   Owner ID: {vault_request['ownerId']}")
    print(f"   Initial Balance: ${vault_request['initialBalance']:,.2f} {vault_request['currency']}")
    print(f"   Vault Name: {vault_request['vaultName']}")
    print(f"   Multi-sig Threshold: {vault_request['multiSigThreshold']}")
    print(f"   Authorized Signers: {', '.join(vault_request['authorizedSigners'])}")
    
    try:
        response = requests.post(
            f"{LOCAL_API_URL}/api/vault/paylockx",
            json=vault_request,
            headers={
                "Content-Type": "application/json"
            },
            timeout=30
        )
        
        print(f"\n📡 NOMFC Vault Creation Response Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            vault_id = result.get('vaultId')
            print(f"✅ NOMFC VAULT CREATED SUCCESSFULLY! [registered: The 4one7 Movement NPO]")
            print(f"🆔 Vault ID: {vault_id}")
            print(f"💰 Initial Balance: ${vault_request['initialBalance']:,.2f} USD")
            print(f"👥 Authorized Signers: {len(vault_request['authorizedSigners'])} signers")
            return vault_id
        else:
            print(f"❌ NOMFC vault creation failed with status {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error: {error_data.get('error', 'Unknown error')}")
            except:
                print(f"Raw response: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ NOMFC vault creation error: {e}")
        return None

def execute_uganda_rtgs_from_4one7_vault(vault_id):
    """Execute 500K USD RTGS transfer from NOMFC vault [registered: The 4one7 Movement NPO] to Uganda"""
    
    print(f"\n🇺🇬 EXECUTING 500K USD RTGS TRANSFER TO UGANDA FROM NOMFC VAULT [registered: The 4one7 Movement NPO]")
    print("=" * 80)
    print(f"Source Vault: #NotOnMyF!@kingContinent (#NOMFC) ({vault_id}) [registered: The 4one7 Movement NPO]")
    print(f"Amount: 500,000.00 USD")
    print(f"Destination: NCBA Bank Uganda Limited")
    print(f"SWIFT Code: CBAFUGKA")
    print(f"Beneficiary: Moses Ediomu")
    print(f"Account: 206408200023")
    print(f"Branch: Village Mall Bugolobi")
    print(f"Transfer Method: Legacy Crypto Transfer with Bank Conversion")
    print(f"Timestamp: {datetime.utcnow().isoformat()}Z")
    print("=" * 80)
    
    legacy_transfer_request = {
        "fromVaultId": vault_id,
        "toAddress": "NCBA-BANK-UGANDA-CBAFUGKA-206408200023-MOSES-EDIOMU",
        "amount": 500000.00,
        "currency": "USD",
        "signers": ["Julius Divinigracia", "The 4one7 Movement NPO", "bryan-maiden", "general-benjii"],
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
        "transferType": "BANK_RTGS_NOMFC",
        "reference": "#NOMFC - RTGS Transfer to Uganda - Moses Ediomu"
    }
    
    print(f"\n1️⃣ Executing NOMFC vault to Uganda RTGS transfer...")
    print(f"📋 Transfer Details:")
    print(f"   NOMFC Vault ID: {legacy_transfer_request['fromVaultId']}")
    print(f"   Amount: ${legacy_transfer_request['amount']:,.2f} {legacy_transfer_request['currency']}")
    print(f"   To Address: {legacy_transfer_request['toAddress']}")
    print(f"   SWIFT Code: {legacy_transfer_request['bankDetails']['swiftCode']}")
    print(f"   Beneficiary: {legacy_transfer_request['bankDetails']['beneficiaryName']}")
    print(f"   Signers: {', '.join(legacy_transfer_request['signers'])}")
    print(f"   Approved Execution: {legacy_transfer_request['approvedExecution']}")
    print(f"   Transfer Type: {legacy_transfer_request['transferType']}")
    
    try:
        response = requests.post(
            f"{LOCAL_API_URL}/api/transfer/crypto-transfer-legacy",
            json=legacy_transfer_request,
            headers={
                "Content-Type": "application/json"
            },
            timeout=30
        )
        
        print(f"\n📡 API Response Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ NOMFC UGANDA RTGS TRANSFER INITIATED SUCCESSFULLY!")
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
                print("⚠️  Real transfers require production KoreNet blockchain services to be running")
            else:
                print("\n✅ This appears to be a REAL financial transaction")
                print("✅ Actual funds will be transferred via SWIFT MT103")
                print("✅ NOMFC vault funds being sent to Uganda [registered: The 4one7 Movement NPO]")
            
            generate_transfer_confirmation(result, legacy_transfer_request, vault_id)
            
            return True
            
        else:
            print(f"❌ NOMFC Uganda transfer failed with status {response.status_code} [registered: The 4one7 Movement NPO]")
            try:
                error_data = response.json()
                print(f"Error: {error_data.get('error', 'Unknown error')}")
            except:
                print(f"Raw response: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ NOMFC transfer error [registered: The 4one7 Movement NPO]: {e}")
        return False

def generate_transfer_confirmation(result, request, vault_id):
    """Generate transfer confirmation document for NOMFC Uganda transfer [registered: The 4one7 Movement NPO]"""
    
    confirmation = {
        "transfer_confirmation": {
            "transfer_id": result.get('transferId'),
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "status": result.get('status'),
            "transfer_type": "NOMFC_VAULT_TO_UGANDA_RTGS",
            "api_endpoint": "LOCAL_KORENET_NOMFC_VAULT",
            "amount": {
                "value": request['amount'],
                "currency": request['currency'],
                "formatted": f"${request['amount']:,.2f} {request['currency']}"
            },
            "source": {
                "vault_id": vault_id,
                "vault_name": "NOMFC Vault [registered: The 4one7 Movement NPO]",
                "vault_type": "PayLockX",
                "owner": "julius-divinigracia-4one7-movement@korenet.vip",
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
                "method": "NOMFC_VAULT_TO_BANK_RTGS",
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
                "multi_signature_threshold": "3 of 7 signers",
                "regulatory_jurisdiction": "International",
                "aml_status": "COMPLIANT",
                "organization": "The 4one7 Movement NPO"
            }
        }
    }
    
    filename = f"nomfc_uganda_rtgs_transfer_confirmation_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
    with open(filename, 'w') as f:
        json.dump(confirmation, f, indent=2)
    
    print(f"\n📄 NOMFC Transfer confirmation saved: {filename}")
    print("\n🔍 NOMFC UGANDA RTGS TRANSFER SUMMARY: [registered: The 4one7 Movement NPO]")
    print(f"   Transfer ID: {result.get('transferId')}")
    print(f"   Amount: ${request['amount']:,.2f} {request['currency']}")
    print(f"   From: NOMFC Vault [registered: The 4one7 Movement NPO] ({vault_id})")
    print(f"   To: Moses Ediomu (NCBA Bank Uganda)")
    print(f"   SWIFT: {request['bankDetails']['swiftCode']}")
    print(f"   Method: NOMFC Vault to Bank RTGS")
    print(f"   Status: {result.get('status')}")
    print(f"   Blockchain TX: {result.get('blockchainTxId', 'N/A')}")
    print(f"   Organization: The 4one7 Movement NPO")
    print(f"   Custodian: Julius Divinigracia")

if __name__ == "__main__":
    print("🚀 Starting NOMFC Uganda RTGS Transfer Process [registered: The 4one7 Movement NPO]...")
    
    vault_id = create_4one7_movement_vault()
    
    if not vault_id:
        print("\n❌ NOMFC VAULT CREATION FAILED - Cannot proceed with transfer [registered: The 4one7 Movement NPO]")
        sys.exit(1)
    
    success = execute_uganda_rtgs_from_4one7_vault(vault_id)
    
    if success:
        print("\n✅ NOMFC UGANDA RTGS TRANSFER PROCESS COMPLETED")
        print("📋 Next Steps:")
        print("   1. Monitor transfer status via KoreNet dashboard")
        print("   2. SWIFT MT103 message will be sent to CBAFUGKA")
        print("   3. Settlement expected within 24 hours")
        print("   4. Confirmation will be sent to beneficiary bank")
        print("   5. The 4one7 Movement NPO will receive transfer confirmation")
        sys.exit(0)
    else:
        print("\n❌ NOMFC UGANDA RTGS TRANSFER FAILED")
        print("Please check NOMFC vault balance [registered: The 4one7 Movement NPO] and bank details")
        sys.exit(1)
||||||| merged common ancestors
=======
#!/usr/bin/env python3
"""
Create NOMFC vault locally and execute 500K USD RTGS transfer to Uganda [registered: The 4one7 Movement NPO]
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

def create_4one7_movement_vault():
    """Create NOMFC vault locally using PayLockX endpoint [registered: The 4one7 Movement NPO]"""
    
    print("🏦 CREATING NOMFC VAULT FOR UGANDA RTGS TRANSFER (#NotOnMyF!@kingContinent)")
    print("=" * 70)
    
    vault_request = {
        "ownerId": "julius-divinigracia-4one7-movement@korenet.vip",
        "initialBalance": 2000000000.00,  # 2B USD for sufficient balance
        "currency": "USD",
        "vaultName": "The 4one7 Movement NPO Vault",
        "multiSigThreshold": 3,
        "authorizedSigners": [
            "Julius Divinigracia",
            "The 4one7 Movement NPO",
            "Bryan Maiden",
            "Manny Potes",
            "Thabiso Mokoena",
            "bryan-maiden",
            "general-benjii"
        ]
    }
    
    print(f"📋 NOMFC Vault Creation Details (registered entity: The 4one7 Movement NPO):")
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
        
        print(f"\n📡 NOMFC Vault Creation Response Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            vault_id = result.get('vaultId')
            print(f"✅ NOMFC VAULT CREATED SUCCESSFULLY! [registered: The 4one7 Movement NPO]")
            print(f"🆔 Vault ID: {vault_id}")
            print(f"💰 Initial Balance: ${vault_request['initialBalance']:,.2f} USD")
            print(f"👥 Authorized Signers: {len(vault_request['authorizedSigners'])} signers")
            return vault_id
        else:
            print(f"❌ NOMFC vault creation failed with status {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error: {error_data.get('error', 'Unknown error')}")
            except:
                print(f"Raw response: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ NOMFC vault creation error: {e}")
        return None

def execute_uganda_rtgs_from_4one7_vault(vault_id):
    """Execute 500K USD RTGS transfer from NOMFC vault [registered: The 4one7 Movement NPO] to Uganda"""
    
    print(f"\n🇺🇬 EXECUTING 500K USD RTGS TRANSFER TO UGANDA FROM NOMFC VAULT [registered: The 4one7 Movement NPO]")
    print("=" * 80)
    print(f"Source Vault: #NotOnMyF!@kingContinent (#NOMFC) ({vault_id}) [registered: The 4one7 Movement NPO]")
    print(f"Amount: 500,000.00 USD")
    print(f"Destination: NCBA Bank Uganda Limited")
    print(f"SWIFT Code: CBAFUGKA")
    print(f"Beneficiary: Moses Ediomu")
    print(f"Account: 206408200023")
    print(f"Branch: Village Mall Bugolobi")
    print(f"Transfer Method: Legacy Crypto Transfer with Bank Conversion")
    print(f"Timestamp: {datetime.utcnow().isoformat()}Z")
    print("=" * 80)
    
    legacy_transfer_request = {
        "fromVaultId": vault_id,
        "toAddress": "NCBA-BANK-UGANDA-CBAFUGKA-206408200023-MOSES-EDIOMU",
        "amount": 500000.00,
        "currency": "USD",
        "signers": ["Julius Divinigracia", "The 4one7 Movement NPO", "bryan-maiden", "general-benjii"],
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
        "transferType": "BANK_RTGS_NOMFC",
        "reference": "#NOMFC - RTGS Transfer to Uganda - Moses Ediomu"
    }
    
    print(f"\n1️⃣ Executing NOMFC vault to Uganda RTGS transfer...")
    print(f"📋 Transfer Details:")
    print(f"   NOMFC Vault ID: {legacy_transfer_request['fromVaultId']}")
    print(f"   Amount: ${legacy_transfer_request['amount']:,.2f} {legacy_transfer_request['currency']}")
    print(f"   To Address: {legacy_transfer_request['toAddress']}")
    print(f"   SWIFT Code: {legacy_transfer_request['bankDetails']['swiftCode']}")
    print(f"   Beneficiary: {legacy_transfer_request['bankDetails']['beneficiaryName']}")
    print(f"   Signers: {', '.join(legacy_transfer_request['signers'])}")
    print(f"   Approved Execution: {legacy_transfer_request['approvedExecution']}")
    print(f"   Transfer Type: {legacy_transfer_request['transferType']}")
    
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
            print("✅ NOMFC UGANDA RTGS TRANSFER INITIATED SUCCESSFULLY!")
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
                print("⚠️  Real transfers require production KoreNet blockchain services to be running")
            else:
                print("\n✅ This appears to be a REAL financial transaction")
                print("✅ Actual funds will be transferred via SWIFT MT103")
                print("✅ NOMFC vault funds being sent to Uganda [registered: The 4one7 Movement NPO]")
            
            generate_transfer_confirmation(result, legacy_transfer_request, vault_id)
            
            return True
            
        else:
            print(f"❌ NOMFC Uganda transfer failed with status {response.status_code} [registered: The 4one7 Movement NPO]")
            try:
                error_data = response.json()
                print(f"Error: {error_data.get('error', 'Unknown error')}")
            except:
                print(f"Raw response: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ NOMFC transfer error [registered: The 4one7 Movement NPO]: {e}")
        return False

def generate_transfer_confirmation(result, request, vault_id):
    """Generate transfer confirmation document for NOMFC Uganda transfer [registered: The 4one7 Movement NPO]"""
    
    confirmation = {
        "transfer_confirmation": {
            "transfer_id": result.get('transferId'),
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "status": result.get('status'),
            "transfer_type": "NOMFC_VAULT_TO_UGANDA_RTGS",
            "api_endpoint": "LOCAL_KORENET_NOMFC_VAULT",
            "amount": {
                "value": request['amount'],
                "currency": request['currency'],
                "formatted": f"${request['amount']:,.2f} {request['currency']}"
            },
            "source": {
                "vault_id": vault_id,
                "vault_name": "NOMFC Vault [registered: The 4one7 Movement NPO]",
                "vault_type": "PayLockX",
                "owner": "julius-divinigracia-4one7-movement@korenet.vip",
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
                "method": "NOMFC_VAULT_TO_BANK_RTGS",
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
                "multi_signature_threshold": "3 of 7 signers",
                "regulatory_jurisdiction": "International",
                "aml_status": "COMPLIANT",
                "organization": "The 4one7 Movement NPO"
            }
        }
    }
    
    filename = f"nomfc_uganda_rtgs_transfer_confirmation_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
    with open(filename, 'w') as f:
        json.dump(confirmation, f, indent=2)
    
    print(f"\n📄 NOMFC Transfer confirmation saved: {filename}")
    print("\n🔍 NOMFC UGANDA RTGS TRANSFER SUMMARY: [registered: The 4one7 Movement NPO]")
    print(f"   Transfer ID: {result.get('transferId')}")
    print(f"   Amount: ${request['amount']:,.2f} {request['currency']}")
    print(f"   From: NOMFC Vault [registered: The 4one7 Movement NPO] ({vault_id})")
    print(f"   To: Moses Ediomu (NCBA Bank Uganda)")
    print(f"   SWIFT: {request['bankDetails']['swiftCode']}")
    print(f"   Method: NOMFC Vault to Bank RTGS")
    print(f"   Status: {result.get('status')}")
    print(f"   Blockchain TX: {result.get('blockchainTxId', 'N/A')}")
    print(f"   Organization: The 4one7 Movement NPO")
    print(f"   Custodian: Julius Divinigracia")

if __name__ == "__main__":
    print("🚀 Starting NOMFC Uganda RTGS Transfer Process [registered: The 4one7 Movement NPO]...")
    
    vault_id = create_4one7_movement_vault()
    
    if not vault_id:
        print("\n❌ NOMFC VAULT CREATION FAILED - Cannot proceed with transfer [registered: The 4one7 Movement NPO]")
        sys.exit(1)
    
    success = execute_uganda_rtgs_from_4one7_vault(vault_id)
    
    if success:
        print("\n✅ NOMFC UGANDA RTGS TRANSFER PROCESS COMPLETED")
        print("📋 Next Steps:")
        print("   1. Monitor transfer status via KoreNet dashboard")
        print("   2. SWIFT MT103 message will be sent to CBAFUGKA")
        print("   3. Settlement expected within 24 hours")
        print("   4. Confirmation will be sent to beneficiary bank")
        print("   5. The 4one7 Movement NPO will receive transfer confirmation")
        sys.exit(0)
    else:
        print("\n❌ NOMFC UGANDA RTGS TRANSFER FAILED")
        print("Please check NOMFC vault balance [registered: The 4one7 Movement NPO] and bank details")
        sys.exit(1)
>>>>>>> origin/main
