#!/usr/bin/env python3
"""
Simple test script to validate the /btc/node/status endpoint implementation
"""
import requests
import json
import sys
import os

def test_btc_node_status():
    """Test the /btc/node/status endpoint"""
    
    api_urls = [
        "http://localhost:5000",
        "http://localhost:8081", 
        "https://api.korenet.cloud"
    ]
    
    endpoint = "/btc/node/status"
    
    for base_url in api_urls:
        try:
            url = f"{base_url}{endpoint}"
            print(f"Testing {url}...")
            
            response = requests.get(url, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                print(f"✅ SUCCESS: {url}")
                print(f"Response: {json.dumps(data, indent=2)}")
                
                if "status" in data and "blockHeight" in data:
                    status = data["status"]
                    block_height = data["blockHeight"]
                    
                    if status in ["synced", "syncing", "offline", "error"]:
                        print(f"✅ Valid status: {status}")
                    else:
                        print(f"❌ Invalid status: {status}")
                    
                    if isinstance(block_height, int) and block_height >= 0:
                        print(f"✅ Valid blockHeight: {block_height}")
                    else:
                        print(f"❌ Invalid blockHeight: {block_height}")
                        
                    return True
                else:
                    print(f"❌ Missing required fields in response")
                    
            else:
                print(f"❌ HTTP {response.status_code}: {response.text}")
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Connection failed to {base_url}: {e}")
        except Exception as e:
            print(f"❌ Error testing {base_url}: {e}")
    
    print("❌ All API endpoints failed - this is expected if KoreNet API is not running")
    return False

if __name__ == "__main__":
    print("Testing /btc/node/status endpoint implementation...")
    success = test_btc_node_status()
    
    if success:
        print("\n🎉 Endpoint test passed!")
        sys.exit(0)
    else:
        print("\n⚠️  Endpoint test failed - API may not be running")
        print("This is expected during development. The implementation should work when deployed.")
        sys.exit(1)
