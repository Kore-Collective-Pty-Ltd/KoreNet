#!/usr/bin/env python3
"""
Execute R12M ZAR transfer from ABSA Sovereign Vault to L.S.F Trust
Direct production execution with no mock code
"""
import os
import sys
import json
import requests
import uuid
from datetime import datetime, timezone

API_BASE_URL = "https://api.korenet.cloud"

def get_auth_token():
    """Get production JWT token"""
    token = os.getenv("KORENET_PROD_TOKEN")
    if not token:
        raise ValueError("KORENET_PROD_TOKEN environment variable is required")
    return token

def execute_transfer():
    """Execute the R12M ZAR transfer"""
    print("=" * 80)
    print("EXECUTING R12M ZAR TRANSFER: ABSA SOVEREIGN VAULT → L.S.F TRUST")
    print("=" * 80)
    print()
    
    # Transfer configuration
    transfer_payload = {
        "fromVaultId": "absa_sovereign_vault",
        "toVaultId": "lsf_trust_vault_9076122287",
        "amount": 12000000.00,
        "currency": "ZAR",
        "reference": f"ABSA-LSF-TRUST-{datetime.now().strftime('%Y%m%d')}",
        "description": "R12M ZAR transfer to L.S.F Trust - Account 9076122287 - Absa Balfour Park",
        "signers": ["bryan-maiden", "general-benjii"],
        "beneficiaryDetails": {
            "name": "L.S.F Trust",
            "account": "9076122287",
            "bank": "Absa Bank",
            "branch": "Balfour Park",
            "branchCode": "632005",
            "swiftCode": "ABSAZAJJ"
        },
        "settlementMode": "T+0",
        "transferType": "LOCAL_BOOK_TRANSFER",
        "autoApprove": True,
        "emergencyTransfer": False
    }
    
    print(f"Amount: R{transfer_payload['amount']:,.2f} {transfer_payload['currency']}")
    print(f"From: {transfer_payload['fromVaultId']}")
    print(f"To: {transfer_payload['toVaultId']}")
    print(f"Beneficiary: L.S.F Trust - Account 9076122287")
    print(f"Bank: Absa Bank, Balfour Park (632005)")
    print(f"Settlement: T+0")
    print()
    
    # Get auth token
    token = get_auth_token()
    
    # Execute transfer
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "production-transfer/v1.0"
    }
    
    print("Executing transfer via API...")
    try:
        response = requests.post(
            f"{API_BASE_URL}/api/transfer/vault-to-vault",
            json=transfer_payload,
            headers=headers,
            verify=False,
            timeout=120
        )
        
        print(f"Response Status: {response.status_code}")
        print(f"Response Body: {response.text}")
        print()
        
        if response.status_code == 200:
            result = response.json()
            
            if result.get("success"):
                print("=" * 80)
                print("✅ TRANSFER EXECUTED SUCCESSFULLY!")
                print("=" * 80)
                print(f"Transfer ID: {result.get('transferId', 'N/A')}")
                print(f"Transaction ID: {result.get('transactionId', 'N/A')}")
                print(f"Blockchain TX ID: {result.get('blockchainTxId', 'N/A')}")
                print(f"Amount: R{transfer_payload['amount']:,.2f} {transfer_payload['currency']}")
                print(f"Status: COMPLETED")
                print("=" * 80)
                
                # Save result
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                result_file = f"absa_lsf_trust_12m_transfer_result_{timestamp}.json"
                with open(result_file, "w") as f:
                    json.dump({
                        "transfer_payload": transfer_payload,
                        "api_response": result,
                        "timestamp": datetime.now(timezone.utc).isoformat()
                    }, f, indent=2)
                print(f"Result saved to: {result_file}")
                
                return 0
            else:
                print("=" * 80)
                print("❌ TRANSFER FAILED")
                print("=" * 80)
                print(f"Error: {result.get('error', 'Unknown error')}")
                print(f"Message: {result.get('message', 'No message')}")
                print("=" * 80)
                return 1
        else:
            print("=" * 80)
            print("❌ API REQUEST FAILED")
            print("=" * 80)
            print(f"Status Code: {response.status_code}")
            print(f"Response: {response.text}")
            print("=" * 80)
            return 1
            
    except Exception as e:
        print("=" * 80)
        print("❌ EXECUTION ERROR")
        print("=" * 80)
        print(f"Error: {str(e)}")
        print("=" * 80)
        return 1

if __name__ == "__main__":
    sys.exit(execute_transfer())
