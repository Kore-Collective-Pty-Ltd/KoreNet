#!/usr/bin/env python3
"""
Test callable vault creation with automatic insurance and sovereign surety bonds
"""

import requests
import json
import jwt
import base64
import os
from datetime import datetime, timedelta, timezone


def test_callable_vault_insurance():
    """Test callable vault creation with insurance wrapper and sovereign surety"""

    print("🏛️ CALLABLE VAULT INSURANCE TEST")
    print("=" * 60)

    # W26: JWT signing secret from env / Key Vault only — no literal.
    jwt_secret_b64 = os.getenv("JWT_SECRET_KEY") or os.getenv("KORENET_JWT_SECRET") or os.getenv("JWT_SECRET")
    if not jwt_secret_b64:
        raise RuntimeError("JWT_SECRET_KEY / KORENET_JWT_SECRET env var is required (W26)")
    jwt_secret = base64.b64decode(jwt_secret_b64)

    payload = {
        "sub": "vault-owner-bryan-maiden",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
        "iat": int(datetime.now(timezone.utc).timestamp()),
        "name": "Bryan Maiden",
        "role": "vault_owner",
        "vault_access": "callable_sovereign",
    }

    token = jwt.encode(payload, jwt_secret, algorithm="HS256")

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}",
        "User-Agent": "KoreNet-CallableVault-Test/1.0",
    }

    vault_request = {
        "custodianId": "barclays-institutional-custody",
        "vaultAmount": 10000000.00,
        "vaultPurpose": "sovereign_treasury_operations",
        "additionalRequirements": {
            "insuranceCoverage": "comprehensive",
            "suretyBondType": "sovereign_grade",
            "notarisationLevel": "supreme_court",
        },
    }

    print("🏦 Creating callable vault with insurance...")
    print(f"Amount: ${vault_request['vaultAmount']:,.2f}")
    print(f"Custodian: {vault_request['custodianId']}")

    response = requests.post(
        "https://api.korenet.cloud/api/onboarding/create-callable-vault",
        json=vault_request,
        headers=headers,
    )

    print(f"\nVault Creation Status: {response.status_code}")

    if response.status_code == 200:
        vault_data = response.json()
        print("✅ Callable vault created successfully!")
        print(f"Vault ID: {vault_data.get('vaultId')}")

        insurance_policy = vault_data.get("insurancePolicy", {})
        print(f"\n📋 Insurance Policy:")
        print(f"  Policy ID: {insurance_policy.get('policyId')}")
        print(f"  Coverage: ${insurance_policy.get('coverageAmount'):,.2f}")
        print(f"  Expires: {insurance_policy.get('expiresAt')}")

        surety_bond = vault_data.get("suretyBond", {})
        print(f"\n🏛️ Sovereign Surety Bond:")
        print(f"  Bond ID: {surety_bond.get('bondId')}")
        print(f"  Bond Amount: ${surety_bond.get('bondAmount'):,.2f}")
        print(f"  Notarised By: {surety_bond.get('notarisedBy')}")
        print(f"  Expires: {surety_bond.get('expiresAt')}")

        print(f"\n💬 Message: {vault_data.get('message')}")
    else:
        print(f"❌ Vault creation failed: {response.text}")

    print("\n" + "=" * 60)


if __name__ == "__main__":
    test_callable_vault_insurance()
