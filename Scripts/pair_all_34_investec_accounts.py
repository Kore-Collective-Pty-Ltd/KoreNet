#!/usr/bin/env python3
"""
Pair ALL 34 Investec Accounts with Investec Node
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
VAULT_CREATE_ENDPOINT = f"{KORENET_API_URL}/api/vault/create"
VAULT_PAIR_ENDPOINT = f"{KORENET_API_URL}/api/vault/{{vault_id}}/pair-bank-account"
JWT_BEARER = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3NTY5NzM5ODIsImlhdCI6MTc1NjgwMTE4Miwic3ViIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsIm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwidXNlcm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwicm9sZSI6InN1cGVyYWRtaW4iLCJyb2xlcyI6InRyYW5zZmVycy5yZWFkLHRyYW5zZmVycy53cml0ZSxrb3JldmF1bHQud3JpdGUiLCJwZXJtaXNzaW9ucyI6InZhdWx0OmNyZWF0ZSx2YXVsdDpyZWFkLHZhdWx0OnVwZGF0ZSx2YXVsdDpkZWxldGUsdHJhbnNmZXI6ZXhlY3V0ZSx0cmFuc2ZlcjpyZWFkLHRyYW5zZmVyOmFwcHJvdmUsYmxvY2tjaGFpbjphY2Nlc3MsYmxvY2tjaGFpbjptYWlubmV0LGJsb2NrY2hhaW46cHJvZHVjdGlvbixhZG1pbjphY2Nlc3MsdmF1bHRfYWRtaW46YWNjZXNzIiwidmF1bHRfYWNjZXNzIjpbIioiXSwiYmxvY2tjaGFpbl9tb2RlIjoiUFJPRFVDVElPTiJ9.-uEyEFkh8GBBYFmGP_Tbst-oPUP2o63n6aZR4tnlT0Y"
LICK_HMAC_KEY = "jxE9d4jkcblx1DHgQ3myWOzGSIgvikn1cB/8NpuRang="

def generate_lick_signature(method, path, body_json, timestamp):
    """Generate LICK HMAC-SHA256 signature"""
    message = f"{method}|{path}|{body_json}|{timestamp}"
    key_bytes = hashlib.sha256(LICK_HMAC_KEY.encode()).digest()
    signature = hmac.new(key_bytes, message.encode(), hashlib.sha256).hexdigest()
    return signature

def create_vault(account_data):
    """Create institutional vault for an account"""
    entity_name = account_data.get("entity") or account_data.get("result", {}).get("entityName", "Unknown")
    result = account_data.get("result", {})
    kore_id = result.get("koreId", "")
    account_number = result.get("accountNumber", "")
    account_id = result.get("accountId", "")
    
    print(f"\n[{entity_name}] Creating institutional vault...")
    
    is_infinity = entity_name == "Kore Collective Pty Ltd"
    
    payload = {
        "ownerId": kore_id,
        "initialBalance": 0.0,
        "vaultType": "INSTITUTIONAL",
        "jurisdiction": "SARB",
        "currency": "ZAR",
        "multiSigThreshold": 1,
        "weeklyLimit": 500000000000.0,
        "regulatoryComplianceLevel": "TIER_1_INSTITUTIONAL",
        "metadata": {
            "accountNumber": account_number,
            "accountId": account_id,
            "koreId": kore_id,
            "entityName": entity_name,
            "bankName": result.get("bankName", "Investec Bank Limited"),
            "swiftCode": result.get("swiftCode", "IVESZAJJ"),
            "isInfinityAccount": is_infinity
        }
    }
    
    timestamp = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    body_json = json.dumps(payload, separators=(',', ':'))
    path = "/api/vault/create"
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
            return {"success": True, "vaultId": vault_id, "result": vault_result}
        else:
            print(f"✗ [{entity_name}] Vault creation failed: {response.status_code}")
            print(f"  Response: {response.text[:200]}")
            return {"success": False, "error": f"HTTP {response.status_code}: {response.text[:200]}"}
    except Exception as e:
        print(f"✗ [{entity_name}] Exception during vault creation: {str(e)}")
        return {"success": False, "error": str(e)}

def pair_account_with_vault(account_data, vault_id):
    """Pair bank account with vault"""
    entity_name = account_data.get("entity") or account_data.get("result", {}).get("entityName", "Unknown")
    result = account_data.get("result", {})
    account_number = result.get("accountNumber", "")
    swift_code = result.get("swiftCode", "IVESZAJJ")
    bank_name = result.get("bankName", "Investec Bank Limited")
    
    print(f"\n[{entity_name}] Pairing account with vault {vault_id}...")
    
    is_infinity = entity_name == "Kore Collective Pty Ltd"
    
    payload = {
        "vaultId": vault_id,
        "bankName": bank_name,
        "swiftCode": swift_code,
        "accountNumber": account_number,
        "branchCode": "580105",
        "accountType": "BUSINESS",
        "pairingMode": "BIDIRECTIONAL",
        "enableEscrow": True,
        "enableLedgerSync": True,
        "enableSTP": True,
        "enableMoneyCreation": True,
        "enableGoldCertificates": True,
        "isInfinityAccount": is_infinity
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
    
    pairing_result = pair_account_with_vault(account_data, vault_id)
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
        "koreId": account_data.get("result", {}).get("koreId")
    }

def main():
    """Pair all 34 accounts with Investec node"""
    print("=" * 80)
    print("PAIRING ALL 34 INVESTEC ACCOUNTS WITH INVESTEC NODE")
    print("=" * 80)
    
    accounts_file = "/home/ubuntu/repos/KoreNet/all_34_investec_accounts.json"
    with open(accounts_file, 'r') as f:
        accounts = json.load(f)
    
    print(f"Total Accounts: {len(accounts)}")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print("=" * 80)
    
    results = []
    
    print("\nProcessing accounts in parallel...")
    with ThreadPoolExecutor(max_workers=34) as executor:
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
            print(f"  - {r['entity']}: Vault {r.get('vaultId', 'N/A')}, Pairing {r.get('pairingId', 'N/A')}")
    
    if failed:
        print("\n✗ Failed Pairings:")
        for r in failed:
            print(f"  - {r['entity']}: {r.get('error', 'Unknown error')[:100]}")
    
    print(f"\nResults saved to: {output_file}")
    print("=" * 80)
    
    return 0 if len(failed) == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
