#!/usr/bin/env python3
"""
Direct test of vault creation endpoint to debug 400 error
"""

import json

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def test_vault_creation():
    """Test vault creation with exact working pattern"""

    print("=== Testing Vault Creation Endpoint ===")

    vault_data = {
        "ownerId": "SASFIN-78602509692",
        "initialBalance": 2000000.0,
        "currency": "ZAR",
        "vaultName": "Sasfin Bank Vault - Mr OBEY KAHUNGWA",
    }

    print(f"Payload: {json.dumps(vault_data, indent=2)}")

    try:
        response = requests.post(
            "https://api.korenet.cloud/api/vault/paylockx",
            json=vault_data,
            headers={"Content-Type": "application/json"},
            timeout=15,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )

        print(f"Status Code: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        print(f"Response Body: {response.text}")

        if response.status_code == 200:
            result = response.json()
            vault_id = result.get("vaultId", "N/A")
            print(f"âœ… Vault created: {vault_id}")
            return vault_id
        else:
            print(f"âŒ Vault creation failed: {response.status_code}")
            print(f"Error details: {response.text}")
            return None

    except Exception as e:
        print(f"âŒ Error: {e}")
        return None


if __name__ == "__main__":
    test_vault_creation()
