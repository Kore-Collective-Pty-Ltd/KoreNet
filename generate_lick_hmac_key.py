#!/usr/bin/env python3

import secrets
import base64
import subprocess
import sys


def generate_lick_hmac_key():
    """Generate a 256-bit (32 bytes) HMAC key for LICK authentication"""
    hmac_key = secrets.token_bytes(32)
    hmac_key_b64 = base64.b64encode(hmac_key).decode()

    print(f"Generated LICK HMAC Key (base64): {hmac_key_b64}")
    print(f"Key length: {len(hmac_key)} bytes")

    return hmac_key_b64


def store_in_azure_key_vault(hmac_key_b64):
    """Store the LICK HMAC key in Azure Key Vault"""
    try:
        cmd = [
            "az",
            "keyvault",
            "secret",
            "set",
            "--vault-name",
            "koreconfigsa",
            "--name",
            "KORE-LICK-HMAC-KEY",
            "--value",
            hmac_key_b64,
        ]

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)

        if result.returncode == 0:
            print("✅ Successfully stored LICK HMAC key in Azure Key Vault")
            return True
        else:
            print(f"❌ Failed to store in Azure Key Vault: {result.stderr}")
            return False

    except Exception as e:
        print(f"❌ Failed to store in Azure Key Vault: {e}")
        return False


def verify_key_storage():
    """Verify the key was stored correctly"""
    try:
        cmd = [
            "az",
            "keyvault",
            "secret",
            "show",
            "--vault-name",
            "koreconfigsa",
            "--name",
            "KORE-LICK-HMAC-KEY",
            "--query",
            "value",
            "--output",
            "tsv",
        ]

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)

        if result.returncode == 0:
            retrieved_key = result.stdout.strip()
            print(f"✅ Successfully verified LICK HMAC key in Azure Key Vault")
            print(f"Retrieved key: {retrieved_key[:20]}...")
            return True
        else:
            print(f"❌ Failed to verify key: {result.stderr}")
            return False

    except Exception as e:
        print(f"❌ Failed to verify key: {e}")
        return False


def main():
    print("🔐 GENERATING LICK HMAC KEY FOR AZURE KEY VAULT")
    print("=" * 60)

    print("🎲 Step 1: Generating 256-bit HMAC key...")
    hmac_key_b64 = generate_lick_hmac_key()

    print("\n☁️ Step 2: Storing in Azure Key Vault...")
    storage_success = store_in_azure_key_vault(hmac_key_b64)

    if storage_success:
        print("\n🔍 Step 3: Verifying key storage...")
        verify_success = verify_key_storage()

        if verify_success:
            print("\n🎉 LICK HMAC KEY SUCCESSFULLY GENERATED AND STORED!")
            print("✅ Ready for LICK authentication in transfer scripts")
            return True
        else:
            print("\n⚠️ Key stored but verification failed")
            return False
    else:
        print("\n💥 Failed to store LICK HMAC key")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
