#!/usr/bin/env python3
"""Test KoreNet API with production JWT secret key"""

import requests
import json
import uuid
import jwt
from datetime import datetime, timezone, timedelta

def generate_production_jwt():
    """Generate JWT token using production secret key"""
    secret_key = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"
    
    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": int((datetime.now(timezone.utc) + timedelta(hours=24)).timestamp()),
        "iat": int(datetime.now(timezone.utc).timestamp()),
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
    
    token = jwt.encode(payload, secret_key, algorithm="HS256")
    print(f"âœ… Generated production JWT token")
    print(f"ðŸ”‘ Token length: {len(token)} characters")
    print(f"ðŸ”‘ Token preview: {token[:50]}...")
    return token

def test_api_with_production_jwt():
    """Test KoreNet API with production-generated JWT token"""
    print("ðŸ” Testing KoreNet API with production JWT secret key")
    print("=" * 60)
    
    token = generate_production_jwt()
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-Production-Mode": "true",
        "X-Disable-Simulation": "true",
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "fabric-prod-route-01",
        "idempotency_key": str(uuid.uuid4()),
        "audit_tags": "production-jwt-test"
    }
    
    payload = {
        "koreId": f"KORE-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-PROD",
        "amount": 1000000,
        "currency": "ZAR",
        "targetAccount": "1053597150"
    }
    
    print(f"\nðŸ“¦ Testing payload: {json.dumps(payload, indent=2)}")
    print(f"ðŸ”— Headers: {json.dumps({k: v for k, v in headers.items() if k != 'Authorization'}, indent=2)}")
    print(f"ðŸ” Authorization: Bearer {token[:20]}...")
    
    try:
        response = requests.post(
            "https://api.korenet.cloud/api/KoreNow/process-payment",
            headers=headers,
            json=payload,
            timeout=30,
# WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
            verify=False
        )
        
        print(f"\nðŸ“Š Status Code: {response.status_code}")
        print(f"ðŸ“‹ Response Headers: {dict(response.headers)}")
        
        if response.text:
            try:
                response_json = response.json()
                print(f"ðŸ“„ Response Body: {json.dumps(response_json, indent=2)}")
            except:
                print(f"ðŸ“„ Response Body (text): {response.text}")
        
        if response.status_code == 200:
            print("âœ… API call successful - Production mode working!")
            return True
        elif response.status_code == 401:
            print("âŒ Authentication failed (401) - JWT token invalid")
            return False
        elif response.status_code == 400:
            print("âš ï¸ Bad request (400) - Payload validation failed")
            return False
        elif response.status_code == 404:
            print("âš ï¸ Endpoint not found (404) - API may be down")
            return False
        else:
            print(f"âš ï¸ Unexpected status code: {response.status_code}")
            return False
            
    except requests.exceptions.RequestException as e:
        print(f"âŒ Request failed: {e}")
        return False

if __name__ == "__main__":
    print("ðŸ§ª Testing KoreNet API with Production JWT Secret Key")
    print("=" * 70)
    
    success = test_api_with_production_jwt()
    
    print("\n" + "=" * 70)
    if success:
        print("âœ… Production JWT authentication working - API accessible")
    else:
        print("âŒ Production JWT authentication failed - API not accessible")
