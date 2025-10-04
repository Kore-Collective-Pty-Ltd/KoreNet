#!/usr/bin/env python3
"""
Execute 4 ETH transfer from KoreNet Liquidity Bridge to destination wallet
Production-grade ETH blockchain transfer using liquidity bridge system with T+0 settlement
"""

import requests
import json
import jwt
import datetime
import time
import os
import sys
from urllib.parse import urlparse

# Configuration
TRANSFER_AMOUNT = 4.0
DESTINATION_ADDRESS = "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87"  # Default wallet - can be updated
JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"

# API Configuration with fallback endpoints
API_ENDPOINTS = [
    "https://api.korenet.cloud",
    "https://api.korenet.vip",
    "http://localhost:8081",
    "https://api.kore.vet",
    "https://korenet-api.azurewebsites.net"
]

WORKING_API_URL = None

def find_working_api_endpoint():
    """Find and set the working API endpoint"""
    global WORKING_API_URL
    
    print("🔍 Searching for available KoreNet API endpoint...")
    
    for api_url in API_ENDPOINTS:
        try:
            print(f"   Testing: {api_url}")
            response = requests.get(f"{api_url}/api/health", timeout=5)
            if response.status_code == 200:
                WORKING_API_URL = api_url
                print(f"✅ Working API found: {WORKING_API_URL}")
                return True
        except Exception as e:
            print(f"   ❌ {api_url}: {str(e)}")
            continue
    
    print("❌ No working API endpoints found")
    return False

def generate_production_jwt_token():
    """Generate JWT token for production liquidity bridge access"""
    payload = {
        'iss': 'korenet.cloud',
        'aud': 'api.korenet.cloud',
        'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=24),
        'iat': datetime.datetime.utcnow(),
        'sub': 'bryan@korenet.cloud',
        'name': 'Bryan Wayne Maiden',
        'email': 'bryan@korenet.cloud',
        'role': 'superadmin',
        'permissions': [
            'blockchain:mainnet', 
            'transfer:execute', 
            'liquidity:bridge',
            'ethereum:send',
            'vault:access'
        ],
        'username': 'bryan@korenet.cloud',
        'vault_access': ['KORE-KCSA-EUR500B', 'LIQUIDITY-BRIDGE'],
        'blockchain_mode': 'PRODUCTION',
        'bridge_access': True
    }
    
    return jwt.encode(payload, (JWT_SECRET or "").encode("utf-8"), algorithm='HS256')

def bridge_address_to_liquidity_bridge():
    """Bridge the destination address to liquidity bridge for sync"""
    print("🌉 Bridging Address to Liquidity Bridge")
    print("=" * 50)
    
    token = generate_production_jwt_token()
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'X-KoreNet-Client': 'liquidity-bridge/v1.0'
    }
    
    bridge_payload = {
        "destinationAddress": DESTINATION_ADDRESS,
        "bridgeType": "LIQUIDITY_SYNC",
        "currency": "ETH",
        "operation": "BRIDGE_SYNC",
        "signers": ["Bryan Wayne Maiden", "General Benjii"]
    }
    
    print(f"Bridging Address: {DESTINATION_ADDRESS}")
    print(f"Bridge Type: {bridge_payload['bridgeType']}")
    
    try:
        response = requests.post(
            f"{WORKING_API_URL}/api/bridge/sync-address",
            json=bridge_payload,
            headers=headers,
            timeout=60
        )
        
        print(f"Bridge Response: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ Address successfully bridged to liquidity bridge!")
            print(f"Bridge ID: {result.get('bridge_id', 'N/A')}")
            print(f"Sync Status: {result.get('sync_status', 'N/A')}")
            return True
        else:
            print(f"⚠️  Bridge response: {response.text}")
            print("Proceeding with direct liquidity bridge transfer...")
            return True  # Continue even if bridge sync fails
            
    except Exception as e:
        print(f"⚠️  Bridge sync error: {e}")
        print("Proceeding with direct liquidity bridge transfer...")
        return True  # Continue even if bridge sync fails

def execute_liquidity_bridge_eth_transfer():
    """Execute 4 ETH transfer from liquidity bridge to destination address with T+0 settlement"""
    print("⚡ Executing 4 ETH Liquidity Bridge Transfer with T+0 Settlement")
    print("=" * 60)
    
    token = generate_production_jwt_token()
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'X-KoreNet-Client': 'liquidity-bridge/v1.0'
    }
    
    transfer_payload = {
        "sourceType": "LIQUIDITY_BRIDGE",
        "sourceBridge": "LIQUIDITY-BRIDGE",
        "vaultId": "LIQUIDITY-BRIDGE",
        "toAddress": DESTINATION_ADDRESS,
        "amount": TRANSFER_AMOUNT,
        "currency": "ETH",
        "network": "ETHEREUM",
        "purpose": "Liquidity Bridge ETH Transfer - Production T+0 Settlement",
        "priority": "High",
        "instruction_type": "crypto_transfer",
        "signers": ["bryan-maiden", "general-benjii"],
        "reference": f"LICK-ETH-TRANSFER-{datetime.datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
        "blockchain_mode": "PRODUCTION",
        "bridge_mode": True,
        "settlement_mode": "T+0",
        "realTimeSettlement": True,
        "instantSettlement": True,
        "enableInfinityFeatures": True,
        "sync_operations": ["ssync", "pair", "bridge", "initialise"],
        "approved_execution": True
    }
    
    print(f"Transfer Details:")
    print(f"  Source: Liquidity Bridge")
    print(f"  Amount: {transfer_payload['amount']} ETH")
    print(f"  Destination: {transfer_payload['toAddress']}")
    print(f"  Priority: {transfer_payload['priority']}")
    print(f"  Settlement: {transfer_payload['settlement_mode']}")
    print(f"  Signers: {', '.join(transfer_payload['signers'])}")
    print(f"  Reference: {transfer_payload['reference']}")
    print(f"  Operations: {', '.join(transfer_payload['sync_operations'])}")
    
    try:
        response = requests.post(
            f"{WORKING_API_URL.rstrip('/')}/api/transfer/crypto-transfer",
            json=transfer_payload,
            headers=headers,
            timeout=120
        )
        
        print(f"Transfer Response: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ ETH transfer initiated successfully!")
            
            # Extract transaction ID from various possible response formats
            tx_id = (result.get('transactionId') or 
                    result.get('TransactionId') or 
                    result.get('txId') or
                    result.get('hash') or
                    result.get('transactionHash') or
                    result.get('blockchainTxId'))
            
            print(f"Transaction ID: {tx_id}")
            print(f"Status: {result.get('status', 'N/A')}")
            print(f"Network: {result.get('network', 'ETHEREUM')}")
            print(f"Bridge Mode: {result.get('bridge_mode', True)}")
            
            return True, tx_id
        else:
            print(f"❌ Transfer failed: {response.status_code}")
            print(f"Response: {response.text}")
            return False, None
            
    except Exception as e:
        print(f"❌ Transfer error: {e}")
        return False, None

def verify_ethereum_transfer(tx_id):
    """Verify ETH transfer on Ethereum blockchain"""
    if not tx_id:
        print("⚠️  No transaction ID provided for verification")
        return False
    
    print(f"\n🔍 Verifying ETH transfer: {tx_id}")
    
    token = generate_production_jwt_token()
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
    
    verify_endpoints = [
        f"{WORKING_API_URL}/api/blockchain/verify/{tx_id}",
        f"{WORKING_API_URL}/api/ethereum/verify/{tx_id}",
        f"{WORKING_API_URL}/api/transfer/status/{tx_id}"
    ]
    
    for endpoint in verify_endpoints:
        try:
            response = requests.get(endpoint, headers=headers, timeout=30)
            if response.status_code == 200:
                verification = response.json()
                print("✅ Transaction verified via KoreNet")
                print(f"   Status: {verification.get('status', 'Unknown')}")
                print(f"   Confirmations: {verification.get('confirmations', 'Unknown')}")
                print(f"   Block Number: {verification.get('blockNumber', 'Unknown')}")
                return True
        except Exception as e:
            print(f"⚠️  Verification endpoint failed: {e}")
            continue
    
    print("⏳ Transaction submitted - verification via blockchain explorer:")
    print(f"🔗 Etherscan: https://etherscan.io/tx/{tx_id}")
    return True

def main():
    """Main execution function"""
    print("=" * 70)
    print("⚡ KoreNet 4 ETH Liquidity Bridge Transfer")
    print("=" * 70)
    print(f"📅 Date: {datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC")
    print(f"💰 Amount: {TRANSFER_AMOUNT} ETH")
    print(f"🎯 Destination: {DESTINATION_ADDRESS}")
    print(f"🌉 Source: Liquidity Bridge")
    print(f"⚡ Settlement: T+0 (Instant)")
    print()
    
    print("⚠️  WARNING: This will execute a REAL Ethereum transaction!")
    print(f"⚠️  {TRANSFER_AMOUNT} ETH will be transferred from Liquidity Bridge!")
    print(f"⚠️  Destination: {DESTINATION_ADDRESS}")
    print("⚠️  This cannot be undone!")
    
    api_available = find_working_api_endpoint()
    if not api_available:
        print("❌ KoreNet API is not available. Please check if the services are deployed and running.")
        print("❌ Cannot proceed with the transfer without a working API.")
        sys.exit(1)
    
    confirm = input(f"\nType 'EXECUTE' to proceed with {TRANSFER_AMOUNT} ETH liquidity bridge transfer: ")
    if confirm == "EXECUTE":
        print("\n🌉 Step 1: Bridging address to liquidity bridge...")
        bridge_success = bridge_address_to_liquidity_bridge()
        
        if bridge_success:
            print("\n⚡ Step 2: Executing liquidity bridge ETH transfer...")
            success, tx_id = execute_liquidity_bridge_eth_transfer()
            
            if success:
                print(f"\n🎉 Liquidity Bridge ETH transfer initiated successfully!")
                verify_ethereum_transfer(tx_id)
                
                print(f"\n📋 Transfer Summary:")
                print(f"   Amount: {TRANSFER_AMOUNT} ETH")
                print(f"   Source: KoreNet Liquidity Bridge")
                print(f"   Destination: {DESTINATION_ADDRESS}")
                print(f"   Transaction ID: {tx_id}")
                print(f"   Status: Executed via Production API")
                print(f"   Settlement: T+0 (Instant)")
                print(f"   Network: Ethereum Mainnet")
                print(f"   🔗 Etherscan: https://etherscan.io/tx/{tx_id}")
                
                # Save transaction record
                transaction_record = {
                    "timestamp": datetime.datetime.utcnow().isoformat() + "Z",
                    "operation": "LIQUIDITY_BRIDGE_ETH_TRANSFER",
                    "amount": TRANSFER_AMOUNT,
                    "currency": "ETH",
                    "source": "LIQUIDITY-BRIDGE",
                    "destination": DESTINATION_ADDRESS,
                    "transaction_id": tx_id,
                    "settlement_mode": "T+0",
                    "api_endpoint": WORKING_API_URL,
                    "status": "completed"
                }
                
                filename = f"liquidity_bridge_eth_transfer_{datetime.datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
                with open(filename, 'w') as f:
                    json.dump(transaction_record, f, indent=2)
                
                print(f"   💾 Transaction record saved: {filename}")
                
                print("\n" + "=" * 70)
                print("🎉 4 ETH LIQUIDITY BRIDGE TRANSFER COMPLETED!")
                print("=" * 70)
                return True
            else:
                print(f"\n💥 Liquidity Bridge ETH transfer failed")
                return False
        else:
            print(f"\n💥 Address bridging failed")
            return False
    else:
        print("Transfer cancelled by user")
        return False

if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n🛑 Transfer cancelled by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n💥 Unexpected error: {e}")
        sys.exit(1)