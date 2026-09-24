#!/usr/bin/env python3
"""
First National Bank Vault Pairing Script
Version: 7.7.7
"""

import os
import sys
import json
import hashlib
import requests
import jwt
from datetime import datetime, timedelta, timezone

API_ENDPOINT = os.environ.get("KORENET_API_ENDPOINT", "https://api.korenet.cloud")
SWIFT_CODE_PLACEHOLDER = "FIRNZAJJ"
BRANCH_CODE_PLACEHOLDER = "250655"

def get_jwt_token():
    jwt_secret = os.environ.get("JWT_SECRET")
    if not jwt_secret:
        raise ValueError("JWT_SECRET environment variable not set")
    
    key_bytes = jwt_secret.encode("utf-8")
    if len(key_bytes) not in [16, 24, 32]:
        key_bytes = hashlib.sha256(key_bytes).digest()
    
    payload = {
        "sub": "fnb-integration@korenet.cloud",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "role": "bank_integration",
        "permissions": "vault:create,vault:read,transfer:execute",
        "bank": "First National Bank",
        "swift_code": "FIRNZAJJ",
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(hours=2),
    }
    
    return jwt.encode(payload, key_bytes, algorithm="HS256")

def create_vault(jwt_token):
    print("Creating First National Bank institutional vault...")
    
    vault_data = {
        "ownerId": "FNB-MASTER-VAULT",
        "initialBalance": 100000000.00,
        "vaultType": "INSTITUTIONAL",
        "jurisdiction": "SARB",
        "multiSigThreshold": 2,
        "authorizedSigners": ["First National Bank Officer 1", "First National Bank Officer 2"],
        "weeklyLimit": 500000000.00,
        "regulatoryComplianceLevel": "TIER_1_INSTITUTIONAL",
    }
    
    response = requests.post(
        f"{API_ENDPOINT}/api/BankRegistration/institutional-vault",
        json=vault_data,
        headers={"Authorization": f"Bearer {jwt_token}", "Content-Type": "application/json"},
        timeout=120
    )
    
    if response.status_code in [200, 201, 202]:
        print("✅ Vault created successfully")
        result = response.json()
        vault_id = result.get("vaultId") or result.get("data", {}).get("vaultId")
        return vault_id
    else:
        print(f"❌ Vault creation failed: {response.status_code}")
        return None

def pair_account(vault_id, jwt_token):
    print("Pairing bank account...")
    
    account_number = os.environ.get("FNB_ACCOUNT_NUMBER")
    
    pairing_data = {
        "vaultId": vault_id,
        "bankName": "First National Bank Limited",
        "swiftCode": "FIRNZAJJ",
        "accountNumber": account_number,
        "branchCode": "250655",
        "accountType": "BUSINESS",
        "pairingMode": "BIDIRECTIONAL",
    }
    
    response = requests.post(
        f"{API_ENDPOINT}/api/vault/{vault_id}/pair-bank-account",
        json=pairing_data,
        headers={"Authorization": f"Bearer {jwt_token}", "Content-Type": "application/json"},
        timeout=60
    )
    
    if response.status_code in [200, 201]:
        print("✅ Account paired successfully")
        return True
    else:
        print(f"⚠️ Account pairing returned: {response.status_code}")
        return False

def main():
    try:
        jwt_token = get_jwt_token()
        vault_id = create_vault(jwt_token)
        
        if vault_id:
            pair_account(vault_id, jwt_token)
            print(f"\n✅ First National Bank vault pairing complete")
            print(f"Vault ID: {vault_id}")
            return True
        return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

if __name__ == "__main__":
    sys.exit(0 if main() else 1)
