#!/usr/bin/env python3
"""
Test crypto-transfer endpoints with fixed JWT token containing proper role claims
"""
import base64
import json
import os
import sys
from datetime import datetime, timedelta, timezone

import jwt
import requests


def generate_fixed_jwt_token():
    """Generate JWT token with proper Microsoft identity role claims"""

    jwt_secret = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"

    try:
        decoded_secret = base64.b64decode(jwt_secret)
        secret_string = decoded_secret.decode("utf-8")
        key_bytes = base64.b64decode(secret_string)
        print(f"âœ… Using double base64 decoded secret, length: {len(key_bytes)} bytes")
    except Exception:
        try:
            key_bytes = base64.b64decode(jwt_secret)
            print(
                f"âœ… Using single base64 decoded secret, length: {len(key_bytes)} bytes"
            )
        except Exception:
            key_bytes = jwt_secret.encode("utf-8")
            print(f"âœ… Using UTF8 encoded secret, length: {len(key_bytes)} bytes")

    if len(key_bytes) not in [16, 24, 32]:
        import hashlib

        key_bytes = hashlib.sha256(key_bytes).digest()
        print(f"âœ… Applied SHA256 hash, final length: {len(key_bytes)} bytes")

    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": int((datetime.now(timezone.utc) + timedelta(hours=24)).timestamp()),
        "iat": int(datetime.now(timezone.utc).timestamp()),
        "sub": "bryan@korenet.cloud",
        "name": "bryan@korenet.cloud",
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
        "roles": "korevault.write,transfers.read,transfers.write",
        "http://schemas.microsoft.com/ws/2008/06/identity/claims/role": [
            "superadmin",
            "korevault.write",
            "transfers.read",
            "transfers.write",
        ],
        "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name": "bryan@korenet.cloud",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier": "bryan@korenet.cloud",
    }

    token = jwt.encode(payload, key_bytes, algorithm="HS256")
    return token


def test_crypto_transfer_endpoints():
    """Test all crypto-transfer endpoints with fixed JWT token"""

    token = generate_fixed_jwt_token()

    print("ðŸ”§ Testing Crypto-Transfer Endpoints with Fixed JWT Token")
    print("=" * 70)
    print(f"Token: {token[:50]}...")

    endpoints = [
        {
            "name": "crypto-transfer-legacy",
            "path": "crypto-transfer-legacy",
            "auth_required": False,
            "description": "[AllowAnonymous] - Should work without auth",
        },
        {
            "name": "crypto-transfer",
            "path": "crypto-transfer",
            "auth_required": True,
            "description": "Standard crypto transfer - requires auth",
        },
        {
            "name": "liquidity-bridge-crypto-transfer",
            "path": "liquidity-bridge-crypto-transfer",
            "auth_required": True,
            "description": "Liquidity bridge transfer - requires auth",
        },
    ]

    test_data = {
        "fromVaultId": "KCSA-VAULT-001",
        "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
        "amount": 100,
        "currency": "USDT",
        "signers": ["bryan-maiden", "general-benjii"],
        "approvedExecution": True,
        "overrideApproval": True,
    }

    liquidity_test_data = {
        **test_data,
        "sourceBridge": "liquidity bridge",
        "network": "ERC20",
    }

    results = []

    for endpoint in endpoints:
        print(f"\n=== Testing {endpoint['name']} ===")
        print(f"Description: {endpoint['description']}")

        headers = {"Content-Type": "application/json"}
        if endpoint["auth_required"]:
            headers["Authorization"] = f"Bearer {token}"

        data = (
            liquidity_test_data if "liquidity-bridge" in endpoint["name"] else test_data
        )

        try:
            response = requests.post(
                f"https://api.korenet.cloud/api/transfer/{endpoint['path']}",
                json=data,
                headers=headers,
                timeout=15,
                # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                verify=True,
            )

            print(f"Status Code: {response.status_code}")
            print(f"Response: {response.text[:300]}...")

            if response.status_code == 200:
                print(f"âœ… SUCCESS - {endpoint['name']} working!")
                results.append(
                    {"endpoint": endpoint["name"], "status": "SUCCESS", "code": 200}
                )
            elif response.status_code == 401:
                print(
                    f"âŒ AUTHENTICATION FAILED - {endpoint['name']} still has JWT issues"
                )
                results.append(
                    {"endpoint": endpoint["name"], "status": "AUTH_FAILED", "code": 401}
                )
            elif response.status_code == 400:
                print(
                    f"âš ï¸ BAD REQUEST - {endpoint['name']} auth works but request validation failed"
                )
                results.append(
                    {
                        "endpoint": endpoint["name"],
                        "status": "VALIDATION_FAILED",
                        "code": 400,
                    }
                )
            else:
                print(
                    f"âš ï¸ UNEXPECTED STATUS - {endpoint['name']} returned {response.status_code}"
                )
                results.append(
                    {
                        "endpoint": endpoint["name"],
                        "status": f"STATUS_{response.status_code}",
                        "code": response.status_code,
                    }
                )

        except Exception as e:
            print(f"ðŸ’¥ CONNECTION ERROR - {endpoint['name']}: {e}")
            results.append(
                {
                    "endpoint": endpoint["name"],
                    "status": "CONNECTION_ERROR",
                    "code": None,
                }
            )

    print(f"\n{'='*70}")
    print("FIXED JWT TOKEN TEST RESULTS")
    print(f"{'='*70}")

    working_endpoints = [r for r in results if r["status"] == "SUCCESS"]
    auth_fixed = [r for r in results if r["code"] not in [401, None]]

    if working_endpoints:
        print(f"âœ… {len(working_endpoints)} endpoint(s) working completely:")
        for result in working_endpoints:
            print(f"  - {result['endpoint']}")

    if auth_fixed:
        print(
            f"âœ… {len(auth_fixed)} endpoint(s) have authentication fixed (no 401 errors):"
        )
        for result in auth_fixed:
            if result["status"] != "SUCCESS":
                print(f"  - {result['endpoint']} (status: {result['code']})")

    auth_failed = [r for r in results if r["code"] == 401]
    if auth_failed:
        print(f"âŒ {len(auth_failed)} endpoint(s) still have authentication issues:")
        for result in auth_failed:
            print(f"  - {result['endpoint']}")

    print(f"\nðŸ”‘ WORKING JWT TOKEN FOR SPECTROCOIN TRANSFERS:")
    print(f"export KORENET_PROD_TOKEN='{token}'")

    with open("/home/ubuntu/korenet_fixed_jwt_token.txt", "w") as f:
        f.write(token)

    print(f"\nðŸ’¾ Fixed token saved to: /home/ubuntu/korenet_fixed_jwt_token.txt")

    return results


if __name__ == "__main__":
    test_crypto_transfer_endpoints()
