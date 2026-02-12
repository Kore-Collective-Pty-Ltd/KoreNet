#!/usr/bin/env python3
"""
Register ALL NEW Investec Accounts Across Multiple Regions
Uses the same format as the successful register_investec_accounts.py script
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
INVESTEC_ONBOARDING_ENDPOINT = f"{KORENET_API_URL}/api/investec/InvestecOnboarding/register"
JWT_BEARER = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3NTY5NzM5ODIsImlhdCI6MTc1NjgwMTE4Miwic3ViIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsIm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwidXNlcm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwicm9sZSI6InN1cGVyYWRtaW4iLCJyb2xlcyI6InRyYW5zZmVycy5yZWFkLHRyYW5zZmVycy53cml0ZSxrb3JldmF1bHQud3JpdGUiLCJwZXJtaXNzaW9ucyI6InZhdWx0OmNyZWF0ZSx2YXVsdDpyZWFkLHZhdWx0OnVwZGF0ZSx2YXVsdDpkZWxldGUsdHJhbnNmZXI6ZXhlY3V0ZSx0cmFuc2ZlcjpyZWFkLHRyYW5zZmVyOmFwcHJvdmUsYmxvY2tjaGFpbjphY2Nlc3MsYmxvY2tjaGFpbjptYWlubmV0LGJsb2NrY2hhaW46cHJvZHVjdGlvbixhZG1pbjphY2Nlc3MsdmF1bHRfYWRtaW46YWNjZXNzIiwidmF1bHRfYWNjZXNzIjpbIioiXSwiYmxvY2tjaGFpbl9tb2RlIjoiUFJPRFVDVElPTiJ9.-uEyEFkh8GBBYFmGP_Tbst-oPUP2o63n6aZR4tnlT0Y"
LICK_HMAC_KEY = "jxE9d4jkcblx1DHgQ3myWOzGSIgvikn1cB/8NpuRang="

ACCOUNTS = [
    {"name": "Elise Tshilumba", "type": 1, "region": "ZA"},
    {"name": "Philip Sklar Jr", "type": 1, "region": "ZA"},
    {"name": "Christiaan Sklar", "type": 1, "region": "ZA"},
    {"name": "Alexander Sklar", "type": 1, "region": "ZA"},
    {"name": "Philip Sklar Snr", "type": 1, "region": "ZA"},
    {"name": "Philip Smith", "type": 1, "region": "ZA"},
    {"name": "Wyatt Milton", "type": 1, "region": "ZA"},
    {"name": "Eugene Joubert", "type": 1, "region": "ZA"},
    {"name": "Zelmarie Botha", "type": 1, "region": "ZA"},
    {"name": "Corne Kotze", "type": 1, "region": "ZA"},
    {"name": "Corne van Tonder", "type": 1, "region": "ZA"},
    {"name": "Dr Neo Coangae", "type": 1, "region": "ZA"},
    {"name": "Stephen Senkubuge", "type": 1, "region": "ZA"},
    {"name": "Cornelius Hlatswayo", "type": 1, "region": "ZA"},
    {"name": "Promise Ncube", "type": 1, "region": "ZA"},
    {"name": "Jonathan Gumbi", "type": 1, "region": "ZA"},
    {"name": "Jethro Rombwa", "type": 1, "region": "ZA"},
    {"name": "Thabiso Mokoena", "type": 1, "region": "ZA"},
    {"name": "Lwandisa Princess Majali", "type": 1, "region": "ZA"},
    
    {"name": "Luke Anthony Maiden", "type": 1, "region": "NL"},
    {"name": "Kate Lily Maiden", "type": 1, "region": "NL"},
    {"name": "Erica Swart", "type": 1, "region": "NL"},
    
    {"name": "Zaheer Sheikh", "type": 1, "region": "UK"},
    
    {"name": "Ambient", "type": 0, "region": "ZA"},
    {"name": "Morrison Connect", "type": 0, "region": "ZA"},
    {"name": "Strategic Five", "type": 0, "region": "ZA"},
]

REGION_CONFIG = {
    "ZA": {"country": "South Africa", "city": "Johannesburg"},
    "NL": {"country": "Netherlands", "city": "Amsterdam"},
    "UK": {"country": "United Kingdom", "city": "London"}
}

def generate_lick_signature(method, path, body_json, timestamp):
    """Generate LICK HMAC-SHA256 signature"""
    message = f"{method}|{path}|{body_json}|{timestamp}"
    key_bytes = hashlib.sha256(LICK_HMAC_KEY.encode()).digest()
    signature = hmac.new(key_bytes, message.encode(), hashlib.sha256).hexdigest()
    return signature

def register_account(account):
    """Register a single account using the same format as successful registrations"""
    name = account["name"]
    account_type = account["type"]  # 0=Corporate, 1=Personal
    region = account["region"]
    region_config = REGION_CONFIG[region]
    
    print(f"\n[{name}] Starting registration in {region_config['country']}...")
    
    payload = {
        "entityName": name,
        "tradingAs": "" if account_type == 1 else name,
        "accountType": account_type,
        "email": f"{name.lower().replace(' ', '.')}@korenet.cloud",
        "phoneNumber": "+27 11 123 4567",
        "address": {
            "street": "123 Main Street",
            "city": region_config["city"],
            "province": "Gauteng" if region == "ZA" else "",
            "postalCode": "2000",
            "country": region_config["country"]
        },
        "kyc": {
            "registrationNumber": None if account_type == 1 else f"REG-{name.upper().replace(' ', '-')}",
            "dateOfIncorporation": None if account_type == 1 else "2024-01-01",
            "taxNumber": None if account_type == 1 else f"9000{hash(name) % 1000000:06d}",
            "beneficialOwners": [],
            "directors": [],
            "politicallyExposed": False,
            "sourceOfFunds": "Personal Income" if account_type == 1 else "Business Operations",
            "businessPurpose": "Personal Banking" if account_type == 1 else "Corporate Banking"
        },
        "limitLevel": 28,
        "creditLineAmount": 1000000000,
        "creditLineCurrency": "ZAR",
        "authorizedSigners": [name],
        "multiSigThreshold": 1,
        "supportedCurrencies": ["ZAR", "USD", "EUR", "GBP"]
    }
    
    timestamp = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    body_json = json.dumps(payload, separators=(',', ':'))
    path = "/api/investec/InvestecOnboarding/register"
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
            print(f"✓ [{name}] Registration successful!")
            print(f"  Account Number: {result.get('accountNumber', 'N/A')}")
            print(f"  KoreID: {result.get('koreId', 'N/A')}")
            print(f"  Region: {region_config['country']}")
            return {
                "entity": name,
                "type": "Personal" if account_type == 1 else "Corporate",
                "region": region,
                "success": True,
                "result": result
            }
        else:
            error_text = response.text[:500]
            print(f"✗ [{name}] Registration failed: {response.status_code}")
            print(f"  Response: {error_text}")
            return {
                "entity": name,
                "type": "Personal" if account_type == 1 else "Corporate",
                "region": region,
                "success": False,
                "error": f"HTTP {response.status_code}: {error_text}"
            }
    except Exception as e:
        print(f"✗ [{name}] Exception: {str(e)}")
        return {
            "entity": name,
            "type": "Personal" if account_type == 1 else "Corporate",
            "region": region,
            "success": False,
            "error": str(e)
        }

def main():
    """Register all accounts in parallel"""
    print("=" * 80)
    print("REGISTERING ALL NEW INVESTEC ACCOUNTS")
    print("=" * 80)
    print(f"API Endpoint: {INVESTEC_ONBOARDING_ENDPOINT}")
    print(f"Total Accounts: {len(ACCOUNTS)}")
    print(f"  - South Africa: {len([a for a in ACCOUNTS if a['region'] == 'ZA'])}")
    print(f"  - Netherlands: {len([a for a in ACCOUNTS if a['region'] == 'NL'])}")
    print(f"  - London: {len([a for a in ACCOUNTS if a['region'] == 'UK'])}")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print("=" * 80)
    
    results = []
    
    print("\nExecuting registrations in parallel...")
    with ThreadPoolExecutor(max_workers=26) as executor:
        futures = {executor.submit(register_account, account): account for account in ACCOUNTS}
        
        for future in as_completed(futures):
            account = futures[future]
            try:
                result = future.result()
                results.append(result)
            except Exception as e:
                print(f"✗ [{account['name']}] Unexpected error: {str(e)}")
                results.append({
                    "entity": account["name"],
                    "type": "Personal" if account["type"] == 1 else "Corporate",
                    "region": account["region"],
                    "success": False,
                    "error": str(e)
                })
    
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    output_file = f"/home/ubuntu/repos/KoreNet/investec_all_new_accounts_results_{timestamp}.json"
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
        for region in ["ZA", "NL", "UK"]:
            region_success = [r for r in successful if r.get("region") == region]
            if region_success:
                print(f"\n  {REGION_CONFIG[region]['country']}:")
                for r in region_success:
                    result = r.get("result", {})
                    print(f"    - {r['entity']}: {result.get('accountNumber', 'N/A')} ({result.get('koreId', 'N/A')})")
    
    if failed:
        print("\n✗ Failed Registrations:")
        for r in failed:
            print(f"  - {r['entity']} ({r['region']}): {r.get('error', 'Unknown error')[:100]}")
    
    print(f"\nResults saved to: {output_file}")
    print("=" * 80)
    
    return 0 if len(failed) == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
