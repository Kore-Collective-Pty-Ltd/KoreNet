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

JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"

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
