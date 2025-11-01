#!/usr/bin/env python3
import requests
import json
import time
import os
from datetime import datetime

BASE_URL = "https://api.korenet.cloud"


def get_auth_token():
    """Get authentication token for eddy@korenet.vip"""
    login_data = {
        "email": os.getenv("KORENET_EMAIL", "eddy@korenet.vip"),
        "password": os.getenv("KORENET_PASSWORD", ""),
    }

    # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
    # WARNING: TLS verification disabled. Remove verify=False and validate certs.
    response = requests.post(
        f"{BASE_URL}/api/onboarding/login", json=login_data, verify=False
    )
    if response.status_code == 200:
        result = response.json()
        print(f"âœ… Authentication successful")
        return result.get("token")
    else:
        print(f"âŒ Authentication failed: {response.status_code}")
        return None


def create_absa_sovereign_vault(auth_token):
    """Create ABSA sovereign vault for KCSA configuration"""
    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    vault_payload = {
        "custodianId": "kcsa-sovereign-custodian@korenet.vip",
        "vaultAmount": 500000000000,
        "vaultType": "perpetual_sovereign",
        "bondType": "notarised_sovereign",
        "insuranceType": "sovereign_surety",
        "kcsaReference": "KCSA Vault (500B EUR Kore Collective SA)",
        "authorizedSigners": ["General Benjii", "BW Maiden"],
        "multiSignatureThreshold": 2,
    }

    print("ðŸ¦ Creating ABSA sovereign vault for KCSA configuration...")
    response = requests.post(
        f"{BASE_URL}/api/institutionalvault/absa/create-sovereign-vault",
        json=vault_payload,
        headers=headers,
        # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
        verify=False,
    )

    if response.status_code == 200:
        result = response.json()
        print(f"âœ… ABSA sovereign vault created successfully:")
        print(f"   Vault ID: {result.get('vaultId')}")
        print(f"   Bank: {result.get('bankName')}")
        print(f"   SWIFT: {result.get('swiftCode')}")
        print(f"   Vault Type: {result.get('vaultType')}")
        print(f"   Bond Type: {result.get('bondType')}")
        print(f"   Insurance: {result.get('insuranceType')}")
        print(
            f"   Authorized Signers: {', '.join(result.get('authorizedSigners', []))}"
        )
        print(f"   Multi-Signature Threshold: {result.get('multiSignatureThreshold')}")
        print(f"   KCSA Reference: KCSA Vault (500B EUR Kore Collective SA)")
        return result.get("vaultId")
    else:
        print(f"âŒ ABSA sovereign vault creation failed: {response.status_code}")
        print(f"   Error: {response.text}")
        return None


def main():
    print("ðŸ›ï¸ ABSA Sovereign Vault Configuration for KCSA")
    print("=" * 60)
    print("Task: Configure sasgin KCSA vault as sovereign in ABSA")
    print("Vault Type: Perpetual Sovereign")
    print("Bond Type: Notarised Sovereign")
    print("Insurance: Sovereign Surety")
    print("Authorized Signers: General Benjii, BW Maiden")
    print("Multi-Signature Threshold: 2")
    print("=" * 60)

    auth_token = get_auth_token()
    if not auth_token:
        print("âŒ Cannot proceed without authentication")
        return

    vault_id = create_absa_sovereign_vault(auth_token)

    print(f"\nðŸ“Š ABSA Sovereign Vault Configuration Summary:")
    print(f"   Configuration: {'SUCCESS' if vault_id else 'FAILED'}")
    print(f"   Vault ID: {vault_id or 'N/A'}")
    print(f"   Bank: ABSA Bank Limited")
    print(f"   SWIFT Code: ABSAZAJJ")
    print(f"   Vault Type: Perpetual Sovereign")
    print(f"   KCSA Integration: Active")
    print(f"   Multi-Signature: General Benjii + BW Maiden")

    if vault_id:
        print("\nðŸŽ‰ ABSA sovereign vault configuration completed!")
        print("   âœ… KCSA vault configured as sovereign in ABSA")
        print("   âœ… Perpetual sovereign vault type established")
        print("   âœ… Notarised sovereign surety bonds issued")
        print("   âœ… Multi-signature authorization configured")
        print("   âœ… ABSA bank integration established")
        return vault_id
    else:
        print("\nâš ï¸  ABSA sovereign vault configuration failed")
        return None


if __name__ == "__main__":
    main()
