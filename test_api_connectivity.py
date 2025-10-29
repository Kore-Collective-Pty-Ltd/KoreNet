#!/usr/bin/env python3
"""Test KoreNet Production API Connectivity"""

import requests
import json
import time
import hmac
import hashlib
import os
from requests.exceptions import RequestException

API_BASE_URL = "https://api.korenet.cloud/api/v1"
TREASURY_ENDPOINT = "https://treasury.korenet.cloud/api/v1"
SWIFT_ALLIANCE_ENDPOINT = "https://swift.korenet.cloud/alliance"

JWT_SECRET = "6959e1f9d8910e33d367f78b9b95c6d568697b1861fb22f513f29ce0d20d538f"
LICK_HMAC_KEY = "jxE9d4jkcblx1DHgQ3myWOzGSIgvikn1cB/8NpuRang="

def build_lick_headers(payload_dict):
    """Build LICK authentication headers"""
    try:
        timestamp = int(time.time())
        body = json.dumps(payload_dict, separators=(',', ':'))
        
        canonical_string = body + '\n' + str(timestamp)
        signature = hmac.new(
            LICK_HMAC_KEY.encode('utf-8'),
            canonical_string.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        
        headers = {
            "Content-Type": "application/json",
            "x-lick-ts": str(timestamp),
            "x-lick-sig": signature
        }
        return headers
    except Exception as e:
        print(f"❌ LICK header generation failed: {e}")
        return {"Content-Type": "application/json"}

def test_endpoint(name, url, method="GET", payload=None):
    """Test a single endpoint"""
    print(f"\n{'='*80}")
    print(f"Testing: {name}")
    print(f"URL: {url}")
    print(f"Method: {method}")
    
    try:
        if method == "GET":
            response = requests.get(url, timeout=10)
        else:
            headers = build_lick_headers(payload or {})
            response = requests.post(url, headers=headers, json=payload, timeout=10)
        
        print(f"✅ Status Code: {response.status_code}")
        print(f"✅ Response Time: {response.elapsed.total_seconds():.2f}s")
        
        if response.status_code < 500:
            print(f"✅ Endpoint is accessible")
            try:
                print(f"Response preview: {response.text[:200]}")
            except:
                pass
            return True
        else:
            print(f"⚠️ Server error: {response.status_code}")
            return False
            
    except RequestException as e:
        print(f"❌ Connection failed: {e}")
        return False
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False

def main():
    """Test all production endpoints"""
    print("="*80)
    print("KORENET PRODUCTION API CONNECTIVITY TEST")
    print("="*80)
    
    results = {}
    
    # Test API Base
    results['api_base'] = test_endpoint(
        "API Base - Health Check",
        f"{API_BASE_URL}/health",
        "GET"
    )
    
    # Test Treasury Endpoint
    results['treasury'] = test_endpoint(
        "Treasury API - Health Check",
        f"{TREASURY_ENDPOINT}/health",
        "GET"
    )
    
    # Test SWIFT Alliance Endpoint
    results['swift'] = test_endpoint(
        "SWIFT Alliance - Health Check",
        f"{SWIFT_ALLIANCE_ENDPOINT}/health",
        "GET"
    )
    
    # Test Treasury Submit (with LICK auth)
    test_payload = {
        "test": "connectivity",
        "timestamp": int(time.time())
    }
    results['treasury_submit'] = test_endpoint(
        "Treasury Submit - With LICK Auth",
        f"{TREASURY_ENDPOINT}/treasury/submit",
        "POST",
        test_payload
    )
    
    # Test SWIFT Track (with LICK auth)
    track_payload = {
        "uetr": "test-uetr-connectivity-check"
    }
    results['swift_track'] = test_endpoint(
        "SWIFT Track - With LICK Auth",
        f"{SWIFT_ALLIANCE_ENDPOINT}/swift/track",
        "POST",
        track_payload
    )
    
    print("\n" + "="*80)
    print("CONNECTIVITY TEST SUMMARY")
    print("="*80)
    
    for endpoint, status in results.items():
        status_icon = "✅" if status else "❌"
        print(f"{status_icon} {endpoint}: {'ACCESSIBLE' if status else 'NOT ACCESSIBLE'}")
    
    accessible_count = sum(1 for status in results.values() if status)
    total_count = len(results)
    
    print(f"\n📊 Overall: {accessible_count}/{total_count} endpoints accessible")
    
    if accessible_count == 0:
        print("\n⚠️ WARNING: No production endpoints are accessible!")
        print("⚠️ Settlements will run in offline/auto-approval mode")
        print("⚠️ No real fund movements will occur")
    elif accessible_count < total_count:
        print("\n⚠️ WARNING: Some endpoints are not accessible")
        print("⚠️ Settlements may run in partial offline mode")
    else:
        print("\n✅ All endpoints accessible - ready for production execution")
    
    return accessible_count > 0

if __name__ == "__main__":
    main()
