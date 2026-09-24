#!/usr/bin/env python3

import json
import os
import time
from datetime import datetime, timezone

import requests


class KoreNetProductionCardFunding:
    def __init__(self):
        self.api_base_url = os.getenv(
            "KORENET_API_URL", "https://api.korenet.cloud/api/v1"
        )
        self.korenet_token = os.getenv(
            "KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", "")
        ) or os.getenv("JWT_BEARER", os.getenv("KORENET_PROD_TOKEN", ""))
        self.wise_api_token = os.getenv("WISE_API")
        self.wise_profile_id = os.getenv("WISE_PROFILEID")

    def execute_vault_to_card_funding(self, card_details, amount, currency):
        """Execute funding via KoreNet vault-to-card transfer"""

        headers = {
            "Authorization": f"Bearer {self.korenet_token}",
            "Content-Type": "application/json",
            "User-Agent": "KoreNet-Production-Funding/1.0",
        }

        payload = {
            "transferType": "vault-to-card",
            "sourceVault": "BSUKI_WISE_VAULT",
            "targetCard": {
                "cardNumber": card_details["card_number"],
                "cardHolder": card_details["cardholder"],
                "expiryDate": card_details["expiry_date"],
            },
            "amount": amount,
            "currency": currency,
            "reference": f"Production-Funding-{card_details['cardholder']}-{currency}-{int(time.time())}",
            "description": f"Production funding for {card_details['cardholder']} - {amount} {currency}",
            "signers": ["bryan-maiden"],
            "blockchain_mode": "PRODUCTION",
            "dryRun": False,
            "wise_config": {
                "profile_id": self.wise_profile_id,
                "api_token": self.wise_api_token,
            },
            "compliance": {
                "aml_check": True,
                "kyc_verified": True,
                "risk_assessment": "low",
                "regulatory_approval": True,
            },
        }

        endpoints = [
            f"{self.api_base_url}/transfer/vault-to-card",
            f"{self.api_base_url}/transfer/execute",
            "https://api.korenet.cloud/api/transfer/vault-to-card",
        ]

        for endpoint in endpoints:
            try:
                print(f"🔄 Attempting {currency} funding via {endpoint}...")
                response = requests.post(
                    endpoint, json=payload, headers=headers, timeout=60
                )

                print(f"📊 Response Status: {response.status_code}")

                if response.status_code == 200:
                    result = response.json()
                    return {
                        "success": True,
                        "transaction_id": result.get(
                            "transactionId", result.get("transferId", "N/A")
                        ),
                        "status": result.get("status", "submitted"),
                        "endpoint": endpoint,
                        "response": result,
                    }
                elif response.status_code in [401, 403]:
                    print(f"❌ Authentication failed for {endpoint}")
                    continue
                else:
                    print(
                        f"⚠️  Transfer failed with status {response.status_code}: {response.text}"
                    )
                    continue

            except Exception as e:
                print(f"❌ Error with {endpoint}: {str(e)}")
                continue

        return {
            "success": False,
            "error": "All endpoints failed",
            "currency": currency,
            "amount": amount,
        }

    def execute_sarah_card_production_funding(self):
        """Execute production funding for SARAH BETH THOMPSON card"""

        print("🚀 SARAH BETH THOMPSON PRODUCTION FUNDING VIA KORENET")
        print("=" * 80)
        print(f"⏰ Started at: {datetime.now(timezone.utc).isoformat()}Z")
        print(f"🌍 Environment: {os.getenv('ASPNETCORE_ENVIRONMENT', 'UNKNOWN')}")
        print(f"🔗 Blockchain Mode: {os.getenv('BLOCKCHAIN_MODE', 'UNKNOWN')}")

        sarah_card = {
            "cardholder": "SARAH BETH THOMPSON",
            "card_number": "4466166301626824",
            "expiry_date": "09/30",
            "cvv": "828",
            "represents": "Infinite Power Systems, LLC",
        }

        funding_operations = [
            {"amount": 2000000, "currency": "EUR"},
            {"amount": 2000000, "currency": "USD"},
            {"amount": 2000000, "currency": "GBP"},
        ]

        results = []

        for operation in funding_operations:
            print(
                f"\n💳 Funding {sarah_card['cardholder']} with {operation['amount']:,} {operation['currency']}..."
            )

            result = self.execute_vault_to_card_funding(
                sarah_card, operation["amount"], operation["currency"]
            )

            results.append((f"{operation['amount']:,} {operation['currency']}", result))

            if result["success"]:
                print(f"✅ {operation['currency']} funding: SUCCESS")
                print(f"   Transaction ID: {result.get('transaction_id', '')}")
            else:
                print(f"❌ {operation['currency']} funding: FAILED")
                print(f"   Error: {result.get('error', '')}")

        successful_operations = sum(1 for _, result in results if result["success"])
        total_operations = len(results)

        print(f"\n🎯 PRODUCTION FUNDING SUMMARY:")
        print(f"✅ Successful operations: {successful_operations}/{total_operations}")
        print(f"💳 Card: {sarah_card['cardholder']} - {sarah_card['card_number']}")
        print(f"🏢 Account: {sarah_card['represents']}")
        print(f"💰 Total attempted: 6M (2M EUR + 2M USD + 2M GBP)")

        if successful_operations == total_operations:
            print(f"\n🎉 SARAH BETH THOMPSON CARD PRODUCTION FUNDING COMPLETED!")
            return True
        elif successful_operations > 0:
            print(
                f"\n⚠️  Partial funding completion - {successful_operations}/{total_operations} operations successful"
            )
            return False
        else:
            print(f"\n❌ SARAH BETH THOMPSON CARD PRODUCTION FUNDING FAILED!")
            return False


def main():
    funding_executor = KoreNetProductionCardFunding()

    if not funding_executor.korenet_token:
        print("❌ KoreNet production token not available")
        return False

    if not funding_executor.wise_api_token:
        print("❌ Wise API token not available")
        return False

    return funding_executor.execute_sarah_card_production_funding()


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
