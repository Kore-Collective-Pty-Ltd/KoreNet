#!/usr/bin/env python3
"""
Pair ALL 35 Investec Accounts with Investec Node
Creates institutional vaults and pairs each account with its vault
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
VAULT_CREATE_ENDPOINT = f"{KORENET_API_URL}/api/vault/create-institutional"
VAULT_PAIR_ENDPOINT = f"{KORENET_API_URL}/api/vault/{{vault_id}}/pair-bank-account"
JWT_BEARER = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3NTY5NzM5ODIsImlhdCI6MTc1NjgwMTE4Miwic3ViIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsIm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwidXNlcm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwicm9sZSI6InN1cGVyYWRtaW4iLCJyb2xlcyI6InRyYW5zZmVycy5yZWFkLHRyYW5zZmVycy53cml0ZSxrb3JldmF1bHQud3JpdGUiLCJwZXJtaXNzaW9ucyI6InZhdWx0OmNyZWF0ZSx2YXVsdDpyZWFkLHZhdWx0OnVwZGF0ZSx2YXVsdDpkZWxldGUsdHJhbnNmZXI6ZXhlY3V0ZSx0cmFuc2ZlcjpyZWFkLHRyYW5zZmVyOmFwcHJvdmUsYmxvY2tjaGFpbjphY2Nlc3MsYmxvY2tjaGFpbjptYWlubmV0LGJsb2NrY2hhaW46cHJvZHVjdGlvbixhZG1pbjphY2Nlc3MsdmF1bHRfYWRtaW46YWNjZXNzIiwidmF1bHRfYWNjZXNzIjpbIioiXSwiYmxvY2tjaGFpbl9tb2RlIjoiUFJPRFVDVElPTiJ9.-uEyEFkh8GBBYFmGP_Tbst-oPUP2o63n6aZR4tnlT0Y"
LICK_HMAC_KEY = "jxE9d4jkcblx1DHgQ3myWOzGSIgvikn1cB/8NpuRang="

REGION_CONFIG = {
    "ZA": {"swift": "IVESZAJJ", "branch": "580105", "currency": "ZAR", "jurisdiction": "SOUTH_AFRICA"},
    "NL": {"swift": "INSTNL2A", "branch": "000000", "currency": "EUR", "jurisdiction": "NETHERLANDS"},
    "UK": {"swift": "INVSGB2L", "branch": "000000", "currency": "GBP", "jurisdiction": "UNITED_KINGDOM"}
}

def generate_lick_signature(method, path, body_json, timestamp):
    """Generate LICK HMAC-SHA256 signature"""
    message = f"{method}|{path}|{body_json}|{timestamp}"
    key_bytes = hashlib.sha256(LICK_HMAC_KEY.encode()).digest()
    signature = hmac.new(key_bytes, message.encode(), hashlib.sha256).hexdigest()
    return signature

def determine_region(account_data):
    """Determine region from account data"""
    entity_name = account_data.get("entity") or account_data.get("result", {}).get("entityName", "Unknown")
    
    if entity_name in ["Luke Anthony Maiden", "Kate Lily Maiden", "Erica Swart"]:
        return "NL"
    elif entity_name == "Zaheer Sheikh":
        return "UK"
    else:
        return "ZA"

def create_vault(account_data):
    """Create institutional vault for an account"""
    entity_name = account_data.get("entity") or account_data.get("result", {}).get("entityName", "Unknown")
    result = account_data.get("result", {})
    kore_id = result.get("koreId", "")
    account_number = result.get("accountNumber", "")
    account_id = result.get("accountId", "")
    
    region = determine_region(account_data)
    region_config = REGION_CONFIG[region]
    
    print(f"\n[{entity_name}] Creating institutional vault (Region: {region})...")
    
    is_infinity = entity_name == "Kore Collective Pty Ltd"
    
    payload = {
        "ownerId": kore_id,
        "initialBalance": 0.0,
        "currency": region_config["currency"],
        "vaultName": f"{entity_name} Investec Vault",
        "multiSigThreshold": 1,
        "authorizedSigners": [entity_name],
        "vaultType": "institutional",
        "jurisdiction": region_config["jurisdiction"],
        "weeklyLimit": 500000000000.0 if is_infinity else 10000000000.0,
        "regulatoryComplianceLevel": "INSTITUTIONAL_GRADE"
    }
    
    timestamp = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    body_json = json.dumps(payload, separators=(',', ':'))
    path = "/api/vault/create-institutional"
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
            VAULT_CREATE_ENDPOINT,
            json=payload,
            headers=headers,
            timeout=30
        )
        
        if response.status_code in [200, 201, 202]:
            vault_result = response.json()
            vault_id = vault_result.get("vaultId") or vault_result.get("id")
            print(f"✓ [{entity_name}] Vault created: {vault_id}")
            return {"success": True, "vaultId": vault_id, "result": vault_result, "region": region}
        else:
            print(f"✗ [{entity_name}] Vault creation failed: {response.status_code}")
            print(f"  Response: {response.text[:200]}")
            return {"success": False, "error": f"HTTP {response.status_code}: {response.text[:200]}", "region": region}
    except Exception as e:
        print(f"✗ [{entity_name}] Exception during vault creation: {str(e)}")
        return {"success": False, "error": str(e), "region": region}

def pair_account_with_vault(account_data, vault_id, region):
    """Pair bank account with vault"""
    entity_name = account_data.get("entity") or account_data.get("result", {}).get("entityName", "Unknown")
    result = account_data.get("result", {})
    account_number = result.get("accountNumber", "")
    
    region_config = REGION_CONFIG[region]
    swift_code = region_config["swift"]
    branch_code = region_config["branch"]
    
    print(f"\n[{entity_name}] Pairing account with vault {vault_id}...")
    
    payload = {
        "vaultId": vault_id,
        "bankAccountId": result.get("accountId", ""),
        "bankName": result.get("bankName", "Investec Bank Limited"),
        "swiftCode": swift_code,
        "accountNumber": account_number,
        "branchCode": branch_code,
        "accountHolder": entity_name,
        "accountType": "business"
    }
    
    timestamp = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    body_json = json.dumps(payload, separators=(',', ':'))
    path = f"/api/vault/{vault_id}/pair-bank-account"
    signature = generate_lick_signature("POST", path, body_json, timestamp)
    
    headers = {
        "Authorization": f"Bearer {JWT_BEARER}",
        "Content-Type": "application/json",
        "X-LICK-Timestamp": timestamp,
        "X-LICK-Signature": signature,
        "X-LICK-Universal": "true",
        "X-LICK-Sovereign": "true"
    }
    
    endpoint = VAULT_PAIR_ENDPOINT.replace("{vault_id}", vault_id)
    
    try:
        response = requests.post(
            endpoint,
            json=payload,
            headers=headers,
            timeout=30
        )
        
        if response.status_code in [200, 201, 202]:
            pairing_result = response.json()
            pairing_id = pairing_result.get("pairingId") or pairing_result.get("id")
            print(f"✓ [{entity_name}] Account paired: {pairing_id}")
            return {"success": True, "pairingId": pairing_id, "result": pairing_result}
        else:
            print(f"✗ [{entity_name}] Pairing failed: {response.status_code}")
            print(f"  Response: {response.text[:200]}")
            return {"success": False, "error": f"HTTP {response.status_code}: {response.text[:200]}"}
    except Exception as e:
        print(f"✗ [{entity_name}] Exception during pairing: {str(e)}")
        return {"success": False, "error": str(e)}

def process_account(account_data):
    """Create vault and pair account"""
    entity_name = account_data.get("entity") or account_data.get("result", {}).get("entityName", "Unknown")
    
    vault_result = create_vault(account_data)
    if not vault_result.get("success"):
        return {
            "entity": entity_name,
            "success": False,
            "error": f"Vault creation failed: {vault_result.get('error')}"
        }
    
    vault_id = vault_result.get("vaultId")
    region = vault_result.get("region")
    
    pairing_result = pair_account_with_vault(account_data, vault_id, region)
    if not pairing_result.get("success"):
        return {
            "entity": entity_name,
            "success": False,
            "vaultId": vault_id,
            "error": f"Pairing failed: {pairing_result.get('error')}"
        }
    
    return {
        "entity": entity_name,
        "success": True,
        "vaultId": vault_id,
        "pairingId": pairing_result.get("pairingId"),
        "accountNumber": account_data.get("result", {}).get("accountNumber"),
        "koreId": account_data.get("result", {}).get("koreId"),
        "region": region
    }

def main():
    """Pair all 35 accounts with Investec node"""
    print("=" * 80)
    print("PAIRING ALL 35 INVESTEC ACCOUNTS WITH INVESTEC NODE")
    print("=" * 80)
    
    accounts_file = "/home/ubuntu/repos/KoreNet/all_35_investec_accounts.json"
    with open(accounts_file, 'r') as f:
        accounts = json.load(f)
    
    print(f"Total Accounts: {len(accounts)}")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print("=" * 80)
    
    results = []
    
    print("\nProcessing accounts in parallel...")
    with ThreadPoolExecutor(max_workers=35) as executor:
        futures = {executor.submit(process_account, account): account for account in accounts}
        
        for future in as_completed(futures):
            account = futures[future]
            try:
                result = future.result()
                results.append(result)
            except Exception as e:
                entity_name = account.get("entity") or account.get("result", {}).get("entityName", "Unknown")
                print(f"✗ [{entity_name}] Unexpected error: {str(e)}")
                results.append({
                    "entity": entity_name,
                    "success": False,
                    "error": str(e)
                })
    
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    output_file = f"/home/ubuntu/repos/KoreNet/investec_pairing_results_{timestamp}.json"
    with open(output_file, 'w') as f:
        json.dump(results, f, indent=2)
    
    print("\n" + "=" * 80)
    print("PAIRING SUMMARY")
    print("=" * 80)
    successful = [r for r in results if r.get("success")]
    failed = [r for r in results if not r.get("success")]
    
    print(f"\nTotal Accounts: {len(results)}")
    print(f"Successful: {len(successful)}")
    print(f"Failed: {len(failed)}")
    
    if successful:
        print("\n✓ Successful Pairings:")
        for r in successful:
            print(f"  - {r['entity']} ({r.get('region', 'ZA')}): Vault {r.get('vaultId', 'N/A')}, Pairing {r.get('pairingId', 'N/A')}")
    
    if failed:
        print("\n✗ Failed Pairings:")
        for r in failed:
            print(f"  - {r['entity']}: {r.get('error', 'Unknown error')[:100]}")
    
    print(f"\nResults saved to: {output_file}")
    print("=" * 80)
    
    return 0 if len(failed) == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
