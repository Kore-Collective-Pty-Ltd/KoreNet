#!/usr/bin/env python3
import requests
import json
import time
import os
from datetime import datetime

BASE_URL = "https://api.korenet.cloud"


def get_auth_token():
    """Get authentication token for production"""
    login_data = {
        "email": os.getenv("KORENET_EMAIL", "eddy@korenet.vip"),
        "password": os.getenv("KORENET_PASSWORD", ""),
    }

    try:
        # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
        response = requests.post(
            f"{BASE_URL}/api/onboarding/login", json=login_data, verify=False
        )
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Authentication successful")
            return result.get("token")
        else:
            print(f"❌ Authentication failed: {response.status_code}")
            print(f"   Response: {response.text}")

            vip_login_data = {
                "email": "eddy@korenet.vip",
                "password": os.getenv("KORENET_VIP_PASSWORD", ""),
                "loginType": "vip",
            }

            # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
            vip_response = requests.post(
                f"{BASE_URL}/api/onboarding/vip-login",
                json=vip_login_data,
                verify=False,
            )
            if vip_response.status_code == 200:
                vip_result = vip_response.json()
                print(f"✅ VIP Authentication successful")
                return vip_result.get("token")
            else:
                print(f"❌ VIP Authentication also failed: {vip_response.status_code}")
                return None
    except Exception as e:
        print(f"❌ Authentication error: {str(e)}")
        return None


def create_sovereign_collateral_vault(auth_token):
    """Create sovereign infinity global collateral vault with shared ownership"""
    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    vault_payload = {
        "custodianId": "julius-divinigracia-4one7-movement@korenet.vip",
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
            "Julius Divinigracia",
            "The 4one7 Movement NPO",
            "Manny Potes",
            "Bryan Maiden",
            "Thabiso Mokoena",
        ],
        "multiSignatureThreshold": 3,
        "enableEscrow": True,
        "enableLedgerSync": True,
        "enableSTP": True,
        "enableMoneyCreation": True,
        "enableGoldCertificates": True,
        "enableInfinityFeatures": True,
    }

    print(
        "ðŸ¦ Creating sovereign infinity global collateral vault with shared ownership..."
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
        print(f"âœ… Sovereign collateral vault created successfully:")
        print(f"   Vault ID: {result.get('vaultId')}")
        print(
            f"   Shared Ownership: Julius Divinigracia & #NotOnMyF!@kingContinent (#NOMFC) [registered: The 4one7 Movement NPO]"
        )
        print(f"   Bank: {result.get('bankName')}")
        print(f"   SWIFT: {result.get('swiftCode')}")
        print(f"   Vault Type: {result.get('vaultType')}")
        print(f"   Sovereign Account: {result.get('sovereignAccountNumber')}")
        print(
            f"   Global Collateral Accounts: {', '.join(result.get('pairedGlobalCollateralAccounts', []))}"
        )
        print(
            f"   Authorized Signers: {', '.join(result.get('authorizedSigners', []))}"
        )
        print(f"   Multi-Signature Threshold: {result.get('multiSignatureThreshold')}")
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
        print(f"âŒ Sovereign collateral vault creation failed: {response.status_code}")
        print(f"   Error: {response.text}")
        return None


def main():
    print("ðŸ›ï¸ Sovereign Infinity Global Collateral Account Pairing")
    print("=" * 80)
    print(
        "Task: Create shared vault ownership between Julius Divinigracia & #NotOnMyF!@kingContinent (#NOMFC) [registered: The 4one7 Movement NPO]"
    )
    print("Global Collateral Account Holders:")
    print("  - Spiritual Wonder Boy")
    print("  - White Spiritual Boy (2398521453)")
    print("  - Indrawan Hery Widyanto (103.357.777)")
    print("Authority: Manny Potes, Bryan Maiden, Thabiso Mokoena")
    print(
        "Features: Shared Escrow, Nostro Linking, Infinity Account, Gold Certificates"
    )
    print("=" * 80)

    auth_token = get_auth_token()
    if not auth_token:
        print("âŒ Cannot proceed without authentication")
        return

    vault_id = create_sovereign_collateral_vault(auth_token)

    print(f"\nðŸ“Š Sovereign Collateral Account Pairing Summary:")
    print(f"   Creation: {'SUCCESS' if vault_id else 'FAILED'}")
    print(f"   Vault ID: {vault_id or 'N/A'}")
    print(
        f"   Shared Ownership: Julius Divinigracia & #NotOnMyF!@kingContinent (#NOMFC) [registered: The 4one7 Movement NPO]"
    )
    print(f"   Bank: Investec Bank Limited")
    print(f"   SWIFT Code: IVESZAJJ")
    print(f"   Vault Type: Sovereign Nostro with Infinity Features")
    print(f"   Sovereign Account: 77762534AM-519")
    print(f"   Global Collateral Integration: Active")
    print(f"   Shared Escrow Facility: Enabled")

    if vault_id:
        print("\nðŸŽ‰ Sovereign infinity global collateral account pairing completed!")
        print(
            "   âœ… Shared vault ownership established (#NOMFC branding; registered entity remains The 4one7 Movement NPO):"
        )
        print("      - Julius Divinigracia")
        print(
            "      - #NotOnMyF!@kingContinent (#NOMFC) [registered: The 4one7 Movement NPO]"
        )
        print("   âœ… Global collateral accounts paired:")
        print("      - Spiritual Wonder Boy")
        print("      - White Spiritual Boy (2398521453)")
        print("      - Indrawan Hery Widyanto (103.357.777)")
        print("   âœ… Authority structure configured:")
        print("      - Manny Potes")
        print("      - Bryan Maiden")
        print("      - Thabiso Mokoena")
        print("   âœ… Shared escrow facility enabled")
        print("   âœ… Nostro account linking established")
        print("   âœ… Infinity features activated")
        print("   âœ… Gold certificates generation enabled")
        print("   âœ… Multi-signature threshold: 3 of 8 signers")
        return vault_id
    else:
        print("\nâš ï¸  Sovereign collateral account pairing failed")
        print(
            "   Note: Authentication may be required. Set KORENET_EMAIL and KORENET_PASSWORD environment variables."
        )
        print("   Alternative: Set KORENET_VIP_PASSWORD for VIP access.")
        return None


if __name__ == "__main__":
    main()
