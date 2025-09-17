#!/usr/bin/env python3
"""
Generate JWT token for SASFI payment using exact user-provided secret key
"""

import jwt
import datetime
import requests

JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

def generate_sasfi_jwt_token():
    """Generate JWT token using exact user-provided secret key"""
    now = datetime.datetime.now(datetime.timezone.utc)
    payload = {
        'iss': JWT_ISSUER,
        'aud': JWT_AUDIENCE,
        'exp': now + datetime.timedelta(hours=24),
        'iat': now,
        'sub': 'bryan@korenet.cloud',
        'name': 'bryan@korenet.cloud',
        'username': 'bryan@korenet.cloud',
        'email': 'bryan@korenet.cloud',
        'role': 'superadmin',
        'roles': 'korevault.write,transfers.read,transfers.write',
        'permissions': 'vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access',
        'vault_access': ['*'],
        'blockchain_mode': 'PRODUCTION',
        'http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name': 'bryan@korenet.cloud',
        'http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier': 'bryan@korenet.cloud'
    }
    
    token = jwt.encode(payload, JWT_SECRET, algorithm='HS256')
    print(f"Generated SASFI JWT token: {token[:50]}...")
    return token

def test_sasfi_token():
    """Test the SASFI token with vault transfer endpoint"""
    token = generate_sasfi_jwt_token()
    
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'X-KoreNet-Client': 'sasfi-payment/v1.0'
    }
    
    test_payload = {
        'fromVaultId': 'test',
        'toVaultId': 'test',
        'amount': 100,
        'signers': ['bryan@korenet.cloud']
    }
    
    try:
        print("Testing SASFI token with vault-to-vault endpoint...")
        response = requests.post(
            "https://api.korenet.cloud/api/transfer/vault-to-vault",
            json=test_payload,
            headers=headers,
            timeout=30
        )
        
        print(f"Response Status: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        print(f"Response Body: {response.text}")
        
        if response.status_code == 200 or response.status_code == 400:
            print("✅ SASFI token authentication SUCCESSFUL!")
            return token
        else:
            print(f"❌ SASFI token authentication failed: {response.status_code}")
            return None
            
    except Exception as e:
        print(f"❌ SASFI token test error: {e}")
        return None

if __name__ == "__main__":
    print("🔄 Generating and testing SASFI JWT token...")
    working_token = test_sasfi_token()
    
    if working_token:
        print(f"\n✅ SUCCESS! Working SASFI token generated:")
        print(f"Token: {working_token}")
        
        with open("sasfi_jwt_token.txt", "w") as f:
            f.write(working_token)
        print("💾 Token saved to sasfi_jwt_token.txt")
    else:
        print("\n❌ Failed to generate working SASFI token")
