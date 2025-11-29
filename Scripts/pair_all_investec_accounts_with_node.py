#!/usr/bin/env python3
"""
Pair All Investec Accounts with Investec Node
Pairs all 7 registered Investec accounts with their respective vaults
Uses LICK Universal Sovereign authentication for production operations
"""

import os
import sys
import json
import hmac
import hashlib
import requests
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
LICK_HMAC_KEY = "jxE9d4jkcblx1DHgQ3myWOzGSIgvikn1cB/8NpuRang="
JWT_BEARER = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3NTY5NzM5ODIsImlhdCI6MTc1NjgwMTE4Miwic3ViIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsIm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwidXNlcm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwicm9sZSI6InN1cGVyYWRtaW4iLCJyb2xlcyI6InRyYW5zZmVycy5yZWFkLHRyYW5zZmVycy53cml0ZSxrb3JldmF1bHQud3JpdGUiLCJwZXJtaXNzaW9ucyI6InZhdWx0OmNyZWF0ZSx2YXVsdDpyZWFkLHZhdWx0OnVwZGF0ZSx2YXVsdDpkZWxldGUsdHJhbnNmZXI6ZXhlY3V0ZSx0cmFuc2ZlcjpyZWFkLHRyYW5zZmVyOmFwcHJvdmUsYmxvY2tjaGFpbjphY2Nlc3MsYmxvY2tjaGFpbjptYWlubmV0LGJsb2NrY2hhaW46cHJvZHVjdGlvbixhZG1pbjphY2Nlc3MsdmF1bHRfYWRtaW46YWNjZXNzIiwidmF1bHRfYWNjZXNzIjpbIioiXSwiYmxvY2tjaGFpbl9tb2RlIjoiUFJPRFVDVElPTiJ9.-uEyEFkh8GBBYFmGP_Tbst-oPUP2o63n6aZR4tnlT0Y"

def generate_lick_signature(method, path, body_json, timestamp):
    """Generate LICK HMAC-SHA256 signature"""
    message = f"{method}|{path}|{body_json}|{timestamp}"
    key_bytes = hashlib.sha256(LICK_HMAC_KEY.encode()).digest()
    signature = hmac.new(key_bytes, message.encode(), hashlib.sha256).hexdigest()
    return signature

def create_vault_for_account(account_data):
    """Create institutional vault for an Investec account"""
    entity_name = account_data["entity"]
    account_number = account_data["accountNumber"]
    kore_id = account_data["koreId"]
    account_id = account_data["accountId"]
    
    print(f"\n[{entity_name}] Creating vault...")
    
    vault_data = {
        "ownerId": kore_id,
        "initialBalance": 0.0,
        "vaultType": "INSTITUTIONAL",
        "jurisdiction": "SARB",
        "currency": "ZAR",
        "multiSigThreshold": 1,
        "authorizedSigners": [entity_name],
        "weeklyLimit": 500000000000.0,
        "regulatoryComplianceLevel": "TIER_1_INSTITUTIONAL",
        "metadata": {
            "accountNumber": account_number,
            "accountId": account_id,
            "koreId": kore_id,
            "bankName": "Investec Bank Limited",
            "swiftCode": "IVESZAJJ"
        }
    }
    
    timestamp = datetime.utcnow().isoformat() + "Z"
    path = "/api/vault/create"
    body_json = json.dumps(vault_data, separators=(',', ':'))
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
            f"{API_BASE_URL}{path}",
            json=vault_data,
            headers=headers,
            timeout=60
        )
        
        if response.status_code in [200, 201, 202]:
            result = response.json()
            vault_id = result.get("vaultId") or result.get("data", {}).get("vaultId")
            print(f"  ✓ Vault created: {vault_id}")
            return vault_id
        else:
            print(f"  ✗ Vault creation failed: {response.status_code}")
            print(f"    Response: {response.text[:200]}")
            return None
    except Exception as e:
        print(f"  ✗ Error creating vault: {e}")
        return None

def pair_account_with_vault(account_data, vault_id):
    """Pair Investec account with vault"""
    entity_name = account_data["entity"]
    account_number = account_data["accountNumber"]
    kore_id = account_data["koreId"]
    
    print(f"[{entity_name}] Pairing account {account_number} with vault {vault_id}...")
    
    pairing_data = {
        "vaultId": vault_id,
        "bankName": "Investec Bank Limited",
        "swiftCode": "IVESZAJJ",
        "accountNumber": account_number,
        "branchCode": "580105",
        "accountType": "BUSINESS",
        "pairingMode": "BIDIRECTIONAL",
        "koreId": kore_id,
        "isInfinityAccount": entity_name == "Kore Collective Pty Ltd",
        "escrowEnabled": True,
        "ledgerSyncEnabled": True,
        "stpEnabled": True,
        "moneyCreationEnabled": True,
        "goldCertificatesEnabled": True
    }
    
    timestamp = datetime.utcnow().isoformat() + "Z"
    path = f"/api/vault/{vault_id}/pair-bank-account"
    body_json = json.dumps(pairing_data, separators=(',', ':'))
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
            f"{API_BASE_URL}{path}",
            json=pairing_data,
            headers=headers,
            timeout=60
        )
        
        if response.status_code in [200, 201, 202]:
            result = response.json()
            pairing_id = result.get("pairingId") or result.get("id")
            print(f"  ✓ Account paired successfully: {pairing_id}")
            return {
                "success": True,
                "entity": entity_name,
                "accountNumber": account_number,
                "koreId": kore_id,
                "vaultId": vault_id,
                "pairingId": pairing_id
            }
        else:
            print(f"  ✗ Pairing failed: {response.status_code}")
            print(f"    Response: {response.text[:200]}")
            return {
                "success": False,
                "entity": entity_name,
                "accountNumber": account_number,
                "error": f"HTTP {response.status_code}: {response.text[:200]}"
            }
    except Exception as e:
        print(f"  ✗ Error pairing account: {e}")
        return {
            "success": False,
            "entity": entity_name,
            "accountNumber": account_number,
            "error": str(e)
        }

def process_account(account_data):
    """Process single account: create vault and pair"""
    entity_name = account_data["entity"]
    
    print(f"\n{'='*80}")
    print(f"Processing: {entity_name}")
    print(f"{'='*80}")
    
    vault_id = create_vault_for_account(account_data)
    
    if not vault_id:
        return {
            "success": False,
            "entity": entity_name,
            "error": "Vault creation failed"
        }
    
    return pair_account_with_vault(account_data, vault_id)

def main():
    """Main function to pair all accounts in parallel"""
    
    results_file = "investec_registration_results_20251117_085331.json"
    
    if not os.path.exists(results_file):
        print(f"ERROR: Registration results file not found: {results_file}")
        return 1
    
    with open(results_file, 'r') as f:
        registration_results = json.load(f)
    
    accounts = []
    for reg_data in registration_results:
        if reg_data["result"]["success"]:
            accounts.append({
                "entity": reg_data["entity"],
                "accountNumber": reg_data["result"]["accountNumber"],
                "koreId": reg_data["result"]["koreId"],
                "accountId": reg_data["result"]["accountId"]
            })
    
    print("\n" + "="*80)
    print("INVESTEC ACCOUNT PAIRING WITH NODE")
    print("="*80)
    print(f"API Endpoint: {API_BASE_URL}")
    print(f"Total Accounts: {len(accounts)}")
    print(f"Timestamp: {datetime.utcnow().isoformat()}Z")
    print("="*80)
    
    pairing_results = []
    
    print("\nExecuting pairing operations in parallel...")
    with ThreadPoolExecutor(max_workers=7) as executor:
        futures = {executor.submit(process_account, account): account for account in accounts}
        
        for future in as_completed(futures):
            account = futures[future]
            try:
                result = future.result()
                pairing_results.append(result)
            except Exception as e:
                print(f"\n✗ Exception processing {account['entity']}: {e}")
                pairing_results.append({
                    "success": False,
                    "entity": account["entity"],
                    "error": str(e)
                })
    
    print("\n" + "="*80)
    print("PAIRING SUMMARY")
    print("="*80)
    
    successful = [r for r in pairing_results if r.get("success")]
    failed = [r for r in pairing_results if not r.get("success")]
    
    print(f"\nTotal Accounts: {len(pairing_results)}")
    print(f"Successful: {len(successful)}")
    print(f"Failed: {len(failed)}")
    
    if successful:
        print("\n✓ SUCCESSFUL PAIRINGS:")
        for result in successful:
            print(f"  • {result['entity']}")
            print(f"    Account: {result['accountNumber']}")
            print(f"    KoreID: {result['koreId']}")
            print(f"    VaultID: {result['vaultId']}")
            print(f"    PairingID: {result.get('pairingId', 'N/A')}")
    
    if failed:
        print("\n✗ FAILED PAIRINGS:")
        for result in failed:
            print(f"  • {result['entity']}")
            print(f"    Error: {result.get('error', 'Unknown error')}")
    
    output_file = f"investec_pairing_results_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, 'w') as f:
        json.dump(pairing_results, f, indent=2)
    
    print(f"\nResults saved to: {output_file}")
    print("="*80 + "\n")
    
    return 0 if len(failed) == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
