#!/usr/bin/env python3

import requests
import json
import time
import sys
import os

BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
if os.getenv("ENVIRONMENT") == "development":
    BASE_URL = "http://localhost:8081/api"

def test_api_health():
    """Test if API is running"""
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=10)
        return response.status_code == 200
    except:
        return False

def register_vip_user():
    """Register e@korenet.vip as a VIP user with ddyeddy as preferred name"""
    registration_data = {
        "preferredName": "ddyeddy",
        "email": "e@korenet.vip", 
        "userType": "vip",
        "requestedVaultAccess": ["kcsa", "general"]
    }
    
    try:
        response = requests.post(
            f"{BASE_URL}/onboarding/register",
            json=registration_data,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        
        print(f"Registration Status: {response.status_code}")
        result = response.json()
        print(f"Registration Result: {json.dumps(result, indent=2)}")
        
        if result.get('success'):
            return {
                'userId': result.get('userId'),
                'username': result.get('username'),
                'publicKey': result.get('publicKey'),
                'requiresApproval': result.get('requiresApproval')
            }
        else:
            print(f"❌ Registration failed: {result.get('error', 'Unknown error')}")
            return None
            
    except Exception as e:
        print(f"Registration error: {e}")
        return None

def generate_jwt_token(user_id):
    """Generate JWT token for API authentication"""
    try:
        token_data = {
            "userId": user_id,
            "email": "e@korenet.vip"
        }
        
        response = requests.post(
            f"{BASE_URL}/identity/authenticate",
            json=token_data,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            return result.get('token')
        else:
            print(f"Token generation failed: {response.status_code}")
            return None
            
    except Exception as e:
        print(f"Token generation error: {e}")
        return None

def main():
    print("🚀 Generating API Key for e@korenet.vip")
    print("=" * 50)
    
    print("Waiting for API to start...")
    time.sleep(5)
    
    if not test_api_health():
        print("⚠️  API not responding, continuing anyway...")
    
    print("\n1. Registering VIP user...")
    user_info = register_vip_user()
    
    if not user_info:
        print("❌ Failed to register user")
        return False
    
    print(f"\n✅ User registered successfully:")
    print(f"   User ID: {user_info['userId']}")
    print(f"   Username: {user_info['username']}")
    print(f"   Requires Approval: {user_info['requiresApproval']}")
    
    if user_info['requiresApproval']:
        print("\n⚠️  VIP user requires admin approval before API access")
        print("   Contact admin to approve vault access")
    
    print(f"\n🔑 Public Key (for API verification):")
    print(f"   {user_info['publicKey']}")
    
    print(f"\n📧 API Key Details:")
    print(f"   Email: e@korenet.vip")
    print(f"   Username: {user_info['username']}")
    print(f"   User Type: VIP")
    print(f"   Vault Access: KCSA, General (pending approval)")
    
    return True

if __name__ == "__main__":
    success = main()
    if success:
        print("\n🎉 API key generation completed!")
    else:
        print("\n❌ API key generation failed")
