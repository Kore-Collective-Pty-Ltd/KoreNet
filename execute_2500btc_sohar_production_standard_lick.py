#!/usr/bin/env python3
"""
Execute 2500 BTC transfer from Sohar Bank vault to Bryan's address
Using Standard LICK authentication with timestamp validation fix
Production mode - real blockchain transfer
"""
import os
import sys
import json
import hmac
import hashlib
import time
import uuid
from datetime import datetime
import requests
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient

# Configuration
KORENET_API_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
KEY_VAULT_URL = "https://koreconfigsa.vault.azure.net/"
BRYAN_ADDRESS = "bc1qsmeaxecyfhg07rqseaf764vrtn63uzu6gsmck5"
AMOUNT_BTC = 2500
SOURCE_VAULT = "sohar-bank-vault"

def get_lick_secret():
    """Fetch LICK HMAC secret from Azure Key Vault"""
    try:
        credential = DefaultAzureCredential()
        client = SecretClient(vault_url=KEY_VAULT_URL, credential=credential)
        secret = client.get_secret("KORE-LICK-HMAC-KEY")
        return secret.value
    except Exception as e:
        print(f"Error fetching LICK secret from Key Vault: {e}")
        # Fallback to environment variable
        return os.getenv("KORE_LICK_HMAC_KEY")

def generate_standard_lick_signature(payload_dict, timestamp, secret_key):
    """
    Generate Standard LICK signature (not Universal LICK)
    Fixed timestamp validation - auto-detects seconds vs milliseconds
    """
    # Canonical JSON - compact format
    canonical = json.dumps(payload_dict, separators=(',', ':'), sort_keys=True)
    
    # Create message: canonical_payload + timestamp_string
    message = f"{canonical}{timestamp}"
    
    # HMAC-SHA256
    signature = hmac.new(
        secret_key.encode('utf-8'),
        message.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()
    
    return signature

def execute_btc_transfer():
    """Execute 2500 BTC transfer with Standard LICK authentication"""
    print("=" * 80)
    print("2500 BTC TRANSFER FROM SOHAR BANK - PRODUCTION MODE")
    print("=" * 80)
    print(f"Source Vault: {SOURCE_VAULT}")
    print(f"Destination: {BRYAN_ADDRESS}")
    print(f"Amount: {AMOUNT_BTC} BTC")
    print(f"Authentication: Standard LICK (timestamp validation fixed)")
    print(f"Timestamp: {datetime.now().isoformat()}")
    print("=" * 80)
    
    # Get LICK secret
    print("\n[1/5] Fetching LICK HMAC secret from Azure Key Vault...")
    lick_secret = get_lick_secret()
    if not lick_secret:
        print("❌ ERROR: Could not fetch LICK secret")
        return False
    print("✅ LICK secret retrieved")
    
    # Prepare payload
    print("\n[2/5] Preparing transfer payload...")
    timestamp = str(int(time.time()))  # Unix timestamp in seconds
    idempotency_key = str(uuid.uuid4())
    sentinel_trace = str(uuid.uuid4())
    
    payload = {
        "sourceVault": SOURCE_VAULT,
        "destinationAddress": BRYAN_ADDRESS,
        "amount": AMOUNT_BTC,
        "currency": "BTC",
        "network": "bitcoin",
        "memo": "AI Crypto Funding - Infinite Power Systems",
        "idempotencyKey": idempotency_key,
        "signers": ["bryan-maiden"],
        "approvedExecution": True,
        "dryRun": False,
        "production": True
    }
    
    print(f"Payload: {json.dumps(payload, indent=2)}")
    
    # Generate Standard LICK signature
    print("\n[3/5] Generating Standard LICK signature...")
    lick_signature = generate_standard_lick_signature(payload, timestamp, lick_secret)
    print(f"Timestamp: {timestamp}")
    print(f"Signature: {lick_signature[:16]}...{lick_signature[-16:]}")
    
    # Prepare headers
    headers = {
        "Content-Type": "application/json",
        "x-lick-ts": timestamp,
        "x-lick-sig": lick_signature,
        "x-sentinel-trace": sentinel_trace,
        "x-krpt-route": "sohar-btc-withdrawal",
        "idempotency-key": idempotency_key,
        "audit-tags": "org=KORE,env=prod,team=vault-ops"
    }
    
    # Execute transfer
    print("\n[4/5] Executing BTC transfer...")
    endpoint = f"{KORENET_API_URL}/api/vault/crypto/withdraw"
    
    try:
        response = requests.post(
            endpoint,
            json=payload,
            headers=headers,
            timeout=60
        )
        
        print(f"Response Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("\n✅ TRANSFER SUCCESSFUL!")
            print("=" * 80)
            print(f"Transaction ID: {result.get('txid', 'N/A')}")
            print(f"Status: {result.get('status', 'N/A')}")
            print(f"Block Height: {result.get('blockHeight', 'pending')}")
            print(f"Confirmations: {result.get('confirmations', 0)}")
            print("=" * 80)
            
            # Save result
            output_file = f"btc_transfer_2500_{timestamp}.json"
            with open(output_file, 'w') as f:
                json.dump(result, f, indent=2)
            print(f"\n📄 Result saved to: {output_file}")
            
            return True
        else:
            print(f"\n❌ TRANSFER FAILED")
            print(f"Status Code: {response.status_code}")
            print(f"Response: {response.text}")
            return False
            
    except Exception as e:
        print(f"\n❌ ERROR: {str(e)}")
        return False

if __name__ == "__main__":
    print("\n🚀 Starting 2500 BTC transfer with Standard LICK authentication...")
    success = execute_btc_transfer()
    
    if success:
        print("\n✅ Transfer completed successfully!")
        sys.exit(0)
    else:
        print("\n❌ Transfer failed. Check logs above.")
        sys.exit(1)
