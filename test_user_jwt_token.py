#!/usr/bin/env python3
"""
Test script using the exact JWT token provided by the user
"""

import requests


def test_with_user_token():
    user_jwt_token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3NTU3MDA5MjIsImlhdCI6MTc1NTYxNDUyMiwic3ViIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsIm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwicm9sZSI6InN1cGVyYWRtaW4iLCJwZXJtaXNzaW9ucyI6WyJ2YXVsdDpjcmVhdGUiLCJ2YXVsdDpyZWFkIiwidmF1bHQ6dXBkYXRlIiwidmF1bHQ6ZGVsZXRlIiwidHJhbnNmZXI6ZXhlY3V0ZSIsInRyYW5zZmVyOnJlYWQiLCJ0cmFuc2ZlcjphcHByb3ZlIiwiYmxvY2tjaGFpbjphY2Nlc3MiLCJibG9ja2NoYWluOm1haW5uZXQiLCJibG9ja2NoYWluOnByb2R1Y3Rpb24iXSwidXNlcm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwidmF1bHRfYWNjZXNzIjpbIktPUkUtS0NTQS1FVVI1MDBCIl0sImJsb2NrY2hhaW5fbW9kZSI6IlBST0RVQ1RJT04ifQ.vZa2X7Vi1Dz7AND-5ylEzEqMzttiDbA6azsET5HlPbA"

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
                print("âœ… SUCCESS: Vault balance check successful")
                return True
            else:
                print("âŒ FAILED: Vault balance check failed")

        except Exception as e:
            print(f"âŒ ERROR: {str(e)}")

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
            print("âœ… SUCCESS: Get vaults successful")
            return True
        else:
            print("âŒ FAILED: Get vaults failed")

    except Exception as e:
        print(f"âŒ ERROR: {str(e)}")

    return False


if __name__ == "__main__":
    print("=" * 80)
    print("ðŸ” Testing with User's JWT Token")
    print("=" * 80)

    success = test_with_user_token()

    if success:
        print("\nâœ… Authentication successful! Ready to run USDT purchase.")
    else:
        print("\nâŒ Authentication failed. Need to investigate further.")
