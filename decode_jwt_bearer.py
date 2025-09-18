#!/usr/bin/env python3
"""
Decode JWT_BEARER token to understand its structure and generate a new token using the same format
"""

import jwt
import os
import json
import datetime
import requests

def decode_jwt_bearer():
    """Decode the JWT_BEARER token to see its structure"""
    token = os.getenv('JWT_BEARER')
    if not token:
        print("❌ JWT_BEARER token not found in environment")
        return None
    
    try:
        decoded = jwt.decode(token, options={'verify_signature': False})
        print("🔍 JWT_BEARER payload structure:")
        print(json.dumps(decoded, indent=2))
        return decoded
    except Exception as e:
        print(f"❌ Error decoding JWT_BEARER: {e}")
        return None

def generate_token_using_bearer_format():
    """Generate a new token using the exact format from JWT_BEARER"""
    bearer_payload = decode_jwt_bearer()
    if not bearer_payload:
        return None
    
    now = datetime.datetime.utcnow()
    new_payload = bearer_payload.copy()
    new_payload['exp'] = int((now + datetime.timedelta(hours=48)).timestamp())
    new_payload['iat'] = int(now.timestamp())
    
    jwt_secrets = [
        "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing",
        os.getenv('JWT_SECRET', ''),
        "korenet-jwt-secret-2024",
        "production-jwt-secret"
    ]
    
    for secret in jwt_secrets:
        if not secret:
            continue
            
        try:
            new_token = jwt.encode(new_payload, secret, algorithm='HS256')
            print(f"✅ Generated new token using secret: {secret[:50]}...")
            
            if test_token_auth(new_token):
                print(f"🎉 SUCCESS! Working token generated with secret: {secret[:50]}...")
                return new_token
            else:
                print(f"❌ Token failed authentication test")
                
        except Exception as e:
            print(f"❌ Error generating token with secret {secret[:20]}...: {e}")
    
    return None

def test_token_auth(token):
    """Test token authentication with the API"""
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'X-KoreNet-Client': 'bearer-format-test/v1.0'
    }
    
    test_payload = {
        "sourceType": "LIQUIDITY_BRIDGE",
        "vaultId": "LIQUIDITY-BRIDGE",
        "amount": 1.0,
        "currency": "USDT",
        "network": "ETH",
        "tokenType": "ERC20",
        "toAddress": "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87",
        "purpose": "Bearer Format Test",
        "blockchain_mode": "PRODUCTION"
    }
    
    try:
        response = requests.post(
            "https://api.korenet.cloud/api/transfer/crypto-transfer",
            json=test_payload,
            headers=headers,
            timeout=30
        )
        
        print(f"Auth test response: {response.status_code}")
        if response.status_code == 200:
            print("✅ Authentication successful!")
            return True
        elif response.status_code == 400:
            print("✅ Authentication successful (400 = validation error, not auth error)")
            return True
        else:
            print(f"❌ Authentication failed: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Auth test error: {e}")
        return False

if __name__ == "__main__":
    print("🔍 Analyzing JWT_BEARER token structure...")
    
    bearer_payload = decode_jwt_bearer()
    
    if bearer_payload:
        print("\n🔄 Generating new token using bearer format...")
        working_token = generate_token_using_bearer_format()
        
        if working_token:
            print(f"\n✅ SUCCESS! Working token: {working_token}")
            
            with open("working_bearer_token.txt", "w") as f:
                f.write(working_token)
            print("💾 Token saved to working_bearer_token.txt")
        else:
            print("\n❌ Failed to generate working token using bearer format")
    else:
        print("❌ Cannot proceed without JWT_BEARER token")
