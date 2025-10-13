#!/usr/bin/env python3
"""
Simple KoreNet API Test
"""

import requests
import json
from datetime import datetime

# Disable SSL warnings for testing
requests.packages.urllib3.disable_warnings()

API_BASE = "https://api.korenet.cloud"

def test_basic_endpoints():
    """Test basic endpoints without authentication"""
    
    endpoints = [
        "/health",
        "/api/health", 
        "/status",
        "/api/ArchitecturalWorkflow/workflow-status"
    ]
    
    print(f"🔍 Testing basic endpoints...")
    print("=" * 50)
    
    for endpoint in endpoints:
        try:
            url = f"{API_BASE}{endpoint}"
            response = requests.get(url, verify=False, timeout=5)
            
            print(f"📡 {endpoint}")
            print(f"   Status: {response.status_code}")
            
            if response.status_code == 200:
                try:
                    content = response.json()
                    print(f"   Response: {json.dumps(content, indent=2)}")
                except:
                    print(f"   Response: {response.text[:200]}")
            elif response.status_code == 401:
                print(f"   🔒 Authentication required")
            elif response.status_code == 404:
                print(f"   ❌ Not found")
            else:
                print(f"   ⚠️  Unexpected status")
                
            print()
                    
        except Exception as e:
            print(f"❌ {endpoint}: {e}")
            print()

if __name__ == "__main__":
    print(f"🚀 Simple KoreNet API Test - {datetime.now()}")
    test_basic_endpoints()
    print("✅ Test completed!")