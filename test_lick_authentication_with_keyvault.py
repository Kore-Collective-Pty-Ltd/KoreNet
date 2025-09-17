#!/usr/bin/env python3
"""
Test LICK authentication with deployed KoreVault and Azure Key Vault integration
"""

import requests
import hmac
import hashlib
import time
import json
from azure.keyvault.secrets import SecretClient
from azure.identity import DefaultAzureCredential

def test_lick_authentication():
    """Test LICK authentication with Azure Key Vault and deployed KoreVault"""
    try:
        print("🔐 Testing LICK authentication with Azure Key Vault...")
        
        credential = DefaultAzureCredential()
        client = SecretClient(vault_url="https://koreconfigsa.vault.azure.net/", credential=credential)
        
        lick_key = client.get_secret("KORE-LICK-HMAC-KEY").value
        jwt_secret = client.get_secret("JWT-SECRET-KEY").value
        
        print(f"✅ Retrieved LICK key from Key Vault (length: {len(lick_key)})")
        print(f"✅ Retrieved JWT secret from Key Vault (length: {len(jwt_secret)})")
        
        timestamp = str(int(time.time()))
        test_body = json.dumps({"test": "lick_auth", "timestamp": timestamp})
        signing_string = test_body + timestamp
        
        signature = hmac.new(
            lick_key.encode(),
            signing_string.encode(),
            hashlib.sha256
        ).hexdigest()
        
        print(f"✅ Generated LICK signature: {signature[:16]}...")
        
        headers = {
            'Content-Type': 'application/json',
            'X-LICK-Timestamp': timestamp,
            'X-LICK-Signature': signature,
            'X-KoreNet-Client': 'lick-test/v1.0'
        }
        
        test_endpoints = [
            'https://vault.korenet.cloud/health',
            'http://localhost:5021/health'
        ]
        
        for endpoint in test_endpoints:
            try:
                print(f"🌐 Testing {endpoint}...")
                response = requests.post(endpoint, headers=headers, json=json.loads(test_body), timeout=10)
                print(f"   Status: HTTP {response.status_code}")
                if response.text:
                    print(f"   Response: {response.text[:100]}...")
            except Exception as e:
                print(f"   ❌ Connection error: {e}")
        
        print("✅ LICK authentication test completed")
        return True
        
    except Exception as e:
        print(f"❌ LICK authentication test failed: {e}")
        return False

def test_korevault_health():
    """Test KoreVault health endpoints"""
    print("🏥 Testing KoreVault health endpoints...")
    
    endpoints = [
        'https://vault.korenet.cloud/health',
        'https://vault.korenet.cloud/api/v1/health'
    ]
    
    for endpoint in endpoints:
        try:
            response = requests.get(endpoint, timeout=10)
            print(f"🌐 {endpoint}: HTTP {response.status_code}")
            if response.status_code == 200:
                print(f"   ✅ Healthy")
            else:
                print(f"   ⚠️  Status: {response.status_code}")
        except Exception as e:
            print(f"🌐 {endpoint}: ❌ Connection error: {e}")

if __name__ == "__main__":
    print("🔧 KoreVault LICK Authentication Test")
    print("=" * 50)
    
    test_lick_authentication()
    test_korevault_health()
    
    print("\n✅ KoreVault authentication tests completed")
