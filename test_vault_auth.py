#!/usr/bin/env python3
import jwt
import hashlib
import requests
from datetime import datetime, timedelta, timezone

def generate_jwt_token():
    JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"
    JWT_ISSUER = "korenet.cloud"
    JWT_AUDIENCE = "korenet.api"
    
    secret_bytes = hashlib.sha256(JWT_SECRET.encode('utf-8')).digest()
    
    payload = {
        'iss': JWT_ISSUER,
        'aud': JWT_AUDIENCE,
        'exp': datetime.now(timezone.utc) + timedelta(hours=24),
        'iat': datetime.now(timezone.utc),
        'sub': 'bryan@korenet.cloud',
        'name': 'bryan@korenet.cloud',
        'username': 'bryan@korenet.cloud',
        'role': 'superadmin',
        'permissions': ['vault:read', 'vault:write', 'transfer:execute', 'admin:all']
    }
    
    return jwt.encode(payload, secret_bytes, algorithm='HS256')

def test_vault_endpoints():
    token = generate_jwt_token()
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'X-KoreNet-Client': 'vault-test/v1.0'
    }
    
    base_url = "http://localhost:8081/api"
    vault_ids = ["liquidity-bridge", "12345678-1234-5678-9abc-123456789012"]
    
    for vault_id in vault_ids:
        print(f"\n🔍 Testing vault: {vault_id}")
        
        balance_url = f"{base_url}/vault/{vault_id}/balance"
        try:
            response = requests.get(balance_url, headers=headers, timeout=10)
            print(f"Balance endpoint: {response.status_code} - {response.text[:200]}")
        except Exception as e:
            print(f"Balance endpoint error: {e}")
        
        info_url = f"{base_url}/vault/{vault_id}"
        try:
            response = requests.get(info_url, headers=headers, timeout=10)
            print(f"Info endpoint: {response.status_code} - {response.text[:200]}")
        except Exception as e:
            print(f"Info endpoint error: {e}")

if __name__ == "__main__":
    test_vault_endpoints()
