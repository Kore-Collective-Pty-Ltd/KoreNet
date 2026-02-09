#!/usr/bin/env python3
"""
Register ALL NEW Investec Accounts Across Multiple Regions
Registers 28 new accounts at Investec with LICK authentication:
- 21 personal accounts at Investec South Africa
- 3 personal accounts at Investec Netherlands (Luke Maiden, Kate Maiden, Erica Swart)
- 1 personal account at Investec London (Zaheer Sheikh)
- 3 company accounts at Investec South Africa (Ambient, Morrison Connect, Strategic Five)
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
    {"name": "Elise Tshilumba", "type": "PERSONAL", "region": "ZA"},
    {"name": "Philip Sklar Jr", "type": "PERSONAL", "region": "ZA"},
    {"name": "Christiaan Sklar", "type": "PERSONAL", "region": "ZA"},
    {"name": "Alexander Sklar", "type": "PERSONAL", "region": "ZA"},
    {"name": "Philip Sklar Snr", "type": "PERSONAL", "region": "ZA"},
    {"name": "Philip Smith", "type": "PERSONAL", "region": "ZA"},
    {"name": "Wyatt Milton", "type": "PERSONAL", "region": "ZA"},
    {"name": "Eugene Joubert", "type": "PERSONAL", "region": "ZA"},
    {"name": "Zelmarie Botha", "type": "PERSONAL", "region": "ZA"},
    {"name": "Corne Kotze", "type": "PERSONAL", "region": "ZA"},
    {"name": "Corne van Tonder", "type": "PERSONAL", "region": "ZA"},
    {"name": "Dr Neo Coangae", "type": "PERSONAL", "region": "ZA"},
    {"name": "Stephen Senkubuge", "type": "PERSONAL", "region": "ZA"},
    {"name": "Cornelius Hlatswayo", "type": "PERSONAL", "region": "ZA"},
    {"name": "Promise Ncube", "type": "PERSONAL", "region": "ZA"},
    {"name": "Jonathan Gumbi", "type": "PERSONAL", "region": "ZA"},
    {"name": "Jethro Rombwa", "type": "PERSONAL", "region": "ZA"},
    {"name": "Thabiso Mokoena", "type": "PERSONAL", "region": "ZA"},
    {"name": "Lwandisa Princess Majali", "type": "PERSONAL", "region": "ZA"},
    
    {"name": "Luke Anthony Maiden", "type": "PERSONAL", "region": "NL"},
    {"name": "Kate Lily Maiden", "type": "PERSONAL", "region": "NL"},
    {"name": "Erica Swart", "type": "PERSONAL", "region": "NL"},
    
    {"name": "Zaheer Sheikh", "type": "PERSONAL", "region": "UK"},
    
    {"name": "Ambient", "type": "CORPORATE", "region": "ZA"},
    {"name": "Morrison Connect", "type": "CORPORATE", "region": "ZA"},
    {"name": "Strategic Five", "type": "CORPORATE", "region": "ZA"},
]

REGION_CONFIG = {
    "ZA": {
        "bankName": "Investec Bank Limited",
        "swiftCode": "IVESZAJJ",
        "branchCode": "580105",
        "country": "South Africa"
    },
    "NL": {
        "bankName": "Investec Bank N.V.",
        "swiftCode": "INSTNL2A",
        "branchCode": "000000",
        "country": "Netherlands"
    },
    "UK": {
        "bankName": "Investec Bank plc",
        "swiftCode": "INVSGB2L",
        "branchCode": "000000",
        "country": "United Kingdom"
    }
}

def generate_lick_signature(method, path, body_json, timestamp):
    """Generate LICK HMAC-SHA256 signature"""
    message = f"{method}|{path}|{body_json}|{timestamp}"
    key_bytes = hashlib.sha256(LICK_HMAC_KEY.encode()).digest()
    signature = hmac.new(key_bytes, message.encode(), hashlib.sha256).hexdigest()
    return signature

def register_account(account):
    """Register a single account"""
    name = account["name"]
    account_type = account["type"]
    region = account["region"]
    region_config = REGION_CONFIG[region]
    
    print(f"\n[{name}] Starting registration at {region_config['bankName']}...")
    
    payload = {
        "accountType": account_type,
        "entityName": name,
        "registrationNumber": None if account_type == "PERSONAL" else f"REG-{name.upper().replace(' ', '-')}",
        "taxId": None,
        "contactEmail": f"{name.lower().replace(' ', '.')}@korenet.cloud",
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
        "relationshipManagerTitle": "Senior Relationship Manager",
        "bankName": region_config["bankName"],
        "swiftCode": region_config["swiftCode"],
        "branchCode": region_config["branchCode"],
        "country": region_config["country"]
    }
    
    timestamp = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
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
            print(f"✓ [{name}] Registration successful!")
            print(f"  Account Number: {result.get('accountNumber', 'N/A')}")
            print(f"  KoreID: {result.get('koreId', 'N/A')}")
            print(f"  Bank: {region_config['bankName']}")
            return {
                "entity": name,
                "type": account_type,
                "region": region,
                "success": True,
                "result": result
            }
        else:
            print(f"✗ [{name}] Registration failed: {response.status_code}")
            print(f"  Response: {response.text[:200]}")
            return {
                "entity": name,
                "type": account_type,
                "region": region,
                "success": False,
                "error": f"HTTP {response.status_code}: {response.text[:200]}"
            }
    except Exception as e:
        print(f"✗ [{name}] Exception: {str(e)}")
        return {
            "entity": name,
            "type": account_type,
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
    with ThreadPoolExecutor(max_workers=28) as executor:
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
                    "type": account["type"],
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
                print(f"\n  {REGION_CONFIG[region]['bankName']}:")
                for r in region_success:
                    result = r.get("result", {})
                    print(f"    - {r['entity']}: {result.get('accountNumber', 'N/A')} ({result.get('koreId', 'N/A')})")
    
    if failed:
        print("\n✗ Failed Registrations:")
        for r in failed:
            print(f"  - {r['entity']} ({r['region']}): {r.get('error', 'Unknown error')}")
    
    print(f"\nResults saved to: {output_file}")
    print("=" * 80)
    
    return 0 if len(failed) == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
