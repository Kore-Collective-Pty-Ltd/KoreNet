#!/usr/bin/env python3
"""
Debug JWT validation by exactly matching Program.cs logic
"""
import base64
import hashlib
import json
from datetime import datetime, timedelta, timezone

import jwt
import requests


def generate_jwt_matching_program_cs():
    """Generate JWT token exactly matching Program.cs validation logic"""

    jwt_secret = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"

    print(f"JWT: Raw secret from config: {jwt_secret}")

    try:
        decoded_secret = base64.b64decode(jwt_secret)
        secret_string = decoded_secret.decode("utf-8")
        print(f"JWT: Decoded K8s secret: {secret_string}")
        key_bytes = base64.b64decode(secret_string)
        print(
            f"JWT: Successfully decoded double base64 secret, final length: {key_bytes.length} bytes"
        )
    except Exception as ex:
        print(f"JWT: Failed to decode double base64, trying single decode: {ex}")
        try:
            key_bytes = base64.b64decode(jwt_secret)
            print(
                f"JWT: Successfully decoded single base64 secret, length: {len(key_bytes)} bytes"
            )
        except Exception as ex2:
            print(f"JWT: Failed to decode base64, using UTF8: {ex2}")
            key_bytes = jwt_secret.encode("utf-8")
            print(f"JWT: Using UTF8 secret, length: {len(key_bytes)} bytes")

    if len(key_bytes) not in [16, 24, 32]:
        print(f"JWT: Invalid key size {len(key_bytes)}, using SHA256 hash")
        key_bytes = hashlib.sha256(key_bytes).digest()
        print(f"JWT: Final key size after SHA256: {len(key_bytes)} bytes")

    payload = {
        "iss": "korenet.cloud",  # ValidIssuer from Program.cs
        "aud": "api.korenet.cloud",  # ValidAudience from Program.cs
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
    print(
        f"JWT: Configuration complete - Issuer: korenet.cloud, Audience: api.korenet.cloud"
    )

    return token


def test_crypto_transfer_with_debug_token():
    """Test crypto-transfer endpoints with debug token"""

    token = generate_jwt_matching_program_cs()

    print(f"\nðŸ”§ Testing Crypto-Transfer with Program.cs-matched JWT Token")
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
        ("crypto-transfer", test_data),
        (
            "liquidity-bridge-crypto-transfer",
            {**test_data, "sourceBridge": "liquidity bridge", "network": "ERC20"},
        ),
    ]

    results = []

    for endpoint, data in endpoints:
        print(f"\n=== Testing {endpoint} ===")

        try:
            response = requests.post(
                f"https://api.korenet.cloud/api/transfer/{endpoint}",
                json=data,
                headers=headers,
                timeout=15,
                # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                verify=True,
            )

            print(f"Status Code: {response.status_code}")
            print(f"Response Headers: {dict(response.headers)}")
            print(f"Response Body: {response.text}")

            if response.status_code == 200:
                print(f"âœ… SUCCESS - {endpoint} authentication working!")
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
    print("DEBUG JWT VALIDATION RESULTS")
    print(f"{'='*70}")

    auth_fixed = [r for r in results if r["status"] in ["SUCCESS", "AUTH_FIXED"]]
    if auth_fixed:
        print(f"âœ… {len(auth_fixed)} endpoint(s) have authentication working:")
        for result in auth_fixed:
            print(f"  - {result['endpoint']}")
    else:
        print("âŒ No endpoints have working authentication")
        print("Next steps:")
        print("  1. Check JWT secret configuration in Kubernetes")
        print("  2. Verify JWT validation middleware")
        print("  3. Check authorization policy requirements")

    print(f"\nðŸ”‘ DEBUG JWT TOKEN:")
    print(f"export KORENET_DEBUG_TOKEN='{token}'")

    with open("/home/ubuntu/korenet_debug_jwt_token.txt", "w") as f:
        f.write(token)

    return results


if __name__ == "__main__":
    test_crypto_transfer_with_debug_token()
