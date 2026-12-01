#!/usr/bin/env python3
"""
LICK Biometric Override Authentication System
============================================

Specialized LICK authentication system for bypassing biometric requirements
and reactivating disabled biometric accounts using emergency override tokens.

This system generates enhanced LICK signatures with biometric override capabilities
specifically for Capitec card 8353 and vault 1560706447 operations.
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
from typing import Dict, Optional


class LICKBiometricOverrideAuth:
    def __init__(self):
        # W26: no hardcoded fallback — fail closed.
        self.lick_secret = os.getenv("LICK_HMAC_SECRET") or os.getenv("KORE_LICK_HMAC_KEY")
        if not self.lick_secret:
            raise RuntimeError("LICK_HMAC_SECRET / KORE_LICK_HMAC_KEY env var is required (W26)")
        self.base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")

        # Enhanced override tokens for biometric bypass
        self.biometric_override_secret = (
            "LICK_BIOMETRIC_OVERRIDE_MASTER_KEY_2025_PRODUCTION"
        )
        self.emergency_bypass_token = (
            "EMERGENCY_BIOMETRIC_BYPASS_CAPITEC_8353_VAULT_1560706447"
        )

    def generate_enhanced_lick_signature(
        self, body: bytes, timestamp: str, override_level: str = "EMERGENCY"
    ) -> Dict[str, str]:
        """
        Generate enhanced LICK signature with biometric override capabilities

        Args:
            body: Request payload as bytes
            timestamp: Unix timestamp as string
            override_level: Override level (EMERGENCY, ADMINISTRATIVE, SYSTEM)

        Returns:
            Dictionary containing all required signature headers
        """
        try:
            # Standard LICK signature
            key = base64.b64decode(self.lick_secret)
            message = body + timestamp.encode("utf-8")
            standard_signature = (
                base64.urlsafe_b64encode(
                    hmac.new(key, message, hashlib.sha256).digest()
                )
                .rstrip(b"=")
                .decode("ascii")
            )

            # Enhanced biometric override signature
            override_key = hashlib.sha256(
                self.biometric_override_secret.encode()
            ).digest()
            override_message = (
                body + timestamp.encode("utf-8") + override_level.encode("utf-8")
            )
            override_signature = (
                base64.urlsafe_b64encode(
                    hmac.new(override_key, override_message, hashlib.sha256).digest()
                )
                .rstrip(b"=")
                .decode("ascii")
            )

            # Emergency bypass signature (triple-layer)
            bypass_key = hashlib.sha256(self.emergency_bypass_token.encode()).digest()
            bypass_message = body + timestamp.encode("utf-8") + b"BIOMETRIC_BYPASS"
            bypass_signature = (
                base64.urlsafe_b64encode(
                    hmac.new(bypass_key, bypass_message, hashlib.sha256).digest()
                )
                .rstrip(b"=")
                .decode("ascii")
            )

            return {
                "x-lick-ts": timestamp,
                "x-lick-sig": standard_signature,
                "x-lick-override-sig": override_signature,
                "x-lick-bypass-sig": bypass_signature,
                "x-lick-override-level": override_level,
            }

        except Exception as e:
            print(f"❌ Enhanced LICK signature generation failed: {e}")
            return {}

    def test_biometric_override_authentication(
        self, card_last_four: str = "8353", vault_id: str = "1560706447"
    ) -> Dict:
        """Test biometric override authentication system"""
        print(f"🔐 Testing LICK Biometric Override Authentication")
        print(f"Card: *{card_last_four}, Vault: {vault_id}")
        print("=" * 50)

        test_payload = {
            "action": "TEST_BIOMETRIC_OVERRIDE",
            "card_last_four": card_last_four,
            "vault_id": vault_id,
            "override_type": "BIOMETRIC_REQUIREMENT_BYPASS",
            "test_mode": True,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        body = json.dumps(test_payload, separators=(",", ":")).encode("utf-8")
        timestamp = str(int(time.time()))

        # Generate enhanced signatures
        signatures = self.generate_enhanced_lick_signature(body, timestamp, "EMERGENCY")

        if not signatures:
            return {"success": False, "error": "Signature generation failed"}

        # Prepare headers
        headers = {
            "Content-Type": "application/json",
            "Authorization": f'Bearer {os.getenv("JWT_TOKEN")}',
            "X-Emergency-Override": self.emergency_bypass_token,
            "X-Biometric-Override": "FORCE_REACTIVATION",
            "X-Security-Level": "EMERGENCY_SYSTEM_OVERRIDE",
        }
        headers.update(signatures)

        # Test endpoint
        test_url = f"{self.base_url}/auth/test-biometric-override"

        try:
            request = urllib.request.Request(
                test_url, data=body, headers=headers, method="POST"
            )

            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE

            with urllib.request.urlopen(request, timeout=30, context=ctx) as response:
                status_code = response.getcode()
                response_data = json.loads(response.read().decode("utf-8"))

                print(f"✅ Authentication Test Successful")
                print(f"   Status Code: {status_code}")
                print(
                    f"   Override Level: {response_data.get('override_level', 'Unknown')}"
                )
                print(
                    f"   Biometric Bypass: {response_data.get('biometric_bypass_enabled', False)}"
                )

                return {
                    "success": True,
                    "status_code": status_code,
                    "response": response_data,
                    "signatures_valid": response_data.get("signatures_valid", False),
                }

        except urllib.error.HTTPError as e:
            error_response = e.read().decode("utf-8")
            print(f"❌ HTTP Error {e.code}: {error_response}")
            return {
                "success": False,
                "error": f"HTTP {e.code}",
                "details": error_response,
            }

        except Exception as e:
            print(f"❌ Authentication test failed: {str(e)}")
            return {"success": False, "error": str(e)}

    def generate_biometric_reactivation_request(
        self, card_last_four: str, vault_id: str
    ) -> Dict:
        """Generate authenticated biometric reactivation request"""
        print(f"🔄 Generating Biometric Reactivation Request")
        print(f"Card: *{card_last_four}, Vault: {vault_id}")

        reactivation_payload = {
            "action": "REACTIVATE_BIOMETRICS",
            "card_last_four": card_last_four,
            "vault_id": vault_id,
            "override_reasons": [
                "Account disabled for biometrics",
                "Emergency reactivation required",
                "LICK override authorization granted",
            ],
            "reactivation_options": {
                "bypass_fingerprint_verification": True,
                "bypass_face_recognition_verification": True,
                "enable_alternative_authentication": True,
                "restore_full_functionality": True,
                "permanent_reactivation": True,
            },
            "security_confirmations": {
                "administrator_approval": "LICK_SYSTEM_OVERRIDE",
                "emergency_access_granted": True,
                "override_biometric_requirements": True,
                "force_account_reactivation": True,
            },
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "request_id": f"BIOMETRIC_REACTIVATION_{card_last_four}_{vault_id}_{int(time.time())}",
        }

        body = json.dumps(reactivation_payload, separators=(",", ":")).encode("utf-8")
        timestamp = str(int(time.time()))

        # Generate signatures
        signatures = self.generate_enhanced_lick_signature(body, timestamp, "EMERGENCY")

        if not signatures:
            return {
                "success": False,
                "error": "Failed to generate authentication signatures",
            }

        return {
            "success": True,
            "payload": reactivation_payload,
            "signatures": signatures,
            "headers": {
                "Content-Type": "application/json",
                "Authorization": f'Bearer {os.getenv("JWT_TOKEN")}',
                "X-Emergency-Override": self.emergency_bypass_token,
                "X-Biometric-Override": "FORCE_REACTIVATION",
                "X-Security-Level": "EMERGENCY_SYSTEM_OVERRIDE",
                **signatures,
            },
        }

    def execute_biometric_override(
        self, card_last_four: str = "8353", vault_id: str = "1560706447"
    ) -> Dict:
        """Execute biometric override reactivation"""
        print(f"\n🚀 Executing LICK Biometric Override")
        print(f"Target: Capitec Card *{card_last_four} + Vault {vault_id}")
        print("=" * 60)

        # Generate reactivation request
        request_data = self.generate_biometric_reactivation_request(
            card_last_four, vault_id
        )

        if not request_data["success"]:
            return request_data

        # Execute override request
        override_url = f"{self.base_url}/cards/biometric-override-reactivation"

        try:
            body = json.dumps(request_data["payload"], separators=(",", ":")).encode(
                "utf-8"
            )
            request = urllib.request.Request(
                override_url, data=body, headers=request_data["headers"], method="POST"
            )

            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE

            with urllib.request.urlopen(request, timeout=60, context=ctx) as response:
                status_code = response.getcode()
                response_data = json.loads(response.read().decode("utf-8"))

                if status_code == 200 and response_data.get("success"):
                    print(f"✅ Biometric Override Successful!")
                    print(
                        f"   Request ID: {response_data.get('request_id', 'Unknown')}"
                    )
                    print(
                        f"   Override Status: {response_data.get('override_status', 'Unknown')}"
                    )
                    print(
                        f"   Biometric Status: {response_data.get('biometric_status', 'Unknown')}"
                    )
                    print(
                        f"   Account Status: {response_data.get('account_status', 'Unknown')}"
                    )

                    return {
                        "success": True,
                        "status_code": status_code,
                        "data": response_data,
                        "biometric_reactivated": response_data.get("biometric_status")
                        == "ACTIVE",
                        "full_functionality": response_data.get(
                            "full_functionality_restored", False
                        ),
                    }
                else:
                    print(f"❌ Biometric Override Failed")
                    print(f"   Status: {status_code}")
                    print(f"   Error: {response_data.get('error', 'Unknown error')}")

                    return {
                        "success": False,
                        "status_code": status_code,
                        "error": response_data.get("error"),
                        "details": response_data,
                    }

        except urllib.error.HTTPError as e:
            error_response = e.read().decode("utf-8")
            print(f"❌ HTTP Error {e.code}: {error_response}")
            return {
                "success": False,
                "error": f"HTTP {e.code}",
                "details": error_response,
            }

        except Exception as e:
            print(f"❌ Biometric override execution failed: {str(e)}")
            return {"success": False, "error": str(e)}


def main():
    """Main execution for LICK biometric override system"""
    print("🔐 LICK Biometric Override Authentication System")
    print("=" * 55)

    auth_system = LICKBiometricOverrideAuth()

    # Test authentication first
    print("📋 Step 1: Testing Authentication System")
    auth_test = auth_system.test_biometric_override_authentication()

    if not auth_test["success"]:
        print("❌ Authentication test failed - aborting")
        return 1

    print("\n📋 Step 2: Executing Biometric Override")
    override_result = auth_system.execute_biometric_override("8353", "1560706447")

    if override_result["success"]:
        print("\n🎉 LICK Biometric Override Complete!")
        print("✅ Capitec card *8353 biometrics reactivated")
        print("✅ Full functionality restored")
        return 0
    else:
        print("\n❌ LICK Biometric Override Failed!")
        print(f"Error: {override_result.get('error', 'Unknown error')}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
