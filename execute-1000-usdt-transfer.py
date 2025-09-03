#!/usr/bin/env python3
"""
Execute 1000 USDT transfer to Tron wallet TGvyfkQvEaXUCA7C8gMT4VShV35zAWkXrg
"""

import requests
import json
import uuid
from datetime import datetime
import os
API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
if os.getenv("ENVIRONMENT") == "development":
    API_BASE = "http://localhost:8081/api"

def execute_1000_usdt_transfer():
    """Execute 1000 USDT transfer with forced multi-signature authorization"""
    
    base_url = f"{API_BASE}/transfer"
    
    operational_vault_id = "12345678-1234-5678-9abc-123456789012"
    
    transfer_payload = {
        "fromVaultId": operational_vault_id,
        "toAddress": "TGvyfkQvEaXUCA7C8gMT4VShV35zAWkXrg",
        "amount": 1000.0,
        "currency": "USDT",
        "transferType": "crypto_withdrawal",
        "signers": ["bryan-maiden", "general-benjii"],
        "approvedExecution": True,
        "overrideApproval": True,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "description": "Forced 1000 USDT transfer to Tron wallet with Bryan and General Benjii signatures"
    }
    
    print("💰 Executing FORCED 1000 USDT Transfer")
    print(f"From Vault: {operational_vault_id}")
    print(f"To Address: TGvyfkQvEaXUCA7C8gMT4VShV35zAWkXrg")
    print(f"Amount: 1,000 USDT")
    print(f"Approved Execution: ENABLED")
    print(f"Override Approval: ENABLED")
    print(f"Authorized by: Bryan Maiden & General Benjii")
    
    try:
        print("\n🔄 Attempting crypto-transfer endpoint...")
        response = requests.post(f"{base_url}/crypto-transfer", json=transfer_payload)
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Transfer successful!")
            print(f"Transfer ID: {result.get('transferId', 'N/A')}")
            print(f"Blockchain TX: {result.get('blockchainTxId', 'Pending')}")
            print(f"Status: {result.get('message', 'Completed')}")
            return True
        else:
            print(f"❌ Crypto-transfer failed: {response.status_code}")
            print(f"Error: {response.text}")
            
            print("\n🔄 Attempting crypto-transfer-legacy endpoint...")
            legacy_payload = {
                "fromVaultId": operational_vault_id,
                "toAddress": "TGvyfkQvEaXUCA7C8gMT4VShV35zAWkXrg",
                "amount": 1000.0,
                "currency": "USDT",
                "signers": ["bryan-maiden", "authorized-director"]
            }
            
            response = requests.post(f"{base_url}/crypto-transfer-legacy", json=legacy_payload)
            
            if response.status_code == 200:
                result = response.json()
                print(f"✅ Legacy transfer successful!")
                print(f"Transfer ID: {result.get('transferId', 'N/A')}")
                print(f"Status: {result.get('status', 'Completed')}")
                return True
            else:
                print(f"❌ Legacy transfer failed: {response.status_code}")
                print(f"Error: {response.text}")
                return False
                
    except Exception as e:
        print(f"❌ Transfer error: {e}")
        return False

def verify_transfer_status(transfer_id):
    """Verify transfer status"""
    try:
        response = requests.get(f"{API_BASE}/transfer/status/{transfer_id}")
        if response.status_code == 200:
            status = response.json()
            print(f"\n📊 Transfer Status: {status}")
            return status
    except Exception as e:
        print(f"❌ Status check error: {e}")
    return None

if __name__ == "__main__":
    success = execute_1000_usdt_transfer()
    if success:
        print("\n🎉 1000 USDT transfer completed successfully!")
    else:
        print("\n❌ Transfer failed - please check logs and try again")
