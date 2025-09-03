#!/usr/bin/env python3

import requests
import json
import sys
import os

BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
if os.getenv("ENVIRONMENT") == "development":
    BASE_URL = "http://localhost:8081/api"

def approve_vip_user(user_id):
    """Approve VIP user for vault access"""
    approval_data = {
        "userId": user_id,
        "approvedVaultAccess": ["kcsa", "general"]
    }
    
    headers = {
        "Content-Type": "application/json",
    }
    
    try:
        response = requests.post(
            f"{BASE_URL}/onboarding/approve-user",
            json=approval_data,
            headers=headers,
            timeout=30
        )
        
        print(f"Approval Status: {response.status_code}")
        if response.status_code == 200:
            result = response.json()
            print(f"Approval Result: {json.dumps(result, indent=2)}")
            return True
        else:
            print(f"Approval failed: {response.text}")
            return False
            
    except Exception as e:
        print(f"Approval error: {e}")
        return False

if __name__ == "__main__":
    if len(sys.argv) > 1:
        user_id = sys.argv[1]
    else:
        user_id = input("Enter User ID to approve: ")
    
    if approve_vip_user(user_id):
        print("✅ User approved successfully")
    else:
        print("❌ User approval failed")
