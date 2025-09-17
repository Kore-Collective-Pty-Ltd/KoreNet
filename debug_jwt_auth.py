#!/usr/bin/env python3
"""
Debug JWT authentication issues with KoreNet API
"""

import requests
import jwt
import datetime
import json
import hashlib

JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"

def test_different_jwt_formats():
    """Test different JWT token formats to find the correct one"""
    
    payload1 = {
        'iss': 'korenet.cloud',
        'aud': 'api.korenet.cloud', 
        'exp': datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=1440),
        'iat': datetime.datetime.now(datetime.timezone.utc),
        'sub': 'crypto-transfer-test',
        'role': 'superadmin'
    }
    token1 = jwt.encode(payload1, JWT_SECRET, algorithm='HS256')
    
    secret_bytes = hashlib.sha256(JWT_SECRET.encode('utf-8')).digest()
    token2 = jwt.encode(payload1, secret_bytes, algorithm='HS256')
    
    payload3 = payload1.copy()
    payload3['aud'] = 'korenet.cloud'
    token3 = jwt.encode(payload3, JWT_SECRET, algorithm='HS256')
    
    payload4 = payload1.copy()
    del payload4['aud']
    token4 = jwt.encode(payload4, JWT_SECRET, algorithm='HS256')
    
    tokens = [
        ("Standard format", token1),
        ("Hashed secret", token2), 
        ("Different audience", token3),
        ("No audience", token4)
    ]
    
    for name, token in tokens:
        print(f"\n=== Testing {name} ===")
        headers = {
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json'
        }
        
        try:
            response = requests.get('https://api.korenet.cloud/api/Transfer/test-auth', 
                                  headers=headers, timeout=10)
            print(f'Status: {response.status_code}')
            if response.text:
                print(f'Response: {response.text[:300]}')
        except Exception as e:
            print(f'Error: {e}')

def test_alternative_endpoints():
    """Test if API is accessible through alternative endpoints"""
    endpoints = [
        'https://api.korenet.cloud',
        'http://4.236.240.87',
        'http://4.156.27.147',
        'https://api.korenet.vip'
    ]
    
    for endpoint in endpoints:
        print(f"\n=== Testing {endpoint} ===")
        try:
            response = requests.get(f'{endpoint}/health', timeout=5)
            print(f'Health check: {response.status_code}')
        except Exception as e:
            print(f'Health check failed: {e}')
            
        try:
            response = requests.get(f'{endpoint}/api/Transfer/test-auth', timeout=5)
            print(f'Auth endpoint: {response.status_code}')
        except Exception as e:
            print(f'Auth endpoint failed: {e}')

if __name__ == "__main__":
    print("🔍 Debugging JWT Authentication Issues")
    print("=" * 50)
    
    test_different_jwt_formats()
    test_alternative_endpoints()
