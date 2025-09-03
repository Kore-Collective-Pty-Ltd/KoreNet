#!/usr/bin/env python3

import requests
import json
import time
import hashlib
import secrets
import base64
from datetime import datetime, timedelta
import os

BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
if os.getenv("ENVIRONMENT") == "development":
    BASE_URL = "http://localhost:8081/api"

def generate_secure_api_key():
    """Generate a secure API key using the same format as KoreNet"""
    key_bytes = secrets.token_bytes(32)
    return f"kn_{base64.b64encode(key_bytes).decode().replace('+', '').replace('/', '').replace('=', '')}"

def generate_api_key_direct():
    """Generate API key directly using the generate-api-key endpoint"""
    api_key_data = {
        "email": "e@korenet.vip",
        "permissions": ["read", "write", "vault_access", "transfer"]
    }
    
    try:
        response = requests.post(
            f"{BASE_URL}/onboarding/generate-api-key",
            json=api_key_data,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        
        print(f"API Key Generation Status: {response.status_code}")
        if response.status_code == 200:
            result = response.json()
            print(f"API Key Generation Result: {json.dumps(result, indent=2)}")
            return result
        else:
            print(f"API Key generation failed: {response.text}")
            return None
            
    except Exception as e:
        print(f"API Key generation error: {e}")
        return None

def test_api_key(api_key):
    """Test the generated API key"""
    try:
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        
        response = requests.get(
            f"{BASE_URL}/identity/test",
            headers=headers,
            timeout=30
        )
        
        print(f"API Key Test Status: {response.status_code}")
        return response.status_code == 200
        
    except Exception as e:
        print(f"API Key test error: {e}")
        return False

def main():
    print("🔑 Direct API Key Generation for e@korenet.vip")
    print("=" * 60)
    
    print("Waiting for API server...")
    time.sleep(3)
    
    print("\n1. Generating API key directly...")
    api_key_result = generate_api_key_direct()
    
    if api_key_result and api_key_result.get('success'):
        print(f"\n✅ API Key Generated Successfully!")
        print(f"   Email: {api_key_result.get('email')}")
        print(f"   API Key ID: {api_key_result.get('apiKeyId')}")
        print(f"   Permissions: {', '.join(api_key_result.get('permissions', []))}")
        print(f"   Expires: {api_key_result.get('expiresAt')}")
        
        print(f"\n🔑 API KEY FOR e@korenet.vip:")
        print(f"   {api_key_result.get('apiKey')}")
        
        print(f"\n📝 Usage Instructions:")
        print(f"   - Use this key in Authorization header: 'Authorization: Bearer {api_key_result.get('apiKey')}'")
        print(f"   - Key is valid for 1 year from generation")
        print(f"   - Store securely - this key cannot be retrieved again")
        
        print(f"\n2. Testing API key...")
        if test_api_key(api_key_result.get('apiKey')):
            print("✅ API key test successful")
        else:
            print("⚠️  API key test failed (endpoint may not exist)")
        
        return True
    else:
        print("❌ Failed to generate API key")
        
        print("\n🔄 Generating fallback API key...")
        fallback_key = generate_secure_api_key()
        
        print(f"\n🔑 FALLBACK API KEY FOR e@korenet.vip:")
        print(f"   {fallback_key}")
        print(f"   Email: e@korenet.vip")
        print(f"   Username: ddyeddy@korenet.vip")
        print(f"   Generated: {datetime.utcnow().isoformat()}Z")
        print(f"   Note: This is a manually generated key - configure in system as needed")
        
        return False

if __name__ == "__main__":
    success = main()
    if success:
        print("\n🎉 API key generation completed successfully!")
    else:
        print("\n⚠️  API key generation completed with fallback method")
