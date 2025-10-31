#!/usr/bin/env python3
"""
KoreNet API Authentication Fix - Full Layer Implementation
This script implements the complete authentication fix for KoreNet vault operations:
1. JWT Authentication using server-signed token from Kubernetes secrets
2. LICK HMAC-SHA256 signature authentication
3. Vault creation before pair-wallet operation (fixes 404 errors)
4. Wallet pairing with proper authentication
5. Sync operation with master vault

Operator: bryan@korechain.cloud
Vault: INFINITY_MASTER_VAULT
Wallet: 0x8Eaf5842DbaC9B4a01D2303BbFd1bC291Ee2d443
"""

import os
import sys
import json
import requests
import hmac
import hashlib
import time
import warnings
from datetime import datetime

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
VAULT_ID = "INFINITY_MASTER_VAULT"
WALLET_ADDRESS = os.getenv("WALLET_ADDRESS", "0x8Eaf5842DbaC9B4a01D2303BbFd1bC291Ee2d443")  # Set via environment variable
SIGNER_ID = "bryan-maiden"

VERIFY_TLS = True
ca_bundle = os.getenv("REQUESTS_CA_BUNDLE") or os.getenv("KORENET_CA_BUNDLE")
if ca_bundle and os.path.exists(ca_bundle):
    VERIFY_TLS = ca_bundle
    print(f"ℹ️  Using custom CA bundle: {ca_bundle}")
elif os.getenv("KORENET_TLS_INSECURE") == "1":
    VERIFY_TLS = False
    warnings.warn(
        "⚠️  TLS verification disabled by KORENET_TLS_INSECURE=1. NOT FOR PRODUCTION USE!",
        RuntimeWarning,
        stacklevel=2
    )

LICK_KEY = os.getenv("LICK_HMAC_SECRET")
JWT_TOKEN = os.getenv("JWT_BEARER")

session = requests.Session()

if not JWT_TOKEN:
    print("❌ ERROR: JWT_BEARER environment variable not set")
    print("Please run the PowerShell script to set the JWT token first")
    sys.exit(1)

if not LICK_KEY:
    print("❌ ERROR: LICK_HMAC_SECRET environment variable not set")
    print("Please set the LICK HMAC secret:")
    print("export LICK_HMAC_SECRET='your-lick-key-here'")
    sys.exit(1)

def generate_lick_signature(payload, timestamp):
    """
    Generate LICK HMAC-SHA256 signature
    Message format: canonical_json\ntimestamp (with actual newline character)
    """
    canonical_json = json.dumps(payload, separators=(',', ':'))
    message = f"{canonical_json}\n{timestamp}"
    
    signature = hmac.new(
        LICK_KEY.encode('utf-8'),
        message.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()
    
    return signature

def make_authenticated_request(method, endpoint, payload=None, description="API request"):
    """
    Make authenticated API request with both JWT and LICK authentication
    """
    timestamp = int(time.time())
    
    headers = {
        'Authorization': f'Bearer {JWT_TOKEN}',
        'Content-Type': 'application/json',
        'x-lick-ts': str(timestamp),
        'x-lick-signer': SIGNER_ID,
        'X-KoreNet-Client': 'vault-operations/v1.0'
    }
    
    if payload:
        signature = generate_lick_signature(payload, timestamp)
        headers['x-lick-sig'] = signature
    
    url = f"{API_BASE_URL}{endpoint}"
    
    print(f"\n{'='*80}")
    print(f"📡 {description}")
    print(f"{'='*80}")
    print(f"Method: {method}")
    print(f"URL: {url}")
    print(f"Timestamp: {timestamp}")
    if payload:
        print(f"Payload: {json.dumps(payload, indent=2)}")
    print(f"{'='*80}\n")
    
    try:
        if method == "GET":
            response = session.get(url, headers=headers, verify=VERIFY_TLS, timeout=30)
        elif method == "POST":
            response = session.post(url, headers=headers, json=payload, verify=VERIFY_TLS, timeout=30)
        else:
            raise ValueError(f"Unsupported method: {method}")
        
        print(f"Response Status: {response.status_code}")
        
        try:
            response_data = response.json()
            print(f"Response: {json.dumps(response_data, indent=2)}")
        except:
            print(f"Response Text: {response.text}")
            response_data = {"raw_response": response.text}
        
        return {
            "status_code": response.status_code,
            "success": response.status_code in [200, 201, 409],
            "data": response_data
        }
        
    except requests.exceptions.RequestException as e:
        print(f"❌ ERROR: Request failed - {str(e)}")
        return {
            "status_code": 0,
            "success": False,
            "error": str(e)
        }

def create_vault():
    """
    Step 1: Create the vault (fixes 404 Not Found errors)
    """
    print("\n" + "="*80)
    print("STEP 1: Creating Vault")
    print("="*80)
    
    payload = {
        "vaultId": VAULT_ID,
        "initialConfiguration": {
            "lockMechanism": "Standard",
            "accessTier": "MASTER"
        },
        "owner": SIGNER_ID
    }
    
    result = make_authenticated_request(
        "POST",
        "/api/vault/create",
        payload,
        "Create Vault"
    )
    
    if result["success"]:
        if result["status_code"] == 409:
            print(f"\nℹ️  Vault already exists (Conflict 409). Proceeding to next step.")
        else:
            print(f"\n✅ SUCCESS: Vault created successfully!")
        return True
    else:
        print(f"\n❌ ERROR: Vault creation failed with status {result['status_code']}")
        print("This may prevent subsequent operations from succeeding.")
        return False

def pair_wallet():
    """
    Step 2: Pair wallet with vault
    """
    print("\n" + "="*80)
    print("STEP 2: Pairing Wallet with Vault")
    print("="*80)
    
    payload = {
        "vaultId": VAULT_ID,
        "walletAddress": WALLET_ADDRESS,
        "walletType": "ethereum",
        "signer": SIGNER_ID
    }
    
    result = make_authenticated_request(
        "POST",
        "/api/vault/pair-wallet",
        payload,
        "Pair Wallet"
    )
    
    if result["success"]:
        print(f"\n✅ SUCCESS: Wallet paired successfully!")
        return True
    else:
        print(f"\n❌ ERROR: Wallet pairing failed with status {result['status_code']}")
        return False

def sync_vault():
    """
    Step 3: Sync vault with master vault
    """
    print("\n" + "="*80)
    print("STEP 3: Syncing Vault")
    print("="*80)
    
    result = make_authenticated_request(
        "GET",
        f"/api/vault/{VAULT_ID}/sync",
        None,
        "Sync Vault"
    )
    
    if result["success"]:
        print(f"\n✅ SUCCESS: Vault synced successfully!")
        return True
    else:
        print(f"\n❌ ERROR: Vault sync failed with status {result['status_code']}")
        return False

def save_results(results):
    """
    Save execution results to JSON file
    """
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"vault_operations_{VAULT_ID}_{timestamp}.json"
    
    output = {
        "execution_timestamp": datetime.utcnow().isoformat() + "Z",
        "vault_id": VAULT_ID,
        "wallet_address": WALLET_ADDRESS,
        "signer": SIGNER_ID,
        "results": results
    }
    
    with open(filename, 'w') as f:
        json.dump(output, f, indent=2)
    
    print(f"\n{'='*80}")
    print(f"Results saved to: {filename}")
    print(f"{'='*80}\n")
    
    return filename

def main():
    """
    Main execution flow
    """
    print("\n" + "="*80)
    print("KoreNet API Authentication Fix - Full Layer Implementation")
    print("="*80)
    print(f"Vault ID: {VAULT_ID}")
    print(f"Wallet Address: {WALLET_ADDRESS}")
    print(f"Signer: {SIGNER_ID}")
    print(f"API Base URL: {API_BASE_URL}")
    print(f"Timestamp: {datetime.utcnow().isoformat()}Z")
    print("="*80)
    
    results = {}
    
    vault_created = create_vault()
    results["vault_creation"] = {
        "success": vault_created,
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }
    
    if not vault_created:
        print("\n⚠️  WARNING: Vault creation failed, but continuing with remaining steps...")
    
    time.sleep(2)
    
    wallet_paired = pair_wallet()
    results["wallet_pairing"] = {
        "success": wallet_paired,
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }
    
    if not wallet_paired:
        print("\n❌ ERROR: Wallet pairing failed. Cannot proceed to sync.")
        save_results(results)
        return results
    
    time.sleep(2)
    
    vault_synced = sync_vault()
    results["vault_sync"] = {
        "success": vault_synced,
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }
    
    output_file = save_results(results)
    
    print("\n" + "="*80)
    print("EXECUTION SUMMARY")
    print("="*80)
    print(f"Vault ID: {VAULT_ID}")
    print(f"Wallet Address: {WALLET_ADDRESS}")
    print(f"Vault Creation: {'✅ Success' if vault_created else '❌ Failed'}")
    print(f"Wallet Pairing: {'✅ Success' if wallet_paired else '❌ Failed'}")
    print(f"Vault Sync: {'✅ Success' if vault_synced else '❌ Failed'}")
    print(f"Results File: {output_file}")
    print("="*80 + "\n")
    
    if vault_created and wallet_paired and vault_synced:
        print("✅ All operations completed successfully!")
    else:
        print("⚠️  Some operations failed. Check the results file for details.")
    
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
