#!/usr/bin/env python3
"""
Generate a fresh JWT token using the exact working method and test it immediately
"""

import requests
import jwt
import datetime

JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

def generate_fresh_jwt_token():
    """Generate fresh JWT token with current timestamp"""
    now = datetime.datetime.utcnow()
    payload = {
        'iss': JWT_ISSUER,
        'aud': JWT_AUDIENCE,
        'exp': now + datetime.timedelta(hours=48),  # 48 hour expiration
        'iat': now,
        'sub': 'bryan@korenet.cloud',
        'name': 'bryan@korenet.cloud',
        'username': 'bryan@korenet.cloud',
        'email': 'bryan@korenet.cloud',
        'role': 'superadmin',
        'permissions': 'vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access',
        'vault_access': ['*'],
        'blockchain_mode': 'PRODUCTION',
        'http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name': 'bryan@korenet.cloud',
        'http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier': 'bryan@korenet.cloud'
    }
    
    token = jwt.encode(payload, JWT_SECRET, algorithm='HS256')
    print(f"Generated fresh JWT token: {token[:50]}...")
    return token

def test_fresh_token():
    """Test the fresh token immediately"""
    token = generate_fresh_jwt_token()
    
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'X-KoreNet-Client': 'fresh-token-test/v1.0'
    }
    
    test_payload = {
        "sourceType": "LIQUIDITY_BRIDGE",
        "vaultId": "LIQUIDITY-BRIDGE",
        "amount": 1.0,
        "currency": "USDT",
        "network": "ETH",
        "tokenType": "ERC20",
        "toAddress": "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87",
        "purpose": "Fresh Token Test",
        "blockchain_mode": "PRODUCTION"
    }
    
    try:
        print("Testing fresh token with crypto-transfer endpoint...")
        response = requests.post(
            "https://api.korenet.cloud/api/transfer/crypto-transfer",
            json=test_payload,
            headers=headers,
            timeout=30
        )
        
        print(f"Response Status: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        print(f"Response Body: {response.text}")
        
        if response.status_code == 200:
            print("✅ Fresh token authentication SUCCESSFUL!")
            return token
        else:
            print(f"❌ Fresh token authentication failed: {response.status_code}")
            return None
            
    except Exception as e:
        print(f"❌ Fresh token test error: {e}")
        return None

if __name__ == "__main__":
    print("🔄 Generating and testing fresh JWT token...")
    working_token = test_fresh_token()
    
    if working_token:
        print(f"\n✅ SUCCESS! Working token generated:")
        print(f"Token: {working_token}")
        
        with open("working_jwt_token.txt", "w") as f:
            f.write(working_token)
        print("💾 Token saved to working_jwt_token.txt")
    else:
        print("\n❌ Failed to generate working token")
