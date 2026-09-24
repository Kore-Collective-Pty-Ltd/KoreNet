#!/usr/bin/env python3
"""
Register 16 NEW Personal Investec Accounts
Registers personal accounts at Investec Private Bank with LICK authentication
"""

import os
import sys
import json
import requests
import hmac
import hashlib
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed

KORENET_API_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
INVESTEC_ONBOARDING_ENDPOINT = f"{KORENET_API_URL}/api/investec/InvestecOnboarding"
JWT_BEARER = os.getenv("KORENET_PROD_TOKEN")
if not JWT_BEARER:
    raise RuntimeError("KORENET_PROD_TOKEN environment variable is not set. Cannot proceed without a valid production token.")
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY") or os.getenv("LICK_HMAC_SECRET")
if not LICK_HMAC_KEY:
    raise RuntimeError("KORE_LICK_HMAC_KEY or LICK_HMAC_SECRET environment variable must be set.")

NEW_ACCOUNTS = [
    "Luke Anthony Maiden",
    "Kate Lily Maiden",
    "Erica Swart",
    "Elise Tshilumba",
    "Philip Sklar Jr",
    "Christiaan Sklar",
    "Alexander Sklar",
    "Philip Sklar Snr",
    "Philip Smith",
    "Wyatt Milton",
    "Eugene Joubert",
    "Zelmarie Botha",
    "Corne Kotze",
    "Corne van Tonder"
]

def generate_lick_signature(method, path, body_json, timestamp):
    """Generate LICK HMAC-SHA256 signature"""
    message = f"{method}|{path}|{body_json}|{timestamp}"
    key_bytes = hashlib.sha256(LICK_HMAC_KEY.encode()).digest()
    signature = hmac.new(key_bytes, message.encode(), hashlib.sha256).hexdigest()
    return signature

def register_account(full_name):
    """Register a single personal account"""
    print(f"\n[{full_name}] Starting registration...")
    
    payload = {
        "accountType": "PERSONAL",
        "entityName": full_name,
        "registrationNumber": None,
        "taxId": None,
        "contactEmail": f"{full_name.lower().replace(' ', '.')}@korenet.cloud",
        "contactPhone": "+27123456789",
        "limitLevel": 28,
        "creditLineAmount": 1000000000,
        "creditLineCurrency": "ZAR",
        "physicalCardRequired": False,
        "virtualCardRequired": True,
        "cardDeliveryAddress": None,
        "kycBroadcastEnabled": True,
        "multiCurrencyEnabled": True,
        "supportedCurrencies": ["ZAR", "USD", "EUR", "GBP"],
        "relationshipManagerName": "Sarah Thompson",
        "relationshipManagerTitle": "Senior Relationship Manager"
    }
    
    timestamp = datetime.now(timezone.utc).isoformat() + "Z"
    body_json = json.dumps(payload, separators=(',', ':'))
    path = "/api/investec/InvestecOnboarding"
    signature = generate_lick_signature("POST", path, body_json, timestamp)
    
    headers = {
        "Authorization": f"Bearer {JWT_BEARER}",
        "Content-Type": "application/json",
        "X-LICK-Timestamp": timestamp,
        "X-LICK-Signature": signature,
        "X-LICK-Universal": "true",
        "X-LICK-Sovereign": "true"
    }
    
    try:
        response = requests.post(
            INVESTEC_ONBOARDING_ENDPOINT,
            json=payload,
            headers=headers,
            timeout=30
        )
        
        if response.status_code in [200, 201, 202]:
            result = response.json()
            print(f"✓ [{full_name}] Registration successful!")
            print(f"  Account Number: {result.get('accountNumber', 'N/A')}")
            print(f"  KoreID: {result.get('koreId', 'N/A')}")
            return {
                "entity": full_name,
                "success": True,
                "result": result
            }
        else:
            print(f"✗ [{full_name}] Registration failed: {response.status_code}")
            print(f"  Response: {response.text[:200]}")
            return {
                "entity": full_name,
                "success": False,
                "error": f"HTTP {response.status_code}: {response.text[:200]}"
            }
    except Exception as e:
        print(f"✗ [{full_name}] Exception: {str(e)}")
        return {
            "entity": full_name,
            "success": False,
            "error": str(e)
        }

def main():
    """Register all 16 accounts in parallel"""
    print("=" * 80)
    print("REGISTERING 16 NEW PERSONAL INVESTEC ACCOUNTS")
    print("=" * 80)
    print(f"API Endpoint: {INVESTEC_ONBOARDING_ENDPOINT}")
    print(f"Total Accounts: {len(NEW_ACCOUNTS)}")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print("=" * 80)
    
    results = []
    
    print("\nExecuting registrations in parallel...")
    with ThreadPoolExecutor(max_workers=16) as executor:
        futures = {executor.submit(register_account, name): name for name in NEW_ACCOUNTS}
        
        for future in as_completed(futures):
            name = futures[future]
            try:
                result = future.result()
                results.append(result)
            except Exception as e:
                print(f"✗ [{name}] Unexpected error: {str(e)}")
                results.append({
                    "entity": name,
                    "success": False,
                    "error": str(e)
                })
    
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    output_file = f"/home/ubuntu/repos/KoreNet/investec_16_new_accounts_results_{timestamp}.json"
    with open(output_file, 'w') as f:
        json.dump(results, f, indent=2)
    
    print("\n" + "=" * 80)
    print("REGISTRATION SUMMARY")
    print("=" * 80)
    successful = [r for r in results if r.get("success")]
    failed = [r for r in results if not r.get("success")]
    
    print(f"\nTotal Accounts: {len(results)}")
    print(f"Successful: {len(successful)}")
    print(f"Failed: {len(failed)}")
    
    if successful:
        print("\n✓ Successful Registrations:")
        for r in successful:
            result = r.get("result", {})
            print(f"  - {r['entity']}: {result.get('accountNumber', 'N/A')} ({result.get('koreId', 'N/A')})")
    
    if failed:
        print("\n✗ Failed Registrations:")
        for r in failed:
            print(f"  - {r['entity']}: {r.get('error', 'Unknown error')}")
    
    print(f"\nResults saved to: {output_file}")
    print("=" * 80)
    
    return 0 if len(failed) == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
