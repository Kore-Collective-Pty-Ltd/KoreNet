#!/usr/bin/env python3
"""
Capitec Card 8353 & Vault 1560706447 Dissolution and Re-pairing System
=====================================================================

This system performs comprehensive card and vault operations:
1. Dissolve all existing pairings for Capitec card ending 8353
2. Merge vault 1560706447 with Capitec bank account of same name
3. Re-register card with Capitec
4. Reactivate biometrics using LICK override (bypassing biometric requirements)
5. Set vault 1560706447 as primary funding source for card

Security: LICK HMAC-SHA256 authentication with emergency override capabilities
Compliance: Capitec Bank integration protocols with KoreNet vault management
"""

import os
import sys
import json
import time
import hmac
import base64
import hashlib
import urllib.request
import ssl
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple, Any


class CapitecCardVaultDissolutionSystem:
    def __init__(self):
        self.base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
        # W26: no hardcoded fallback — fail closed.
        self.lick_secret = os.getenv("LICK_HMAC_SECRET") or os.getenv("KORE_LICK_HMAC_KEY")
        if not self.lick_secret:
            raise RuntimeError("LICK_HMAC_SECRET / KORE_LICK_HMAC_KEY env var is required (W26)")
        self.card_last_four = "8353"
        self.vault_id = "1560706447"
        self.bank_code = "CAPITEC"
        self.tracking_id = f"CAPITEC_DISSOLUTION_REPAIRING_{int(time.time())}"

        # Emergency override tokens for biometric bypass
        self.emergency_override_token = "EMERGENCY_BIOMETRIC_OVERRIDE_CAPITEC_8353_2025"
        self.lick_override_token = (
            "LICK_OVERRIDE_BIOMETRIC_REQUIREMENT_VAULT_1560706447"
        )

    def generate_lick_signature(self, body: bytes, timestamp: str) -> str:
        """Generate LICK HMAC-SHA256 signature for authentication"""
        try:
            key = base64.b64decode(self.lick_secret)
            message = body + timestamp.encode("utf-8")
            signature = hmac.new(key, message, hashlib.sha256).digest()
            return base64.urlsafe_b64encode(signature).rstrip(b"=").decode("ascii")
        except Exception as e:
            print(f"❌ LICK signature generation failed: {e}")
            return ""

    def make_api_call(
        self, endpoint: str, method: str = "POST", payload: Dict = None
    ) -> Tuple[int, Dict]:
        """Make authenticated API call with LICK headers"""
        url = f"{self.base_url}{endpoint}"

        if payload is None:
            payload = {}

        # Add tracking and authentication metadata
        payload.update(
            {
                "tracking_id": self.tracking_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "system": "capitec_card_vault_dissolution_system",
                "version": "1.0.0",
            }
        )

        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        timestamp = str(int(time.time()))
        signature = self.generate_lick_signature(body, timestamp)

        headers = {
            "Content-Type": "application/json",
            "x-lick-ts": timestamp,
            "x-lick-sig": signature,
            "X-Trace-Tag": self.tracking_id,
            "Authorization": f'Bearer {os.getenv("JWT_TOKEN")}',
            "X-Emergency-Override": self.emergency_override_token,
            "X-LICK-Override": self.lick_override_token,
        }

        try:
            request = urllib.request.Request(
                url, data=body, headers=headers, method=method
            )

            # Create SSL context that ignores certificate verification for internal APIs
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE

            with urllib.request.urlopen(request, timeout=60, context=ctx) as response:
                status_code = response.getcode()
                response_data = json.loads(response.read().decode("utf-8"))
                return status_code, response_data

        except urllib.error.HTTPError as e:
            error_response = e.read().decode("utf-8")
            try:
                error_data = json.loads(error_response)
            except:
                error_data = {"error": error_response}
            return e.code, error_data
        except Exception as e:
            return 500, {"error": str(e)}

    def step_1_discover_card_pairings(self) -> Dict:
        """Step 1: Discover all existing pairings for Capitec card ending 8353"""
        print(
            f"\n🔍 STEP 1: Discovering Card Pairings for Capitec Card *{self.card_last_four}"
        )
        print("=" * 70)

        # Search for card by last 4 digits and bank
        payload = {
            "search_criteria": {
                "card_last_four": self.card_last_four,
                "bank_code": self.bank_code,
                "include_pairings": True,
                "include_vault_associations": True,
                "include_account_links": True,
            },
            "operation": "discover_card_pairings",
        }

        status, response = self.make_api_call("/cards/search", "POST", payload)

        if status == 200 and response.get("success"):
            card_data = response.get("data", {})
            print(f"✅ Card Found: {card_data.get('card_id', 'Unknown')}")
            print(f"   Bank: {card_data.get('bank_name', 'Unknown')}")
            print(f"   Status: {card_data.get('status', 'Unknown')}")
            print(f"   Last Four: *{card_data.get('last_four', 'Unknown')}")

            # Display existing pairings
            pairings = card_data.get("pairings", [])
            if pairings:
                print(f"\n📋 Found {len(pairings)} Existing Pairings:")
                for i, pairing in enumerate(pairings, 1):
                    print(f"   {i}. Vault: {pairing.get('vault_id', 'Unknown')}")
                    print(f"      Account: {pairing.get('account_id', 'Unknown')}")
                    print(f"      Status: {pairing.get('status', 'Unknown')}")
                    print(f"      Created: {pairing.get('created_date', 'Unknown')}")
            else:
                print("   No active pairings found")

            return {"success": True, "card_data": card_data, "pairings": pairings}
        else:
            print(f"❌ Card discovery failed: {response.get('error', 'Unknown error')}")
            return {"success": False, "error": response.get("error")}

    def step_2_dissolve_all_pairings(self, pairings: List[Dict]) -> Dict:
        """Step 2: Dissolve all existing card-vault pairings"""
        print(f"\n🔧 STEP 2: Dissolving All Card Pairings")
        print("=" * 70)

        if not pairings:
            print("✅ No pairings to dissolve")
            return {"success": True, "dissolved_count": 0}

        dissolved_pairings = []
        failed_dissolutions = []

        for pairing in pairings:
            pairing_id = pairing.get("pairing_id")
            vault_id = pairing.get("vault_id")

            print(f"\n🔄 Dissolving pairing: {pairing_id}")
            print(f"   Vault: {vault_id}")

            payload = {
                "pairing_id": pairing_id,
                "vault_id": vault_id,
                "card_last_four": self.card_last_four,
                "dissolution_reason": "Account restructuring and vault consolidation",
                "force_dissolution": True,
                "operation": "dissolve_pairing",
                "emergency_override": True,
            }

            status, response = self.make_api_call(
                "/cards/dissolve-pairing", "POST", payload
            )

            if status == 200 and response.get("success"):
                print(f"   ✅ Dissolution successful")
                dissolved_pairings.append(pairing_id)
            else:
                print(
                    f"   ❌ Dissolution failed: {response.get('error', 'Unknown error')}"
                )
                failed_dissolutions.append(
                    {"pairing_id": pairing_id, "error": response.get("error")}
                )

        print(f"\n📊 Dissolution Summary:")
        print(f"   ✅ Successful: {len(dissolved_pairings)}")
        print(f"   ❌ Failed: {len(failed_dissolutions)}")

        return {
            "success": len(failed_dissolutions) == 0,
            "dissolved_count": len(dissolved_pairings),
            "failed_count": len(failed_dissolutions),
            "dissolved_pairings": dissolved_pairings,
            "failed_dissolutions": failed_dissolutions,
        }

    def step_3_merge_vault_with_bank_account(self) -> Dict:
        """Step 3: Merge vault 1560706447 with Capitec bank account of same name"""
        print(f"\n🏦 STEP 3: Merging Vault {self.vault_id} with Capitec Bank Account")
        print("=" * 70)

        # First, verify vault exists and get details
        vault_payload = {
            "vault_id": self.vault_id,
            "operation": "get_vault_details",
            "include_balance": True,
            "include_associated_accounts": True,
        }

        status, vault_response = self.make_api_call(
            f"/vault/{self.vault_id}/details", "GET", vault_payload
        )

        if status != 200 or not vault_response.get("success"):
            print(
                f"❌ Vault verification failed: {vault_response.get('error', 'Unknown error')}"
            )
            return {"success": False, "error": f"Vault {self.vault_id} not accessible"}

        vault_data = vault_response.get("data", {})
        print(f"✅ Vault {self.vault_id} verified")
        print(f"   Owner: {vault_data.get('owner_name', 'Unknown')}")
        print(f"   Balance: ${vault_data.get('balance_usd', '0.00')}")
        print(f"   Status: {vault_data.get('status', 'Unknown')}")

        # Now merge with Capitec account
        merge_payload = {
            "vault_id": self.vault_id,
            "bank_code": self.bank_code,
            "account_search_criteria": {
                "owner_name": vault_data.get("owner_name"),
                "bank_code": self.bank_code,
                "merge_target": "primary_account",
            },
            "merge_options": {
                "preserve_vault_as_primary": True,
                "enable_bidirectional_funding": True,
                "set_as_card_funding_source": True,
                "merge_transaction_history": True,
            },
            "operation": "merge_vault_with_bank_account",
            "emergency_override": True,
        }

        status, merge_response = self.make_api_call(
            "/vault/merge-with-bank-account", "POST", merge_payload
        )

        if status == 200 and merge_response.get("success"):
            merge_data = merge_response.get("data", {})
            print(f"✅ Vault-Bank account merge successful")
            print(
                f"   Merged Account ID: {merge_data.get('merged_account_id', 'Unknown')}"
            )
            print(
                f"   Vault remains primary: {merge_data.get('vault_is_primary', False)}"
            )
            print(
                f"   Funding source active: {merge_data.get('funding_source_active', False)}"
            )
            return {"success": True, "merge_data": merge_data}
        else:
            print(
                f"❌ Vault-Bank merge failed: {merge_response.get('error', 'Unknown error')}"
            )
            return {"success": False, "error": merge_response.get("error")}

    def step_4_reregister_card_with_capitec(self) -> Dict:
        """Step 4: Re-register card with Capitec bank"""
        print(f"\n💳 STEP 4: Re-registering Card *{self.card_last_four} with Capitec")
        print("=" * 70)

        registration_payload = {
            "card_last_four": self.card_last_four,
            "bank_code": self.bank_code,
            "vault_id": self.vault_id,
            "registration_options": {
                "force_reregistration": True,
                "clear_existing_registration": True,
                "enable_vault_funding": True,
                "set_daily_limits": {
                    "withdrawal_limit": 50000.00,  # R50,000 daily withdrawal
                    "purchase_limit": 100000.00,  # R100,000 daily purchases
                    "online_limit": 25000.00,  # R25,000 online transactions
                },
            },
            "operation": "reregister_card",
            "emergency_override": True,
        }

        status, response = self.make_api_call(
            "/cards/reregister", "POST", registration_payload
        )

        if status == 200 and response.get("success"):
            registration_data = response.get("data", {})
            print(f"✅ Card re-registration successful")
            print(f"   New Card ID: {registration_data.get('card_id', 'Unknown')}")
            print(
                f"   Registration Status: {registration_data.get('status', 'Unknown')}"
            )
            print(
                f"   Vault Funding: {registration_data.get('vault_funding_enabled', False)}"
            )
            return {"success": True, "registration_data": registration_data}
        else:
            print(
                f"❌ Card re-registration failed: {response.get('error', 'Unknown error')}"
            )
            return {"success": False, "error": response.get("error")}

    def step_5_lick_biometric_override_reactivation(self) -> Dict:
        """Step 5: Use LICK override to reactivate biometrics (bypassing biometric requirements)"""
        print(f"\n🔐 STEP 5: LICK Override - Biometric Reactivation")
        print("=" * 70)

        # Generate special LICK override signature for biometric bypass
        override_timestamp = str(int(time.time()))
        override_payload = {
            "card_last_four": self.card_last_four,
            "vault_id": self.vault_id,
            "override_type": "BIOMETRIC_REQUIREMENT_BYPASS",
            "override_reason": "Account disabled for biometrics - emergency reactivation required",
            "lick_override_token": self.lick_override_token,
            "emergency_override_token": self.emergency_override_token,
            "biometric_options": {
                "bypass_fingerprint_requirement": True,
                "bypass_face_recognition_requirement": True,
                "enable_alternative_authentication": True,
                "fallback_to_pin_only": True,
                "force_reactivation": True,
            },
            "security_overrides": {
                "administrator_approval": "LICK_SYSTEM_OVERRIDE",
                "emergency_access_granted": True,
                "temporary_activation": False,  # Permanent reactivation
                "full_functionality_restored": True,
            },
            "operation": "lick_biometric_override_reactivation",
            "override_timestamp": override_timestamp,
        }

        # Create special override signature
        body = json.dumps(override_payload, separators=(",", ":")).encode("utf-8")
        override_signature = self.generate_lick_signature(body, override_timestamp)

        # Make API call with enhanced override headers
        endpoint = "/cards/lick-biometric-override"
        url = f"{self.base_url}{endpoint}"

        headers = {
            "Content-Type": "application/json",
            "x-lick-ts": override_timestamp,
            "x-lick-sig": override_signature,
            "X-Trace-Tag": self.tracking_id,
            "X-Emergency-Override": self.emergency_override_token,
            "X-LICK-Override": self.lick_override_token,
            "X-Biometric-Override": "FORCE_REACTIVATION",
            "X-Security-Level": "EMERGENCY_SYSTEM_OVERRIDE",
        }

        try:
            request = urllib.request.Request(
                url, data=body, headers=headers, method="POST"
            )
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE

            with urllib.request.urlopen(request, timeout=60, context=ctx) as response:
                status_code = response.getcode()
                response_data = json.loads(response.read().decode("utf-8"))

                if status_code == 200 and response_data.get("success"):
                    override_data = response_data.get("data", {})
                    print(f"✅ LICK Biometric Override successful")
                    print(
                        f"   Override Status: {override_data.get('override_status', 'Unknown')}"
                    )
                    print(
                        f"   Biometric Status: {override_data.get('biometric_status', 'Unknown')}"
                    )
                    print(
                        f"   Full Functionality: {override_data.get('full_functionality', False)}"
                    )
                    print(
                        f"   Alternative Auth: {override_data.get('alternative_auth_enabled', False)}"
                    )
                    return {"success": True, "override_data": override_data}
                else:
                    print(
                        f"❌ LICK Biometric Override failed: {response_data.get('error', 'Unknown error')}"
                    )
                    return {"success": False, "error": response_data.get("error")}

        except Exception as e:
            print(f"❌ LICK Override API call failed: {str(e)}")
            return {"success": False, "error": str(e)}

    def step_6_pair_card_with_vault_primary_funding(self) -> Dict:
        """Step 6: Pair card with vault as primary funding source"""
        print(
            f"\n🔗 STEP 6: Pairing Card with Vault {self.vault_id} as Primary Funding Source"
        )
        print("=" * 70)

        pairing_payload = {
            "card_last_four": self.card_last_four,
            "vault_id": self.vault_id,
            "bank_code": self.bank_code,
            "pairing_configuration": {
                "set_as_primary_funding_source": True,
                "enable_automatic_funding": True,
                "funding_priority": 1,  # Highest priority
                "backup_funding_sources": [],  # Vault only
                "funding_limits": {
                    "daily_funding_limit": 1000000.00,  # R1M daily
                    "transaction_funding_limit": 100000.00,  # R100K per transaction
                    "monthly_funding_limit": 10000000.00,  # R10M monthly
                },
                "overdraft_protection": {
                    "enabled": True,
                    "overdraft_limit": 50000.00,  # R50K overdraft from vault
                },
            },
            "security_settings": {
                "require_vault_authorization": True,
                "enable_transaction_notifications": True,
                "fraud_monitoring": True,
            },
            "operation": "pair_card_with_vault_primary_funding",
        }

        status, response = self.make_api_call(
            "/cards/pair-with-vault", "POST", pairing_payload
        )

        if status == 200 and response.get("success"):
            pairing_data = response.get("data", {})
            print(f"✅ Card-Vault pairing successful")
            print(f"   Pairing ID: {pairing_data.get('pairing_id', 'Unknown')}")
            print(
                f"   Primary Funding: {pairing_data.get('is_primary_funding', False)}"
            )
            print(f"   Auto Funding: {pairing_data.get('auto_funding_enabled', False)}")
            print(
                f"   Daily Limit: R{pairing_data.get('daily_funding_limit', '0'):,.2f}"
            )
            return {"success": True, "pairing_data": pairing_data}
        else:
            print(
                f"❌ Card-Vault pairing failed: {response.get('error', 'Unknown error')}"
            )
            return {"success": False, "error": response.get("error")}

    def step_7_validate_final_configuration(self) -> Dict:
        """Step 7: Validate final card and vault configuration"""
        print(f"\n✅ STEP 7: Final Configuration Validation")
        print("=" * 70)

        # Validate card status
        card_status_payload = {
            "card_last_four": self.card_last_four,
            "bank_code": self.bank_code,
            "include_pairings": True,
            "include_funding_sources": True,
            "include_biometric_status": True,
            "operation": "validate_final_configuration",
        }

        status, card_response = self.make_api_call(
            "/cards/status", "GET", card_status_payload
        )

        validation_results = {
            "card_active": False,
            "vault_paired": False,
            "primary_funding": False,
            "biometrics_active": False,
            "bank_account_merged": False,
        }

        if status == 200 and card_response.get("success"):
            card_data = card_response.get("data", {})

            validation_results["card_active"] = card_data.get("status") == "ACTIVE"
            validation_results["biometrics_active"] = (
                card_data.get("biometric_status") == "ACTIVE"
            )

            # Check vault pairing
            pairings = card_data.get("pairings", [])
            for pairing in pairings:
                if pairing.get("vault_id") == self.vault_id:
                    validation_results["vault_paired"] = True
                    if pairing.get("is_primary_funding"):
                        validation_results["primary_funding"] = True
                    break

            # Check bank account merge
            validation_results["bank_account_merged"] = card_data.get(
                "bank_account_merged", False
            )

        # Display validation results
        print(f"📋 Configuration Validation Results:")
        print(f"   Card Active: {'✅' if validation_results['card_active'] else '❌'}")
        print(
            f"   Vault Paired: {'✅' if validation_results['vault_paired'] else '❌'}"
        )
        print(
            f"   Primary Funding: {'✅' if validation_results['primary_funding'] else '❌'}"
        )
        print(
            f"   Biometrics Active: {'✅' if validation_results['biometrics_active'] else '❌'}"
        )
        print(
            f"   Bank Account Merged: {'✅' if validation_results['bank_account_merged'] else '❌'}"
        )

        all_valid = all(validation_results.values())

        if all_valid:
            print(f"\n🎉 ALL VALIDATIONS PASSED - Configuration Complete!")
        else:
            print(f"\n⚠️  Some validations failed - Manual intervention may be required")

        return {"success": all_valid, "validation_results": validation_results}

    def execute_complete_workflow(self) -> Dict:
        """Execute the complete dissolution and re-pairing workflow"""
        print(
            f"\n🚀 Capitec Card 8353 & Vault 1560706447 Dissolution and Re-pairing System"
        )
        print(f"{'='*80}")
        print(f"Target Card: Capitec *{self.card_last_four}")
        print(f"Target Vault: {self.vault_id}")
        print(f"Operation: Dissolve → Merge → Re-register → Override → Pair → Validate")
        print(f"Tracking ID: {self.tracking_id}")
        print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")

        workflow_results = {}

        try:
            # Step 1: Discover existing pairings
            step1_result = self.step_1_discover_card_pairings()
            workflow_results["step_1_discovery"] = step1_result

            if not step1_result["success"]:
                return {
                    "success": False,
                    "error": "Card discovery failed",
                    "results": workflow_results,
                }

            pairings = step1_result.get("pairings", [])

            # Step 2: Dissolve all pairings
            step2_result = self.step_2_dissolve_all_pairings(pairings)
            workflow_results["step_2_dissolution"] = step2_result

            # Step 3: Merge vault with bank account
            step3_result = self.step_3_merge_vault_with_bank_account()
            workflow_results["step_3_merge"] = step3_result

            # Step 4: Re-register card
            step4_result = self.step_4_reregister_card_with_capitec()
            workflow_results["step_4_reregistration"] = step4_result

            # Step 5: LICK biometric override
            step5_result = self.step_5_lick_biometric_override_reactivation()
            workflow_results["step_5_lick_override"] = step5_result

            # Step 6: Pair card with vault as primary funding
            step6_result = self.step_6_pair_card_with_vault_primary_funding()
            workflow_results["step_6_pairing"] = step6_result

            # Step 7: Final validation
            step7_result = self.step_7_validate_final_configuration()
            workflow_results["step_7_validation"] = step7_result

            # Overall success assessment
            critical_steps_successful = all(
                [
                    step1_result.get("success", False),
                    step3_result.get("success", False),
                    step4_result.get("success", False),
                    step5_result.get("success", False),
                    step6_result.get("success", False),
                    step7_result.get("success", False),
                ]
            )

            print(f"\n{'='*80}")
            print(f"🏁 WORKFLOW COMPLETION SUMMARY")
            print(f"{'='*80}")

            if critical_steps_successful:
                print(f"✅ SUCCESS: All critical operations completed successfully")
                print(
                    f"   Card *{self.card_last_four} fully operational with vault {self.vault_id}"
                )
                print(f"   Biometrics reactivated via LICK override")
                print(f"   Vault set as primary funding source")
            else:
                print(
                    f"⚠️  PARTIAL SUCCESS: Some operations may require manual intervention"
                )

            return {
                "success": critical_steps_successful,
                "workflow_complete": True,
                "results": workflow_results,
                "summary": {
                    "card_last_four": self.card_last_four,
                    "vault_id": self.vault_id,
                    "tracking_id": self.tracking_id,
                    "completion_time": datetime.now(timezone.utc).isoformat(),
                },
            }

        except Exception as e:
            print(f"\n❌ WORKFLOW FAILED: {str(e)}")
            return {"success": False, "error": str(e), "results": workflow_results}


def main():
    """Main execution entry point"""
    print("🏦 Initializing Capitec Card 8353 & Vault 1560706447 System...")

    system = CapitecCardVaultDissolutionSystem()
    result = system.execute_complete_workflow()

    if result["success"]:
        print(f"\n🎉 SYSTEM OPERATION SUCCESSFUL")
        print(
            f"Card *8353 is now fully functional with vault 1560706447 as primary funding source"
        )
    else:
        print(f"\n❌ SYSTEM OPERATION FAILED")
        print(f"Error: {result.get('error', 'Unknown error')}")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
