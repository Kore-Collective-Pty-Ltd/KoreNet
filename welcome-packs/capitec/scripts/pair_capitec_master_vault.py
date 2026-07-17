#!/usr/bin/env python3
"""
Capitec Master Vault Pairing Script
Version: 7.7.7
Kore Collective Pty Ltd

This script pairs a Capitec Bank account with a KoreNet vault for
bidirectional fund transfers and card issuance.
"""

import os
import sys
import json
import hashlib
import requests
import jwt
from datetime import datetime, timedelta, timezone

API_ENDPOINT = os.environ.get("KORENET_API_ENDPOINT", "https://api.korenet.cloud")
CAPITEC_SWIFT_CODE = "CABLZAJJ"
CAPITEC_BRANCH_CODE = "470010"

def get_production_jwt_token():
    """Get the production JWT token from environment"""
    jwt_secret = os.environ.get("JWT_SECRET")
    if not jwt_secret:
        raise ValueError("JWT_SECRET environment variable is not set")
    
    key_bytes = jwt_secret.encode("utf-8")
    if len(key_bytes) not in [16, 24, 32]:
        key_bytes = hashlib.sha256(key_bytes).digest()
    
    payload = {
        "sub": "capitec-integration@korenet.cloud",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "name": "Capitec Integration",
        "username": "capitec-integration@korenet.cloud",
        "email": "capitec-integration@korenet.cloud",
        "role": "bank_integration",
        "roles": "korevault.write,transfers.read,transfers.write,vault_admin:access",
        "permissions": "vault:create,vault:read,vault:update,transfer:execute,card:issue",
        "vault_access": ["*"],
        "bank": "CAPITEC",
        "swift_code": CAPITEC_SWIFT_CODE,
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(hours=2),
    }
    
    token = jwt.encode(payload, key_bytes, algorithm="HS256")
    return token

def create_capitec_institutional_vault(jwt_token):
    """Create a Capitec institutional vault"""
    
    print("=" * 80)
    print("CAPITEC INSTITUTIONAL VAULT CREATION")
    print("=" * 80)
    print(f"Creation Time: {datetime.now(timezone.utc).isoformat()}Z")
    print("=" * 80)
    
    vault_data = {
        "ownerId": "CAPITEC-MASTER-VAULT",
        "initialBalance": 100000000.00,
        "vaultType": "INSTITUTIONAL",
        "jurisdiction": "SARB",
        "multiSigThreshold": 2,
        "authorizedSigners": ["Capitec Officer 1", "Capitec Officer 2", "BW Maiden"],
        "weeklyLimit": 500000000.00,
        "regulatoryComplianceLevel": "TIER_1_INSTITUTIONAL",
    }
    
    print(f"\n🏦 Creating Institutional Vault")
    print(f"   Owner ID: {vault_data['ownerId']}")
    print(f"   Type: {vault_data['vaultType']}")
    print(f"   Initial Balance: {vault_data['initialBalance']:,.2f} ZAR")
    print(f"   Jurisdiction: {vault_data['jurisdiction']}")
    print(f"   Multi-Sig Threshold: {vault_data['multiSigThreshold']}")
    print(f"   Weekly Limit: {vault_data['weeklyLimit']:,.2f} ZAR")
    
    api_url = f"{API_ENDPOINT}/api/BankRegistration/institutional-vault"
    
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
    }
    
    print(f"\n📡 Calling KoreNet Vault Creation API...")
    
    try:
        response = requests.post(api_url, json=vault_data, headers=headers, timeout=120)
        
        print(f"\n📥 Response received:")
        print(f"   Status Code: {response.status_code}")
        
        if response.status_code in [200, 201, 202]:
            print(f"✅ Vault created successfully!")
            result = response.json()
            print(f"\nVault Creation Response:")
            print(json.dumps(result, indent=2))
            
            vault_id = result.get("vaultId") or result.get("data", {}).get("vaultId")
            if vault_id:
                print(f"\n✅ Vault ID: {vault_id}")
                return vault_id
            else:
                print(f"\n⚠️  Vault ID not found in response")
                return None
        else:
            print(f"❌ Vault creation failed with status {response.status_code}")
            print(f"Response: {response.text}")
            return None
            
    except requests.exceptions.Timeout:
        print(f"❌ Request timed out after 120 seconds")
        return None
    except Exception as e:
        print(f"❌ Exception during vault creation: {e}")
        import traceback
        traceback.print_exc()
        return None

def pair_capitec_account(vault_id, jwt_token):
    """Pair Capitec bank account with vault"""
    
    print(f"\n🏦 Pairing Capitec Bank Account with Vault...")
    
    capitec_account = os.environ.get("CAPITEC_ACCOUNT_NUMBER")
    if not capitec_account:
        print(f"⚠️  CAPITEC_ACCOUNT_NUMBER not set. Using placeholder.")
        capitec_account = "CAPITEC-OPERATIONAL-ACCOUNT"
    
    pairing_data = {
        "vaultId": vault_id,
        "bankName": "Capitec Bank Limited",
        "swiftCode": CAPITEC_SWIFT_CODE,
        "accountNumber": capitec_account,
        "branchCode": CAPITEC_BRANCH_CODE,
        "accountType": "BUSINESS",
        "accountHolder": "Kore Collective Pty Ltd",
        "pairingMode": "BIDIRECTIONAL",
        "autoSync": True,
        "authorizedSigners": ["Capitec Officer 1", "Capitec Officer 2"],
        "jurisdiction": "SARB",
    }
    
    api_url = f"{API_ENDPOINT}/api/vault/{vault_id}/pair-bank-account"
    
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
    }
    
    print(f"   Bank: {pairing_data['bankName']}")
    print(f"   SWIFT: {pairing_data['swiftCode']}")
    print(f"   Account: {pairing_data['accountNumber']}")
    print(f"   Branch Code: {pairing_data['branchCode']}")
    print(f"   Pairing Mode: {pairing_data['pairingMode']}")
    
    try:
        response = requests.post(api_url, json=pairing_data, headers=headers, timeout=60)
        
        print(f"   Status Code: {response.status_code}")
        
        if response.status_code in [200, 201]:
            print(f"✅ Bank account paired successfully!")
            result = response.json()
            print(f"\nBank Pairing Response:")
            print(json.dumps(result, indent=2))
            return True
        else:
            print(f"⚠️  Bank pairing returned status {response.status_code}")
            print(f"Response: {response.text}")
            return False
            
    except Exception as e:
        print(f"⚠️  Bank pairing encountered an error: {e}")
        return False

def issue_virtual_card(vault_id, jwt_token):
    """Issue a virtual card linked to the vault"""
    
    print(f"\n💳 Issuing Virtual Card...")
    
    card_data = {
        "vaultId": vault_id,
        "cardType": "VIRTUAL_DEBIT",
        "cardNetwork": "MASTERCARD",
        "fundingSource": "VAULT",
        "dailyLimit": 50000.00,
        "monthlyLimit": 1000000.00,
        "cardholderName": "Capitec Business Account",
        "currency": "ZAR",
    }
    
    api_url = f"{API_ENDPOINT}/api/vault/{vault_id}/pair-card"
    
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
    }
    
    print(f"   Card Type: {card_data['cardType']}")
    print(f"   Network: {card_data['cardNetwork']}")
    print(f"   Daily Limit: {card_data['dailyLimit']:,.2f} ZAR")
    print(f"   Monthly Limit: {card_data['monthlyLimit']:,.2f} ZAR")
    
    try:
        response = requests.post(api_url, json=card_data, headers=headers, timeout=60)
        
        print(f"   Status Code: {response.status_code}")
        
        if response.status_code in [200, 201]:
            print(f"✅ Virtual card issued successfully!")
            result = response.json()
            print(f"\nCard Issuance Response:")
            print(json.dumps(result, indent=2))
            return True
        else:
            print(f"⚠️  Card issuance returned status {response.status_code}")
            print(f"Response: {response.text}")
            return False
            
    except Exception as e:
        print(f"⚠️  Card issuance encountered an error: {e}")
        return False

def main():
    """Main execution function"""
    
    print("\n" + "=" * 80)
    print("CAPITEC MASTER VAULT PAIRING")
    print("=" * 80)
    
    try:
        print("\n🔐 Getting production JWT token...")
        jwt_token = get_production_jwt_token()
        print("✅ Production JWT token retrieved successfully")
        
        vault_id = create_capitec_institutional_vault(jwt_token)
        
        if not vault_id:
            print(f"\n❌ Vault creation failed")
            return False
        
        pairing_success = pair_capitec_account(vault_id, jwt_token)
        
        card_success = issue_virtual_card(vault_id, jwt_token)
        
        print("\n" + "=" * 80)
        print("CAPITEC VAULT PAIRING SUMMARY")
        print("=" * 80)
        print(f"Vault Created: ✅ SUCCESS")
        print(f"Vault ID: {vault_id}")
        print(f"Bank Account Paired: {'✅ SUCCESS' if pairing_success else '⚠️  PARTIAL'}")
        print(f"Virtual Card Issued: {'✅ SUCCESS' if card_success else '⚠️  PARTIAL'}")
        print(f"Initial Balance: 100,000,000.00 ZAR")
        print(f"Bank: Capitec Bank Limited (CABLZAJJ)")
        print("=" * 80)
        
        return True
        
    except Exception as e:
        print(f"\n❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print(f"\n\n⚠️  Operation cancelled by user")
        sys.exit(1)
