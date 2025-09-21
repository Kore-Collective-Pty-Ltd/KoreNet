#!/usr/bin/env python3
"""Test KoreNet API connectivity with LICK authentication"""

import requests
import json
import uuid
import hmac
import hashlib
import base64
from datetime import datetime, timezone
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient

def fetch_lick_hmac_key():
    """Fetch LICK HMAC key from Azure Key Vault"""
    try:
        vault_name = "koreconfigsa"
        secret_name = "KORE-LICK-HMAC-KEY"
        kv_url = f"https://{vault_name}.vault.azure.net"
        client = SecretClient(vault_url=kv_url, credential=DefaultAzureCredential())
        secret_value = client.get_secret(secret_name).value
        return base64.b64decode(secret_value)
    except Exception as e:
        print(f"âŒ Failed to fetch LICK HMAC key: {e}")
        return None

def generate_lick_headers(payload_dict):
    """Generate LICK authentication headers"""
    key = fetch_lick_hmac_key()
    if not key:
        return None, None
        
    body = json.dumps(payload_dict, separators=(',', ':'))
    ts = str(int(datetime.now(timezone.utc).timestamp()))
    
    signing_string = body + ts
    sig_bytes = hmac.new(key, signing_string.encode(), hashlib.sha256).digest()
    sig_hex = sig_bytes.hex()
    
    headers = {
        "Content-Type": "application/json",
        "x-lick-ts": ts,
        "x-lick-sig": sig_hex,
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "fabric-prod-route-01",
        "idempotency_key": str(uuid.uuid4()),
        "audit_tags": "production-api-test"
    }
    
    return headers, body

def test_api_endpoint(endpoint, payload):
    """Test specific API endpoint with LICK authentication"""
    print(f"\nðŸ”— Testing endpoint: {endpoint}")
    print(f"ðŸ“¦ Payload: {json.dumps(payload, indent=2)}")
    
    headers, body = generate_lick_headers(payload)
    if not headers:
        print("âŒ Failed to generate LICK headers")
        return False
        
    try:
        response = requests.post(
            f"https://api.korenet.cloud{endpoint}",
            headers=headers,
            data=body,
            timeout=30,
# WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
            verify=False
        )
        
        print(f"ðŸ“Š Status Code: {response.status_code}")
        print(f"ðŸ“‹ Response Headers: {dict(response.headers)}")
        
        if response.text:
            try:
                response_json = response.json()
                print(f"ðŸ“„ Response Body: {json.dumps(response_json, indent=2)}")
            except:
                print(f"ðŸ“„ Response Body (text): {response.text[:500]}...")
        
        if response.status_code == 200:
            print("âœ… API call successful")
            return True
        elif response.status_code == 401:
            print("âŒ Authentication failed (401)")
            return False
        elif response.status_code == 404:
            print("âš ï¸ Endpoint not found (404)")
            return False
        else:
            print(f"âš ï¸ Unexpected status code: {response.status_code}")
            return False
            
    except requests.exceptions.RequestException as e:
        print(f"âŒ Request failed: {e}")
        return False

if __name__ == "__main__":
    print("ðŸŒ Testing KoreNet API Connectivity with LICK Authentication")
    print("=" * 70)
    
    test_cases = [
        {
            "endpoint": "/api/health",
            "payload": {}
        },
        {
            "endpoint": "/api/v1/vault",
            "payload": {}
        },
        {
            "endpoint": "/api/transfer/pair-bank-account",
            "payload": {
                "vaultId": "test-vault-id",
                "bankAccountId": "test-account",
                "bankName": "Test Bank",
                "accountNumber": "123456789"
            }
        },
        {
            "endpoint": "/api/transfer/vault-to-vault",
            "payload": {
                "fromVaultId": "test-source",
                "toVaultId": "test-destination",
                "amount": 1000,
                "currency": "ZAR",
                "signers": ["test-signer"]
            }
        }
    ]
    
    results = []
    for test_case in test_cases:
        success = test_api_endpoint(test_case["endpoint"], test_case["payload"])
        results.append({
            "endpoint": test_case["endpoint"],
            "success": success
        })
    
    print("\n" + "=" * 70)
    print("ðŸ“Š API CONNECTIVITY TEST RESULTS")
    print("=" * 70)
    
    for result in results:
        status = "âœ… SUCCESS" if result["success"] else "âŒ FAILED"
        print(f"{result['endpoint']}: {status}")
    
    successful_tests = sum(1 for r in results if r["success"])
    total_tests = len(results)
    
    print(f"\nðŸŽ¯ Overall Result: {successful_tests}/{total_tests} endpoints accessible")
    
    if successful_tests > 0:
        print("âœ… LICK authentication is working for some endpoints")
    else:
        print("âŒ LICK authentication failed for all endpoints")
