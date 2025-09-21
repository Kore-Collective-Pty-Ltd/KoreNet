<<<<<<< HEAD

#!/usr/bin/env python3
"""
Execute 1000 USDC transfer to Ethereum address 0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5
Using Ethereum Validator Service
"""

import requests
import json
import uuid
from datetime import datetime

def execute_1000_usdc_transfer():
    """Execute 1000 USDC transfer using Ethereum validator"""
    
    base_url = "https://api.korenet.cloud/api/transfer"

    
    operational_vault_id = "12345678-1234-5678-9abc-123456789012"
    
    transfer_payload = {
        "fromVaultId": operational_vault_id,
        "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
        "amount": 1000.0,
        "currency": "USDC",
        "transferType": "crypto_withdrawal",
        "network": "ethereum",
        "validator": "ethereum_validator",
        "signers": ["bryan-maiden", "general-benjii"],
        "approvedExecution": True,
        "overrideApproval": True,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "description": "1000 USDC transfer to Ethereum address using validator service"
    }
    
    print("💰 Executing 1000 USDC Transfer via Ethereum Validator")
    print(f"From Vault: {operational_vault_id}")
    print(f"To Address: 0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5")
    print(f"Amount: 1,000 USDC")
    print(f"Network: Ethereum")
    print(f"Validator: Ethereum Validator Service")
    print(f"Approved Execution: ENABLED")
    print(f"Override Approval: ENABLED")
    print(f"Authorized by: Bryan Maiden & General Benjii")
    
    try:
        print("\n🔄 Attempting validator crypto-transfer endpoint...")
        response = requests.post(f"{base_url}/validator/ethereum/transfer", json=transfer_payload)
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Validator transfer successful!")
            print(f"Transfer ID: {result.get('transferId', 'N/A')}")
            print(f"Blockchain TX: {result.get('blockchainTxId', 'Pending')}")
            print(f"Validator Status: {result.get('validatorStatus', 'Processing')}")
            print(f"Status: {result.get('message', 'Completed')}")
            return True
        else:
            print(f"❌ Validator transfer failed: {response.status_code}")
            print(f"Error: {response.text}")
            
            print("\n🔄 Attempting standard crypto-transfer endpoint...")
            response = requests.post(f"{base_url}/crypto-transfer", json=transfer_payload)
            
            if response.status_code == 200:
                result = response.json()
                print(f"✅ Standard transfer successful!")
                print(f"Transfer ID: {result.get('transferId', 'N/A')}")
                print(f"Blockchain TX: {result.get('blockchainTxId', 'Pending')}")
                print(f"Status: {result.get('message', 'Completed')}")
                return True
            else:
                print(f"❌ Standard transfer failed: {response.status_code}")
                print(f"Error: {response.text}")
                
                print("\n🔄 Attempting crypto-transfer-legacy endpoint...")
                legacy_payload = {
                    "fromVaultId": operational_vault_id,
                    "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
                    "amount": 1000.0,
                    "currency": "USDC",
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
        response = requests.get(f"https://api.korenet.cloud/api/transfer/status/{transfer_id}")

        if response.status_code == 200:
            status = response.json()
            print(f"\n📊 Transfer Status: {status}")
            return status
    except Exception as e:
        print(f"❌ Status check error: {e}")
    return None

if __name__ == "__main__":
    success = execute_1000_usdc_transfer()
    if success:
        print("\n🎉 1000 USDC transfer completed successfully!")
    else:
        print("\n❌ Transfer failed - please check logs and try again")
||||||| merged common ancestors


=======
#!/usr/bin/env python3
"""
Execute 1000 USDC transfer to Ethereum address 0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5
Using Ethereum Validator Service
"""

import requests
import json
import uuid
from datetime import datetime

def execute_1000_usdc_transfer():
    """Execute 1000 USDC transfer using Ethereum validator"""
    
    base_url = "https://api.korenet.cloud/api/transfer"
    base_url = "http://localhost:8081/api/transfer"
    
    operational_vault_id = "12345678-1234-5678-9abc-123456789012"
    
    transfer_payload = {
        "fromVaultId": operational_vault_id,
        "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
        "amount": 1000.0,
        "currency": "USDC",
        "transferType": "crypto_withdrawal",
        "network": "ethereum",
        "validator": "ethereum_validator",
        "signers": ["bryan-maiden", "general-benjii"],
        "approvedExecution": True,
        "overrideApproval": True,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "description": "1000 USDC transfer to Ethereum address using validator service"
    }
    
    print("💰 Executing 1000 USDC Transfer via Ethereum Validator")
    print(f"From Vault: {operational_vault_id}")
    print(f"To Address: 0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5")
    print(f"Amount: 1,000 USDC")
    print(f"Network: Ethereum")
    print(f"Validator: Ethereum Validator Service")
    print(f"Approved Execution: ENABLED")
    print(f"Override Approval: ENABLED")
    print(f"Authorized by: Bryan Maiden & General Benjii")
    
    try:
        print("\n🔄 Attempting validator crypto-transfer endpoint...")
        response = requests.post(f"{base_url}/validator/ethereum/transfer", json=transfer_payload)
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Validator transfer successful!")
            print(f"Transfer ID: {result.get('transferId', 'N/A')}")
            print(f"Blockchain TX: {result.get('blockchainTxId', 'Pending')}")
            print(f"Validator Status: {result.get('validatorStatus', 'Processing')}")
            print(f"Status: {result.get('message', 'Completed')}")
            return True
        else:
            print(f"❌ Validator transfer failed: {response.status_code}")
            print(f"Error: {response.text}")
            
            print("\n🔄 Attempting standard crypto-transfer endpoint...")
            response = requests.post(f"{base_url}/crypto-transfer", json=transfer_payload)
            
            if response.status_code == 200:
                result = response.json()
                print(f"✅ Standard transfer successful!")
                print(f"Transfer ID: {result.get('transferId', 'N/A')}")
                print(f"Blockchain TX: {result.get('blockchainTxId', 'Pending')}")
                print(f"Status: {result.get('message', 'Completed')}")
                return True
            else:
                print(f"❌ Standard transfer failed: {response.status_code}")
                print(f"Error: {response.text}")
                
                print("\n🔄 Attempting crypto-transfer-legacy endpoint...")
                legacy_payload = {
                    "fromVaultId": operational_vault_id,
                    "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
                    "amount": 1000.0,
                    "currency": "USDC",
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
        response = requests.get(f"https://api.korenet.cloud/api/transfer/status/{transfer_id}")
        response = requests.get(f"http://localhost:8081/api/transfer/status/{transfer_id}")
        if response.status_code == 200:
            status = response.json()
            print(f"\n📊 Transfer Status: {status}")
            return status
    except Exception as e:
        print(f"❌ Status check error: {e}")
    return None

if __name__ == "__main__":
    success = execute_1000_usdc_transfer()
    if success:
        print("\n🎉 1000 USDC transfer completed successfully!")
    else:
        print("\n❌ Transfer failed - please check logs and try again")

#!/usr/bin/env python3
"""
Execute 1000 USDC transfer to Ethereum address 0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5
Using Ethereum Validator Service
"""

import requests
import json
import uuid
from datetime import datetime
import os

API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
if os.getenv("ENVIRONMENT") == "development":
    API_BASE = "http://localhost:8081/api/v1"

def execute_1000_usdc_transfer():
    """Execute 1000 USDC transfer using Ethereum validator"""
    
    base_url = f"{API_BASE}/transfer"
    
    operational_vault_id = "12345678-1234-5678-9abc-123456789012"
    
    transfer_payload = {
        "fromVaultId": operational_vault_id,
        "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
        "amount": 1000.0,
        "currency": "USDC",
        "transferType": "crypto_withdrawal",
        "network": "ethereum",
        "validator": "ethereum_validator",
        "signers": ["bryan-maiden", "general-benjii"],
        "approvedExecution": True,
        "overrideApproval": True,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "description": "1000 USDC transfer to Ethereum address using validator service"
    }
    
    print("💰 Executing 1000 USDC Transfer via Ethereum Validator")
    print(f"From Vault: {operational_vault_id}")
    print(f"To Address: 0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5")
    print(f"Amount: 1,000 USDC")
    print(f"Network: Ethereum")
    print(f"Validator: Ethereum Validator Service")
    print(f"Approved Execution: ENABLED")
    print(f"Override Approval: ENABLED")
    print(f"Authorized by: Bryan Maiden & General Benjii")
    
    try:
        print("\n🔄 Attempting validator crypto-transfer endpoint...")
        response = requests.post(f"{base_url}/validator/ethereum/transfer", json=transfer_payload)
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Validator transfer successful!")
            print(f"Transfer ID: {result.get('transferId', 'N/A')}")
            print(f"Blockchain TX: {result.get('blockchainTxId', 'Pending')}")
            print(f"Validator Status: {result.get('validatorStatus', 'Processing')}")
            print(f"Status: {result.get('message', 'Completed')}")
            return True
        else:
            print(f"❌ Validator transfer failed: {response.status_code}")
            print(f"Error: {response.text}")
            
            print("\n🔄 Attempting standard crypto-transfer endpoint...")
            response = requests.post(f"{base_url}/crypto-transfer", json=transfer_payload)
            
            if response.status_code == 200:
                result = response.json()
                print(f"✅ Standard transfer successful!")
                print(f"Transfer ID: {result.get('transferId', 'N/A')}")
                print(f"Blockchain TX: {result.get('blockchainTxId', 'Pending')}")
                print(f"Status: {result.get('message', 'Completed')}")
                return True
            else:
                print(f"❌ Standard transfer failed: {response.status_code}")
                print(f"Error: {response.text}")
                
                print("\n🔄 Attempting crypto-transfer-legacy endpoint...")
                legacy_payload = {
                    "fromVaultId": operational_vault_id,
                    "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
                    "amount": 1000.0,
                    "currency": "USDC",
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
    success = execute_1000_usdc_transfer()
    if success:
        print("\n🎉 1000 USDC transfer completed successfully!")
    else:
        print("\n❌ Transfer failed - please check logs and try again")
>>>>>>> 4984e1371b8b0adf83eea6d337f1914fe885cfe8
