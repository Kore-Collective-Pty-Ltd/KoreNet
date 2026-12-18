#!/usr/bin/env python3
"""Test Alternative Execution Methods for Real Settlements"""

import requests
import json
import time
import hmac
import hashlib
import os

JWT_SECRET = "6959e1f9d8910e33d367f78b9b95c6d568697b1861fb22f513f29ce0d20d538f"
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY") or os.getenv("LICK_HMAC_SECRET")
if not LICK_HMAC_KEY:
    raise RuntimeError("KORE_LICK_HMAC_KEY or LICK_HMAC_SECRET environment variable must be set.")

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

def test_endpoint(name, url, method="GET", payload=None, use_lick=False):
    """Test an endpoint"""
    print(f"\n{'='*80}")
    print(f"Testing: {name}")
    print(f"URL: {url}")
    print(f"Method: {method}")
    
    try:
        if use_lick and payload:
            headers = build_lick_headers(payload)
        else:
            headers = {"Content-Type": "application/json"}
        
        if method == "GET":
            response = requests.get(url, headers=headers, timeout=10)
        else:
            response = requests.post(url, headers=headers, json=payload, timeout=10)
        
        print(f"✅ Status Code: {response.status_code}")
        print(f"Response: {response.text[:500]}")
        
        return response.status_code, response.text
    except Exception as e:
        print(f"❌ Error: {e}")
        return None, str(e)

def main():
    """Test alternative execution methods"""
    print("="*80)
    print("TESTING ALTERNATIVE EXECUTION METHODS")
    print("="*80)
    
    # Test 1: Treasury root endpoint
    test_endpoint(
        "Treasury Root",
        "https://treasury.korenet.cloud",
        "GET"
    )
    
    # Test 2: Treasury API endpoint
    test_endpoint(
        "Treasury API",
        "https://treasury.korenet.cloud/api",
        "GET"
    )
    
    # Test 3: API root endpoint
    test_endpoint(
        "API Root",
        "https://api.korenet.cloud",
        "GET"
    )
    
    # Test 4: API health endpoint
    test_endpoint(
        "API Health",
        "https://api.korenet.cloud/health",
        "GET"
    )
    
    # Test 5: Try direct settlement submission
    settlement_payload = {
        "amount": 200000000,
        "currency": "USD",
        "beneficiary": "KHADIJA ISLAM PERFUME TRADING L.L.C",
        "account": "3708501517102",
        "swift": "MEBLAEADXXX",
        "test": True
    }
    
    test_endpoint(
        "Direct Settlement Submission (with LICK)",
        "https://treasury.korenet.cloud/submit",
        "POST",
        settlement_payload,
        use_lick=True
    )
    
    # Test 6: Try vault transfer endpoint
    vault_payload = {
        "fromVaultId": "test-vault",
        "toVaultId": "khadija-vault",
        "amount": 200000000,
        "currency": "USD",
        "signers": ["bryan-maiden"]
    }
    
    test_endpoint(
        "Vault Transfer (with LICK)",
        "https://api.korenet.cloud/api/transfer/vault-to-vault",
        "POST",
        vault_payload,
        use_lick=True
    )
    
    print(f"\n{'='*80}")
    print("ALTERNATIVE EXECUTION RECOMMENDATIONS")
    print(f"{'='*80}")
    print("\n1. Use AKS kubectl access for server-side execution")
    print("2. Use gRPC Fabric with LICK signing")
    print("3. Use direct API calls with proper authentication")
    print("4. Contact infrastructure team to configure SWIFT DNS")

if __name__ == "__main__":
    main()
