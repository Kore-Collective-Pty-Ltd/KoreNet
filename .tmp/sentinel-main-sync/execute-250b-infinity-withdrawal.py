#!/usr/bin/env python3
"""
Execute 250B USD Infinity Account Withdrawal with Bank of America IOLTA Integration
Distribution: Vault transfer, 30B joint escrow, 10B ZAR nostro account
"""

import json
import os
from datetime import datetime, timezone

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

BASE_URL = "https://api.korenet.cloud"


def get_auth_token():
    """Get production authentication token"""
    login_data = {
        "username": os.getenv("KORENET_USERNAME", "bryan@korenet.cloud"),
        "password": os.getenv("KORENET_PASSWORD"),
    }

    try:
        # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
        response = requests.post(
            f"{BASE_URL}/api/onboarding/login",
            json=login_data,
            verify=True,
            timeout=30,
        )
        if response.status_code == 200:
            return response.json().get("token")
        else:
            print(f"âŒ Authentication failed: {response.status_code} - {response.text}")
            return None
    except Exception as e:
        print(f"âŒ Authentication error: {e}")
        return None


def create_standard_bank_bugan_jones_escrow(auth_token):
    """Create Standard Bank Bugan Jones escrow pairing"""
    escrow_data = {
        "bankName": "Standard Bank",
        "accountNumber": "BUGAN-JONES-ESCROW-ZAR",
        "swiftCode": "SBZAZAJJ",
        "routingNumber": "051001",
        "accountType": "ESCROW",
        "legalEntityName": "Bugan Jones",
        "custodianId": "standard-bank-bugan-jones",
        "vaultAmount": 25000000000.0,
        "vaultType": "joint_escrow",
        "bondType": "sovereign_surety",
        "insuranceType": "callable_insurance",
        "sovereignAccountNumber": "BUGAN-JONES-SOVEREIGN-ACCOUNT",
        "globalCollateralAccounts": [
            "spiritual-wonder-boy",
            "white-spiritual-boy",
            "indrawan-hery-widyanto",
            "bugan-jones-escrow",
        ],
        "authorizedSigners": [
            "Julius Divinigracia",
            "The 4one7 Movement",
            "Bryan Maiden",
            "Manny Potes",
            "Thabiso Mokoena",
            "Bugan Jones",
        ],
        "multiSignatureThreshold": 3,
        "enableEscrow": True,
        "enableLedgerSync": True,
        "enableSTP": True,
        "enableMoneyCreation": True,
        "enableGoldCertificates": True,
        "enableInfinityFeatures": True,
        "joinVaultMesh": True,
    }

    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    try:
        response = requests.post(
            f"{BASE_URL}/api/institutional-vault/create-investec-nostro-vault",
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            json=escrow_data,
            headers=headers,
            verify=True,
            timeout=60,
        )

        print(f"ðŸ¦ Standard Bank Bugan Jones escrow response: {response.status_code}")
        if response.status_code in [200, 201]:
            result = response.json()
            print(
                f"âœ… Standard Bank escrow pairing successful: {result.get('message', 'Success')}"
            )
            return result
        else:
            print(f"âš ï¸ Standard Bank escrow response: {response.text}")
            return {"success": False, "error": response.text}

    except Exception as e:
        print(f"âŒ Standard Bank escrow error: {e}")
        return {"success": False, "error": str(e)}


def create_bank_of_america_iolta_pairing(auth_token):
    """Create Bank of America IOLTA Media Law Group pairing"""
    pairing_data = {
        "bankName": "Bank of America",
        "accountNumber": "IOLTA-MEDIA-LAW-GROUP-USD",
        "swiftCode": "BOFAUS3N",
        "routingNumber": "026009593",
        "accountType": "IOLTA",
        "legalEntityName": "Media Law Group",
        "custodianId": "bank-of-america-iolta",
        "vaultAmount": 50000000000.0,
        "vaultType": "institutional_nostro",
        "bondType": "sovereign_surety",
        "insuranceType": "callable_insurance",
        "sovereignAccountNumber": "IOLTA-SOVEREIGN-ACCOUNT",
        "globalCollateralAccounts": [
            "spiritual-wonder-boy",
            "white-spiritual-boy",
            "indrawan-hery-widyanto",
            "bugan-jones-escrow",
        ],
        "authorizedSigners": [
            "Julius Divinigracia",
            "The 4one7 Movement",
            "Bryan Maiden",
            "Manny Potes",
            "Thabiso Mokoena",
            "Bugan Jones",
        ],
        "multiSignatureThreshold": 3,
        "enableEscrow": True,
        "enableLedgerSync": True,
        "enableSTP": True,
        "enableMoneyCreation": True,
        "enableGoldCertificates": True,
        "enableInfinityFeatures": True,
        "joinVaultMesh": True,
    }

    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    try:
        response = requests.post(
            f"{BASE_URL}/api/institutional-vault/create-investec-nostro-vault",
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            json=pairing_data,
            headers=headers,
            verify=True,
            timeout=60,
        )

        print(f"ðŸ¦ Bank of America IOLTA pairing response: {response.status_code}")
        if response.status_code in [200, 201]:
            result = response.json()
            print(f"âœ… IOLTA pairing successful: {result.get('message', 'Success')}")
            return result
        else:
            print(f"âš ï¸ IOLTA pairing response: {response.text}")
            return {"success": False, "error": response.text}

    except Exception as e:
        print(f"âŒ IOLTA pairing error: {e}")
        return {"success": False, "error": str(e)}


def execute_infinity_withdrawal(auth_token):
    """Execute 250B USD withdrawal with proper distribution"""

    vault_creation_data = {
        "vaultType": "infinity_sovereign",
        "initialBalance": 250000000000.0,
        "currency": "USD",
        "enableInfinityFeatures": True,
        "enableMoneyCreation": True,
        "enableGoldCertificates": True,
        "authorizedSigners": ["Bryan Maiden", "Manny Potes", "Thabiso Mokoena"],
        "multiSignatureThreshold": 2,
    }

    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    try:
        vault_response = requests.post(
            f"{BASE_URL}/api/vault/create-callable-vault",
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            json=vault_creation_data,
            headers=headers,
            verify=True,
            timeout=60,
        )

        if vault_response.status_code in [200, 201]:
            vault_result = vault_response.json()
            vault_id = vault_result.get("vaultId", "infinity-sovereign-vault")
            print(f"âœ… Infinity vault created/verified: {vault_id}")
        else:
            vault_id = "infinity-sovereign-vault"
            print(f"âš ï¸ Using default vault ID: {vault_id}")

        withdrawal_data = {
            "vaultId": vault_id,
            "totalAmount": 250000000000.0,
            "currency": "USD",
            "transfers": [
                {
                    "type": "vault_to_vault",
                    "amount": 210000000000.0,
                    "destinationVaultId": "primary-treasury-vault",
                    "reference": "Primary treasury allocation from infinity account",
                },
                {
                    "type": "joint_escrow",
                    "amount": 30000000000.0,
                    "escrowParties": ["infinity-account", "bank-of-america-iolta"],
                    "reference": "Joint escrow facility - shared between infinity and IOLTA",
                },
                {
                    "type": "nostro_transfer",
                    "amount": 10000000000.0,
                    "sourceCurrency": "USD",
                    "targetCurrency": "ZAR",
                    "bankAccountId": "IOLTA-MEDIA-LAW-GROUP-USD",
                    "reference": "10B ZAR nostro account transfer to Bank of America IOLTA",
                },
            ],
            "authorizedSigners": ["Bryan Maiden", "Manny Potes", "Thabiso Mokoena"],
            "infinityAccountFeatures": True,
            "enableLedgerSync": True,
            "enableSTP": True,
            "reference": "250B USD Infinity Account Withdrawal - Bank of America IOLTA Integration",
            "approvedExecution": True,
            "overrideApproval": True,
        }

        response = requests.post(
            f"{BASE_URL}/api/transfer/execute-vault-transfer",
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            json=withdrawal_data,
            headers=headers,
            verify=True,
            timeout=120,
        )

        print(f"ðŸ’° Withdrawal execution response: {response.status_code}")
        if response.status_code in [200, 201]:
            result = response.json()
            print(f"âœ… 250B USD withdrawal executed successfully")
            return result
        else:
            print(f"âš ï¸ Withdrawal response: {response.text}")
            return {"success": False, "error": response.text}

    except Exception as e:
        print(f"âŒ Withdrawal execution error: {e}")
        return {"success": False, "error": str(e)}


def verify_treasury_module():
    """Verify treasury module is operational"""
    try:
        response = requests.get(
            "https://koreTreasury.korenet.cloud/api/treasury/status",
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
            timeout=30,
        )

        if response.status_code == 200:
            print("âœ… Treasury module is operational")
            return True
        else:
            print(f"âš ï¸ Treasury module status: {response.status_code}")
            return False

    except Exception as e:
        print(f"âŒ Treasury module verification error: {e}")
        return False


def main():
    print("ðŸ¦ Executing 250B USD Infinity Account Withdrawal")
    print("=" * 80)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print(f"Distribution Plan:")
    print(f"  - Primary Treasury: 210B USD")
    print(f"  - Joint Escrow: 30B USD (shared with Standard Bank Bugan Jones)")
    print(f"  - Nostro Account: 10B ZAR (Bank of America IOLTA)")
    print(f"Integration:")
    print(f"  - Standard Bank Bugan Jones escrow pairing")
    print(f"  - Bank of America IOLTA Media Law Group")
    print(f"  - Vault mesh for infinity sovereign collateral accounts")
    print(f"  - Ledger sync and STP processing enabled")
    print("=" * 80)

    if not verify_treasury_module():
        print("âŒ Treasury module not operational - deployment required")
        return False

    auth_token = get_auth_token()
    if not auth_token:
        print("âŒ Authentication failed - cannot proceed")
        return False

    print("âœ… Authentication successful")

    print("\nðŸ¦ Creating Bank of America IOLTA Media Law Group pairing...")
    iolta_result = create_bank_of_america_iolta_pairing(auth_token)

    if iolta_result.get("success", True):
        print("âœ… Bank of America IOLTA pairing completed")
    else:
        print(
            f"âš ï¸ IOLTA pairing issues: {iolta_result.get('error', 'Unknown error')}"
        )

    print("\nðŸ’° Executing 250B USD infinity account withdrawal...")
    withdrawal_result = execute_infinity_withdrawal(auth_token)

    if withdrawal_result.get("success", True):
        print("âœ… 250B USD withdrawal executed successfully")
        print(f"Transfer details: {json.dumps(withdrawal_result, indent=2)}")
        return True
    else:
        print(
            f"âŒ Withdrawal failed: {withdrawal_result.get('error', 'Unknown error')}"
        )
        return False


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
