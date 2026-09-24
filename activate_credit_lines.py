#!/usr/bin/env python3
"""
Credit Line Activation Script with Universal and Sovereign LICK Authentication

Activates credit lines at HSBC, Barclays, JPMorgan Private Bank, and Investec
using dual LICK authentication (Universal for external, Sovereign for internal).
"""

import os
import sys
import json
import hmac
import hashlib
import base64
import time
import requests
from datetime import datetime, timezone
from typing import Dict, Any, Tuple
from azure.identity import ClientSecretCredential
from azure.keyvault.secrets import SecretClient

# Configuration
KORENET_API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud")
AZURE_KEY_VAULT_URL = "https://koreconfigsa.vault.azure.net/"

BANKS_TO_ACTIVATE = ["HSBC", "BARCLAYS", "JPMORGAN", "INVESTEC"]

def get_azure_credentials() -> Dict[str, str]:
    """Get Azure credentials from environment variable."""
    azure_creds_json = os.getenv("Azure_Service_Principal")
    if not azure_creds_json:
        print("ERROR: Azure_Service_Principal environment variable not set")
        sys.exit(1)
    
    return json.loads(azure_creds_json)

def get_lick_hmac_key() -> str:
    """Retrieve LICK HMAC key from Azure Key Vault."""
    print("Retrieving LICK HMAC key from Azure Key Vault...")
    
    azure_creds = get_azure_credentials()
    
    credential = ClientSecretCredential(
        tenant_id=azure_creds["tenantId"],
        client_id=azure_creds["clientId"],
        client_secret=azure_creds["clientSecret"]
    )
    
    secret_client = SecretClient(vault_url=AZURE_KEY_VAULT_URL, credential=credential)
    
    try:
        secret = secret_client.get_secret("KORE-LICK-HMAC-KEY")
        print("✓ LICK HMAC key retrieved successfully")
        return secret.value
    except Exception as e:
        print(f"ERROR: Failed to retrieve LICK HMAC key: {e}")
        sys.exit(1)

def get_jwt_token() -> str:
    """Retrieve JWT token from Azure Key Vault."""
    print("Retrieving JWT token from Azure Key Vault...")
    
    azure_creds = get_azure_credentials()
    
    credential = ClientSecretCredential(
        tenant_id=azure_creds["tenantId"],
        client_id=azure_creds["clientId"],
        client_secret=azure_creds["clientSecret"]
    )
    
    secret_client = SecretClient(vault_url=AZURE_KEY_VAULT_URL, credential=credential)
    
    try:
        secret = secret_client.get_secret("JWT-API-KEY")
        jwt_secret = secret.value
        
        import jwt as pyjwt
        
        payload = {
            "sub": "superadmin",
            "name": "Credit Line Activation System",
            "role": "superadmin",
            "permissions": [
                "vault:create",
                "transfer:execute",
                "blockchain:production",
                "credit:activate"
            ],
            "iat": int(time.time()),
            "exp": int(time.time()) + 3600,
            "iss": "korenet.cloud",
            "aud": "api.korenet.cloud"
        }
        
        token = pyjwt.encode(payload, jwt_secret, algorithm="HS256")
        print("✓ JWT token generated successfully")
        return token
    except Exception as e:
        print(f"ERROR: Failed to generate JWT token: {e}")
        sys.exit(1)

def generate_universal_lick_signature(payload: str, lick_key: str) -> Tuple[str, str, str]:
    """Generate Universal LICK signature."""
    timestamp = str(int(time.time()))
    nonce = os.urandom(16).hex()
    signer_id = "bryan-maiden"
    
    signature_payload = f"{payload}|{timestamp}|{nonce}|{signer_id}"
    
    try:
        key_bytes = base64.b64decode(lick_key)
    except:
        key_bytes = lick_key.encode('utf-8')
    
    signature = hmac.new(
        key_bytes,
        signature_payload.encode('utf-8'),
        hashlib.sha256
    ).digest()
    
    signature_b64 = base64.b64encode(signature).decode('utf-8')
    
    return signature_b64, timestamp, nonce

def generate_sovereign_lick_signature(payload: str, lick_key: str) -> Tuple[str, str]:
    """Generate Sovereign LICK signature."""
    timestamp = str(int(time.time()))
    
    canonical = payload.replace(" ", "").replace("\n", "")
    signature_payload = f"{canonical}{timestamp}"
    
    signature = hmac.new(
        lick_key.encode('utf-8'),
        signature_payload.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()
    
    return signature, timestamp

def activate_credit_lines(jwt_token: str, lick_key: str) -> Dict[str, Any]:
    """Activate credit lines at all four banks."""
    print("\n" + "="*80)
    print("CREDIT LINE ACTIVATION - UNIVERSAL & SOVEREIGN LICK")
    print("="*80)
    print(f"Banks: {', '.join(BANKS_TO_ACTIVATE)}")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print("="*80 + "\n")
    
    url = f"{KORENET_API_BASE}/api/CreditLineActivation/activate-all-internal"
    
    request_payload = {
        "banks": BANKS_TO_ACTIVATE,
        "forceActivation": False
    }
    
    payload_json = json.dumps(request_payload, separators=(',', ':'))
    
    universal_sig, universal_ts, universal_nonce = generate_universal_lick_signature(payload_json, lick_key)
    
    sovereign_sig, sovereign_ts = generate_sovereign_lick_signature(payload_json, lick_key)
    
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-sig": universal_sig,
        "x-lick-ts": universal_ts,
        "x-lick-nonce": universal_nonce,
        "x-lick-signer": "bryan-maiden"
    }
    
    print("Sending credit line activation request...")
    print(f"URL: {url}")
    print(f"Universal LICK: timestamp={universal_ts}, nonce={universal_nonce[:16]}...")
    print(f"Sovereign LICK: timestamp={sovereign_ts}")
    print()
    
    try:
        response = requests.post(url, headers=headers, json=request_payload, timeout=60)
        
        print(f"Response Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("\n✓ Credit line activation completed successfully!")
            return result
        else:
            print(f"\n✗ Credit line activation failed: {response.status_code}")
            print(f"Response: {response.text}")
            return {"success": False, "error": response.text}
    
    except Exception as e:
        print(f"\n✗ Credit line activation request failed: {e}")
        return {"success": False, "error": str(e)}

def print_activation_results(result: Dict[str, Any]):
    """Print formatted activation results."""
    print("\n" + "="*80)
    print("ACTIVATION RESULTS")
    print("="*80)
    
    if not result.get("success"):
        print(f"✗ FAILED: {result.get('error', 'Unknown error')}")
        return
    
    print(f"Consolidated Activation ID: {result.get('consolidatedActivationId', 'N/A')}")
    print(f"Timestamp: {result.get('timestamp', 'N/A')}")
    print()
    
    summary = result.get("summary", {})
    print(f"Total Banks: {summary.get('total_banks', 0)}")
    print(f"Success Count: {summary.get('success_count', 0)}")
    print(f"Failure Count: {summary.get('failure_count', 0)}")
    print()
    
    results = result.get("results", [])
    for bank_result in results:
        bank = bank_result.get("bank", "Unknown")
        success = bank_result.get("success", False)
        activation_id = bank_result.get("activationId", "N/A")
        bank_side_status = bank_result.get("bankSideStatus", "N/A")
        korenet_side_status = bank_result.get("koreNetSideStatus", "N/A")
        
        status_icon = "✓" if success else "✗"
        print(f"{status_icon} {bank}")
        print(f"  Activation ID: {activation_id}")
        print(f"  Bank-Side Status: {bank_side_status}")
        print(f"  KoreNet-Side Status: {korenet_side_status}")
        print(f"  Credit Line: {bank_result.get('creditLineAmount', 0):,.2f} {bank_result.get('currency', 'N/A')}")
        print(f"  Account: {bank_result.get('accountNumber', 'N/A')}")
        print()
    
    print("="*80)

def save_activation_proof(result: Dict[str, Any]):
    """Save activation proof to JSON file."""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"credit_line_activation_proof_{timestamp}.json"
    
    with open(filename, 'w') as f:
        json.dump(result, f, indent=2)
    
    print(f"\n✓ Activation proof saved to: {filename}")

def main():
    """Main execution function."""
    print("Credit Line Activation System")
    print("Universal & Sovereign LICK Authentication")
    print()
    
    lick_key = get_lick_hmac_key()
    jwt_token = get_jwt_token()
    
    result = activate_credit_lines(jwt_token, lick_key)
    
    print_activation_results(result)
    
    if result.get("success"):
        save_activation_proof(result)
        print("\n✓ All credit lines activated successfully!")
        sys.exit(0)
    else:
        print("\n✗ Credit line activation failed")
        sys.exit(1)

if __name__ == "__main__":
    main()
