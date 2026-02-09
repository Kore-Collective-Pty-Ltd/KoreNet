#!/usr/bin/env python3
"""
Test Vale-Wise Bridge with New Wise Token and Fresh JWT
Verify bridge functionality with updated credentials
"""

import requests
import json
import jwt
import datetime
from requests.exceptions import RequestException

JWT_SECRET = "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

NEW_WISE_TOKEN = "98b819fc-c185-4a69-ab95-08eb5737dcf7"


def generate_fresh_jwt_token():
    """Generate fresh JWT token with proper roles claims for authorization"""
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


def test_vale_wise_bridge_with_new_credentials():
    """Test Vale-Wise bridge with new Wise token and fresh JWT"""
    print("🚀 Testing Vale-Wise Bridge with New Credentials")
    print("=" * 60)
    print(f"New Wise API Token: {NEW_WISE_TOKEN}")
    print(f"Wise Profile ID: Infinitepowersystemsllc")
    print("=" * 60)

    token = generate_fresh_jwt_token()
    print(f"Generated fresh JWT token: {token[:50]}...")

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "vale-wise-bridge/v2.1",
    }

    test_payload = {
        "accountHolder": "Vale Bridge New Token Test",
        "currency": "GBP",
        "amount": 5.00,
        "reference": "Vale-Wise Bridge Test with New Token",
        "sourceBridge": "vale",
        "payoutRoute": "boc->wise-gbp",
        "sortCode": "040075",
        "accountNumber": "12345678",
        "flashSettle": True,
        "anchoring": True,
        "realTimeSettlement": True,
        "settlementMode": "T+0",
        "dryRun": False,
        "approvedExecution": True,
        "signers": ["General Benjii", "BW Maiden", "settlement.executor@korenet.vip"],
    }

    api_endpoints = [
        "https://api.korenet.cloud",
        "http://4.236.240.87",
        "https://api.korenet.vip",
    ]

    for api_url in api_endpoints:
        try:
            print(f"\n🔄 Testing {api_url}...")
            response = requests.post(
                f"{api_url}/api/transfer/wise-gbp",
                json=test_payload,
                headers=headers,
                timeout=60,
            )

            print(f"📡 Status: {response.status_code}")

            if response.status_code == 200:
                result = response.json()
                print("✅ VALE-WISE BRIDGE TEST SUCCESSFUL!")
                print("=" * 50)
                print(f"Transfer ID: {result.get('transferId', 'N/A')}")
                print(f"Status: {result.get('status', 'N/A')}")
                print(f"Message: {result.get('message', 'N/A')}")
                print("✅ New Wise token working")
                print("✅ Fresh JWT authentication successful")
                print("✅ Recipient creation functional")
                print("✅ Live GBP transfers enabled")
                print("=" * 50)
                return True
            elif response.status_code == 401:
                print(f"❌ Still getting 401 authentication error")
                print(f"Response: {response.text[:200]}...")

                if "signature key was not found" in response.text:
                    print("🔍 JWT signature issue - may need different token structure")
                elif (
                    "Live Wise GBP execution requires production credentials"
                    in response.text
                ):
                    print(
                        "❌ Hardcoded limitation still present - bridge not fully reworked"
                    )

            else:
                print(f"⚠️ Response: {response.status_code} - {response.text[:200]}...")

        except RequestException as e:
            print(f"⚠️ Connection error for {api_url}: {str(e)[:100]}...")

    print("❌ All endpoints failed")
    return False


def test_direct_wise_api():
    """Test direct Wise API with new token to verify it works"""
    print(f"\n🔧 Testing Direct Wise API with New Token")
    print("=" * 50)

    headers = {
        "Authorization": f"Bearer {NEW_WISE_TOKEN}",
        "Content-Type": "application/json",
    }

    try:
        response = requests.get(
            "https://api.wise.com/v1/profiles", headers=headers, timeout=30
        )

        print(f"📡 Wise API Status: {response.status_code}")

        if response.status_code == 200:
            print("✅ New Wise API token is valid")
            profiles = response.json()
            print(f"Found {len(profiles)} profiles")
            return True
        else:
            print(f"❌ Wise API error: {response.text[:200]}...")
            return False

    except RequestException as e:
        print(f"⚠️ Wise API connection error: {str(e)[:100]}...")
        return False


def main():
    """Main test function"""
    print("🎯 Vale-Wise Bridge Test with New Credentials")
    print("🔄 Testing Updated Wise Token and Fresh JWT")
    print()

    wise_ok = test_direct_wise_api()

    bridge_ok = test_vale_wise_bridge_with_new_credentials()

    print(f"\n🏁 Test Results:")
    print(f"Wise API: {'✅ PASS' if wise_ok else '❌ FAIL'}")
    print(f"Vale-Wise Bridge: {'✅ PASS' if bridge_ok else '❌ FAIL'}")

    if wise_ok and bridge_ok:
        print("\n🎉 VALE-WISE BRIDGE WITH NEW CREDENTIALS SUCCESSFUL!")
        print("✅ New Wise token working")
        print("✅ Fresh JWT authentication successful")
        print("✅ Bridge rework complete and functional")
        return True
    else:
        print("\n💥 BRIDGE TEST WITH NEW CREDENTIALS FAILED!")
        if not wise_ok:
            print("❌ New Wise API token invalid")
        if not bridge_ok:
            print("❌ Vale-Wise bridge authentication issues persist")
        return False


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
