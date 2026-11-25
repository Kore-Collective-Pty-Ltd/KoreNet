#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
Retrieve Original Bank-Issued Confirmation from Emirates Islamic Bank
Using Universal and Sovereign LICK Authentication
"""

import os
import sys
import json
import hmac
import hashlib
import time
import uuid
import requests
from datetime import datetime, timezone

# Configuration
KORENET_API_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
EIB_SWIFT = "MEBLAEADXXX"
EIB_ACCOUNT_NUMBER = "3708501517102"
EIB_IBAN = "AE100340003708501517102"
CORPORATE_ACCOUNT = "EIB-CORPORATE-1T-USD"

# Account details from registration
KHADJA_KORE_ID = "24112502/01140001-840c-0a1b-03e8-00010daad411e"
CORPORATE_KORE_ID = "24112502/01140001-840c-0a1b-03e8-00010daac37eb"

def get_lick_hmac_key():
    """Retrieve LICK HMAC key from Azure Key Vault"""
    try:
        from azure.keyvault.secrets import SecretClient
        from azure.identity import DefaultAzureCredential
        
        credential = DefaultAzureCredential()
        vault_url = "https://koreconfigsa.vault.azure.net/"
        client = SecretClient(vault_url=vault_url, credential=credential)
        
        secret = client.get_secret("KORE-LICK-HMAC-KEY")
        return secret.value
    except Exception as e:
        print(f"Warning: Could not retrieve LICK key from Azure Key Vault: {e}")
        # Fallback to environment variable
        env_key = os.getenv("KORE_LICK_HMAC_KEY") or os.getenv("LICK_HMAC_SECRET")
        if not env_key:
            raise RuntimeError("KORE_LICK_HMAC_KEY or LICK_HMAC_SECRET environment variable must be set (Azure Key Vault also unavailable).")
        return env_key

def generate_universal_lick_signature(body_json, timestamp, hmac_key):
    """Generate Universal LICK signature (HMAC-SHA256)"""
    message = body_json + str(timestamp)
    signature = hmac.new(
        hmac_key.encode() if isinstance(hmac_key, str) else hmac_key,
        message.encode(),
        hashlib.sha256
    ).hexdigest()
    return signature.upper()

def generate_sovereign_lick_signature(body_json, timestamp, hmac_key):
    """Generate Sovereign LICK signature (HMAC-SHA512)"""
    message = body_json + str(timestamp)
    signature = hmac.new(
        hmac_key.encode() if isinstance(hmac_key, str) else hmac_key,
        message.encode(),
        hashlib.sha512
    ).hexdigest()
    return signature.upper()

def retrieve_bank_confirmation(account_identifier, account_type="corporate"):
    """Retrieve original bank-issued confirmation from Emirates Islamic Bank"""
    
    print(f"\n{'='*80}")
    print(f"RETRIEVING BANK-ISSUED CONFIRMATION FROM EMIRATES ISLAMIC BANK")
    print(f"{'='*80}\n")
    
    # Get LICK HMAC key
    hmac_key = get_lick_hmac_key()
    print(f"✓ Retrieved LICK HMAC key")
    
    # Prepare request body
    request_body = {
        "bank_swift": EIB_SWIFT,
        "account_identifier": account_identifier,
        "account_type": account_type,
        "document_type": "ACCOUNT_CONFIRMATION",
        "include_relationship_manager": True,
        "include_bank_officer": True,
        "kore_id": CORPORATE_KORE_ID if account_type == "corporate" else KHADJA_KORE_ID
    }
    
    body_json = json.dumps(request_body, separators=(',', ':'))
    timestamp = int(time.time())
    
    # Generate Universal and Sovereign LICK signatures
    universal_sig = generate_universal_lick_signature(body_json, timestamp, hmac_key)
    sovereign_sig = generate_sovereign_lick_signature(body_json, timestamp, hmac_key)
    
    print(f"✓ Generated Universal LICK signature: {universal_sig[:32]}...")
    print(f"✓ Generated Sovereign LICK signature: {sovereign_sig[:32]}...")
    
    # Prepare headers
    headers = {
        "Content-Type": "application/json",
        "x-lick-ts": str(timestamp),
        "x-lick-sig": universal_sig,
        "x-lick-sig-sovereign": sovereign_sig,
        "x-lick-level": "SOVEREIGN",
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "bank-integration",
        "idempotency-key": str(uuid.uuid4())
    }
    
    # Try multiple endpoints
    endpoints = [
        f"{KORENET_API_URL}/open-banking/account-information/confirmation",
        f"{KORENET_API_URL}/bank-integration/retrieve-confirmation",
        f"{KORENET_API_URL}/accounts/bank-issued-confirmation",
        f"{KORENET_API_URL}/credit-facilities/bank-confirmation"
    ]
    
    for endpoint in endpoints:
        try:
            print(f"\n→ Attempting: {endpoint}")
            response = requests.post(
                endpoint,
                headers=headers,
                json=request_body,
                timeout=30
            )
            
            print(f"  Status: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                print(f"\n{'='*80}")
                print(f"✓ NOT_EVIDENCED: Retrieved bank-issued confirmation")
                print(f"{'='*80}\n")
                return result
            elif response.status_code == 404:
                print(f"  Endpoint not found, trying next...")
                continue
            else:
                print(f"  Response: {response.text[:200]}")
                
        except requests.exceptions.RequestException as e:
            print(f"  Error: {e}")
            continue
    
    print(f"\n{'='*80}")
    print(f"⚠ Could not retrieve bank confirmation from any endpoint")
    print(f"{'='*80}\n")
    print(f"\nThis suggests that:")
    print(f"1. The bank confirmation retrieval endpoint may not be implemented yet")
    print(f"2. The original bank confirmation may not have been stored during registration")
    print(f"3. We may need to contact Emirates Islamic Bank directly to obtain the confirmation")
    
    return None

def main():
    print(f"\n{'='*80}")
    print(f"EMIRATES ISLAMIC BANK - ORIGINAL CONFIRMATION RETRIEVAL")
    print(f"Using Universal and Sovereign LICK Authentication")
    print(f"{'='*80}\n")
    
    print(f"Target Bank: EMIRATES ISLAMIC BANK (P.J.S.C)")
    print(f"SWIFT Code: {EIB_SWIFT}")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}\n")
    
    # Try to retrieve confirmation for corporate account
    print(f"\n[1/2] Retrieving Corporate Account Confirmation...")
    corporate_confirmation = retrieve_bank_confirmation(CORPORATE_ACCOUNT, "corporate")
    
    if corporate_confirmation:
        print(f"\nCorporate Account Confirmation:")
        print(json.dumps(corporate_confirmation, indent=2))
        
        # Extract relationship manager info
        if "relationship_manager" in corporate_confirmation:
            rm = corporate_confirmation["relationship_manager"]
            print(f"\n{'='*80}")
            print(f"RELATIONSHIP MANAGER INFORMATION (Corporate Account)")
            print(f"{'='*80}")
            print(f"Name: {rm.get('full_name', 'N/A')}")
            print(f"Title: {rm.get('title', 'N/A')}")
            print(f"Email: {rm.get('email', 'N/A')}")
            print(f"Phone: {rm.get('phone', 'N/A')}")
            print(f"Department: {rm.get('department', 'N/A')}")
        
        if "bank_officer" in corporate_confirmation:
            bo = corporate_confirmation["bank_officer"]
            print(f"\n{'='*80}")
            print(f"BANK OFFICER INFORMATION (Corporate Account)")
            print(f"{'='*80}")
            print(f"Name: {bo.get('full_name', 'N/A')}")
            print(f"Title: {bo.get('title', 'N/A')}")
            print(f"Email: {bo.get('email', 'N/A')}")
            print(f"Phone: {bo.get('phone', 'N/A')}")
            print(f"Department: {bo.get('department', 'N/A')}")
    
    # Try to retrieve confirmation for Khadja account
    print(f"\n[2/2] Retrieving Khadja Account Confirmation...")
    khadja_confirmation = retrieve_bank_confirmation(EIB_ACCOUNT_NUMBER, "personal")
    
    if khadja_confirmation:
        print(f"\nKhadja Account Confirmation:")
        print(json.dumps(khadja_confirmation, indent=2))
        
        # Extract relationship manager info
        if "relationship_manager" in khadja_confirmation:
            rm = khadja_confirmation["relationship_manager"]
            print(f"\n{'='*80}")
            print(f"RELATIONSHIP MANAGER INFORMATION (Khadja Account)")
            print(f"{'='*80}")
            print(f"Name: {rm.get('full_name', 'N/A')}")
            print(f"Title: {rm.get('title', 'N/A')}")
            print(f"Email: {rm.get('email', 'N/A')}")
            print(f"Phone: {rm.get('phone', 'N/A')}")
            print(f"Department: {rm.get('department', 'N/A')}")
    
    # Save results
    output_file = f"eib_bank_confirmation_retrieval_{int(time.time())}.json"
    output_data = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "bank_swift": EIB_SWIFT,
        "corporate_confirmation": corporate_confirmation,
        "khadja_confirmation": khadja_confirmation
    }
    
    with open(output_file, 'w') as f:
        json.dump(output_data, f, indent=2)
    
    print(f"\n{'='*80}")
    print(f"Results saved to: {output_file}")
    print(f"{'='*80}\n")
    
    if not corporate_confirmation and not khadja_confirmation:
        print(f"\n⚠ IMPORTANT:")
        print(f"No bank-issued confirmations could be retrieved from the API.")
        print(f"This means the original relationship manager information is not available")
        print(f"in the KoreNet systems and must be obtained directly from Emirates Islamic Bank.")
        return 1
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
