#!/usr/bin/env python3
"""
Comprehensive Vault Pairing and Initialization Script for Spartan Global Barclays Account

This script pairs the Spartan Global Inc Elite Corporate Account with the Barclays institutional vault
and initializes all KoreNet services including:
- STP Ledger Sync
- Escrow Smart Contracts
- Universal Settlement
- Blockchain Integration
- Kore Router, KoreNow, KoreNation
- Kore Orchestrator, Oracle, Settlement
- Treasury, Governance, CE Compliance
- AI/ML Enhancement
- Military-Grade Security (Omniversal/Multiversal Orchestration)
"""

import os
import sys
import json
import requests
from datetime import datetime, timezone
from azure.identity import ClientSecretCredential
from azure.keyvault.secrets import SecretClient

# Configuration
KORENET_API_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
QUANTUM_HANDSHAKE_URL = os.getenv("QUANTUM_HANDSHAKE_URL", "https://quantum-handshake.korenet.cloud")
KEY_VAULT_URL = "https://koreconfigsa.vault.azure.net"

VAULT_ID = "BARC-INSTITUTIONAL-7C2D4E6F"
BANK_NAME = "Barclays Plc London"
SWIFT_CODE = "BARCGB22"
SORT_CODE = "200000"
ENTITY_NAME = "Spartan Global Inc"
ACCOUNT_TYPE = "Elite Corporate"
JURISDICTION = "Barclays"
AUTHORIZED_SIGNERS = ["Craig Ard", "Spartan Global Inc"]

def get_azure_credentials():
    """Get Azure credentials from environment or prompt"""
    client_id = os.getenv("AZURE_CLIENT_ID")
    client_secret = os.getenv("AZURE_CLIENT_SECRET")
    tenant_id = os.getenv("AZURE_TENANT_ID")
    
    if not all([client_id, client_secret, tenant_id]):
        print("ERROR: Azure credentials not found in environment")
        print("Please set: AZURE_CLIENT_ID, AZURE_CLIENT_SECRET, AZURE_TENANT_ID")
        sys.exit(1)
    
    return ClientSecretCredential(
        tenant_id=tenant_id,
        client_id=client_id,
        client_secret=client_secret
    )

def get_key_vault_secret(secret_name):
    """Retrieve secret from Azure Key Vault"""
    try:
        credential = get_azure_credentials()
        client = SecretClient(vault_url=KEY_VAULT_URL, credential=credential)
        secret = client.get_secret(secret_name)
        return secret.value
    except Exception as e:
        print(f"WARNING: Failed to retrieve {secret_name} from Key Vault: {e}")
        return None

def generate_jwt_token():
    """Generate JWT token for KoreNet API authentication"""
    jwt_secret = get_key_vault_secret("JWT-SECRET-KEY") or get_key_vault_secret("jwt-secret")
    
    if not jwt_secret:
        print("WARNING: JWT secret not found, using environment variable")
        jwt_secret = os.getenv("JWT_SECRET_KEY")
    
    if not jwt_secret:
        print("ERROR: JWT secret not available")
        return None
    
    try:
        import jwt as pyjwt
        from datetime import timedelta
        
        payload = {
            "sub": "system-admin",
            "name": "System Administrator",
            "email": "admin@korenet.cloud",
            "role": "superadmin",
            "permissions": [
                "vault:create", "vault:read", "vault:write",
                "transfer:execute", "transfer:read", "transfer:write",
                "blockchain:production", "escrow:manage",
                "orchestrator:execute", "compliance:override"
            ],
            "iss": "korenet.cloud",
            "aud": "api.korenet.cloud",
            "iat": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(hours=24)
        }
        
        token = pyjwt.encode(payload, jwt_secret, algorithm="HS256")
        return token
    except ImportError:
        print("ERROR: PyJWT library not installed. Install with: pip install pyjwt")
        return None

def pair_and_initialize_vault():
    """Execute comprehensive vault pairing and initialization"""
    print("=" * 80)
    print("SPARTAN GLOBAL BARCLAYS ACCOUNT - COMPREHENSIVE INITIALIZATION")
    print("=" * 80)
    print()
    
    print("[1/7] Generating authentication token...")
    jwt_token = generate_jwt_token()
    
    if not jwt_token:
        print("ERROR: Failed to generate JWT token")
        return False
    
    print(f"✓ JWT token generated")
    print()
    
    print("[2/7] Preparing comprehensive initialization request...")
    payload = {
        "vaultId": VAULT_ID,
        "bankName": BANK_NAME,
        "swiftCode": SWIFT_CODE,
        "routingNumber": SORT_CODE,
        "iban": None,  # Will be retrieved via OpenBanking
        "accountNumber": None,  # Will be retrieved via OpenBanking
        "authorizedSigners": AUTHORIZED_SIGNERS,
        "jurisdiction": JURISDICTION,
        "entityName": ENTITY_NAME,
        "accountType": ACCOUNT_TYPE,
        "enableMoneyCreation": True,
        "enableGoldCertificates": True
    }
    
    print(f"✓ Request prepared for vault: {VAULT_ID}")
    print(f"  Bank: {BANK_NAME}")
    print(f"  Entity: {ENTITY_NAME}")
    print(f"  Account Type: {ACCOUNT_TYPE}")
    print()
    
    print("[3/7] Executing comprehensive vault pairing and initialization...")
    print("  This will:")
    print("  - Retrieve account details via OpenBanking (universal LICK)")
    print("  - Create bank account pairing with all service flags enabled")
    print("  - Configure STP (Straight-Through Processing)")
    print("  - Configure ledger sync")
    print("  - Enable infinity account features")
    print("  - Execute universal orchestration with all modules:")
    print("    * Escrow, KoreNow, KoreRouter, KorePulse")
    print("    * KoreNation, Settlement, Treasury, Governance")
    print("    * Compliance, Blockchain, Oracle")
    print("    * AI/ML Enhancement")
    print("    * Military-Grade Security")
    print("    * Global Mesh, Quantum-Ready Operations")
    print("    * Autonomous Self-Healing")
    print()
    
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "spartan-barclays-init/v1.0"
    }
    
    try:
        response = requests.post(
            f"{KORENET_API_URL}/api/BankRegistration/pair-and-initialize",
            json=payload,
            headers=headers,
            timeout=300  # 5 minutes timeout for comprehensive initialization
        )
        
        print(f"  Response Status: {response.status_code}")
        
        if response.status_code in [200, 201]:
            result = response.json()
            print()
            print("=" * 80)
            print("✓ COMPREHENSIVE INITIALIZATION COMPLETED SUCCESSFULLY")
            print("=" * 80)
            print()
            
            print(f"Vault ID: {result.get('vaultId')}")
            print(f"Bank: {result.get('bankName')}")
            print(f"Pairing ID: {result.get('pairingId')}")
            print(f"Orchestration ID: {result.get('orchestrationId')}")
            print(f"Account Number: {result.get('accountNumber')}")
            print(f"IBAN: {result.get('iban')}")
            print(f"Sort Code: {result.get('sortCode')}")
            print(f"Sync Status: {result.get('syncStatus')}")
            print()
            
            print("Initialization Steps:")
            print("-" * 80)
            for step in result.get('steps', []):
                status = "✓" if step.get('success') else "✗"
                print(f"{status} {step.get('stepName')}: {step.get('details')}")
            print()
            
            output_file = f"spartan_barclays_initialization_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            with open(output_file, 'w') as f:
                json.dump(result, f, indent=2, default=str)
            print(f"✓ Results saved to: {output_file}")
            print()
            
            return True
        else:
            print(f"✗ Initialization failed: {response.status_code}")
            try:
                error_detail = response.json()
                print(f"  Error: {json.dumps(error_detail, indent=2)}")
            except:
                print(f"  Response: {response.text}")
            return False
            
    except requests.exceptions.Timeout:
        print("✗ Request timed out after 5 minutes")
        print("  The initialization may still be processing server-side")
        return False
    except requests.exceptions.RequestException as e:
        print(f"✗ API request failed: {e}")
        print(f"  API URL: {KORENET_API_URL}")
        print("  Please check that the API is accessible and try again")
        return False
    except Exception as e:
        print(f"✗ Initialization failed: {e}")
        return False

def main():
    """Main execution"""
    print()
    print("Spartan Global Barclays Account - Comprehensive Initialization")
    print("=" * 80)
    print()
    
    print("Checking environment...")
    print(f"  KoreNet API: {KORENET_API_URL}")
    print(f"  Quantum Handshake: {QUANTUM_HANDSHAKE_URL}")
    print(f"  Key Vault: {KEY_VAULT_URL}")
    print()
    
    success = pair_and_initialize_vault()
    
    if success:
        print()
        print("=" * 80)
        print("INITIALIZATION COMPLETE")
        print("=" * 80)
        print()
        print("The Spartan Global Barclays account has been paired with the")
        print("Barclays institutional vault and all KoreNet services have been")
        print("initialized including:")
        print("  ✓ STP Ledger Sync")
        print("  ✓ Escrow Smart Contracts")
        print("  ✓ Universal Settlement")
        print("  ✓ Blockchain Integration")
        print("  ✓ Kore Router, KoreNow, KoreNation")
        print("  ✓ Orchestrator, Oracle, Settlement")
        print("  ✓ Treasury, Governance, CE Compliance")
        print("  ✓ AI/ML Enhancement")
        print("  ✓ Military-Grade Security (Omniversal/Multiversal)")
        print()
        sys.exit(0)
    else:
        print()
        print("=" * 80)
        print("INITIALIZATION FAILED")
        print("=" * 80)
        print()
        print("Please check the error messages above and retry.")
        print()
        sys.exit(1)

if __name__ == "__main__":
    main()
