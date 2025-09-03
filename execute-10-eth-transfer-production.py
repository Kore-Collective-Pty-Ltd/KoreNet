<<<<<<< HEAD
#!/usr/bin/env python3

import requests
import json
import sys
from datetime import datetime

def check_validator_health():
    """Check if the validator service is healthy and in production mode"""
    try:
        print("🏥 Checking production validator service health...")
        response = requests.get("https://api.korenet.cloud/api/validator/health", timeout=10)
        
        if response.status_code == 200:
            health_data = response.json()
            print("✅ Production Validator Health Check Passed")
            print(f"   Status: {health_data.get('message', 'Unknown')}")
            print(f"   Environment: {health_data.get('environment', 'Unknown')}")
            print(f"   Production Mode: {health_data.get('production_mode', False)}")
            print(f"   Active Validators: {health_data.get('validators_active', 0)}")
            print(f"   Mainnet Endpoints: {health_data.get('mainnet_endpoints', False)}")
            print(f"   Ethereum Node: {health_data.get('ethereum_node', 'Unknown')}")
            print(f"   Bitcoin Node: {health_data.get('bitcoin_node', 'Unknown')}")
            print(f"   Tron Node: {health_data.get('tron_node', 'Unknown')}")
            return True
        else:
            print(f"❌ Health check failed with status: {response.status_code}")
            return False
            
    except requests.exceptions.RequestException as e:
        print(f"❌ Failed to connect to validator service: {e}")
        return False

def execute_eth_transfer():
    """Execute 10 ETH transfer from KCSA vault to Binance wallet in production mode"""
    
    print("=" * 60)
    print("🏦 KoreNet PRODUCTION KCSA Vault ETH Transfer Execution")
    print("=" * 60)
    print()
    
    if not check_validator_health():
        print("❌ Validator service health check failed. Cannot proceed with transfer.")
        return False
    
    print()
    print("🔗 Executing 10 ETH transfer from KCSA vault to Binance wallet (PRODUCTION MODE)...")
    print(f"⏰ Timestamp: {datetime.utcnow().isoformat()}")
    
    transfer_payload = {
        "Amount": 10.0,
        "Currency": "ETH", 
        "ToAddress": "0x189e68461cde198755291c35933a2191ac7915d0",
        "FromVaultId": "12345678-1234-5678-9abc-123456789012",
        "Network": "mainnet"
    }
    
    print("💰 Transfer Details:")
    print(f"   Amount: {transfer_payload['Amount']} {transfer_payload['Currency']}")
    print(f"   From Vault: {transfer_payload['FromVaultId']}")
    print(f"   To Address: {transfer_payload['ToAddress']}")
    print(f"   Network: {transfer_payload['Network']}")
    print(f"   Blockchain: Ethereum (Mainnet)")
    print()
    
    try:
        print("🚀 Sending PRODUCTION transfer request to https://api.korenet.cloud/api/validator/ethereum/transfer...")
        
        response = requests.post(
            "https://api.korenet.cloud/api/validator/ethereum/transfer",
            json=transfer_payload,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        
        print(f"📡 Response Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ PRODUCTION Transfer Successful!")
            print("📋 Transaction Details:")
            print(f"   Transaction Hash: {result.get('transactionHash', 'N/A')}")
            print(f"   Block Number: {result.get('blockNumber', 'N/A')}")
            print(f"   Gas Used: {result.get('gasUsed', 'N/A')}")
            print(f"   Amount: {result.get('amount', 'N/A')} {result.get('currency', 'ETH')}")
            print(f"   To Address: {result.get('toAddress', 'N/A')}")
            print(f"   From Vault: {result.get('fromVaultId', 'N/A')}")
            print(f"   Blockchain: {result.get('blockchain', 'N/A')}")
            print(f"   Network: {result.get('network', 'N/A')}")
            print(f"   Node URL: {result.get('nodeUrl', 'N/A')}")
            print(f"   Chain ID: {result.get('chainId', 'N/A')}")
            print(f"   Production Mode: {result.get('production_mode', False)}")
            print(f"   Environment: {result.get('environment', 'N/A')}")
            print(f"   Timestamp: {result.get('timestamp', 'N/A')}")
            print()
            print(f"🔍 Transaction Hash for verification: {result.get('transactionHash', 'N/A')}")
            print("🌐 Verify at: https://user:e41bb6ab76b5f06d524488f71c0ac9f1@sentinel-ecosystem-repair-app-tunnel-5c7utrd8.devinapps.com")
            print(f"🔗 Etherscan: https://etherscan.io/tx/{result.get('transactionHash', 'N/A')}")
            print()
            print("=" * 60)
            print("🎉 PRODUCTION ETH TRANSFER COMPLETED SUCCESSFULLY!")
            print(f"📝 Transaction Hash: {result.get('transactionHash', 'N/A')}")
            print(f"🏭 Production Mode: {result.get('production_mode', False)}")
            print(f"🌐 Mainnet Network: {result.get('network', 'N/A')}")
            print("🔍 Use the transaction hash to verify on blockchain explorers")
            print("=" * 60)
            return True
            
        else:
            print(f"❌ Transfer failed with status {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error details: {error_data}")
            except:
                print(f"Error response: {response.text}")
            return False
            
    except requests.exceptions.RequestException as e:
        print(f"❌ Failed to connect to API: {e}")
        return False

if __name__ == "__main__":
    success = execute_eth_transfer()
    sys.exit(0 if success else 1)
||||||| merged common ancestors
=======
#!/usr/bin/env python3

import requests
import json
import sys
from datetime import datetime
import os
API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
if os.getenv("ENVIRONMENT") == "development":
    API_BASE = "http://localhost:8081/api"

def check_validator_health():
    """Check if the validator service is healthy and in production mode"""
    try:
        print("🏥 Checking production validator service health...")
        response = requests.get(f"{API_BASE}/validator/health", timeout=10)
        
        if response.status_code == 200:
            health_data = response.json()
            print("✅ Production Validator Health Check Passed")
            print(f"   Status: {health_data.get('message', 'Unknown')}")
            print(f"   Environment: {health_data.get('environment', 'Unknown')}")
            print(f"   Production Mode: {health_data.get('production_mode', False)}")
            print(f"   Active Validators: {health_data.get('validators_active', 0)}")
            print(f"   Mainnet Endpoints: {health_data.get('mainnet_endpoints', False)}")
            print(f"   Ethereum Node: {health_data.get('ethereum_node', 'Unknown')}")
            print(f"   Bitcoin Node: {health_data.get('bitcoin_node', 'Unknown')}")
            print(f"   Tron Node: {health_data.get('tron_node', 'Unknown')}")
            return True
        else:
            print(f"❌ Health check failed with status: {response.status_code}")
            return False
            
    except requests.exceptions.RequestException as e:
        print(f"❌ Failed to connect to validator service: {e}")
        return False

def execute_eth_transfer():
    """Execute 10 ETH transfer from KCSA vault to Binance wallet in production mode"""
    
    print("=" * 60)
    print("🏦 KoreNet PRODUCTION KCSA Vault ETH Transfer Execution")
    print("=" * 60)
    print()
    
    if not check_validator_health():
        print("❌ Validator service health check failed. Cannot proceed with transfer.")
        return False
    
    print()
    print("🔗 Executing 10 ETH transfer from KCSA vault to Binance wallet (PRODUCTION MODE)...")
    print(f"⏰ Timestamp: {datetime.utcnow().isoformat()}")
    
    transfer_payload = {
        "Amount": 10.0,
        "Currency": "ETH", 
        "ToAddress": "0x189e68461cde198755291c35933a2191ac7915d0",
        "FromVaultId": "12345678-1234-5678-9abc-123456789012",
        "Network": "mainnet"
    }
    
    print("💰 Transfer Details:")
    print(f"   Amount: {transfer_payload['Amount']} {transfer_payload['Currency']}")
    print(f"   From Vault: {transfer_payload['FromVaultId']}")
    print(f"   To Address: {transfer_payload['ToAddress']}")
    print(f"   Network: {transfer_payload['Network']}")
    print(f"   Blockchain: Ethereum (Mainnet)")
    print()
    
    try:
        print(f"🚀 Sending PRODUCTION transfer request to {API_BASE}/validator/ethereum/transfer...")
        
        response = requests.post(
            f"{API_BASE}/validator/ethereum/transfer",
            json=transfer_payload,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        
        print(f"📡 Response Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ PRODUCTION Transfer Successful!")
            print("📋 Transaction Details:")
            print(f"   Transaction Hash: {result.get('transactionHash', 'N/A')}")
            print(f"   Block Number: {result.get('blockNumber', 'N/A')}")
            print(f"   Gas Used: {result.get('gasUsed', 'N/A')}")
            print(f"   Amount: {result.get('amount', 'N/A')} {result.get('currency', 'ETH')}")
            print(f"   To Address: {result.get('toAddress', 'N/A')}")
            print(f"   From Vault: {result.get('fromVaultId', 'N/A')}")
            print(f"   Blockchain: {result.get('blockchain', 'N/A')}")
            print(f"   Network: {result.get('network', 'N/A')}")
            print(f"   Node URL: {result.get('nodeUrl', 'N/A')}")
            print(f"   Chain ID: {result.get('chainId', 'N/A')}")
            print(f"   Production Mode: {result.get('production_mode', False)}")
            print(f"   Environment: {result.get('environment', 'N/A')}")
            print(f"   Timestamp: {result.get('timestamp', 'N/A')}")
            print()
            print(f"🔍 Transaction Hash for verification: {result.get('transactionHash', 'N/A')}")
            print("🌐 Verify at: https://user:e41bb6ab76b5f06d524488f71c0ac9f1@sentinel-ecosystem-repair-app-tunnel-5c7utrd8.devinapps.com")
            print(f"🔗 Etherscan: https://etherscan.io/tx/{result.get('transactionHash', 'N/A')}")
            print()
            print("=" * 60)
            print("🎉 PRODUCTION ETH TRANSFER COMPLETED SUCCESSFULLY!")
            print(f"📝 Transaction Hash: {result.get('transactionHash', 'N/A')}")
            print(f"🏭 Production Mode: {result.get('production_mode', False)}")
            print(f"🌐 Mainnet Network: {result.get('network', 'N/A')}")
            print("🔍 Use the transaction hash to verify on blockchain explorers")
            print("=" * 60)
            return True
            
        else:
            print(f"❌ Transfer failed with status {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error details: {error_data}")
            except:
                print(f"Error response: {response.text}")
            return False
            
    except requests.exceptions.RequestException as e:
        print(f"❌ Failed to connect to API: {e}")
        return False

if __name__ == "__main__":
    success = execute_eth_transfer()
    sys.exit(0 if success else 1)
>>>>>>> origin/main
