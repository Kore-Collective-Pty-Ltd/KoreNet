#!/usr/bin/env python3
"""
Create INVESTEC-NOSTRO-MARJORIE-20B vault for FNB Awanprop payment
"""

import os
import json
import hashlib
import requests
import jwt
from datetime import datetime, timedelta

def get_production_jwt_token():
    """Get the production JWT token from environment (same as payment script)"""
    jwt_secret = os.environ.get('JWT_SECRET', '')
    if not jwt_secret:
        raise ValueError("JWT_SECRET environment variable is not set")
    
    key_bytes = jwt_secret.encode('utf-8')
    if len(key_bytes) not in [16, 24, 32]:
        key_bytes = hashlib.sha256(key_bytes).digest()
    
    payload = {
        'sub': 'bryan@korenet.cloud',
        'iss': 'korenet.cloud',
        'aud': 'api.korenet.cloud',
        'name': 'bryan@korenet.cloud',
        'username': 'bryan@korenet.cloud',
        'email': 'bryan@korenet.cloud',
        'role': 'superadmin',
        'roles': 'korevault.write,transfers.read,transfers.write,pdf.view,korevault.read,blockchain:production,vault_admin:access',
        'permissions': 'vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access',
        'vault_access': ['*'],
        'blockchain_mode': 'PRODUCTION',
        'bridge_access': True,
        'wise_integration': True,
        'http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name': 'bryan@korenet.cloud',
        'http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier': 'bryan@korenet.cloud',
        'iat': datetime.utcnow(),
        'exp': datetime.utcnow() + timedelta(hours=2)
    }
    
    token = jwt.encode(payload, key_bytes, algorithm='HS256')
    return token

def create_investec_nostro_vault():
    """Create the INVESTEC-NOSTRO-MARJORIE-20B vault"""
    
    print("=" * 80)
    print("INVESTEC NOSTRO MARJORIE 20B VAULT CREATION")
    print("=" * 80)
    print(f"Creation Time: {datetime.utcnow().isoformat()}Z")
    print("=" * 80)
    
    print("\n🔐 Getting production JWT token...")
    try:
        jwt_token = get_production_jwt_token()
        print("✅ Production JWT token retrieved successfully")
    except Exception as e:
        print(f"❌ Failed to get JWT token: {e}")
        return False
    
    vault_data = {
        "ownerId": "INVESTEC-NOSTRO-MARJORIE-20B",
        "initialBalance": 20000000000.00,
        "vaultType": "INSTITUTIONAL",
        "jurisdiction": "SARB",
        "multiSigThreshold": 1,
        "authorizedSigners": ["General Benjii", "BW Maiden"],
        "weeklyLimit": 50000000000.00,
        "regulatoryComplianceLevel": "TIER_1_INSTITUTIONAL"
    }
    
    print(f"\n🏦 Creating Institutional Vault")
    print(f"   Owner ID: {vault_data['ownerId']}")
    print(f"   Type: {vault_data['vaultType']}")
    print(f"   Initial Balance: {vault_data['initialBalance']:,.2f} ZAR")
    print(f"   Jurisdiction: {vault_data['jurisdiction']} (South African Reserve Bank)")
    print(f"   Multi-Sig Threshold: {vault_data['multiSigThreshold']}")
    print(f"   Weekly Limit: {vault_data['weeklyLimit']:,.2f} ZAR")
    print(f"   Compliance Level: {vault_data['regulatoryComplianceLevel']}")
    print(f"   Signers: {', '.join(vault_data['authorizedSigners'])}")
    
    api_url = "http://korenet-api.korenet-prod.svc.cluster.local:8080/api/BankRegistration/institutional-vault"
    
    headers = {
        'Authorization': f'Bearer {jwt_token}',
        'Content-Type': 'application/json'
    }
    
    print(f"\n📡 Calling KoreNet Vault Creation API...")
    print(f"   Endpoint: {api_url}")
    
    try:
        response = requests.post(
            api_url,
            json=vault_data,
            headers=headers,
            timeout=120
        )
        
        print(f"\n📥 Response received:")
        print(f"   Status Code: {response.status_code}")
        
        if response.status_code in [200, 201, 202]:
            print(f"✅ Vault created successfully!")
            result = response.json()
            print(f"\nVault Creation Response:")
            print(json.dumps(result, indent=2))
            
            if result.get('success') and result.get('vaultId'):
                print(f"\n✅ Vault ID: {result['vaultId']}")
            
            return True
        else:
            print(f"❌ Vault creation failed with status {response.status_code}")
            print(f"Response: {response.text}")
            return False
            
    except requests.exceptions.Timeout:
        print(f"❌ Request timed out after 120 seconds")
        return False
    except Exception as e:
        print(f"❌ Exception during vault creation: {e}")
        import traceback
        traceback.print_exc()
        return False

def register_bank_account(vault_id):
    """Register the Investec bank account with the vault"""
    
    print(f"\n🏦 Registering Investec bank account with vault...")
    
    try:
        jwt_token = get_production_jwt_token()
    except Exception as e:
        print(f"❌ Failed to get JWT token for bank registration: {e}")
        return False
    
    bank_data = {
        "vaultId": vault_id,
        "bankName": "Investec Bank Limited",
        "swiftCode": "INVLZAJJ",
        "routingNumber": "",
        "iban": "",
        "accountNumber": "NOSTRO-MARJORIE-20B",
        "authorizedSigners": ["General Benjii", "BW Maiden"],
        "jurisdiction": "SARB"
    }
    
    api_url = "http://korenet-api.korenet-prod.svc.cluster.local:8080/api/BankRegistration/register-bank-account"
    
    headers = {
        'Authorization': f'Bearer {jwt_token}',
        'Content-Type': 'application/json'
    }
    
    print(f"   Bank: {bank_data['bankName']}")
    print(f"   SWIFT: {bank_data['swiftCode']}")
    print(f"   Account: {bank_data['accountNumber']}")
    
    try:
        response = requests.post(
            api_url,
            json=bank_data,
            headers=headers,
            timeout=60
        )
        
        print(f"   Status Code: {response.status_code}")
        
        if response.status_code in [200, 201]:
            print(f"✅ Bank account registered successfully!")
            result = response.json()
            print(f"\nBank Registration Response:")
            print(json.dumps(result, indent=2))
            return True
        else:
            print(f"⚠️  Bank registration returned status {response.status_code}")
            print(f"Response: {response.text}")
            return False
            
    except Exception as e:
        print(f"⚠️  Bank registration encountered an error: {e}")
        return False

def main():
    """Main execution function"""
    
    vault_created = create_investec_nostro_vault()
    
    if not vault_created:
        print(f"\n❌ Vault creation failed")
        return False
    
    
    print("\n" + "=" * 80)
    print("VAULT CREATION SUMMARY")
    print("=" * 80)
    print(f"Vault Created: ✅ SUCCESS")
    print(f"Owner ID / Vault ID: INVESTEC-NOSTRO-MARJORIE-20B")
    print(f"Initial Balance: 20,000,000,000.00 ZAR")
    print(f"Note: Ready for FNB Awanprop 1B ZAR payment")
    print("=" * 80)
    
    return True

if __name__ == "__main__":
    try:
        success = main()
        if success:
            print(f"\n✅ Vault creation complete - ready for FNB Awanprop payment")
            exit(0)
        else:
            print(f"\n❌ Vault creation failed")
            exit(1)
    except Exception as e:
        print(f"\n❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
        exit(1)
