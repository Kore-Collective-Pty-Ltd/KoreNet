#!/usr/bin/env python3

import requests
import json
import time
from datetime import datetime

def execute_eth_transfer():
    """Execute 10 ETH transfer from KCSA vault to Binance wallet"""
    
    print("🔗 Executing 10 ETH transfer from KCSA vault to Binance wallet...")
    print(f"⏰ Timestamp: {datetime.now().isoformat()}")
    
    transfer_payload = {
        "Amount": 10.0,
        "Currency": "ETH", 
        "ToAddress": "0x189e68461cde198755291c35933a2191ac7915d0",
        "FromVaultId": "12345678-1234-5678-9abc-123456789012"
    }
    
    print(f"💰 Transfer Details:")
    print(f"   Amount: {transfer_payload['Amount']} {transfer_payload['Currency']}")
    print(f"   From Vault: {transfer_payload['FromVaultId']}")
    print(f"   To Address: {transfer_payload['ToAddress']}")
    print(f"   Blockchain: Ethereum")
    
    api_url = "https://api.korenet.cloud/api/validator/ethereum/transfer"
    
    try:
        print(f"\n🚀 Sending transfer request to {api_url}...")
        
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        
        response = requests.post(
            api_url,
            json=transfer_payload,
            headers=headers,
            timeout=30
        )
        
        print(f"📡 Response Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Transfer Successful!")
            print(f"📋 Transaction Details:")
            print(f"   Transaction Hash: {result.get('transactionHash', 'N/A')}")
            print(f"   Block Number: {result.get('blockNumber', 'N/A')}")
            print(f"   Gas Used: {result.get('gasUsed', 'N/A')}")
            print(f"   Blockchain: {result.get('blockchain', 'N/A')}")
            print(f"   Node URL: {result.get('nodeUrl', 'N/A')}")
            print(f"   Timestamp: {result.get('timestamp', 'N/A')}")
            
            tx_hash = result.get('transactionHash')
            if tx_hash:
                print(f"\n🔍 Transaction Hash for verification: {tx_hash}")
                print(f"🌐 Verify at: http://verify.korenet.cloud")
                print(f"🔗 Etherscan: https://etherscan.io/tx/{tx_hash}")
            
            return True, result
            
        else:
            error_data = response.json() if response.content else {}
            print(f"❌ Transfer Failed!")
            print(f"   Error: {error_data.get('error', 'Unknown error')}")
            print(f"   Status: {response.status_code}")
            return False, error_data
            
    except requests.exceptions.ConnectionError:
        print(f"❌ Connection Error: Could not connect to KoreNet API at {api_url}")
        print(f"💡 Make sure the KoreNet API is running on port 8081")
        return False, {"error": "Connection failed"}
        
    except requests.exceptions.Timeout:
        print(f"⏱️ Timeout Error: Request timed out after 30 seconds")
        return False, {"error": "Request timeout"}
        
    except Exception as e:
        print(f"❌ Unexpected Error: {str(e)}")
        return False, {"error": str(e)}

def check_validator_health():
    """Check if validator services are enabled and healthy"""
    
    print("\n🏥 Checking validator service health...")
    
    try:
        health_url = "https://api.korenet.cloud/api/validator/health"
        response = requests.get(health_url, timeout=10)
        
        if response.status_code == 200:
            health_data = response.json()
            print(f"✅ Validator Health Check Passed")
            print(f"   Status: {health_data.get('message', 'N/A')}")
            print(f"   Active Validators: {health_data.get('validators_active', 'N/A')}")
            print(f"   Blockchain Nodes: {health_data.get('blockchain_nodes_connected', 'N/A')}")
            return True
        else:
            print(f"❌ Validator Health Check Failed: {response.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ Health Check Error: {str(e)}")
        return False

def main():
    """Main execution function"""
    
    print("=" * 60)
    print("🏦 KoreNet KCSA Vault ETH Transfer Execution")
    print("=" * 60)
    
    if not check_validator_health():
        print("\n⚠️ Validator services are not healthy. Transfer may fail.")
        print("💡 Make sure the KoreNet API is running and validators are enabled.")
    
    success, result = execute_eth_transfer()
    
    print("\n" + "=" * 60)
    if success:
        print("🎉 ETH TRANSFER COMPLETED SUCCESSFULLY!")
        print(f"📝 Transaction Hash: {result.get('transactionHash', 'N/A')}")
        print("🔍 Use the transaction hash to verify on blockchain explorers")
    else:
        print("💥 ETH TRANSFER FAILED!")
        print("🔧 Check the error details above and try again")
    print("=" * 60)

if __name__ == "__main__":
    main()

#!/usr/bin/env python3

import requests
import json
import time
from datetime import datetime
import os

API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
if os.getenv("ENVIRONMENT") == "development":
    API_BASE = "http://localhost:8081/api"

def execute_eth_transfer():
    """Execute 10 ETH transfer from KCSA vault to Binance wallet"""
    
    print("🔗 Executing 10 ETH transfer from KCSA vault to Binance wallet...")
    print(f"⏰ Timestamp: {datetime.now().isoformat()}")
    
    transfer_payload = {
        "Amount": 10.0,
        "Currency": "ETH", 
        "ToAddress": "0x189e68461cde198755291c35933a2191ac7915d0",
        "FromVaultId": "12345678-1234-5678-9abc-123456789012"
    }
    
    print(f"💰 Transfer Details:")
    print(f"   Amount: {transfer_payload['Amount']} {transfer_payload['Currency']}")
    print(f"   From Vault: {transfer_payload['FromVaultId']}")
    print(f"   To Address: {transfer_payload['ToAddress']}")
    print(f"   Blockchain: Ethereum")
    
    api_url = f"{API_BASE}/validator/ethereum/transfer"
    
    try:
        print(f"\n🚀 Sending transfer request to {api_url}...")
        
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        
        response = requests.post(
            api_url,
            json=transfer_payload,
            headers=headers,
            timeout=30
        )
        
        print(f"📡 Response Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Transfer Successful!")
            print(f"📋 Transaction Details:")
            print(f"   Transaction Hash: {result.get('transactionHash', 'N/A')}")
            print(f"   Block Number: {result.get('blockNumber', 'N/A')}")
            print(f"   Gas Used: {result.get('gasUsed', 'N/A')}")
            print(f"   Blockchain: {result.get('blockchain', 'N/A')}")
            print(f"   Node URL: {result.get('nodeUrl', 'N/A')}")
            print(f"   Timestamp: {result.get('timestamp', 'N/A')}")
            
            tx_hash = result.get('transactionHash')
            if tx_hash:
                print(f"\n🔍 Transaction Hash for verification: {tx_hash}")
                print(f"🌐 Verify at: http://verify.korenet.cloud")
                print(f"🔗 Etherscan: https://etherscan.io/tx/{tx_hash}")
            
            return True, result
            
        else:
            error_data = response.json() if response.content else {}
            print(f"❌ Transfer Failed!")
            print(f"   Error: {error_data.get('error', 'Unknown error')}")
            print(f"   Status: {response.status_code}")
            return False, error_data
            
    except requests.exceptions.ConnectionError:
        print(f"❌ Connection Error: Could not connect to KoreNet API at {api_url}")
        print(f"💡 Make sure the KoreNet API is running on port 8081")
        return False, {"error": "Connection failed"}
        
    except requests.exceptions.Timeout:
        print(f"⏱️ Timeout Error: Request timed out after 30 seconds")
        return False, {"error": "Request timeout"}
        
    except Exception as e:
        print(f"❌ Unexpected Error: {str(e)}")
        return False, {"error": str(e)}

def check_validator_health():
    """Check if validator services are enabled and healthy"""
    
    print("\n🏥 Checking validator service health...")
    
    try:
        health_url = f"{API_BASE}/validator/health"
        response = requests.get(health_url, timeout=10)
        
        if response.status_code == 200:
            health_data = response.json()
            print(f"✅ Validator Health Check Passed")
            print(f"   Status: {health_data.get('message', 'N/A')}")
            print(f"   Active Validators: {health_data.get('validators_active', 'N/A')}")
            print(f"   Blockchain Nodes: {health_data.get('blockchain_nodes_connected', 'N/A')}")
            return True
        else:
            print(f"❌ Validator Health Check Failed: {response.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ Health Check Error: {str(e)}")
        return False

def main():
    """Main execution function"""
    
    print("=" * 60)
    print("🏦 KoreNet KCSA Vault ETH Transfer Execution")
    print("=" * 60)
    
    if not check_validator_health():
        print("\n⚠️ Validator services are not healthy. Transfer may fail.")
        print("💡 Make sure the KoreNet API is running and validators are enabled.")
    
    success, result = execute_eth_transfer()
    
    print("\n" + "=" * 60)
    if success:
        print("🎉 ETH TRANSFER COMPLETED SUCCESSFULLY!")
        print(f"📝 Transaction Hash: {result.get('transactionHash', 'N/A')}")
        print("🔍 Use the transaction hash to verify on blockchain explorers")
    else:
        print("💥 ETH TRANSFER FAILED!")
        print("🔧 Check the error details above and try again")
    print("=" * 60)

if __name__ == "__main__":
    main()
