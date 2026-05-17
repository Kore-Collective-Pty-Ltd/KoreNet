#!/usr/bin/env python3
"""
Capitec Vault Production Setup
Configures vault operations for card pairing, vault renaming, and account merging.
All sensitive data must be provided via environment variables.
See execute_capitec_vault_production_setup_README.md for configuration details.
"""

import json
import os
import time
from datetime import datetime, timezone

import requests
import urllib3
from requests.exceptions import RequestException

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class CapitecVaultProductionSetup:
    def __init__(self):
        self.api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
        self.control_center_url = os.getenv(
            "CONTROL_CENTER_URL", "https://control-center.korenet.cloud"
        )
        self.jwt_token = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))

        if not self.jwt_token:
            raise ValueError("KORENET_PROD_TOKEN environment variable is required")

        self.vault_id = os.getenv("VAULT_ID")
        self.new_vault_name = os.getenv("NEW_VAULT_NAME")
        self.card_number = os.getenv("CARD_NUMBER")
        self.card_expiry = os.getenv("CARD_EXPIRY")
        self.card_cvv = os.getenv("CARD_CVV")
        self.cardholder_name = os.getenv("CARDHOLDER_NAME")
        self.savings_account = os.getenv("SAVINGS_ACCOUNT")

        if not all(
            [
                self.vault_id,
                self.new_vault_name,
                self.card_number,
                self.card_expiry,
                self.card_cvv,
                self.cardholder_name,
                self.savings_account,
            ]
        ):
            raise ValueError(
                "Missing required card configuration environment variables"
            )

        self.capitec_account = {
            "accountNumber": os.getenv("CAPITEC_ACCOUNT_NUMBER"),
            "accountHolder": os.getenv("CAPITEC_ACCOUNT_HOLDER"),
            "bankName": os.getenv("CAPITEC_BANK_NAME", "Capitec Bank"),
            "branchCode": os.getenv("CAPITEC_BRANCH_CODE"),
            "swiftCode": os.getenv("CAPITEC_SWIFT_CODE"),
            "accountType": os.getenv(
                "CAPITEC_ACCOUNT_TYPE", "Business Current Account"
            ),
        }

        if not all(
            [
                self.capitec_account["accountNumber"],
                self.capitec_account["accountHolder"],
                self.capitec_account["branchCode"],
                self.capitec_account["swiftCode"],
            ]
        ):
            raise ValueError("Missing required Capitec account environment variables")

        self.investec_account = {
            "accountNumber": os.getenv("INVESTEC_ACCOUNT_NUMBER"),
            "accountHolder": os.getenv("INVESTEC_ACCOUNT_HOLDER"),
            "bankName": os.getenv("INVESTEC_BANK_NAME", "Investec Bank Limited"),
            "swiftCode": os.getenv("INVESTEC_SWIFT_CODE"),
            "vaultId": os.getenv("INVESTEC_VAULT_ID"),
        }

        if not all(
            [
                self.investec_account["accountNumber"],
                self.investec_account["accountHolder"],
                self.investec_account["swiftCode"],
                self.investec_account["vaultId"],
            ]
        ):
            raise ValueError("Missing required Investec account environment variables")

        self.fnb_account = {
            "accountNumber": os.getenv("FNB_ACCOUNT_NUMBER"),
            "accountHolder": os.getenv("FNB_ACCOUNT_HOLDER"),
            "bankName": os.getenv("FNB_BANK_NAME", "First National Bank"),
            "branchCode": os.getenv("FNB_BRANCH_CODE"),
            "swiftCode": os.getenv("FNB_SWIFT_CODE"),
            "vaultId": os.getenv("FNB_VAULT_ID"),
        }

        if not all(
            [
                self.fnb_account["accountNumber"],
                self.fnb_account["accountHolder"],
                self.fnb_account["branchCode"],
                self.fnb_account["swiftCode"],
                self.fnb_account["vaultId"],
            ]
        ):
            raise ValueError("Missing required FNB account environment variables")

    def get_auth_headers(self):
        """Get authentication headers for API calls"""
        return {
            "Authorization": f"Bearer {self.jwt_token}",
            "Content-Type": "application/json",
        }

    def release_card_pairings(self):
        """Step 1: Release all pairings for Capitec card"""
        print("\n🔓 RELEASING CARD PAIRINGS")
        print("=" * 60)

        dissolution_payload = {
            "vaultId": self.vault_id,
            "cardNumber": self.card_number,
            "dissolutionType": "CARD_PAIRING",
            "reason": "VAULT_RECONFIGURATION",
        }

        try:
            response = requests.post(
                f"{self.api_base_url}/api/vault/{self.vault_id}/dissolve-pairings",
                json=dissolution_payload,
                headers=self.get_auth_headers(),
                timeout=60,
                verify=True,
            )

            if response.status_code == 200:
                result = response.json()
                print(f"✅ Card pairings released successfully!")
                print(f"   Dissolution ID: {result.get('dissolutionId', 'N/A')}")
                return {"success": True, "result": result}
            else:
                print(f"⚠️ Pairing release failed: {response.status_code}")
                print(f"   Response: {response.text}")
                return {"success": False, "error": response.text}

        except Exception as e:
            print(f"❌ Pairing release error: {str(e)}")
            return {"success": False, "error": str(e)}

    def update_vault_name(self):
        """Step 2: Update vault name to account number"""
        print("\n✏️ UPDATING VAULT NAME")
        print("=" * 60)

        payload = {"name": self.new_vault_name}

        try:
            response = requests.put(
                f"{self.control_center_url}/api/v1/admin/vaults/{self.vault_id}/update-name",
                json=payload,
                headers=self.get_auth_headers(),
                timeout=60,
                verify=True,
            )

            if response.status_code == 200:
                result = response.json()
                print(f"✅ Vault name updated successfully!")
                print(f"   Old name: {result.get('old_name', 'N/A')}")
                print(f"   New name: {result.get('new_name', 'N/A')}")
                return {"success": True, "result": result}
            else:
                print(f"⚠️ Name update failed: {response.status_code}")
                print(f"   Response: {response.text}")
                return {"success": False, "error": response.text}

        except Exception as e:
            print(f"❌ Name update error: {str(e)}")
            return {"success": False, "error": str(e)}

    def pair_card_to_vault(self):
        """Step 3: Pair card to vault with primary funding source"""
        print("\n💳 PAIRING CARD TO VAULT")
        print("=" * 60)

        pairing_payload = {
            "cardNumber": self.card_number,
            "expiryDate": self.card_expiry,
            "cvv": self.card_cvv,
            "cardholderName": self.cardholder_name,
            "savingsAccount": self.savings_account,
        }

        try:
            response = requests.post(
                f"{self.api_base_url}/api/morrison/{self.vault_id}/pair-capitec-card",
                json=pairing_payload,
                headers=self.get_auth_headers(),
                timeout=60,
                verify=True,
            )

            if response.status_code == 200:
                result = response.json()
                print(f"✅ Card paired successfully!")
                print(f"   Card ID: {result.get('cardId', 'N/A')}")
                print(f"   Status: {result.get('status', 'N/A')}")
                print(f"   Synchronized: {result.get('synchronized', 'N/A')}")
                print(f"   Initialized: {result.get('initialized', 'N/A')}")
                print(
                    f"   Primary Funding Source: {result.get('primaryFundingSource', 'N/A')}"
                )
                return {"success": True, "result": result}
            else:
                print(f"⚠️ Card pairing failed: {response.status_code}")
                print(f"   Response: {response.text}")
                return {"success": False, "error": response.text}

        except Exception as e:
            print(f"❌ Card pairing error: {str(e)}")
            return {"success": False, "error": str(e)}

    def merge_capitec_account(self):
        """Step 4: Merge Capitec account with vault"""
        print("\n🔗 MERGING CAPITEC ACCOUNT")
        print("=" * 60)

        pairing_payload = {
            "vaultId": self.vault_id,
            "bankAccountId": self.capitec_account["accountNumber"],
            **self.capitec_account,
            "services": ["RTGS", "T+0_SETTLEMENT", "ESCROW", "SWIFT_MT103", "STP"],
            "enableInstitutional": True,
            "enableSovereign": True,
            "enableSTP": True,
            "enableLedgerSync": True,
            "productionMode": True,
        }

        try:
            response = requests.post(
                f"{self.api_base_url}/api/transfer/pair-bank-account",
                json=pairing_payload,
                headers=self.get_auth_headers(),
                timeout=60,
                verify=True,
            )

            if response.status_code == 200:
                result = response.json()
                print(f"✅ Capitec account merged successfully!")
                print(f"   Pairing ID: {result.get('pairingId', 'N/A')}")
                return {"success": True, "result": result}
            else:
                print(f"⚠️ Account merge failed: {response.status_code}")
                print(f"   Response: {response.text}")
                return {"success": False, "error": response.text}

        except Exception as e:
            print(f"❌ Account merge error: {str(e)}")
            return {"success": False, "error": str(e)}

    def merge_investec_account(self):
        """Step 5: Merge Investec account with vault"""
        print("\n🔗 MERGING INVESTEC ACCOUNT")
        print("=" * 60)

        pairing_payload = {
            "vaultId": self.investec_account["vaultId"],
            "bankAccountId": self.investec_account["accountNumber"],
            **self.investec_account,
            "services": ["NOSTRO", "ESCROW", "SWIFT_MT103", "INSTITUTIONAL"],
            "enableInstitutional": True,
            "enableSovereign": True,
            "enableSTP": True,
            "enableLedgerSync": True,
            "productionMode": True,
        }

        try:
            response = requests.post(
                f"{self.api_base_url}/api/transfer/pair-bank-account",
                json=pairing_payload,
                headers=self.get_auth_headers(),
                timeout=60,
                verify=True,
            )

            if response.status_code == 200:
                result = response.json()
                print(f"✅ Investec account merged successfully!")
                print(f"   Pairing ID: {result.get('pairingId', 'N/A')}")
                return {"success": True, "result": result}
            else:
                print(f"⚠️ Account merge failed: {response.status_code}")
                print(f"   Response: {response.text}")
                return {"success": False, "error": response.text}

        except Exception as e:
            print(f"❌ Account merge error: {str(e)}")
            return {"success": False, "error": str(e)}

    def merge_fnb_account(self):
        """Step 6: Merge FNB account with institutional vault"""
        print("\n🔗 MERGING FNB ACCOUNT")
        print("=" * 60)

        pairing_payload = {
            "vaultId": self.fnb_account["vaultId"],
            "bankAccountId": self.fnb_account["accountNumber"],
            **self.fnb_account,
            "services": ["RTGS", "INSTITUTIONAL", "SWIFT_MT103", "STP"],
            "enableInstitutional": True,
            "enableSovereign": True,
            "enableSTP": True,
            "enableLedgerSync": True,
            "productionMode": True,
        }

        try:
            response = requests.post(
                f"{self.api_base_url}/api/transfer/pair-bank-account",
                json=pairing_payload,
                headers=self.get_auth_headers(),
                timeout=60,
                verify=True,
            )

            if response.status_code == 200:
                result = response.json()
                print(f"✅ FNB account merged successfully!")
                print(f"   Pairing ID: {result.get('pairingId', 'N/A')}")
                return {"success": True, "result": result}
            else:
                print(f"⚠️ Account merge failed: {response.status_code}")
                print(f"   Response: {response.text}")
                return {"success": False, "error": response.text}

        except Exception as e:
            print(f"❌ Account merge error: {str(e)}")
            return {"success": False, "error": str(e)}

    def execute_complete_setup(self):
        """Execute complete production setup"""
        print("=" * 80)
        print("🚀 CAPITEC VAULT PRODUCTION SETUP")
        print("=" * 80)
        print(f"Vault ID: {self.vault_id}")
        print(f"New Vault Name: {self.new_vault_name}")
        print(f"Card Number: ****{self.card_number[-4:]}")
        print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
        print("=" * 80)

        results = {}

        results["pairing_release"] = self.release_card_pairings()
        if not results["pairing_release"]["success"]:
            print("\n⚠️ Warning: Pairing release failed, continuing anyway...")

        time.sleep(2)

        results["vault_rename"] = self.update_vault_name()
        if not results["vault_rename"]["success"]:
            print("\n❌ Critical: Vault rename failed, stopping...")
            return results

        time.sleep(2)

        results["card_pairing"] = self.pair_card_to_vault()
        if not results["card_pairing"]["success"]:
            print("\n❌ Critical: Card pairing failed, stopping...")
            return results

        time.sleep(2)

        results["capitec_merge"] = self.merge_capitec_account()
        time.sleep(2)

        results["investec_merge"] = self.merge_investec_account()
        time.sleep(2)

        results["fnb_merge"] = self.merge_fnb_account()

        print("\n" + "=" * 80)
        print("📊 SETUP COMPLETE - SUMMARY")
        print("=" * 80)
        for step, result in results.items():
            status = "✅ SUCCESS" if result["success"] else "❌ FAILED"
            print(f"{step.replace('_', ' ').title()}: {status}")
        print("=" * 80)

        return results


if __name__ == "__main__":
    setup = CapitecVaultProductionSetup()
    results = setup.execute_complete_setup()

    with open(f"capitec_vault_setup_results_{int(time.time())}.json", "w") as f:
        json.dump(results, f, indent=2, default=str)

    print(f"\n📄 Results saved to: capitec_vault_setup_results_{int(time.time())}.json")
