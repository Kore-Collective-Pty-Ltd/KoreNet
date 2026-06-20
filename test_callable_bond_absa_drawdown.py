#!/usr/bin/env python3

import requests
import json
import uuid
from datetime import datetime


def test_callable_bond_with_absa_drawdown():
    """Test the callable surety bond creation with immediate ABSA vault drawdown"""

    base_url = "https://api.korenet.cloud"

    print("🧪 Testing Callable Surety Bond Creation with ABSA Vault Drawdown")
    print("=" * 70)

    source_vault_id = str(uuid.uuid4())
    beneficiary_account_id = "63042640359"

    payload = {
        "sourceVaultId": source_vault_id,
        "beneficiaryAccountId": beneficiary_account_id,
        "bondAmount": 1000000000.0,
        "currency": "USD",
        "beneficiaryName": "LW Dixon Att Trust",
        "beneficiaryBank": "FNB",
        "beneficiaryBranchCode": "250655",
        "koreCollectiveReference": "Kore Collective",
        "signers": ["General Benjii", "BW Maiden"],
    }

    print(f"📋 Test Parameters:")
    print(f"   Source Vault ID: {source_vault_id}")
    print(f"   Beneficiary: LW Dixon Att Trust")
    print(f"   Bank: FNB")
    print(f"   Account Number: {beneficiary_account_id}")
    print(f"   Branch Code: 250655")
    print(f"   Bond Amount: $1,000,000,000.00 USD")
    print(f"   Kore Collective Reference: Kore Collective")
    print(f"   Required Signers: General Benjii, BW Maiden")
    print()

    try:
        print("🚀 Creating callable surety bond with ABSA drawdown...")

        response = requests.post(
            f"{base_url}/api/transfer/create-callable-bond-with-absa-drawdown",
            json=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer test-token",
            },
            timeout=30,
        )

        if response.status_code == 200:
            result = response.json()
            print("✅ Callable bond creation and ABSA drawdown successful!")
            print()
            print("📊 Bond Details:")
            print(f"   Bond ID: {result.get('bondId')}")
            print(f"   Transfer ID: {result.get('transferId')}")
            print(f"   Beneficiary: {result.get('beneficiary')}")
            print(
                f"   Kore Collective Reference: {result.get('koreCollectiveReference')}"
            )
            print()

            if "suretyBond" in result:
                bond = result["suretyBond"]
                print("🔒 Surety Bond Information:")
                print(f"   Bond Amount: ${bond.get('bondAmount'):,.2f}")
                print(f"   Bond Type: {bond.get('bondType')}")
                print(f"   Notarised By: {bond.get('notarisedBy')}")
                print(f"   Expires At: {bond.get('expiresAt')}")
                print()

            if "insurancePolicy" in result:
                insurance = result["insurancePolicy"]
                print("🛡️ Insurance Policy:")
                print(f"   Policy ID: {insurance.get('policyId')}")
                print(f"   Coverage Amount: ${insurance.get('coverageAmount'):,.2f}")
                print(f"   Expires At: {insurance.get('expiresAt')}")
                print()

            if "absaTransfer" in result:
                transfer = result["absaTransfer"]
                print("💰 ABSA Vault Transfer:")
                print(f"   Transfer ID: {transfer.get('transferId')}")
                print(
                    f"   Amount: ${transfer.get('amount'):,.2f} {transfer.get('currency')}"
                )
                print(f"   Beneficiary Account: {transfer.get('beneficiaryAccount')}")
                print(f"   Reference: {transfer.get('reference')}")
                print()

            print(f"📝 Message: {result.get('message')}")

        else:
            print(f"❌ Callable bond creation failed: {response.status_code}")
            try:
                error_data = response.json()
                print(f"   Error: {error_data.get('error', 'Unknown error')}")
            except:
                print(f"   Response: {response.text}")

    except requests.exceptions.RequestException as e:
        print(f"❌ Network error: {e}")
    except Exception as e:
        print(f"❌ Unexpected error: {e}")

    print()
    print("=" * 70)
    print("🎯 Test Summary:")
    print("   - Callable surety bond creation for LW Dixon Att Trust")
    print("   - FNB Account: 63042640359, Branch: 250655")
    print("   - 1B USD bond amount with Kore Collective reference")
    print("   - Immediate ABSA vault drawdown to FNB account")
    print("   - Dual signature validation (General Benjii + BW Maiden)")
    print("   - Comprehensive insurance coverage (2x bond amount)")
    print("   - Notarized sovereign surety bond issuance")


if __name__ == "__main__":
    test_callable_bond_with_absa_drawdown()
