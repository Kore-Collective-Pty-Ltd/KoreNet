#!/usr/bin/env python3
"""
Generate New LICK Signature for General Benjii
==============================================

This script generates a secure LICK HMAC-SHA256 signature key for General Benjii
to be used in the KoreNet dual authorization system.

Security Features:
- Cryptographically secure random key generation
- Base64 URL-safe encoding
- 256-bit key strength for HMAC-SHA256
- Production-grade entropy
"""

import os
import sys
import base64
import secrets
import hmac
import hashlib
import json
from datetime import datetime, timezone


class LICKSignatureGenerator:
    def __init__(self):
        self.key_length = 32  # 256 bits for strong HMAC-SHA256
        self.encoding = "utf-8"

    def generate_secure_key(self) -> str:
        """Generate a cryptographically secure random key"""
        # Use secrets module for cryptographically strong random generation
        random_bytes = secrets.token_bytes(self.key_length)

        # Encode as base64 URL-safe (no padding)
        key_b64 = base64.urlsafe_b64encode(random_bytes).rstrip(b"=").decode("ascii")

        return key_b64

    def test_signature_generation(self, key: str) -> dict:
        """Test the generated key by creating a sample signature"""
        test_message = "KoreNet-General-Benjii-LICK-Test-Message-2025"
        timestamp = str(int(datetime.now(timezone.utc).timestamp()))

        try:
            # Decode the base64 key
            key_bytes = base64.urlsafe_b64decode(key + "==")  # Add padding if needed

            # Create test signature
            message_bytes = (test_message + timestamp).encode(self.encoding)
            signature = hmac.new(key_bytes, message_bytes, hashlib.sha256).digest()
            signature_b64 = (
                base64.urlsafe_b64encode(signature).rstrip(b"=").decode("ascii")
            )

            return {
                "success": True,
                "test_message": test_message,
                "timestamp": timestamp,
                "signature": signature_b64,
                "key_length_bits": len(key_bytes) * 8,
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def generate_benjii_signature_key(self) -> dict:
        """Generate complete LICK signature configuration for General Benjii"""
        print("🔐 Generating New LICK Signature for General Benjii")
        print("=" * 60)

        # Generate the main signature key
        signature_key = self.generate_secure_key()

        # Test the key
        test_result = self.test_signature_generation(signature_key)

        if not test_result["success"]:
            return {
                "success": False,
                "error": f"Key validation failed: {test_result['error']}",
            }

        # Generate additional security metadata
        generation_time = datetime.now(timezone.utc)

        # Create comprehensive configuration
        benjii_config = {
            "identity": {
                "name": "General Benjii",
                "role": "Dual Authorization Signatory",
                "authority_level": "EXECUTIVE",
                "clearance": "TOP_SECRET_KoreNet",
            },
            "signature_key": {
                "key": signature_key,
                "algorithm": "HMAC-SHA256",
                "key_length_bits": 256,
                "encoding": "base64-urlsafe",
                "generated": generation_time.isoformat(),
                "expires": None,  # No expiration for executive keys
                "rotation_required": False,
            },
            "security_attributes": {
                "high_value_authorization": True,
                "emergency_override": True,
                "vault_access": True,
                "settlement_authority": True,
                "transaction_limit_override": True,
            },
            "usage_context": {
                "primary_use": "KoreNet Dual Authorization System",
                "secondary_use": "Emergency Override Operations",
                "compatible_systems": ["KoreNet", "KoreVault", "Ledger Watcher"],
                "environment": "PRODUCTION",
            },
            "test_validation": test_result,
        }

        print(f"✅ Key Generation Successful")
        print(f"   Algorithm: HMAC-SHA256")
        print(f"   Key Length: 256 bits")
        print(f"   Encoding: Base64 URL-Safe")
        print(f"   Generated: {generation_time.strftime('%Y-%m-%d %H:%M:%S UTC')}")
        print(f"   Test Signature: ✅ Valid")

        return {
            "success": True,
            "configuration": benjii_config,
            "signature_key": signature_key,
        }


def main():
    """Main execution function"""
    print("🚀 KoreNet LICK Signature Generator for General Benjii")
    print("=" * 70)

    generator = LICKSignatureGenerator()
    result = generator.generate_benjii_signature_key()

    if not result["success"]:
        print(f"❌ Generation failed: {result['error']}")
        return 1

    config = result["configuration"]
    signature_key = result["signature_key"]

    # Display the key information
    print(f"\n🔑 GENERATED LICK SIGNATURE KEY FOR GENERAL BENJII:")
    print(f"=" * 70)
    print(f"Key: {signature_key}")
    print(f"Algorithm: {config['signature_key']['algorithm']}")
    print(f"Strength: {config['signature_key']['key_length_bits']} bits")
    print(f"Generated: {config['signature_key']['generated']}")

    # Save to configuration file
    config_filename = f"benjii_lick_config_{int(datetime.now().timestamp())}.json"
    try:
        with open(config_filename, "w") as f:
            json.dump(config, f, indent=2, default=str)
        print(f"\n💾 Configuration saved to: {config_filename}")
    except Exception as e:
        print(f"\n⚠️  Could not save config file: {e}")

    # Display environment variable format
    print(f"\n📋 ENVIRONMENT VARIABLE CONFIGURATION:")
    print(f"=" * 70)
    print(f"Add this to your .env.production file:")
    print(f'export BENJII_SIGNATURE_KEY="{signature_key}"')

    # Display Azure Key Vault command
    print(f"\n☁️  AZURE KEY VAULT STORAGE:")
    print(f"=" * 70)
    print(f"Store securely in Azure Key Vault with:")
    print(
        f'az keyvault secret set --vault-name koreconfigsa --name benjii-signature-key --value "{signature_key}"'
    )

    print(f"\n🎉 LICK Signature Generation Complete!")
    print(f"General Benjii is now authorized for dual authorization operations.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
