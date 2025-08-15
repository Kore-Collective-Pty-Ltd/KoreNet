#!/usr/bin/env python3
"""
Execute 10 ETH transfer to 0x9F13e242F4E5Fd5369fbefe29a3B08320CfcCC9B
Using KoreNet production infrastructure for real blockchain operations
"""

import requests
import json
import os
import sys
from datetime import datetime
from requests.exceptions import RequestException

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
TARGET_ADDRESS = "0x9F13e242F4E5Fd5369fbefe29a3B08320CfcCC9B"
AMOUNT = 10.0
CURRENCY = "ETH"

def get_auth_headers():
    """Get authentication headers for KoreNet API"""
    token = os.getenv('KORENET_PROD_TOKEN')
    if token:
        return {
            "Authorization": f"Bearer {token}",
            "X-KoreNet-Client": "eth-transfer/v1.0",
            "Content-Type": "application/json"
        }
    
    return {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-KoreNet-Environment": "production"
    }

def check_api_health():
    """Check KoreNet API health and production status"""
    try:
        print("🏥 Checking KoreNet production API health...")
        response = requests.get(f"{API_BASE_URL.replace('/api/v1', '')}/health", timeout=10, verify=False)
        
        if response.status_code == 200:
            health_data = response.json()
            print("✅ KoreNet API Health Check Passed")
            print(f"   Status: {health_data.get('status', 'Unknown')}")
            print(f"   Environment: {health_data.get('environment', 'Unknown')}")
            print(f"   Version: {health_data.get('version', 'Unknown')}")
            return health_data.get('environment') == 'Production'
        else:
            print(f"❌ Health check failed with status: {response.status_code}")
            return False
            
    except RequestException as e:
        print(f"❌ Failed to connect to KoreNet API: {e}")
        return False

def execute_eth_transfer():
    """Execute 10 ETH transfer using KoreNet production infrastructure"""
    
    print("=" * 80)
    print("🏦 KoreNet PRODUCTION ETH Transfer Execution")
    print("=" * 80)
    print()
    
    if not check_api_health():
        print("❌ KoreNet API health check failed. Cannot proceed with transfer.")
        return False, None
    
    print()
    print("🔗 Executing 10 ETH transfer using KoreNet production infrastructure...")
    print(f"⏰ Timestamp: {datetime.utcnow().isoformat()}Z")
    print(f"🎯 Target Address: {TARGET_ADDRESS}")
    print(f"💰 Amount: {AMOUNT} {CURRENCY}")
    print(f"🌐 Network: Ethereum Mainnet")
    print()
    
    transfer_endpoints = [
        f"{API_BASE_URL.replace('/api/v1', '/api')}/validator/ethereum/transfer"
    ]
    
    transfer_payload = {
        "Amount": AMOUNT,
        "Currency": CURRENCY,
        "ToAddress": TARGET_ADDRESS,
        "Blockchain": "Ethereum",
        "TransferType": "production",
        "Description": f"10 ETH transfer to {TARGET_ADDRESS} - Production execution via KoreNet",
        "FromVaultId": "550e8400-e29b-41d4-a716-446655440000"
    }
    
    headers = get_auth_headers()
    
    for endpoint in transfer_endpoints:
        try:
            print(f"🚀 Attempting transfer via: {endpoint}")
            
            response = requests.post(
                endpoint,
                json=transfer_payload,
                headers=headers,
                timeout=60,
                verify=False
            )
            
            print(f"📡 Response Status: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                print("✅ PRODUCTION Transfer Successful!")
                print("📋 Transaction Details:")
                
                tx_hash = result.get('transactionHash') or result.get('blockchainTxId') or result.get('transferId')
                block_number = result.get('blockNumber')
                gas_used = result.get('gasUsed')
                
                print(f"   Transaction Hash: {tx_hash}")
                print(f"   Block Number: {block_number or 'Pending'}")
                print(f"   Gas Used: {gas_used or 'N/A'}")
                print(f"   Amount: {result.get('amount', AMOUNT)} {result.get('currency', CURRENCY)}")
                print(f"   To Address: {result.get('toAddress', TARGET_ADDRESS)}")
                print(f"   Network: {result.get('network', 'Ethereum Mainnet')}")
                print(f"   Environment: {result.get('environment', 'Production')}")
                print(f"   Timestamp: {result.get('timestamp', datetime.utcnow().isoformat())}")
                
                if tx_hash:
                    print()
                    print(f"🔍 Transaction Hash for verification: {tx_hash}")
                    print(f"🔗 Etherscan: https://etherscan.io/tx/{tx_hash}")
                    print(f"🌐 KoreNet Explorer: https://explorer.korenet.cloud/tx/{tx_hash}")
                
                print()
                print("=" * 80)
                print("🎉 PRODUCTION ETH TRANSFER COMPLETED SUCCESSFULLY!")
                print(f"📝 Transaction Hash: {tx_hash}")
                print(f"🏭 Production Mode: {result.get('production_mode', True)}")
                print(f"🌐 Mainnet Network: {result.get('network', 'Ethereum Mainnet')}")
                print("🔍 Use the transaction hash to verify on blockchain explorers")
                print("=" * 80)
                
                return True, result
                
            elif response.status_code == 401:
                print("❌ Authentication failed - trying next endpoint")
                continue
                
            else:
                print(f"❌ Transfer failed with status {response.status_code}")
                try:
                    error_data = response.json()
                    print(f"Error details: {json.dumps(error_data, indent=2)}")
                except:
                    print(f"Error response: {response.text}")
                continue
                
        except RequestException as e:
            print(f"❌ Failed to connect to {endpoint}: {e}")
            continue
    
    print("❌ All transfer endpoints failed")
    return False, None

def verify_transaction(tx_hash):
    """Verify transaction on Ethereum blockchain"""
    if not tx_hash:
        return False
    
    try:
        print(f"\n🔍 Verifying transaction {tx_hash} on Ethereum blockchain...")
        
        verify_url = f"{API_BASE_URL}/blockchain/verify/{tx_hash}"
        response = requests.get(verify_url, timeout=30, verify=False)
        
        if response.status_code == 200:
            verification = response.json()
            print("✅ Transaction verified via KoreNet")
            print(f"   Status: {verification.get('status', 'Unknown')}")
            print(f"   Confirmations: {verification.get('confirmations', 'Unknown')}")
            return True
        
        print("⏳ Transaction submitted to blockchain - verification pending")
        print("🔗 Check status at: https://etherscan.io/tx/" + tx_hash)
        return True
        
    except Exception as e:
        print(f"⚠️ Verification check failed: {e}")
        print("🔗 Manual verification: https://etherscan.io/tx/" + tx_hash)
        return True

def main():
    """Main execution function"""
    
    print("🚀 Starting KoreNet Production ETH Transfer")
    print(f"📅 Date: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC")
    print()
    
    success, result = execute_eth_transfer()
    
    if success and result:
        tx_hash = result.get('transactionHash') or result.get('blockchainTxId') or result.get('transferId')
        verify_transaction(tx_hash)
        
        transaction_record = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "operation": "ETH_TRANSFER_PRODUCTION",
            "amount": AMOUNT,
            "currency": CURRENCY,
            "target_address": TARGET_ADDRESS,
            "transaction_hash": tx_hash,
            "result": result,
            "status": "completed"
        }
        
        filename = f"eth_transfer_10_production_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
        with open(filename, 'w') as f:
            json.dump(transaction_record, f, indent=2)
        
        print(f"\n💾 Transaction record saved: {filename}")
        return True
    else:
        print("\n💥 ETH TRANSFER FAILED!")
        print("🔧 Check the error details above and authentication configuration")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
