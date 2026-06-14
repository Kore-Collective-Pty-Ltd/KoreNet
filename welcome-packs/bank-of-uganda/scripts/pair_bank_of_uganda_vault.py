#!/usr/bin/env python3
"""
Bank of Uganda Vault Pairing Script
Version: 7.7.7
"""

import hashlib
import os
import sys
from datetime import datetime, timedelta, timezone

import jwt
import requests

API_ENDPOINT = os.environ.get("KORENET_API_ENDPOINT", "https://api.korenet.cloud")
BOU_SWIFT_CODE = os.environ.get("BANK_OF_UGANDA_SWIFT_CODE", "UGBAUGKA")
BOU_BRANCH_CODE = os.environ.get("BANK_OF_UGANDA_BRANCH_CODE", "000001")


def get_jwt_token():
    jwt_secret = os.environ.get("JWT_SECRET")
    if not jwt_secret:
        raise ValueError("JWT_SECRET environment variable not set")

    key_bytes = jwt_secret.encode("utf-8")
    if len(key_bytes) not in [16, 24, 32]:
        key_bytes = hashlib.sha256(key_bytes).digest()

    payload = {
        "sub": "bank-of-uganda-integration@korenet.cloud",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "role": "bank_integration",
        "permissions": "vault:create,vault:read,transfer:execute",
        "bank": "Bank of Uganda",
        "swift_code": BOU_SWIFT_CODE,
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(hours=2),
    }

    return jwt.encode(payload, key_bytes, algorithm="HS256")


def create_vault(jwt_token):
    print("Creating Bank of Uganda institutional vault...")

    vault_data = {
        "ownerId": "BANK-OF-UGANDA-MASTER-VAULT",
        "initialBalance": 100000000.00,
        "vaultType": "INSTITUTIONAL",
        "jurisdiction": "BOU",
        "multiSigThreshold": 5,
        "authorizedSigners": ["Bank of Uganda Officer 1", "Bank of Uganda Officer 2", "Governor of Bank of Uganda"],
        "weeklyLimit": 1000000000000.00,
        "regulatoryComplianceLevel": "TIER_0_CENTRAL_BANK",
    }

    response = requests.post(
        f"{API_ENDPOINT}/api/BankRegistration/institutional-vault",
        json=vault_data,
        headers={"Authorization": f"Bearer {jwt_token}", "Content-Type": "application/json"},
        timeout=120,
    )

    if response.status_code in [200, 201, 202]:
        print("✅ Vault created successfully")
        result = response.json()
        return result.get("vaultId") or result.get("data", {}).get("vaultId")

    print(f"❌ Vault creation failed: {response.status_code}")
    print(response.text)
    return None


def pair_account(vault_id, jwt_token):
    print("Pairing Bank of Uganda account...")

    account_number = os.environ.get("BANK_OF_UGANDA_ACCOUNT_NUMBER")
    if not account_number:
        raise ValueError("BANK_OF_UGANDA_ACCOUNT_NUMBER environment variable is required")

    pairing_data = {
        "vaultId": vault_id,
        "bankName": "Bank of Uganda",
        "swiftCode": BOU_SWIFT_CODE,
        "accountNumber": account_number,
        "branchCode": BOU_BRANCH_CODE,
        "accountType": "BUSINESS",
        "pairingMode": "BIDIRECTIONAL",
    }

    response = requests.post(
        f"{API_ENDPOINT}/api/vault/{vault_id}/pair-bank-account",
        json=pairing_data,
        headers={"Authorization": f"Bearer {jwt_token}", "Content-Type": "application/json"},
        timeout=60,
    )

    if response.status_code in [200, 201]:
        print("✅ Account paired successfully")
        return True

    print(f"⚠️ Account pairing returned: {response.status_code}")
    print(response.text)
    return False


def main():
    try:
        jwt_token = get_jwt_token()
        vault_id = create_vault(jwt_token)

        if vault_id:
            pair_account(vault_id, jwt_token)
            print("\n✅ Bank of Uganda vault pairing complete")
            print(f"Vault ID: {vault_id}")
            return True
        return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
