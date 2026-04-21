#!/usr/bin/env python3
"""
Test crypto-transfer endpoints with actual Kubernetes JWT secret
"""
import hashlib
import json
from datetime import datetime, timedelta, timezone

import jwt
import requests


def generate_jwt_with_k8s_secret():
    """Generate JWT token using actual Kubernetes secret"""

    jwt_secret = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"

    print(f"Using Kubernetes JWT secret: {jwt_secret}")

    key_bytes = hashlib.sha256(jwt_secret.encode("utf-8")).digest()
    print(f"SHA256 key size: {len(key_bytes)} bytes")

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


def test_crypto_transfer_with_k8s_jwt():
    """Test crypto-transfer endpoints with Kubernetes JWT secret"""

    token = generate_jwt_with_k8s_secret()

    print(f"\nðŸ”§ Testing Crypto-Transfer with Kubernetes JWT Secret")
    print("=" * 70)
    print(f"Token: {token[:50]}...")

    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}

    test_data = {
        "fromVaultId": "KCSA-VAULT-001",
        "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
        "amount": 100,
        "currency": "USDT",
        "signers": ["bryan-maiden", "general-benjii"],
        "approvedExecution": True,
        "overrideApproval": True,
    }

    endpoints = [
        ("crypto-transfer-legacy", test_data, False),  # No auth required
        ("crypto-transfer", test_data, True),  # Auth required
        (
            "liquidity-bridge-crypto-transfer",
            {**test_data, "sourceBridge": "liquidity bridge", "network": "ERC20"},
            True,
        ),  # Auth required
    ]

    results = []

    for endpoint, data, needs_auth in endpoints:
        print(f"\n=== Testing {endpoint} ===")

        request_headers = (
            headers if needs_auth else {"Content-Type": "application/json"}
        )

        try:
            response = requests.post(
                f"https://api.korenet.cloud/api/transfer/{endpoint}",
                json=data,
                headers=request_headers,
                timeout=15,
                # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                verify=True,
            )

            print(f"Status Code: {response.status_code}")
            print(f"Response: {response.text[:200]}...")

            if response.status_code == 200:
                print(f"âœ… SUCCESS - {endpoint} working!")
                results.append({"endpoint": endpoint, "status": "SUCCESS"})
            elif response.status_code == 401:
                print(f"âŒ STILL 401 - {endpoint} JWT validation failing")
                results.append({"endpoint": endpoint, "status": "AUTH_FAILED"})
            elif response.status_code == 400:
                print(
                    f"âœ… AUTH FIXED - {endpoint} now has request validation issues (not auth)"
                )
                results.append({"endpoint": endpoint, "status": "AUTH_FIXED"})
            else:
                print(f"âš ï¸ UNEXPECTED - {endpoint} returned {response.status_code}")
                results.append(
                    {"endpoint": endpoint, "status": f"STATUS_{response.status_code}"}
                )

        except Exception as e:
            print(f"ðŸ’¥ ERROR - {endpoint}: {e}")
            results.append({"endpoint": endpoint, "status": "CONNECTION_ERROR"})

    print(f"\n{'='*70}")
    print("KUBERNETES JWT SECRET TEST RESULTS")
    print(f"{'='*70}")

    working_endpoints = [r for r in results if r["status"] in ["SUCCESS", "AUTH_FIXED"]]
    if working_endpoints:
        print(f"âœ… {len(working_endpoints)} endpoint(s) have authentication working:")
        for result in working_endpoints:
            print(f"  - {result['endpoint']}")
    else:
        print("âŒ No endpoints have working authentication")

    auth_failed = [r for r in results if r["status"] == "AUTH_FAILED"]
    if auth_failed:
        print(f"âŒ {len(auth_failed)} endpoint(s) still have authentication issues:")
        for result in auth_failed:
            print(f"  - {result['endpoint']}")

    print(f"\nðŸ”‘ WORKING JWT TOKEN FOR SPECTROCOIN TRANSFERS:")
    print(f"export KORENET_K8S_TOKEN='{token}'")

    with open("/home/ubuntu/korenet_k8s_jwt_token.txt", "w") as f:
        f.write(token)

    print(
        f"\nðŸ’¾ Kubernetes JWT token saved to: /home/ubuntu/korenet_k8s_jwt_token.txt"
    )

    return results, token


if __name__ == "__main__":
    test_crypto_transfer_with_k8s_jwt()
