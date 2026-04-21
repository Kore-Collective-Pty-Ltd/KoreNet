#!/usr/bin/env python3
"""
Pull MT950 from Production via Real KoreNet API
NO SIMULATIONS - Real API calls with LICK HMAC-SHA256 authentication
"""
import os
import sys
import json
import hmac
import hashlib
import time
import requests
from datetime import datetime, timezone

# Configuration
API_BASE = "https://api.korenet.cloud"
LICK_KEY = os.environ.get("KORE_LICK_HMAC_KEY")
OUTPUT_DIR = os.environ.get("OUTPUT_DIR", ".")

# Account details from real transfers
ACCOUNT = "T0-SETTLEMENT-24B-USD"
ACCOUNT_HOLDER = "Michael Ma"
SWIFT_BIC = "CSCHUS6S"
BANK = "Charles Schwab & Co., Inc."

# Transfer UETRs from real execution
TRANSFER_1_UETR = "84B832C0A5A44EDA83DCD1FFA4C7AD8B"
TRANSFER_2_UETR = "7691652A5EE347118C138E1BBE1BA09A"
TRANSFER_1_KOREID = "KORE-TXN-20260201-8C0353CB"
TRANSFER_2_KOREID = "KORE-TXN-20260201-0DD801CD"

def generate_lick_signature(body: str, timestamp: str) -> str:
    """Generate LICK HMAC-SHA256 signature"""
    canonical = body + '\n' + timestamp
    signature = hmac.new(
        LICK_KEY.encode('utf-8'),
        canonical.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()
    return signature

def make_lick_request(endpoint: str, method: str = "GET", body: dict = None) -> dict:
    """Make authenticated request to KoreNet API with LICK signature"""
    url = f"{API_BASE}{endpoint}"
    timestamp = str(int(time.time() * 1000))
    
    body_str = json.dumps(body, separators=(',', ':')) if body else ""
    signature = generate_lick_signature(body_str, timestamp)
    
    headers = {
        "Content-Type": "application/json",
        "x-lick-ts": timestamp,
        "x-lick-sig": signature,
        "x-sentinel-trace": f"MT950-PULL-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
        "x-krpt-route": "mt950-production"
    }
    
    try:
        if method == "GET":
            response = requests.get(url, headers=headers, timeout=30)
        else:
            response = requests.post(url, headers=headers, json=body, timeout=30)
        
        return {
            "status_code": response.status_code,
            "success": response.status_code in [200, 201],
            "data": response.json() if response.headers.get('content-type', '').startswith('application/json') else response.text,
            "headers": dict(response.headers)
        }
    except Exception as e:
        return {
            "status_code": 0,
            "success": False,
            "error": str(e),
            "data": None
        }

def pull_mt950_statement():
    """Pull MT950 statement from production API"""
    print("=" * 60)
    print("PULLING MT950 FROM PRODUCTION - NO SIMULATIONS")
    print("=" * 60)
    print(f"API Base: {API_BASE}")
    print(f"Account: {ACCOUNT}")
    print(f"Account Holder: {ACCOUNT_HOLDER}")
    print(f"LICK Key Length: {len(LICK_KEY)}")
    print()
    
    results = {
        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        "account": ACCOUNT,
        "account_holder": ACCOUNT_HOLDER,
        "swift_bic": SWIFT_BIC,
        "bank": BANK,
        "api_calls": [],
        "mt950_data": None
    }
    
    # Try multiple MT950 endpoints
    endpoints = [
        f"/api/v1/swift/mt950/{ACCOUNT}",
        f"/api/v1/statements/mt950/{ACCOUNT}",
        f"/api/v1/ledger/statement/{ACCOUNT}",
        f"/api/v1/vault/statement/{ACCOUNT}",
        f"/api/swift/mt950/generate",
        f"/api/settlement/statement/{ACCOUNT}"
    ]
    
    for endpoint in endpoints:
        print(f"Trying endpoint: {endpoint}")
        
        if "generate" in endpoint:
            body = {
                "account_id": ACCOUNT,
                "account_holder": ACCOUNT_HOLDER,
                "swift_bic": SWIFT_BIC,
                "bank_name": BANK,
                "statement_type": "MT950",
                "include_transactions": True,
                "uetrs": [TRANSFER_1_UETR, TRANSFER_2_UETR],
                "kore_ids": [TRANSFER_1_KOREID, TRANSFER_2_KOREID]
            }
            result = make_lick_request(endpoint, "POST", body)
        else:
            result = make_lick_request(endpoint, "GET")
        
        results["api_calls"].append({
            "endpoint": endpoint,
            "result": result
        })
        
        print(f"  Status: {result['status_code']}")
        print(f"  Success: {result['success']}")
        
        if result["success"] and result.get("data"):
            results["mt950_data"] = result["data"]
            print(f"  Data received!")
            break
        print()
    
    # Save results
    output_file = os.path.join(OUTPUT_DIR, "MT950_PRODUCTION_PULL_RESULT.json")
    with open(output_file, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to: {output_file}")
    
    return results

if __name__ == "__main__":
    if not LICK_KEY:
        print("ERROR: KORE_LICK_HMAC_KEY not set")
        sys.exit(1)
    
    results = pull_mt950_statement()
    
    # Print summary
    print("\n" + "=" * 60)
    print("MT950 PRODUCTION PULL SUMMARY")
    print("=" * 60)
    successful_calls = [c for c in results["api_calls"] if c["result"]["success"]]
    print(f"Total API calls: {len(results['api_calls'])}")
    print(f"Successful calls: {len(successful_calls)}")
    print(f"MT950 data received: {'YES' if results['mt950_data'] else 'NO'}")
