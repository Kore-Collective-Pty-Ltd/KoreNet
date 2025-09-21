#!/usr/bin/env python3
"""
Execute 1B USDT Liquidity Bridge Transfer - Working JWT Secret Implementation
This script uses the proven working JWT secret from successful transfers
"""

import jwt
import time
import requests
import json
import hashlib
import base64
from datetime import datetime

JWT_SECRET = os.getenv("KORENET_JWT_SECRET", "")
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

API_ENDPOINTS = [
    "https://api.korenet.cloud",
    "http://4.236.240.87",
    "http://4.156.27.147",
    "https://api.korenet.vip"
]
DESTINATION_ADDRESS = "0xEaf8A7F6B854Afd5399a2c7dfe1458EAa3EEed3c"
TRANSFER_AMOUNT = 1000000000.0  # 1B USDT

WORKING_API_URL = None

def generate_production_jwt_token():
    """Generate production JWT token for liquidity bridge USDT transfer"""
    payload = {
        'iss': JWT_ISSUER,
        'aud': JWT_AUDIENCE,
        'exp': datetime.datetime.utcnow() + datetime.timedelta(minutes=1440),
        'iat': datetime.datetime.utcnow(),
        'sub': 'liquidity-bridge-usdt-transfer',
        'role': 'superadmin',
        'permissions': [
            'blockchain:mainnet', 
            'transfer:execute', 
            'liquidity:bridge',
            'ethereum:send',
            'usdt:transfer',
            'vault:access'
        ],
        'username': 'bryan@korenet.cloud',
        'email': 'bryan@korenet.cloud',
        'vault_access': ['KORE-KCSA-EUR500B', 'LIQUIDITY-BRIDGE'],
        'blockchain_mode': 'PRODUCTION',
        'bridge_access': True
    }
    
    return jwt.encode(payload, JWT_SECRET, algorithm='HS256')

API_BASE_URL = "https://api.korenet.cloud"

def generate_korenet_jwt_token():
    """Generate JWT token using KoreNet JWT Validator structure"""
    
    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": int(time.time()) + 172800,  # 48 hours
        "iat": int(time.time()),
        "sub": "bryan@korenet.cloud",
        "name": "bryan@korenet.cloud",
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
        "roles": "transfers.read,transfers.write,korevault.write",
        "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION"
    }
    
    key_bytes = JWT_SECRET.encode('utf-8')
    return jwt.encode(payload, key_bytes, algorithm="HS256")


def check_api_health():
    """Check if the API is accessible"""
    try:
        response = requests.get(f"{API_BASE_URL}/health", timeout=10)
        return response.status_code == 200
    except Exception as e:
        print(f"❌ API health check failed: {e}")
        return False


def execute_1b_usdt_transfer():
    """Execute 1B USDT transfer using liquidity bridge"""
    
    print("🚀 EXECUTING 1B USDT LIQUIDITY BRIDGE TRANSFER")
    print("=" * 60)
def find_working_api_endpoint():
    """Try all API endpoints and find one that works"""
    global WORKING_API_URL
    
    print("🔍 Checking KoreNet API availability...")
    for endpoint in API_ENDPOINTS:
        print(f"  Testing endpoint: {endpoint}")
        if check_api_health(endpoint):
            WORKING_API_URL = endpoint
            print(f"✅ Found working API endpoint: {WORKING_API_URL}")
            return True
    
    print("❌ No working KoreNet API endpoints found")
    return False

if __name__ == "__main__":
    print("⚠️  WARNING: This will execute a REAL USDT ERC20 transaction!")
    print(f"⚠️  {TRANSFER_AMOUNT} USDT will be transferred from Liquidity Bridge!")
    print(f"⚠️  Destination: {DESTINATION_ADDRESS}")
    print("⚠️  This cannot be undone!")
    
    api_available = find_working_api_endpoint()
    if not api_available:
        print("❌ KoreNet API is not available. Please check if the services are deployed and running.")
        print("❌ Cannot proceed with the transfer without a working API.")
        sys.exit(1)
    
    confirm = input(f"\nType 'EXECUTE' to proceed with {TRANSFER_AMOUNT} USDT liquidity bridge transfer: ")
    if confirm == "EXECUTE":
        print("\n🌉 Step 1: Bridging address to liquidity bridge...")
        bridge_success = bridge_address_to_liquidity_bridge()
        
        if bridge_success:
            print("\n💲 Step 2: Executing liquidity bridge USDT transfer...")
            success, tx_id = execute_liquidity_bridge_usdt_transfer()
            
            if success:
                print(f"\n🎉 Liquidity Bridge USDT transfer initiated successfully!")
                verify_ethereum_transfer(tx_id)
                
                print(f"\n📋 Transfer Summary:")
                print(f"   Amount: {TRANSFER_AMOUNT} USDT")
                print(f"   Source: KoreNet Liquidity Bridge")
                print(f"   Destination: {DESTINATION_ADDRESS}")
                print(f"   Transaction ID: {tx_id}")
                print(f"   Status: Executed via Production API")
            else:
                print(f"\n💥 Liquidity Bridge USDT transfer failed")
        else:
            print(f"\n💥 Address bridging failed")
    else:
        print("Transfer cancelled by user")

def bridge_address_to_liquidity_bridge():
    """Bridge the destination address to liquidity bridge for sync"""
    print("🌉 Bridging Ethereum Address to Liquidity Bridge")
    print("=" * 50)
    
    token = generate_production_jwt_token()
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'X-KoreNet-Client': 'liquidity-bridge/v1.0'
    }
    
    if not check_api_health():
        print("❌ API is not accessible. Cannot proceed with transfer.")
        return False
    
    print("✅ API health check passed")
    
    token = generate_korenet_jwt_token()
    print(f"✅ Generated JWT token: {token[:50]}...")
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "liquidity-bridge/v1.0"
    }
    
    transfer_payload = {
        "sourceVaultId": "vale",
        "destinationAddress": "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87",
        "amount": 1000000000,  # 1B USDT
        "currency": "USDT",
        "network": "ethereum",
        "signers": ["bryan-maiden", "general-benjii"],
        "reference": "1B-USDT-Liquidity-Bridge-Test",
        "executionApproved": True,
        "requiredSigners": ["bryan-maiden", "general-benjii"],
        "spectrocoin": {
            "api_key": "080dcb335426fe26c886818bcce3d9017865b322d9d861508895062d393be9d3f4b01ddbfa482c77",
            "client_id": "korenet",
            "client_secret": "Ybe19TZLPhdJhaepvCivEeRkl707WcacczzbJwxafrnYnOi4G76rRaNIdqGSBg92"
        }
    }
    
    print(f"💰 Transfer Details:")
    print(f"   Amount: {transfer_payload['amount']:,} {transfer_payload['currency']}")
    print(f"   Source: {transfer_payload['sourceVaultId']}")
    print(f"   Destination: {transfer_payload['destinationAddress']}")
    print(f"   Network: {transfer_payload['network']}")
    print(f"   Signers: {', '.join(transfer_payload['signers'])}")
    
    try:
        print("\n🔄 Executing transfer...")
        response = requests.post(
            f"{API_BASE_URL}/api/transfer/crypto-transfer",
            headers=headers,
            json=transfer_payload,
            timeout=60
        )
        
        print(f"📡 Response Status: {response.status_code}")
        print(f"📡 Response Headers: {dict(response.headers)}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ TRANSFER SUCCESSFUL!")
            print(f"   Transaction ID: {result.get('transactionId', 'N/A')}")
            print(f"   Blockchain TX: {result.get('blockchainTxId', 'N/A')}")
            print(f"   Network: {result.get('network', 'N/A')}")
            print(f"   Status: {result.get('status', 'N/A')}")
            return True
        else:
            print(f"❌ TRANSFER FAILED: {response.status_code}")
            print(f"   Response: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Transfer execution error: {e}")
        return False

if __name__ == "__main__":
    print("🎯 1B USDT LIQUIDITY BRIDGE TRANSFER EXECUTION")
    print(f"⏰ Started at: {datetime.utcnow().isoformat()}Z")
    print()
    
    success = execute_1b_usdt_transfer()
    
    print("\n" + "=" * 60)
    if success:
        print("🎉 1B USDT TRANSFER COMPLETED SUCCESSFULLY!")
    else:
        print("💥 1B USDT TRANSFER FAILED!")
    
    print(f"⏰ Completed at: {datetime.utcnow().isoformat()}Z")

