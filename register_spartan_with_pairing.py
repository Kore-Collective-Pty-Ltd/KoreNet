#!/usr/bin/env python3
"""
Register Spartan Global Barclays Account and Pair with Institutional Vault
"""
import os
import sys
import json
import requests
from datetime import datetime, timedelta, timezone
import jwt
import hmac
import hashlib
import base64
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient

# Configuration
KORENET_API_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
VAULT_ID = "BARC-INSTITUTIONAL-7C2D4E6F"
BANK_NAME = "Barclays Plc London"
SWIFT_CODE = "BARCGB22"
SORT_CODE = "200000"
ENTITY_NAME = "Spartan Global Inc"
ACCOUNT_TYPE = "Elite Corporate"
AUTHORIZED_SIGNERS = ["Craig Ard", "Spartan Global Inc"]
JURISDICTION = "Barclays"


# Environment defaults for production
if not os.getenv("KORENET_API_URL"):
    os.environ["KORENET_API_URL"] = "https://api.korenet.cloud"
if not os.getenv("ENVIRONMENT"):
    os.environ["ENVIRONMENT"] = "production"

def get_azure_credentials():
    """Get Azure credentials from environment"""
    try:
        credential = DefaultAzureCredential()
        return credential
    except Exception as e:
        print(f"❌ Failed to get Azure credentials: {e}")
        return None

def get_key_vault_secret(secret_name):
    """Retrieve secret from Azure Key Vault"""
    try:
        credential = get_azure_credentials()
        if not credential:
            return None
        
        vault_url = "https://koreconfigsa.vault.azure.net"
        client = SecretClient(vault_url=vault_url, credential=credential)
        secret = client.get_secret(secret_name)
        return secret.value
    except Exception as e:
        print(f"❌ Failed to retrieve secret {secret_name}: {e}")
        return None

def generate_jwt_token():
    """Generate JWT token for API authentication"""
    try:
        jwt_secret = get_key_vault_secret("JWT-SECRET-KEY")
        if not jwt_secret:
            print("❌ Failed to retrieve JWT secret from Key Vault")
            return None
        
        payload = {
            "sub": "spartan-global-registration",
            "iss": "korenet.cloud",
            "aud": "api.korenet.cloud",
            "exp": datetime.now(timezone.utc) + timedelta(hours=1),
            "iat": datetime.now(timezone.utc),
            "roles": ["vault:create", "bank:register", "admin"]
        }
        
        token = jwt.encode(payload, jwt_secret, algorithm="HS256")
        return token
    except Exception as e:
        print(f"❌ Failed to generate JWT token: {e}")
        return None

def register_and_pair_account():
    """Register Spartan Global account and pair with institutional vault"""
    print("\n" + "="*80)
    print("Spartan Global Inc - Barclays Elite Corporate Account Registration")
    print("="*80 + "\n")
    
    # Get JWT token
    print("🔐 Generating JWT token...")
    jwt_token = generate_jwt_token()
    if not jwt_token:
        print("❌ Failed to generate JWT token")
        return False
    
    # Prepare request payload
    payload = {
        "vaultId": VAULT_ID,
        "bankName": BANK_NAME,
        "swiftCode": SWIFT_CODE,
        "routingNumber": SORT_CODE,
        "iban": "PENDING-ASSIGNMENT",
        "accountNumber": "PENDING-ASSIGNMENT",
        "authorizedSigners": AUTHORIZED_SIGNERS,
        "jurisdiction": JURISDICTION,
        "entityName": ENTITY_NAME,
        "accountType": ACCOUNT_TYPE,
        "enableMoneyCreation": True,
        "enableGoldCertificates": True
    }
    
    print("\n📋 Registration Details:")
    print(f"   Vault ID: {VAULT_ID}")
    print(f"   Bank: {BANK_NAME}")
    print(f"   SWIFT: {SWIFT_CODE}")
    print(f"   Sort Code: {SORT_CODE}")
    print(f"   Entity: {ENTITY_NAME}")
    print(f"   Account Type: {ACCOUNT_TYPE}")
    print(f"   Account Number: PENDING-ASSIGNMENT")
    print(f"   IBAN: PENDING-ASSIGNMENT")
    print(f"   Authorized Signers: {', '.join(AUTHORIZED_SIGNERS)}")
    
    # Call API endpoint
    url = f"{KORENET_API_URL}/api/BankRegistration/register-bank-account"
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "spartan-global-registration/v1.0"
    }
    
    print(f"\n📡 Calling API: {url}")
    
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=30)
        
        print(f"📥 Response Status: {response.status_code}")
        
        if response.status_code == 200 or response.status_code == 201:
            result = response.json()
            print("\n✅ Registration Successful!")
            print(f"\n📄 Response:")
            print(json.dumps(result, indent=2))
            
            # Save result
            output_file = "docs/kyc/spartan_global/barclays_registration_result.json"
            os.makedirs(os.path.dirname(output_file), exist_ok=True)
            with open(output_file, 'w') as f:
                json.dump(result, f, indent=2)
            print(f"\n💾 Result saved to: {output_file}")
            
            return True
        else:
            print(f"\n❌ Registration failed")
            print(f"Response: {response.text}")
            return False
            
    except Exception as e:
        print(f"\n❌ Error calling API: {e}")
        return False

if __name__ == "__main__":
    success = register_and_pair_account()
    sys.exit(0 if success else 1)
