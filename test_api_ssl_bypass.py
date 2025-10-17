#!/usr/bin/env python3
import requests
import urllib3
import os
import json

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def test_korenet_api():
    """Test KoreNet API with SSL verification disabled"""
    
    print("🔍 Testing KoreNet API connectivity with SSL bypass...")
    
    token = os.getenv("JWT_BEARER", "")
    headers = {
        "Authorization": f"Bearer {token}" if token else "",
        "Content-Type": "application/json"
    }
    
    url = "https://api.korenet.cloud/api/v1/payments/history"
    params = {"page": 1, "pageSize": 10}
    
    try:
        print(f"📡 Requesting: {url}")
        print(f"🔑 Using Bearer token: {'Yes' if token else 'No'}")
        
        response = requests.get(
            url, 
            headers=headers, 
            params=params,
            verify=False,  # Bypass SSL verification
            timeout=30
        )
        
        print(f"📊 Status Code: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            payments = data.get("payments", [])
            print(f"✅ Success! Found {len(payments)} payments")
            
            for i, payment in enumerate(payments[:5]):
                print(f"  {i+1}. PID: {payment.get('pid', 'N/A')}")
                print(f"     Amount: {payment.get('amount', 0)} {payment.get('currency', '')}")
                print(f"     Status: {payment.get('status', 'N/A')}")
                print(f"     Date: {payment.get('valueDate', 'N/A')}")
                print()
            
            return data
            
        else:
            print(f"❌ Error: {response.status_code}")
            print(f"Response: {response.text[:500]}")
            return None
            
    except requests.exceptions.SSLError as e:
        print(f"🔒 SSL Error: {e}")
        return None
    except requests.exceptions.ConnectionError as e:
        print(f"🌐 Connection Error: {e}")
        return None
    except Exception as e:
        print(f"❌ Unexpected Error: {e}")
        return None

if __name__ == "__main__":
    test_korenet_api()
