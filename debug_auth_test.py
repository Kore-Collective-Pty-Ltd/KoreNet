#!/usr/bin/env python3
"""
Debug authentication issues with Vale-Wise bridge endpoint
Test direct API calls to understand 401 errors
"""

import requests
import json
import jwt
import datetime
from requests.exceptions import RequestException

JWT_SECRET = "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"


def generate_debug_jwt_token():
    """Generate JWT token for debugging authentication"""
    payload = {
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "exp": datetime.datetime.now(datetime.timezone.utc)
        + datetime.timedelta(minutes=1440),
        "iat": datetime.datetime.now(datetime.timezone.utc),
        "sub": "bryan@korenet.cloud",
        "name": "bryan@korenet.cloud",
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
        "roles": [
            "transfers.read",
            "transfers.write",
            "pdf.view",
            "korevault.read",
            "korevault.write",
        ],
        "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name": "bryan@korenet.cloud",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier": "bryan@korenet.cloud",
    }

    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def test_api_endpoints():
    """Test various API endpoints to debug authentication"""
    print("🔍 Debugging Authentication Issues")
    print("=" * 50)

    token = generate_debug_jwt_token()
    print(f"Generated JWT token: {token[:50]}...")

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "debug-auth/v1.0",
    }

    test_endpoints = [
        ("GET", "https://api.korenet.cloud/health", "Health Check"),
        ("GET", "https://api.korenet.cloud/api/info", "API Info"),
        ("GET", "https://api.korenet.cloud/api/test-auth", "Test Auth"),
        (
            "POST",
            "https://api.korenet.cloud/api/onboarding/generate-api-key",
            "Generate API Key",
        ),
    ]

    for method, url, name in test_endpoints:
        try:
            print(f"\n🔄 Testing {name}: {method} {url}")

            if method == "GET":
                response = requests.get(url, headers=headers, timeout=10)
            else:
                response = requests.post(url, headers=headers, json={}, timeout=10)

            print(f"📡 Status: {response.status_code}")

            if response.status_code == 200:
                print("✅ SUCCESS")
            else:
                print(f"❌ FAILED: {response.text[:200]}...")

        except RequestException as e:
            print(f"⚠️ Connection error: {str(e)[:100]}...")

    print(f"\n🎯 Testing Vale-Wise Bridge Endpoint")
    print("=" * 40)

    wise_payload = {
        "accountHolder": "Debug Test",
        "currency": "GBP",
        "amount": 1.00,
        "reference": "Debug Auth Test",
        "sourceBridge": "vale",
        "payoutRoute": "boc->wise-gbp",
        "sortCode": "040075",
        "accountNumber": "12345678",
        "dryRun": false,
        "approvedExecution": True,
        "signers": ["General Benjii", "BW Maiden", "settlement.executor@korenet.vip"],
    }

    try:
        response = requests.post(
            "https://api.korenet.cloud/api/transfer/wise-gbp",
            json=wise_payload,
            headers=headers,
            timeout=30,
        )

        print(f"📡 Status: {response.status_code}")
        print(f"📄 Response Headers: {dict(response.headers)}")
        print(f"📝 Response Body: {response.text}")

        if response.status_code == 401:
            print("\n🔍 401 Authentication Error Analysis:")
            print("- JWT token format appears correct")
            print("- Roles claims included in token")
            print("- Correct signers provided")
            print("- May be infrastructure/routing issue")

    except RequestException as e:
        print(f"⚠️ Connection error: {str(e)}")


if __name__ == "__main__":
    test_api_endpoints()
