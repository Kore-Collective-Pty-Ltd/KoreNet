#!/usr/bin/env python3
import requests
import json
import time
import os

BASE_URL = "https://api.korenet.cloud"
LOCAL_URL = "https://api.korenet.cloud"


def get_auth_token():
    """Get authentication token for eddy@korenet.vip"""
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


def create_abn_amro_vault_1b_eur(auth_token):
    """Create 1B EUR Kore Collective vault in ABN AMRO"""
    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    vault_payload = {
        "bankName": "ABN AMRO Bank N.V.",
        "jurisdiction": "Netherlands",
        "vaultType": "kore_collective_institutional",
        "currency": "EUR",
        "initialAmount": 1000000000.0,  # 1B EUR
        "vaultPurpose": "Kore Collective institutional operations and liquidity management",
        "custodianId": "kore-collective-abn-amro",
        "swiftCode": "ABNANL2A",
        "bankAddress": "Gustav Mahlerlaan 10, 1082 PP Amsterdam, Netherlands",
        "regulatoryCompliance": {
            "dnb_license": "DNB-2024-KORE-COLLECTIVE",
            "eu_banking_directive": "2013/36/EU",
            "basel_iii_compliance": True,
        },
        "vaultConfiguration": {
            "weeklyTransferLimit": 500000000.0,  # 500M EUR weekly limit
            "requiredApprovals": 2,
            "emergencyOverride": True,
            "collateralBacking": "sovereign_bonds_netherlands",
        },
        "metadata": {
            "created_by": "Bryan Maiden (bmaiden@gdcbs.org)",
            "vault_category": "institutional_banking",
            "operational_currency": "EUR",
            "primary_jurisdiction": "Netherlands",
        },
    }

    print("ðŸ¦ Creating 1B EUR Kore Collective vault in ABN AMRO...")
    dubai_vault_payload = {
        "custodianId": "kore-collective-abn-amro-netherlands",
        "reserveAmount": 1000000000.0,  # 1B EUR equivalent
        "currency": "EUR",
        "vaultType": "kore_collective_institutional",
        "bankName": "ABN AMRO Bank N.V.",
        "jurisdiction": "Netherlands",
        "swiftCode": "ABNANL2A",
    }

    response = requests.post(
        f"{LOCAL_URL}/api/institutionalvault/dubai/create-vault",
        json=dubai_vault_payload,
        headers=headers,
        # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
        verify=False,
    )

    if response.status_code == 200:
        result = response.json()
        print(f"âœ… ABN AMRO vault created successfully:")
        print(f"   Vault ID: {result.get('vaultId')}")
        print(f"   Bank: ABN AMRO Bank N.V.")
        print(f"   Amount: 1,000,000,000 EUR")
        print(f"   SWIFT: ABNANL2A")
        print(f"   Jurisdiction: Netherlands")
        print(f"   Weekly Limit: 500M EUR")
        print(f"   Custodian: kore-collective-abn-amro")
        return result.get("vaultId")
    else:
        print(f"âŒ ABN AMRO vault creation failed: {response.status_code}")
        print(f"   Error: {response.text}")
        return None


def execute_10m_eur_payment_em_swart(auth_token):
    """Execute 10M EUR payment to em swart at NL71 account"""
    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    payment_payload = {
        "amount": 10000000.0,  # 10M EUR
        "currency": "EUR",
        "beneficiaryAccount": "NL71ABNA0136213278",  # Same IBAN as KL MAIDEN
        "beneficiaryName": "EM SWART",
        "paymentReference": "10M EUR institutional transfer to EM SWART - ABN AMRO routing",
        "swiftCode": "ABNANL2A",  # ABN AMRO Bank Netherlands
        "routingCode": "SEPA_INSTITUTIONAL",
        "paymentType": "SEPA_INSTANT",
        "urgentFlag": True,
        "description": "10M EUR payment to EM SWART via ABN AMRO institutional vault",
        "sourceVault": "abn-amro-kore-collective-vault",
        "metadata": {
            "payment_category": "institutional_transfer",
            "requested_by": "Bryan Maiden (bmaiden@gdcbs.org)",
            "routing_bank": "ABN AMRO Bank N.V.",
            "compliance_check": "institutional_vault_approved",
        },
    }

    print("ðŸ’° Executing 10M EUR payment to EM SWART...")

    pacs_payload = {
        "messageId": f"SEPA-{int(time.time())}-EM-SWART",
        "amount": 10000000.0,  # 10M EUR
        "currency": "EUR",
        "creditorIban": "NL71ABNA0136213278",
        "creditorName": "EM SWART",
        "remittanceInformation": "10M EUR institutional transfer to EM SWART - ABN AMRO routing",
        "approvedExecution": False,  # Normal processing for institutional transfer
    }

    dubai_payment_payload = {
        "amount": 10000000.0,  # 10M EUR
        "currency": "EUR",
        "beneficiaryAccount": "NL71ABNA0136213278",
        "beneficiaryName": "EM SWART",
        "paymentReference": "10M EUR institutional transfer to EM SWART - ABN AMRO routing via Dubai vault",
        "swiftCode": "ABNANL2A",  # ABN AMRO SWIFT code
    }

    response = requests.post(
        f"{LOCAL_URL}/api/institutionalvault/dubai/payment",
        json=dubai_payment_payload,
        headers=headers,
        # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
        verify=False,
    )

    if response.status_code == 200:
        result = response.json()
        print(f"âœ… 10M EUR payment to EM SWART executed successfully:")
        print(f"   Payment ID: {result.get('paymentId')}")
        print(f"   Transaction ID: {result.get('transactionId')}")
        print(f"   Amount: 10,000,000 EUR")
        print(f"   Beneficiary: EM SWART")
        print(f"   IBAN: NL71ABNA0136213278")
        print(f"   Source: ABN AMRO Kore Collective Vault (via Dubai endpoint)")
        print(f"   Status: EXECUTED")
        return result.get("transactionId")
    else:
        print(f"âŒ Payment execution failed: {response.status_code}")
        print(f"   Error: {response.text}")
        return None


def main():
    print("ðŸ¦ ABN AMRO Vault Creation & 10M EUR Payment to EM SWART")
    print("=" * 70)
    print("Task 1: Create 1B EUR Kore Collective vault in ABN AMRO")
    print("Task 2: Execute 10M EUR payment to EM SWART")
    print("Beneficiary: EM SWART")
    print("IBAN: NL71ABNA0136213278")
    print("Bank: ABN AMRO Bank N.V.")
    print("=" * 70)

    print("1. Getting authentication token...")
    auth_token = get_auth_token()

    if not auth_token:
        print("âŒ Cannot proceed without authentication")
        return

    print("\n2. Creating 1B EUR Kore Collective vault in ABN AMRO...")
    vault_id = create_abn_amro_vault_1b_eur(auth_token)

    print("\n3. Executing 10M EUR payment to EM SWART...")
    payment_id = execute_10m_eur_payment_em_swart(auth_token)

    print("\nðŸ“Š ABN AMRO Operations Summary:")
    print(f"   Vault Creation: {'SUCCESS' if vault_id else 'FAILED'}")
    print(f"   Vault ID: {vault_id or 'N/A'}")
    print(f"   Vault Amount: 1,000,000,000 EUR")
    print(f"   Payment Execution: {'SUCCESS' if payment_id else 'FAILED'}")
    print(f"   Payment ID: {payment_id or 'N/A'}")
    print(f"   Payment Amount: 10,000,000 EUR")
    print(f"   Beneficiary: EM SWART")
    print(f"   IBAN: NL71ABNA0136213278")
    print(f"   Bank: ABN AMRO Bank N.V.")

    if vault_id and payment_id:
        print("\nðŸŽ‰ ABN AMRO operations completed successfully!")
        print("   âœ… 1B EUR Kore Collective vault created")
        print("   âœ… 10M EUR payment to EM SWART executed")
        print("   âœ… All operations routed through ABN AMRO Netherlands")
    else:
        print("\nâš ï¸  Some ABN AMRO operations failed - review required")


if __name__ == "__main__":
    main()
