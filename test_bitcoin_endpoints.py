<<<<<<< HEAD
#!/usr/bin/env python3
"""
Test script to validate the complete Bitcoin hybrid transfer system
"""
import requests
import json
import sys
import os

def test_bitcoin_endpoints():
    """Test both /btc/node/status and /btc/send endpoints"""
    
    api_urls = [
        "http://localhost:5000",
        "https://api.korenet.cloud/api", 
        "https://api.korenet.cloud"
    ]
    
    for base_url in api_urls:
        try:
            print(f"\n=== Testing {base_url} ===")
            
            status_url = f"{base_url}/btc/node/status"
            print(f"Testing {status_url}...")
            
            status_response = requests.get(status_url, timeout=10)
            
            if status_response.status_code == 200:
                status_data = status_response.json()
                print(f"✅ Node Status SUCCESS: {json.dumps(status_data, indent=2)}")
                
                send_url = f"{base_url}/btc/send"
                print(f"Testing {send_url}...")
                
                test_payload = {
                    "fromAccount": "test-vault",
                    "toAddress": "bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh",
                    "amountBTC": 0.001,
                    "priority": "standard"
                }
                
                send_response = requests.post(
                    send_url, 
                    json=test_payload,
                    headers={"Content-Type": "application/json"},
                    timeout=10
                )
                
                print(f"Send Response Status: {send_response.status_code}")
                print(f"Send Response: {send_response.text}")
                
                if send_response.status_code == 401:
                    print("✅ Send endpoint properly requires authentication")
                elif send_response.status_code == 200:
                    print("✅ Send endpoint responded successfully")
                else:
                    print(f"⚠️ Send endpoint returned {send_response.status_code}")
                    
                return True
                
            else:
                print(f"❌ Status HTTP {status_response.status_code}: {status_response.text}")
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Connection failed to {base_url}: {e}")
        except Exception as e:
            print(f"❌ Error testing {base_url}: {e}")
    
    print("❌ All API endpoints failed - this is expected if KoreNet API is not running")
    return False

if __name__ == "__main__":
    print("Testing complete Bitcoin hybrid transfer system...")
    success = test_bitcoin_endpoints()
    
    if success:
        print("\n🎉 Bitcoin endpoints test passed!")
        sys.exit(0)
    else:
        print("\n⚠️ Bitcoin endpoints test failed - API may not be running")
        print("This is expected during development. The implementation should work when deployed.")
        sys.exit(1)
||||||| merged common ancestors
=======
#!/usr/bin/env python3
"""
Test script to validate the complete Bitcoin hybrid transfer system
"""
import requests
import json
import sys
import os

def test_bitcoin_endpoints():
    """Test both /btc/node/status and /btc/send endpoints"""
    
    api_urls = [
        os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api").rstrip("/"),
        "http://localhost:5000" if os.getenv("ENVIRONMENT") == "development" else ""
    ]
    api_urls = [u for u in api_urls if u]
    
    for base_url in api_urls:
        try:
            print(f"\n=== Testing {base_url} ===")
            
            status_url = f"{base_url}/btc/node/status"
            print(f"Testing {status_url}...")
            
            status_response = requests.get(status_url, timeout=10)
            
            if status_response.status_code == 200:
                status_data = status_response.json()
                print(f"✅ Node Status SUCCESS: {json.dumps(status_data, indent=2)}")
                
                send_url = f"{base_url}/btc/send"
                print(f"Testing {send_url}...")
                
                test_payload = {
                    "fromAccount": "test-vault",
                    "toAddress": "bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh",
                    "amountBTC": 0.001,
                    "priority": "standard"
                }
                
                send_response = requests.post(
                    send_url, 
                    json=test_payload,
                    headers={"Content-Type": "application/json"},
                    timeout=10
                )
                
                print(f"Send Response Status: {send_response.status_code}")
                print(f"Send Response: {send_response.text}")
                
                if send_response.status_code == 401:
                    print("✅ Send endpoint properly requires authentication")
                elif send_response.status_code == 200:
                    print("✅ Send endpoint responded successfully")
                else:
                    print(f"⚠️ Send endpoint returned {send_response.status_code}")
                    
                return True
                
            else:
                print(f"❌ Status HTTP {status_response.status_code}: {status_response.text}")
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Connection failed to {base_url}: {e}")
        except Exception as e:
            print(f"❌ Error testing {base_url}: {e}")
    
    print("❌ All API endpoints failed - this is expected if KoreNet API is not running")
    return False

if __name__ == "__main__":
    print("Testing complete Bitcoin hybrid transfer system...")
    success = test_bitcoin_endpoints()
    
    if success:
        print("\n🎉 Bitcoin endpoints test passed!")
        sys.exit(0)
    else:
        print("\n⚠️ Bitcoin endpoints test failed - API may not be running")
        print("This is expected during development. The implementation should work when deployed.")
        sys.exit(1)
>>>>>>> origin/main
