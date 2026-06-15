#!/usr/bin/env python3
"""
Investec Nostro Account Balance Verification
Verify 10B ZAR presence in account 50023258486 (Marjorie Mary Bingham)
"""

import requests
import json
import datetime
import os
from typing import Dict, Any


class InvestecNostroVerifier:
    def __init__(self):
        self.operation_id = (
            f"nostro-verification-{int(datetime.datetime.now().timestamp())}"
        )
        self.target_account = "50023258486"
        self.target_beneficiary = "Marjorie Mary Bingham"
        self.expected_balance = 10000000000.00  # 10B ZAR
        self.korenet_api_url = "https://api.korenet.cloud/api"
        self.korenet_token = os.getenv("KORENET_PROD_TOKEN")

    def verify_nostro_balance(self) -> Dict[str, Any]:
        """Verify 10B ZAR balance in Investec nostro account 50023258486"""

        headers = {
            "Authorization": f"Bearer {self.korenet_token}",
            "Content-Type": "application/json",
            "X-KoreNet-Client": "nostro-verifier/v1.0",
        }

        verification_payload = {
            "accountNumber": self.target_account,
            "beneficiaryName": self.target_beneficiary,
            "currency": "ZAR",
            "expectedAmount": self.expected_balance,
            "verificationType": "NOSTRO_BALANCE_CHECK",
            "bankCode": "IVESZAJJ",
        }

        try:
            print(f"🔍 Verifying Investec Nostro Account Balance")
            print(f"   Account: {self.target_account}")
            print(f"   Beneficiary: {self.target_beneficiary}")
            print(f"   Expected: ZAR {self.expected_balance:,.2f}")

            response = requests.post(
                f"{self.korenet_api_url}/investec/verify-nostro-balance",
                json=verification_payload,
                headers=headers,
                timeout=60,
            )

            if response.status_code == 200:
                result = response.json()
                current_balance = result.get("currentBalance", 0)

                print(f"✅ Nostro Balance Verification Complete")
                print(f"   Current Balance: ZAR {current_balance:,.2f}")
                print(
                    f"   Status: {'✅ SUFFICIENT' if current_balance >= self.expected_balance else '⚠️ INSUFFICIENT'}"
                )

                return {
                    "success": True,
                    "accountNumber": self.target_account,
                    "beneficiaryName": self.target_beneficiary,
                    "currentBalance": current_balance,
                    "expectedBalance": self.expected_balance,
                    "sufficient": current_balance >= self.expected_balance,
                    "timestamp": datetime.datetime.now().isoformat(),
                }
            else:
                print(f"❌ Balance verification failed: {response.status_code}")
                return {
                    "success": False,
                    "error": f"API request failed: {response.status_code}",
                }

        except Exception as e:
            print(f"❌ Error verifying nostro balance: {e}")
            return {"success": False, "error": str(e)}


def main():
    print("🏦 Investec Nostro Account Balance Verification")
    print("=" * 60)

    verifier = InvestecNostroVerifier()
    result = verifier.verify_nostro_balance()

    if result.get("success"):
        if result.get("sufficient"):
            print("\n🎉 NOSTRO BALANCE VERIFICATION SUCCESSFUL!")
            print("✅ 10B ZAR confirmed in Investec nostro account 50023258486")
        else:
            print("\n⚠️ INSUFFICIENT BALANCE DETECTED")
            print(f"❌ Expected: ZAR {result.get('expectedBalance', 0):,.2f}")
            print(f"❌ Current: ZAR {result.get('currentBalance', 0):,.2f}")
    else:
        print(f"\n❌ VERIFICATION FAILED: {result.get('error')}")


if __name__ == "__main__":
    main()
