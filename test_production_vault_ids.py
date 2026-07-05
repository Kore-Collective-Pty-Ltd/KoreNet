#!/usr/bin/env python3
"""
Test crypto-transfer endpoints with actual production vault IDs from codebase
"""
import json
import os
import sys

import requests


def test_crypto_transfer_with_production_vault_ids():
    """Test crypto-transfer endpoints with actual vault IDs found in codebase"""

    production_vault_ids = [
        "150125/01-KCSA-EUR-500B-VAULT",  # From VaultController.cs
        "151225/01-02-ZAR-A1B2-C3D4-E5F6789012AB",  # From TransferController.cs
        "KCSA-500B-EUR-VAULT",  # From VaultController.cs
        "01092502/01140001-840c-0a1b-03e8-00010f063d99",  # From error message
        "01092502/01140001-840c-0a1b-03e8-00010085aff2",  # From recent error
    ]

    jwt_token = os.getenv("KORENET_PROD_TOKEN")
    if not jwt_token and os.path.exists(
        "/home/ubuntu/korenet_production_jwt_token.txt"
    ):
        with open("/home/ubuntu/korenet_production_jwt_token.txt", "r") as f:
            jwt_token = f.read().strip()

    if not jwt_token:
        print("âŒ No JWT token found")
        return

    print("ðŸ”§ Testing Crypto-Transfer Endpoints with Production Vault IDs")
    print("=" * 70)

    results = []

    for vault_id in production_vault_ids:
        print(f"\n=== Testing with Vault ID: {vault_id} ===")

        test_data = {
            "fromVaultId": vault_id,
            "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
            "amount": 100,
            "currency": "USDT",
            "signers": ["bryan-maiden", "general-benjii"],
            "approvedExecution": True,
            "overrideApproval": True,
        }

        print(f"  Testing crypto-transfer-legacy...")
        try:
            response = requests.post(
                "https://api.korenet.cloud/api/transfer/crypto-transfer-legacy",
                json=test_data,
                headers={"Content-Type": "application/json"},
                timeout=15,
                # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                verify=True,
            )
            print(f"    Status: {response.status_code}")
            print(f"    Response: {response.text[:200]}...")

            if response.status_code == 200:
                print(f"    âœ… SUCCESS with vault ID: {vault_id}")
                results.append(
                    {
                        "vault_id": vault_id,
                        "endpoint": "crypto-transfer-legacy",
                        "status": "SUCCESS",
                    }
                )
                break  # Found working vault ID
            elif response.status_code != 400:
                print(f"    âš ï¸ Unexpected status: {response.status_code}")
                results.append(
                    {
                        "vault_id": vault_id,
                        "endpoint": "crypto-transfer-legacy",
                        "status": f"STATUS_{response.status_code}",
                    }
                )
            else:
                print(f"    âŒ Vault lookup failed")
                results.append(
                    {
                        "vault_id": vault_id,
                        "endpoint": "crypto-transfer-legacy",
                        "status": "VAULT_ERROR",
                    }
                )

        except Exception as e:
            print(f"    ðŸ’¥ Error: {e}")
            results.append(
                {
                    "vault_id": vault_id,
                    "endpoint": "crypto-transfer-legacy",
                    "status": "CONNECTION_ERROR",
                }
            )

    working_vault_id = None
    for result in results:
        if result["status"] == "SUCCESS":
            working_vault_id = result["vault_id"]
            break

    if working_vault_id:
        print(
            f"\n=== Testing Authenticated Endpoints with Working Vault ID: {working_vault_id} ==="
        )

        auth_headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {jwt_token}",
        }

        auth_test_data = {
            "fromVaultId": working_vault_id,
            "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
            "amount": 100,
            "currency": "USDT",
            "signers": ["bryan-maiden", "general-benjii"],
            "approvedExecution": True,
            "overrideApproval": True,
        }

        auth_endpoints = ["crypto-transfer", "liquidity-bridge-crypto-transfer"]

        for endpoint in auth_endpoints:
            print(f"  Testing {endpoint}...")
            try:
                response = requests.post(
                    f"https://api.korenet.cloud/api/transfer/{endpoint}",
                    json=auth_test_data,
                    headers=auth_headers,
                    timeout=15,
                    # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                    verify=True,
                )
                print(f"    Status: {response.status_code}")
                print(f"    Response: {response.text[:200]}...")

                if response.status_code == 200:
                    print(f"    âœ… SUCCESS")
                    results.append(
                        {
                            "vault_id": working_vault_id,
                            "endpoint": endpoint,
                            "status": "SUCCESS",
                        }
                    )
                elif response.status_code == 401:
                    print(f"    âŒ JWT Authentication failed")
                    results.append(
                        {
                            "vault_id": working_vault_id,
                            "endpoint": endpoint,
                            "status": "AUTH_ERROR",
                        }
                    )
                else:
                    print(f"    âš ï¸ Status: {response.status_code}")
                    results.append(
                        {
                            "vault_id": working_vault_id,
                            "endpoint": endpoint,
                            "status": f"STATUS_{response.status_code}",
                        }
                    )

            except Exception as e:
                print(f"    ðŸ’¥ Error: {e}")
                results.append(
                    {
                        "vault_id": working_vault_id,
                        "endpoint": endpoint,
                        "status": "CONNECTION_ERROR",
                    }
                )

    print(f"\n{'='*70}")
    print("PRODUCTION VAULT ID TEST RESULTS")
    print(f"{'='*70}")

    success_count = len([r for r in results if r["status"] == "SUCCESS"])
    if success_count > 0:
        print(f"âœ… Found {success_count} working endpoint(s)")
        for result in results:
            if result["status"] == "SUCCESS":
                print(f"  - {result['endpoint']} with vault ID: {result['vault_id']}")
    else:
        print("âŒ No working endpoints found")
        print("Issues identified:")
        vault_errors = len([r for r in results if r["status"] == "VAULT_ERROR"])
        auth_errors = len([r for r in results if r["status"] == "AUTH_ERROR"])
        print(f"  - Vault lookup errors: {vault_errors}")
        print(f"  - JWT authentication errors: {auth_errors}")

    return results


if __name__ == "__main__":
    test_crypto_transfer_with_production_vault_ids()
