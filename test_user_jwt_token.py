#!/usr/bin/env python3
"""
Test script using the exact JWT token provided by the user
"""

import os
import requests


def test_with_user_token():
    user_jwt_token = os.environ["KORENET_SUPERADMIN_JWT"]

    api_url = "https://api.korenet.cloud/api"

    vault_ids = [
        "KORE-KCSA-EUR500B",  # From the user's token vault_access
        "liquidity-bridge",
        "00000000-0000-0000-0000-500000000000",
    ]

    for vault_id in vault_ids:
        print(f"\nðŸ” Testing vault ID: {vault_id}")

        headers = {
            "Authorization": f"Bearer {user_jwt_token}",
            "Content-Type": "application/json",
            "X-KoreNet-Client": "vault-test/v1.0",
        }

        balance_url = f"{api_url}/vault/{vault_id}/balance"

        try:
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            response = requests.get(
                balance_url, headers=headers, timeout=30, verify=True
            )

            print(f"Status code: {response.status_code}")
            print(f"Response: {response.text}")

            if response.status_code == 200:
                print("✅ SUCCESS: Vault balance check successful")
                return True
            else:
                print("❌ FAILED: Vault balance check failed")

        except Exception as e:
            print(f"❌ ERROR: {str(e)}")

    print(f"\nðŸ” Testing get-vaults endpoint")

    headers = {
        "Authorization": f"Bearer {user_jwt_token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "vault-test/v1.0",
    }

    vaults_url = f"{api_url}/vault/get-vaults"

    try:
        # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
        response = requests.get(vaults_url, headers=headers, timeout=30, verify=True)

        print(f"Status code: {response.status_code}")
        print(f"Response: {response.text[:500]}...")  # Truncate long responses

        if response.status_code == 200:
            print("✅ SUCCESS: Get vaults successful")
            return True
        else:
            print("❌ FAILED: Get vaults failed")

    except Exception as e:
        print(f"❌ ERROR: {str(e)}")

    return False


if __name__ == "__main__":
    print("=" * 80)
    print("ðŸ” Testing with User's JWT Token")
    print("=" * 80)

    success = test_with_user_token()

    if success:
        print("\n✅ Authentication successful! Ready to run USDT purchase.")
    else:
        print("\n❌ Authentication failed. Need to investigate further.")
