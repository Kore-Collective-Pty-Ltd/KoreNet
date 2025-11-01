#!/usr/bin/env python3
"""
Bitcoin Wallet Pairing with Sohar Bank Vault
Pairs bc1q6d32l7349hmznmz9kvw7nfr9js4uzwlfacpmne with Sohar Bank vault
Initializes Bitcoin crypto and Ledger Nano sync and Exodus sync
Enables continual 1 BTC balance top-up for Exodus wallet
"""

import os
import sys
import json
import requests
from datetime import datetime
import time

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
BITCOIN_ADDRESS = "bc1q6d32l7349hmznmz9kvw7nfr9js4uzwlfacpmne"
SOHAR_BANK_VAULT_ID = "oman_sohar_islamic_banking"
TARGET_BALANCE_BTC = 1.0
FUNDING_VAULT_ID = "oman_sohar_islamic_banking"

def get_bearer_token():
    """Get production bearer token from environment"""
    token = os.getenv("KORENET_PROD_TOKEN")
    if not token:
        print("ERROR: KORENET_PROD_TOKEN environment variable not set")
        print("Please set the production bearer token:")
        print("export KORENET_PROD_TOKEN='your-token-here'")
        sys.exit(1)
    return token

def make_api_request(method, endpoint, data=None, description="API request"):
    """Make authenticated API request to KoreNet"""
    token = get_bearer_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "bitcoin-wallet-pairing/v1.0"
    }
    
    url = f"{API_BASE_URL}{endpoint}"
    
    print(f"\n{'='*80}")
    print(f"Making {method} request: {description}")
    print(f"URL: {url}")
    if data:
        print(f"Payload: {json.dumps(data, indent=2)}")
    print(f"{'='*80}\n")
    
    try:
        if method == "GET":
            response = requests.get(url, headers=headers, timeout=30)
        elif method == "POST":
            response = requests.post(url, headers=headers, json=data, timeout=30)
        else:
            raise ValueError(f"Unsupported method: {method}")
        
        print(f"Response Status: {response.status_code}")
        
        try:
            response_data = response.json()
            print(f"Response: {json.dumps(response_data, indent=2)}")
        except:
            print(f"Response Text: {response.text}")
            response_data = {"raw_response": response.text}
        
        if response.status_code >= 400:
            print(f"WARNING: Request failed with status {response.status_code}")
            return {"success": False, "error": f"HTTP {response.status_code}", "details": response_data}
        
        return response_data
        
    except requests.exceptions.RequestException as e:
        print(f"ERROR: Request failed - {str(e)}")
        return {"success": False, "error": str(e)}

def pair_bitcoin_wallet():
    """Pair Bitcoin wallet with Sohar Bank vault"""
    print("\n" + "="*80)
    print("STEP 1: Pairing Bitcoin Wallet with Sohar Bank Vault")
    print("="*80)
    
    payload = {
        "VaultId": SOHAR_BANK_VAULT_ID,
        "BitcoinAddress": BITCOIN_ADDRESS,
        "SyncType": 3  # Both Ledger Nano and Exodus (1 | 2 = 3)
    }
    
    result = make_api_request(
        "POST",
        "/api/bitcoin-wallet/pair",
        payload,
        "Pair Bitcoin wallet with vault"
    )
    
    return result

def get_bitcoin_balance():
    """Get current Bitcoin wallet balance"""
    print("\n" + "="*80)
    print("STEP 2: Getting Bitcoin Wallet Balance")
    print("="*80)
    
    result = make_api_request(
        "GET",
        f"/api/bitcoin-wallet/balance/{BITCOIN_ADDRESS}",
        None,
        "Get Bitcoin wallet balance"
    )
    
    return result

def sync_with_ledger_nano():
    """Sync Bitcoin wallet with Ledger Nano"""
    print("\n" + "="*80)
    print("STEP 3: Syncing with Ledger Nano")
    print("="*80)
    
    payload = {
        "BitcoinAddress": BITCOIN_ADDRESS
    }
    
    result = make_api_request(
        "POST",
        "/api/bitcoin-wallet/sync/ledger",
        payload,
        "Sync with Ledger Nano"
    )
    
    return result

def sync_with_exodus():
    """Sync Bitcoin wallet with Exodus wallet"""
    print("\n" + "="*80)
    print("STEP 4: Syncing with Exodus Wallet")
    print("="*80)
    
    payload = {
        "BitcoinAddress": BITCOIN_ADDRESS
    }
    
    result = make_api_request(
        "POST",
        "/api/bitcoin-wallet/sync/exodus",
        payload,
        "Sync with Exodus wallet"
    )
    
    return result

def enable_continual_topup():
    """Enable continual 1 BTC balance top-up"""
    print("\n" + "="*80)
    print("STEP 5: Enabling Continual 1 BTC Top-Up")
    print("="*80)
    
    payload = {
        "BitcoinAddress": BITCOIN_ADDRESS,
        "TargetBalance": TARGET_BALANCE_BTC,
        "FundingVaultId": FUNDING_VAULT_ID
    }
    
    result = make_api_request(
        "POST",
        "/api/bitcoin-wallet/topup/enable",
        payload,
        "Enable continual top-up"
    )
    
    return result

def execute_initial_topup(current_balance):
    """Execute initial top-up if needed"""
    print("\n" + "="*80)
    print("STEP 6: Executing Initial Top-Up (if needed)")
    print("="*80)
    
    if current_balance >= TARGET_BALANCE_BTC:
        print(f"Current balance ({current_balance} BTC) already at or above target ({TARGET_BALANCE_BTC} BTC)")
        print("Skipping initial top-up")
        return {"success": True, "message": "No top-up needed"}
    
    payload = {
        "BitcoinAddress": BITCOIN_ADDRESS,
        "CurrentBalance": current_balance,
        "TargetBalance": TARGET_BALANCE_BTC,
        "FundingVaultId": FUNDING_VAULT_ID
    }
    
    result = make_api_request(
        "POST",
        "/api/bitcoin-wallet/topup/execute",
        payload,
        "Execute initial top-up"
    )
    
    return result

def save_results(results):
    """Save execution results to JSON file"""
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"bitcoin_wallet_pairing_sohar_{timestamp}.json"
    
    output = {
        "execution_timestamp": datetime.utcnow().isoformat() + "Z",
        "bitcoin_address": BITCOIN_ADDRESS,
        "sohar_bank_vault_id": SOHAR_BANK_VAULT_ID,
        "target_balance_btc": TARGET_BALANCE_BTC,
        "funding_vault_id": FUNDING_VAULT_ID,
        "results": results
    }
    
    with open(filename, 'w') as f:
        json.dump(output, f, indent=2)
    
    print(f"\n{'='*80}")
    print(f"Results saved to: {filename}")
    print(f"{'='*80}\n")
    
    return filename

def main():
    """Main execution flow"""
    print("\n" + "="*80)
    print("Bitcoin Wallet Pairing with Sohar Bank Vault")
    print("="*80)
    print(f"Bitcoin Address: {BITCOIN_ADDRESS}")
    print(f"Sohar Bank Vault ID: {SOHAR_BANK_VAULT_ID}")
    print(f"Target Balance: {TARGET_BALANCE_BTC} BTC")
    print(f"Funding Vault: {FUNDING_VAULT_ID}")
    print(f"API Base URL: {API_BASE_URL}")
    print(f"Timestamp: {datetime.utcnow().isoformat()}Z")
    print("="*80)
    
    results = {}
    
    pairing_result = pair_bitcoin_wallet()
    results["pairing"] = pairing_result
    
    if not pairing_result.get("success", False):
        print("\n❌ ERROR: Bitcoin wallet pairing failed")
        print("Continuing with remaining steps...")
    else:
        print("\n✅ SUCCESS: Bitcoin wallet paired with Sohar Bank vault")
    
    time.sleep(2)
    
    balance_result = get_bitcoin_balance()
    results["balance_check"] = balance_result
    current_balance = balance_result.get("Balance", 0.0) if balance_result.get("success", False) else 0.0
    
    if balance_result.get("success", False):
        print(f"\n✅ SUCCESS: Current balance: {current_balance} BTC")
    else:
        print("\n❌ ERROR: Failed to get Bitcoin wallet balance")
    
    time.sleep(2)
    
    ledger_result = sync_with_ledger_nano()
    results["ledger_sync"] = ledger_result
    
    if ledger_result.get("success", False):
        print("\n✅ SUCCESS: Synced with Ledger Nano")
    else:
        print("\n❌ ERROR: Ledger Nano sync failed")
    
    time.sleep(2)
    
    exodus_result = sync_with_exodus()
    results["exodus_sync"] = exodus_result
    
    if exodus_result.get("success", False):
        print("\n✅ SUCCESS: Synced with Exodus wallet")
    else:
        print("\n❌ ERROR: Exodus wallet sync failed")
    
    time.sleep(2)
    
    topup_enable_result = enable_continual_topup()
    results["topup_enabled"] = topup_enable_result
    
    if topup_enable_result.get("success", False):
        print(f"\n✅ SUCCESS: Continual {TARGET_BALANCE_BTC} BTC top-up enabled")
    else:
        print("\n❌ ERROR: Failed to enable continual top-up")
    
    time.sleep(2)
    
    topup_execute_result = execute_initial_topup(current_balance)
    results["initial_topup"] = topup_execute_result
    
    if topup_execute_result.get("success", False):
        print("\n✅ SUCCESS: Initial top-up executed")
    else:
        print("\n❌ ERROR: Initial top-up failed")
    
    output_file = save_results(results)
    
    print("\n" + "="*80)
    print("EXECUTION SUMMARY")
    print("="*80)
    print(f"Bitcoin Address: {BITCOIN_ADDRESS}")
    print(f"Sohar Bank Vault: {SOHAR_BANK_VAULT_ID}")
    print(f"Pairing Status: {'✅ Success' if pairing_result.get('success', False) else '❌ Failed'}")
    print(f"Ledger Nano Sync: {'✅ Success' if ledger_result.get('success', False) else '❌ Failed'}")
    print(f"Exodus Wallet Sync: {'✅ Success' if exodus_result.get('success', False) else '❌ Failed'}")
    print(f"Continual Top-Up: {'✅ Enabled' if topup_enable_result.get('success', False) else '❌ Failed'}")
    print(f"Current Balance: {current_balance} BTC")
    print(f"Target Balance: {TARGET_BALANCE_BTC} BTC")
    print(f"Results File: {output_file}")
    print("="*80 + "\n")
    
    return results

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nExecution interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\nFATAL ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
