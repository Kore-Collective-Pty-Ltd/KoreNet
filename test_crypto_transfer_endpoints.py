#!/usr/bin/env python3
"""
Test crypto-transfer endpoints to investigate 401 authorization errors
"""
import json
import os
import sys

import requests


def test_crypto_transfer_endpoint(endpoint_path, use_auth=False):
    """Test a specific crypto-transfer endpoint"""

    print(f"\n=== Testing {endpoint_path} ===")

    test_data = {
        "fromVaultId": "test-vault-id",
        "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
        "amount": 100,
        "currency": "USDT",
        "signers": ["bryan-maiden", "general-benjii"],
        "approvedExecution": True,
        "overrideApproval": True,
    }

    headers = {"Content-Type": "application/json"}

    if use_auth:
        jwt_token = os.getenv("KORENET_PROD_TOKEN")
        if jwt_token:
            clean_token = (
                jwt_token.strip().split("\n")[-1]
                if "\n" in jwt_token
                else jwt_token.strip()
            )
            headers["Authorization"] = f"Bearer {clean_token}"
            print(f"Using JWT token: {clean_token[:50]}...")
        else:
            print("No JWT token found in environment")

    try:
        url = f"https://api.korenet.cloud/api/transfer/{endpoint_path}"
        print(f"URL: {url}")
        print(f"Headers: {headers}")
        print(f"Data: {json.dumps(test_data, indent=2)}")

        response = requests.post(
            url,
            json=test_data,
            headers=headers,
            timeout=15,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )

        print(f"Status Code: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        print(f"Response Body: {response.text}")

        return response.status_code, response.text

    except Exception as e:
        print(f"Error: {e}")
        return None, str(e)


def main():
    """Test all crypto-transfer endpoints"""

    print("KoreNet Crypto-Transfer Endpoint Investigation")
    print("=" * 60)

    endpoints = [
        ("crypto-transfer-legacy", False),  # Should work without auth (AllowAnonymous)
        ("crypto-transfer", True),  # Requires auth
        ("liquidity-bridge-crypto-transfer", True),  # Requires auth
    ]

    results = []

    for endpoint, needs_auth in endpoints:
        status_code, response = test_crypto_transfer_endpoint(endpoint, needs_auth)
        results.append(
            {
                "endpoint": endpoint,
                "needs_auth": needs_auth,
                "status_code": status_code,
                "response": response,
            }
        )

    print(f"\n{'='*60}")
    print("ENDPOINT TEST RESULTS")
    print(f"{'='*60}")

    for result in results:
        endpoint = result["endpoint"]
        status = result["status_code"]
        auth_status = "WITH AUTH" if result["needs_auth"] else "NO AUTH"

        if status == 200:
            print(f"âœ… {endpoint} ({auth_status}): SUCCESS")
        elif status == 401:
            print(f"âŒ {endpoint} ({auth_status}): 401 UNAUTHORIZED")
        elif status is None:
            print(f"ðŸ’¥ {endpoint} ({auth_status}): CONNECTION ERROR")
        else:
            print(f"âš ï¸ {endpoint} ({auth_status}): {status}")

    print(f"\n{'='*60}")
    print("ALTERNATIVE ENDPOINT SUGGESTIONS")
    print(f"{'='*60}")

    working_endpoints = [r for r in results if r["status_code"] == 200]
    if working_endpoints:
        print("âœ… Working endpoints found:")
        for endpoint in working_endpoints:
            print(f"  - {endpoint['endpoint']}")
    else:
        print("âŒ No working endpoints found")
        print("Suggestions:")
        print("  1. Check JWT token validity")
        print("  2. Verify authorization policies")
        print("  3. Check middleware authentication")
        print("  4. Use liquidity bridge instead of direct crypto transfer")


if __name__ == "__main__":
    main()
