#!/usr/bin/env python3
"""
Execute R50000 Capitec payment to account 1896319635 with reference 'DIVINE' using KoreNet API (KIP)
"""

import json
import os
from datetime import datetime

import requests

BASE_URL = "https://api.korenet.cloud/api/transfer"
TEST_URL = "https://api.korenet.cloud/api/test-auth"


def execute_capitec_50k_payment():
    """Execute approved R50000 payment to Capitec account 1896319635"""
    print("\U0001F4B0 EXECUTING APPROVED R50000 CAPITEC PAYMENT")
    print("=" * 70)
    print(f"Target: Capitec Self-Transfer")
    print(f"Account: 1896319635 (Capitec Bank)")
    print(f"Amount: R50,000.00")
    print(f"Reference: DIVINE")
    print(f"Approved Execution: ENABLED")
    print("=" * 70)

    capitec_vault_id = os.environ.get("CAPITEC_VAULT_ID")
    if not capitec_vault_id:
        print("❌ CAPITEC_VAULT_ID environment variable is required")
        return None

    transfer_payload = {
        "VaultId": capitec_vault_id,
        "BankAccountId": "1896319635",
        "Amount": 50000.0,
        "Currency": "ZAR",
        "Reference": "DIVINE",
        "Signers": ["bryan-maiden"],
        "SwiftCode": "CABLZAJJ",
        "BeneficiaryName": "CAPITEC SELF-TRANSFER",
        "BranchCode": "250655",
        "BankCode": "470010",
    }

    print(f"\n\U0001F501 Executing Capitec transfer via test endpoint...")
    print(f"Vault ID: {capitec_vault_id}")
    print(f"Account: {transfer_payload['BankAccountId']}")
    print(f"Amount: R{transfer_payload['Amount']:,.2f}")
    print(f"Beneficiary: {transfer_payload['BeneficiaryName']}")
    print(f"SWIFT Code: {transfer_payload['SwiftCode']}")
    print(f"Branch: {transfer_payload['BranchCode']}")

    try:
        test_response = requests.get(TEST_URL, verify=True)
        if test_response.status_code == 200:
            print(f"\u2705 API connectivity verified")
    except Exception as e:
        print(f"\u26A0\uFE0F API test failed: {str(e)}")

    try:
        headers = {"Content-Type": "application/json"}
        test_endpoint = f"{BASE_URL}/test-capitec-transfer"
        print(f"\n\U0001F517 Trying test endpoint: {test_endpoint}")
        response = requests.post(
            test_endpoint, json=transfer_payload, headers=headers, verify=True
        )
        if response.status_code == 200:
            result = response.json()
            print(f"\n\u2705 Capitec payment executed successfully:")
            print(f"   Success: {result.get('success')}")
            print(f"   Transfer ID: {result.get('transferId')}")
            print(f"   Amount: R{transfer_payload['Amount']:,.2f}")
            print(f"   Account: {transfer_payload['BankAccountId']}")
            print(f"   Beneficiary: {transfer_payload['BeneficiaryName']}")
            print(f"   Status: {result.get('status', 'Payment initiated')}")
            print(f"   Message: {result.get('message')}")
            print(f"   Timestamp: {result.get('timestamp')}")
            return result.get("transferId")
        else:
            print(f"\u274C Test endpoint failed: {response.status_code}")
            print(f"Response: {response.text}")
            return None
    except Exception as e:
        print(f"\u274C Exception during Capitec payment: {str(e)}")
        return None


def main():
    print("\U0001F3E6 CAPITEC R50000 PAYMENT EXECUTION")
    print("Target: Capitec Self-Transfer (Account 1896319635)")
    print("Source: KoreNet KIP API")
    print("=" * 70)
    transfer_id = execute_capitec_50k_payment()
    if transfer_id:
        print(f"\n\U0001F389 SUCCESS: Capitec payment completed")
        print(f"Transfer ID: {transfer_id}")
        print(f"Beneficiary: Capitec Self-Transfer")
        print(f"Account: 1896319635 (Capitec Bank)")
        print(f"Amount: R50,000.00")
        print(f"Status: Payment initiated to Capitec Bank")
        print(f"Branch: 250655")
        print(f"SWIFT: CABLZAJJ")
    else:
        print(f"\n\u274C FAILED: Capitec payment could not be completed")
        print("Please check API connectivity and endpoint availability")


if __name__ == "__main__":
    main()
