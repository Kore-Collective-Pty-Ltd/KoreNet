#!/usr/bin/env python3
"""
Dead Man Switch Check-In Script
Posts a check-in to prevent automatic fund withdrawal triggers
"""
import requests
import json
import os
from datetime import datetime, timezone

# Configuration
# Try local development API first, then production
API_ENDPOINTS = [
    "http://localhost:52956",      # KoreNet.API local (HTTP)
    "https://localhost:52955",     # KoreNet.API local (HTTPS)
    "https://api.korenet.cloud",   # Production
    "http://localhost:5000",
    "http://localhost:5173",
    "http://localhost:80"
]
CHECKIN_PATH = "/api/dead-man-switch/checkin"
USER_ID = "bryan-maiden"
# Codeword from DeadManSwitchService default configuration
CODEWORD = "H@ppyB!tch1975"

def find_active_endpoint():
    """Find the first working API endpoint"""
    print("Testing endpoints in priority order...")
    for endpoint in API_ENDPOINTS:
        try:
            # Test the actual dead-man-switch endpoint, not just health
            test_url = f"{endpoint}{CHECKIN_PATH}"
            print(f"  Trying {endpoint}... ", end="", flush=True)
            # Quick OPTIONS request to test if endpoint exists
            response = requests.options(test_url, timeout=2)
            # If we get any response (including 405 Method Not Allowed), endpoint is alive
            if response.status_code in [200, 404, 405, 401]:
                print(f"✓ Active")
                return endpoint
            print(f"✗ Status {response.status_code}")
        except requests.exceptions.Timeout:
            print("✗ Timeout")
        except requests.exceptions.ConnectionError:
            print("✗ Connection failed")
        except Exception as e:
            print(f"✗ Error: {type(e).__name__}")
    
    print(f"⚠️  No endpoints responded, defaulting to {API_ENDPOINTS[0]}")
    return API_ENDPOINTS[0]  # Default to first in list

def post_checkin():
    """Post check-in to dead man switch"""
    
    print("=" * 80)
    print("🔐 DEAD MAN SWITCH CHECK-IN")
    print("=" * 80)
    print(f"⏰ Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print(f"👤 User: {USER_ID}")
    print()
    
    # Find active endpoint
    print("🔍 Finding active API endpoint...")
    api_base = find_active_endpoint()
    checkin_endpoint = f"{api_base}{CHECKIN_PATH}"
    print(f"🔗 Endpoint: {checkin_endpoint}")
    print()
    
    # Prepare request payload
    payload = {
        "userId": USER_ID,
        "codeword": CODEWORD
    }
    
    try:
        print("📤 Posting check-in...")
        response = requests.post(
            checkin_endpoint,
            json=payload,
            headers={
                "Content-Type": "application/json",
                "User-Agent": "DeadManSwitch-CheckIn-Script/1.0"
            },
            timeout=30
        )
        
        print(f"📊 Status Code: {response.status_code}")
        print()
        
        if response.status_code == 200:
            result = response.json()
            print("✅ CHECK-IN SUCCESSFUL!")
            print("=" * 80)
            print(f"✓ Check-in ID: {result.get('checkInId')}")
            print(f"✓ Check-in Time: {result.get('checkInTime')}")
            print(f"✓ Window ID: {result.get('windowId')}")
            print(f"✓ Next Check-in Due: {result.get('nextCheckInDue')}")
            print(f"✓ Message: {result.get('message')}")
            print("=" * 80)
            print()
            print("🛡️  Dead man switch has been reset. Automatic withdrawals prevented.")
            return True
            
        elif response.status_code == 401:
            result = response.json()
            print("❌ CHECK-IN FAILED - INVALID CODEWORD!")
            print("=" * 80)
            print(f"✗ Status: Unauthorized")
            print(f"✗ Message: {result.get('message')}")
            print(f"✗ Check-in ID: {result.get('checkInId')}")
            print("=" * 80)
            print()
            print("⚠️  WARNING: Invalid codeword may trigger security alerts!")
            return False
            
        else:
            print(f"❌ CHECK-IN FAILED - HTTP {response.status_code}")
            print("=" * 80)
            try:
                result = response.json()
                print(f"Response: {json.dumps(result, indent=2)}")
            except:
                print(f"Response: {response.text}")
            print("=" * 80)
            return False
            
    except requests.exceptions.ConnectionError:
        print("❌ CONNECTION ERROR")
        print("=" * 80)
        print("Could not connect to KoreNet API")
        print(f"Endpoint: {checkin_endpoint}")
        print()
        print("Verify that:")
        print("  • KoreNet API server is running")
        print("  • Dead man switch module is enabled")
        print("  • Correct port is configured")
        print("=" * 80)
        return False
        
    except Exception as ex:
        print(f"❌ ERROR: {type(ex).__name__}")
        print("=" * 80)
        print(f"{str(ex)}")
        print("=" * 80)
        return False

if __name__ == "__main__":
    success = post_checkin()
    exit(0 if success else 1)
