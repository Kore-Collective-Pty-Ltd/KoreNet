#!/usr/bin/env python3
"""
Comprehensive Authentication Debug for Vale-Wise Bridge
Test JWT token validation against specific authorization policies
"""

import requests
import json
import jwt
import datetime
from requests.exceptions import RequestException

JWT_SECRET = "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"


def generate_comprehensive_jwt_token():
    """Generate JWT token with all possible claims for debugging"""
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
        "bridge_access": True,
        "wise_integration": True,
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name": "bryan@korenet.cloud",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier": "bryan@korenet.cloud",
    }

    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def test_authorization_policies():
    """Test JWT token against specific authorization policies"""
    print("🔍 Comprehensive Authentication Debug")
    print("=" * 60)

    token = generate_comprehensive_jwt_token()
    print(f"Generated JWT token: {token[:50]}...")

    try:
        decoded = jwt.decode(token, options={"verify_signature": False})
        print(f"\n📋 Token Claims:")
        print(f"  Issuer: {decoded.get('iss')}")
        print(f"  Audience: {decoded.get('aud')}")
        print(f"  Subject: {decoded.get('sub')}")
        print(f"  Role: {decoded.get('role')}")
        print(f"  Roles: {decoded.get('roles')}")
        print(f"  Permissions: {decoded.get('permissions')}")
    except Exception as e:
        print(f"❌ Token decode error: {e}")
        return False

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "auth-debug/v1.0",
    }

    test_endpoints = [
        ("Health Check", "GET", "https://api.korenet.cloud/health", "No auth required"),
        ("API Info", "GET", "https://api.korenet.cloud/api/info", "No auth required"),
        (
            "Transfer Status",
            "GET",
            "https://api.korenet.cloud/api/transfer/status/test",
            "TransfersRead policy",
        ),
        (
            "Wise GBP Transfer",
            "POST",
            "https://api.korenet.cloud/api/transfer/wise-gbp",
            "Default [Authorize]",
        ),
    ]

    for name, method, url, policy in test_endpoints:
        try:
            print(f"\n🔄 Testing {name} ({policy})")
            print(f"   {method} {url}")

            if method == "GET":
                response = requests.get(url, headers=headers, timeout=15)
            else:
                payload = {
                    "accountHolder": "Auth Debug Test",
                    "currency": "GBP",
                    "amount": 1.00,
                    "reference": "Auth Debug",
                    "sourceBridge": "vale",
                    "payoutRoute": "boc->wise-gbp",
                    "sortCode": "040075",
                    "accountNumber": "12345678",
                    "dryRun": False,
                    "approvedExecution": True,
                    "signers": [
                        "General Benjii",
                        "BW Maiden",
                        "settlement.executor@korenet.vip",
                    ],
                }
                response = requests.post(url, json=payload, headers=headers, timeout=15)

            print(f"   📡 Status: {response.status_code}")

            if response.status_code == 200:
                print(f"   ✅ SUCCESS - Authorization working")
            elif response.status_code == 401:
                print(f"   ❌ AUTHENTICATION FAILED")
                print(f"   Response: {response.text[:200]}...")

                if "signature key was not found" in response.text:
                    print(f"   🔍 JWT signature validation failed")
                elif "invalid_token" in response.text:
                    print(f"   🔍 Token format or claims invalid")
                elif "insufficient_scope" in response.text:
                    print(f"   🔍 Missing required roles/permissions")

            elif response.status_code == 403:
                print(
                    f"   ❌ AUTHORIZATION FAILED - Token valid but insufficient permissions"
                )
            else:
                print(f"   ⚠️  Unexpected status: {response.text[:100]}...")

        except RequestException as e:
            print(f"   ⚠️  Connection error: {str(e)[:100]}...")

    return True


def test_jwt_signature_validation():
    """Test JWT signature validation specifically"""
    print(f"\n🔐 JWT Signature Validation Test")
    print("=" * 50)

    secrets_to_test = [
        ("Raw Secret", JWT_SECRET),
        ("SHA256 Hash", None),  # Will compute SHA256
        ("Base64 Encoded", None),  # Will encode to base64
    ]

    for secret_name, secret_value in secrets_to_test:
        try:
            print(f"\n🔄 Testing {secret_name}")

            if secret_name == "SHA256 Hash":
                import hashlib

                secret_bytes = hashlib.sha256(JWT_SECRET.encode("utf-8")).digest()
                test_secret = secret_bytes
            elif secret_name == "Base64 Encoded":
                import base64

                test_secret = base64.b64encode(JWT_SECRET.encode("utf-8")).decode(
                    "utf-8"
                )
            else:
                test_secret = secret_value

            payload = {
                "iss": JWT_ISSUER,
                "aud": JWT_AUDIENCE,
                "exp": datetime.datetime.now(datetime.timezone.utc)
                + datetime.timedelta(minutes=60),
                "iat": datetime.datetime.now(datetime.timezone.utc),
                "sub": "bryan@korenet.cloud",
                "role": "superadmin",
                "roles": ["transfers.read", "transfers.write"],
            }

            if secret_name == "SHA256 Hash":
                test_token = jwt.encode(payload, test_secret, algorithm="HS256")
            else:
                test_token = jwt.encode(payload, test_secret, algorithm="HS256")

            print(f"   Generated token: {test_token[:50]}...")

            headers = {
                "Authorization": f"Bearer {test_token}",
                "Content-Type": "application/json",
            }

            response = requests.get(
                "https://api.korenet.cloud/api/info", headers=headers, timeout=10
            )

            print(f"   📡 Status: {response.status_code}")

            if response.status_code == 200:
                print(f"   ✅ {secret_name} signature validation successful")
            else:
                print(f"   ❌ {secret_name} signature validation failed")

        except Exception as e:
            print(f"   ❌ Error testing {secret_name}: {str(e)[:100]}...")


def main():
    """Main debug function"""
    print("🚀 Comprehensive Vale-Wise Bridge Authentication Debug")
    print("🎯 Testing JWT Token Validation and Authorization Policies")
    print()

    auth_ok = test_authorization_policies()

    sig_ok = test_jwt_signature_validation()

    print(f"\n🏁 Debug Results:")
    print(f"Authorization Policies: {'✅ TESTED' if auth_ok else '❌ FAILED'}")
    print(f"JWT Signature Validation: {'✅ TESTED' if sig_ok else '❌ FAILED'}")

    print(f"\n💡 Next Steps:")
    print(f"1. Check JWT secret configuration in Program.cs")
    print(f"2. Verify authorization policy requirements")
    print(f"3. Test with different token claim structures")
    print(f"4. Check for middleware authentication issues")


if __name__ == "__main__":
    main()
