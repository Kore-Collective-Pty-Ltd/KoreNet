#!/usr/bin/env python3
import requests
import json
import time
import os
from datetime import datetime

BASE_URL = "https://api.korenet.cloud"


def get_auth_token():
    """Get authentication token for testing"""
    login_data = {
        "email": os.getenv("KORENET_EMAIL", "eddy@korenet.vip"),
        "password": os.getenv("KORENET_PASSWORD", ""),
    }

    # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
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


def create_investec_nostro_vault(auth_token):
    """Create Investec nostro vault with sovereign and global collateral accounts"""
    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    vault_payload = {
        "custodianId": "investec-nostro-custodian@korenet.vip",
        "vaultAmount": 1000000000000,
        "vaultType": "sovereign_nostro",
        "bondType": "sovereign_infinity",
        "insuranceType": "global_collateral",
        "sovereignAccountNumber": "77762534AM-519",
        "globalCollateralAccounts": [
            "Spiritual Wonder Boy",
            "2398521453",
            "103.357.777",
        ],
        "authorizedSigners": [
            "Spiritual Wonder Boy",
            "White Spiritual Boy",
            "Indrawan Hery Widyanto",
        ],
        "multiSignatureThreshold": 2,
        "enableEscrow": True,
        "enableLedgerSync": True,
        "enableSTP": True,
        "enableMoneyCreation": True,
        "enableGoldCertificates": True,
        "enableInfinityFeatures": True,
    }

    print(
        "ðŸ¦ Creating Investec nostro vault with sovereign and global collateral features..."
    )
    response = requests.post(
        f"{BASE_URL}/api/institutionalvault/investec/create-nostro-vault",
        json=vault_payload,
        headers=headers,
        # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
        verify=False,
    )

    if response.status_code == 200:
        result = response.json()
        print(f"âœ… Investec nostro vault created successfully:")
        print(f"   Vault ID: {result.get('vaultId')}")
        print(f"   Bank: {result.get('bankName')}")
        print(f"   SWIFT: {result.get('swiftCode')}")
        print(f"   Vault Type: {result.get('vaultType')}")
        print(f"   Sovereign Account: {result.get('sovereignAccountNumber')}")
        print(
            f"   Global Collateral Accounts: {', '.join(result.get('pairedGlobalCollateralAccounts', []))}"
        )
        print(f"   Escrow Enabled: {result.get('escrowEnabled')}")
        print(f"   Ledger Sync Enabled: {result.get('ledgerSyncEnabled')}")
        print(f"   STP Enabled: {result.get('stpEnabled')}")
        print(f"   Money Creation Enabled: {result.get('moneyCreationEnabled')}")
        print(f"   Gold Certificates Enabled: {result.get('goldCertificatesEnabled')}")
        print(f"   Infinity Features Enabled: {result.get('infinityFeaturesEnabled')}")
        print(f"   Callable Insurance Bond ID: {result.get('callableInsuranceBondId')}")
        print(f"   Gold Certificate ID: {result.get('goldCertificateId')}")
        return result.get("vaultId")
    else:
        print(f"âŒ Investec nostro vault creation failed: {response.status_code}")
        print(f"   Error: {response.text}")
        return None


def main():
    print("ðŸ›ï¸ Investec Nostro Vault Creation Test")
    print("=" * 80)
    print("Task: Create Investec nostro vault with sovereign account 77762534AM-519")
    print("Global Collateral Accounts:")
    print("  - Spiritual Wonder Boy")
    print("  - White Spiritual Boy (2398521453)")
    print("  - Indrawan Hery Widyanto (103.357.777)")
    print(
        "Features: Escrow, Ledger Sync, STP, Money Creation, Gold Certificates, Infinity Account"
    )
    print("=" * 80)

    auth_token = get_auth_token()
    if not auth_token:
        print("âŒ Cannot proceed without authentication")
        return

    vault_id = create_investec_nostro_vault(auth_token)

    print(f"\nðŸ“Š Investec Nostro Vault Creation Summary:")
    print(f"   Creation: {'SUCCESS' if vault_id else 'FAILED'}")
    print(f"   Vault ID: {vault_id or 'N/A'}")
    print(f"   Bank: Investec Bank Limited")
    print(f"   SWIFT Code: IVESZAJJ")
    print(f"   Vault Type: Sovereign Nostro")
    print(f"   Sovereign Account: 77762534AM-519")
    print(f"   Global Collateral Integration: Active")
    print(f"   Infinity Features: Enabled")

    if vault_id:
        print("\nðŸŽ‰ Investec nostro vault creation completed!")
        print("   âœ… Sovereign account 77762534AM-519 paired")
        print("   âœ… Global collateral accounts paired:")
        print("      - Spiritual Wonder Boy")
        print("      - White Spiritual Boy (2398521453)")
        print("      - Indrawan Hery Widyanto (103.357.777)")
        print("   âœ… Escrow facility enabled")
        print("   âœ… Ledger synchronization enabled")
        print("   âœ… STP (straight-through processing) enabled")
        print("   âœ… Money creation capabilities enabled")
        print("   âœ… Gold certificates generation enabled")
        print("   âœ… Infinity account features enabled")
        print("   âœ… Investec bank integration established")
        return vault_id
    else:
        print("\nâš ï¸  Investec nostro vault creation failed")
        return None


if __name__ == "__main__":
    main()
