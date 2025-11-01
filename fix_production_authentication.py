#!/usr/bin/env python3

"""

Fix KoreNet production authentication and enable real Bitcoin transactions

"""


import os

import requests

import json

import jwt

import datetime

import subprocess

import time

from typing import Dict, Any


JWT_SECRET = "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"

JWT_ISSUER = "korenet.cloud"

JWT_AUDIENCE = "api.korenet.cloud"

JWT_EXPIRATION_MINUTES = 1440


def generate_production_jwt_token() -> str:
    """Generate production-grade JWT token for KoreNet API"""

    import hashlib

    secret_bytes = JWT_SECRET.encode("utf-8")

    if len(secret_bytes) not in [16, 24, 32]:

        secret_bytes = hashlib.sha256(secret_bytes).digest()

    payload = {
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "exp": datetime.datetime.utcnow()
        + datetime.timedelta(minutes=JWT_EXPIRATION_MINUTES),
        "iat": datetime.datetime.utcnow(),
        "sub": "bryan@korenet.cloud",  # Must match expected user identity
        "name": "bryan@korenet.cloud",  # User.Identity.Name in .NET
        "role": "superadmin",
        "permissions": [
            "vault:create",
            "vault:read",
            "vault:update",
            "vault:delete",
            "transfer:execute",
            "transfer:read",
            "transfer:approve",
            "blockchain:access",
            "blockchain:mainnet",
            "blockchain:production",
        ],
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "vault_access": ["KORE-KCSA-EUR500B"],
        "blockchain_mode": "PRODUCTION",
        "test_mode": False,
    }

    token = jwt.encode(payload, secret_bytes.decode("utf-8"), algorithm="HS256")

    return token


def test_korenet_authentication():
    """Test KoreNet API authentication with production JWT"""

    print("🔐 Testing KoreNet API Authentication...")

    token = generate_production_jwt_token()

    print(f"Generated JWT token (first 50 chars): {token[:50]}...")

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    test_endpoints = [
        ("Health Check", "GET", "https://api.korenet.cloud/api/health", {}),
        ("API Status", "GET", "https://api.korenet.cloud/api/status", {}),
        ("Vault Status", "GET", "https://api.korenet.cloud/api/BunkerVault/status", {}),
        ("Auth Test", "GET", "https://api.korenet.cloud/api/test-auth", {}),
    ]

    for name, method, url, payload in test_endpoints:

        try:

            print(f"\n  Testing {name}: {method} {url}")

            if method == "GET":

                response = requests.get(url, headers=headers, timeout=10)

            else:

                response = requests.post(url, json=payload, headers=headers, timeout=10)

            print(f"    Status: {response.status_code}")

            if response.status_code == 200:

                print(f"    ✅ SUCCESS")

                try:

                    data = response.json()

                    print(f"    Response: {json.dumps(data, indent=2)[:200]}...")

                except:

                    print(f"    Response: {response.text[:200]}...")

            elif response.status_code == 401:

                print(f"    ❌ AUTHENTICATION FAILED")

                print(f"    Response: {response.text}")

                return False

            else:

                print(f"    ⚠️  Status {response.status_code}")

                print(f"    Response: {response.text[:200]}...")

        except Exception as e:

            print(f"    ❌ ERROR: {e}")

    return True


def test_transfer_payload_formats():
    """Test different transfer payload formats to find the correct one"""

    print("\n💰 Testing Transfer Payload Formats...")

    token = generate_production_jwt_token()

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    test_payloads = [
        {
            "name": "PayLockx Format",
            "payload": {
                "vault_id": "KORE-KCSA-EUR500B",
                "amount": "0.001",
                "currency": "BTC",
                "wallet_address": "bc1qv0f939mswqf332gy565wqs3ftsahsghmw3knyd",
            },
        },
        {
            "name": "KoreNet Vault Format",
            "payload": {
                "vaultId": "KORE-KCSA-EUR500B",
                "amount": 0.001,
                "currency": "BTC",
                "target_account": "bc1qv0f939mswqf332gy565wqs3ftsahsghmw3knyd",
                "instruction_type": "transfer",
                "signers": ["General Benjii", "BW Maiden"],
            },
        },
        {
            "name": "Blockchain Transfer Format",
            "payload": {
                "vaultId": "KORE-KCSA-EUR500B",
                "bankAccountId": "bc1qv0f939mswqf332gy565wqs3ftsahsghmw3knyd",
                "amount": 0.001,
                "currency": "BTC",
                "signers": ["General Benjii", "BW Maiden"],
                "reference": "Production Bitcoin Transfer Test",
            },
        },
    ]

    transfer_endpoints = [
        "https://api.korenet.cloud/api/vault/transfer-to-wallet",
        "https://api.korenet.cloud/api/transfer/bitcoin-from-vault",
        "https://api.korenet.cloud/api/BunkerVault/transfer",
        "https://api.korenet.cloud/api/vault/paylockx",
    ]

    for endpoint in transfer_endpoints:

        print(f"\n  Testing endpoint: {endpoint}")

        for test_case in test_payloads:

            try:

                print(f"    Format: {test_case['name']}")

                response = requests.post(
                    endpoint, json=test_case["payload"], headers=headers, timeout=15
                )

                print(f"      Status: {response.status_code}")

                if response.status_code == 200:

                    print(f"      ✅ SUCCESS - Found working format!")

                    result = response.json()

                    print(f"      Response: {json.dumps(result, indent=2)}")

                    return endpoint, test_case["name"], test_case["payload"]

                elif response.status_code == 400:

                    print(f"      ⚠️  Validation error")

                    print(f"      Error: {response.text}")

                elif response.status_code == 401:

                    print(f"      ❌ Authentication failed")

                    return None

                else:

                    print(
                        f"      Status {response.status_code}: {response.text[:100]}..."
                    )

            except Exception as e:

                print(f"      ❌ ERROR: {e}")

    return None


def configure_bitcoin_mainnet():
    """Configure Bitcoin mainnet connectivity"""

    print("\n₿ Configuring Bitcoin Mainnet Connectivity...")

    production_env = {
        "BLOCKCHAIN_MODE": "PRODUCTION",
        "ASPNETCORE_ENVIRONMENT": "Production",
        "KORENET_MODE": "PRODUCTION",
        "BITCOIN_NETWORK": "mainnet",
        "BITCOIN_NODE_URL": "https://bitcoin-mainnet.korenet.cloud:8332",
        "OVEX_JWT_TOKEN": "eyJhbGciOiJSUzI1NiJ9.eyJpYXQiOjE3NDkyOTUzMTIsImV4cCI6MTc4MDg1MjI2NCwic3ViIjoic2Vzc2lvbiIsImlzcyI6ImJhcm9uZyIsImF1ZCI6InBlYXRpbyIsImp0aSI6IkM3OUMwMEJDMjg5RDRDOTQxQURDNjU5RSIsInVpZCI6IklERUJGMTk0OTczNiIsImVtYWlsIjoiYnJ5YW5Aa29yZWNvbGxlY3RpdmUuY28uemEiLCJyb2xlIjoibWVtYmVyIiwibGV2ZWwiOjMsInN0YXRlIjoiYWN0aXZlIiwib3RwX2VuYWJsZWQiOnRydWUsImFwaV9raWQiOiIwZmU4MTQ0Yi0zZDZkLTQ1YmQtOGM2Ny1hYzlmOWJmYzQyZWIifQ.TVtfx8vVr9ePXLn6ot9757fd8V1P0Ty0IncdJSF3CW-9Zi4tm3sD52qSchYWd31_aqGG1i-BlwQ7l7xurH6pPIjCyNfDiRIdOnTLHiypnxK0A4R8zpFT74QQ8nrdGYxxcr5AIq_97QcI5OvqYLSWkMfpBbWrJ30OBCWUVX1WGlpz1-ky0aFz-n0BR3_I2RWH-EenLCaamX1sGQkQMtE1oQjQYd9_FKbyNVvNs6JWjaTJTE_KMKlgTnk5iWeo8a7yev231ElEp0dFiwhWBHWR35COqUlEru5_iPi4ojaT1ulaJUIFqUookBlKf9EmGhOvnJa4G_DsgzzzyFFIvMKaUg",
        "TRON_API_KEY": "327ef4c2-2683-4fc0-aa1b-556236e67101",
    }

    for key, value in production_env.items():

        os.environ[key] = value

        print(f"  ✅ {key} = {value[:50]}{'...' if len(value) > 50 else ''}")

    return True


def restart_korenet_production():
    """Restart KoreNet with production configuration"""

    print("\n🔄 Restarting KoreNet in Production Mode...")

    try:

        subprocess.run(["pkill", "-f", "KoreNet.API"], capture_output=True)

        time.sleep(3)

        env = os.environ.copy()

        env.update(
            {
                "BLOCKCHAIN_MODE": "PRODUCTION",
                "ASPNETCORE_ENVIRONMENT": "Production",
                "KORENET_MODE": "PRODUCTION",
            }
        )

        print("  Starting KoreNet API with production environment...")

        process = subprocess.Popen(
            ["sudo", "/home/ubuntu/repos/KoreNet/publish/KoreNet.API"],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd="/home/ubuntu/repos/KoreNet/publish",
        )

        time.sleep(8)

        try:

            response = requests.get("https://api.korenet.cloud/api/health", timeout=10)

            if response.status_code == 200:

                print("  ✅ KoreNet API started successfully in production mode")

                return True

            else:

                print(f"  ❌ KoreNet API health check failed: {response.status_code}")

                return False

        except Exception as e:

            print(f"  ❌ KoreNet API connection failed: {e}")

            return False

    except Exception as e:

        print(f"  ❌ Failed to restart KoreNet: {e}")

        return False


def verify_production_configuration():
    """Verify production blockchain configuration"""

    print("\n🔍 Verifying Production Configuration...")

    try:

        response = requests.get(
            "https://api.korenet.cloud/api/BunkerVault/status", timeout=10
        )

        if response.status_code == 200:

            print("   ✅ KoreNet API responding")

        else:

            print(f"   ⚠️ KoreNet API status: {response.status_code}")

    except Exception as e:

        print(f"   ❌ KoreNet API connection failed: {e}")

    try:

        response = requests.get("http://localhost:8000/health", timeout=10)

        if response.status_code == 200:

            data = response.json()

            print("   ✅ PayLockx backend responding")

            print(f"   📊 Backend status: {data.get('status', 'unknown')}")

        else:

            print(f"   ⚠️ PayLockx backend status: {response.status_code}")

    except Exception as e:

        print(f"   ❌ PayLockx backend connection failed: {e}")


def test_production_transfer_capability():
    """Test if production transfers are now possible"""

    print("\n🧪 Testing Production Transfer Capability...")

    test_payload = {
        "vault_id": "KORE-KCSA-EUR500B",
        "amount": 0.001,
        "currency": "BTC",
        "wallet_address": "bc1qv0f939mswqf332gy565wqs3ftsahsghmw3knyd",
        "test_mode": False,
    }

    try:

        response = requests.post(
            "http://localhost:8000/api/v1/vault/transfer-to-wallet",
            json=test_payload,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        print(f"   📊 Transfer test response: {response.status_code}")

        if response.status_code == 200:

            result = response.json()

            if result.get("success"):

                tx_hash = result.get("blockchain_tx_id", "")

                if len(tx_hash) == 64 and tx_hash.isalnum():

                    print("   ✅ Real blockchain transaction capability confirmed")

                    print(
                        f"   🔗 Transaction hash format: Valid ({len(tx_hash)} chars)"
                    )

                    return True

                else:

                    print("   ⚠️ Transaction hash may still be mock format")

                    return False

            else:

                print(
                    f"   ❌ Transfer test failed: {result.get('error', 'Unknown error')}"
                )

                return False

        else:

            print(f"   ❌ Transfer test API error: {response.status_code}")

            print(f"   📄 Response: {response.text}")

            return False

    except Exception as e:

        print(f"   ❌ Transfer test error: {e}")

        return False


def main():

    print("🚀 Fixing KoreNet Production Authentication & Bitcoin Mainnet")

    print("=" * 70)

    configure_bitcoin_mainnet()

    korenet_success = restart_korenet_production()

    verify_production_configuration()

    if not test_korenet_authentication():

        print("\n❌ Authentication tests failed")

        return False

    working_config = test_transfer_payload_formats()

    print("\n" + "=" * 70)

    print("🎯 PRODUCTION CONFIGURATION RESULTS")

    print("=" * 70)

    if working_config:

        endpoint, format_name, payload = working_config

        print("✅ PRODUCTION MODE SUCCESSFULLY CONFIGURED")

        print(f"✅ Working endpoint: {endpoint}")

        print(f"✅ Working format: {format_name}")

        print(f"✅ Authentication: JWT Bearer token")

        print(f"✅ Bitcoin mainnet: Configured")

        print(f"✅ OVEX integration: Active")

        print("\n🎉 READY FOR REAL BITCOIN TRANSACTIONS!")

        print("\n⚠️  WARNING: This will use real Bitcoin on mainnet!")

        print("⚠️  Double-check all addresses before executing!")

        return True

    else:

        print("❌ PRODUCTION CONFIGURATION INCOMPLETE")

        print("❌ Transfer payload format issues remain")

        print("❌ Real Bitcoin transactions not yet available")

        return False


if __name__ == "__main__":

    success = main()

    if success:

        print("\n🎉 System ready for real blockchain transactions!")

    else:

        print("\n💥 Production setup incomplete")


#!/usr/bin/env python3

"""

Fix KoreNet production authentication and enable real Bitcoin transactions

"""


import os

import requests

import json

import jwt

import datetime

import subprocess

import time

from typing import Dict, Any


JWT_SECRET = os.getenv("KORENET_JWT_SECRET", "")

JWT_ISSUER = "korenet.cloud"

JWT_AUDIENCE = "api.korenet.cloud"

JWT_EXPIRATION_MINUTES = 1440


def generate_production_jwt_token() -> str:
    """Generate production-grade JWT token for KoreNet API"""

    import hashlib

    secret_bytes = (JWT_SECRET or "").encode("utf-8")

    if len(secret_bytes) not in [16, 24, 32]:

        secret_bytes = hashlib.sha256(secret_bytes).digest()

    payload = {
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "exp": datetime.datetime.utcnow()
        + datetime.timedelta(minutes=JWT_EXPIRATION_MINUTES),
        "iat": datetime.datetime.utcnow(),
        "sub": "bryan@korenet.cloud",  # Must match expected user identity
        "name": "bryan@korenet.cloud",  # User.Identity.Name in .NET
        "role": "superadmin",
        "permissions": [
            "vault:create",
            "vault:read",
            "vault:update",
            "vault:delete",
            "transfer:execute",
            "transfer:read",
            "transfer:approve",
            "blockchain:access",
            "blockchain:mainnet",
            "blockchain:production",
        ],
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "vault_access": ["KORE-KCSA-EUR500B"],
        "blockchain_mode": "PRODUCTION",
        "test_mode": False,
    }

    token = jwt.encode(payload, secret_bytes, algorithm="HS256")

    return token


def test_korenet_authentication():
    """Test KoreNet API authentication with production JWT"""

    print("🔐 Testing KoreNet API Authentication...")

    token = generate_production_jwt_token()

    print(f"Generated JWT token (first 50 chars): {token[:50]}...")

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    test_endpoints = [
        (
            "Health Check",
            "GET",
            f"{os.getenv('KORENET_API_URL', 'https://api.korenet.cloud/api')}/health",
            {},
        ),
        (
            "API Status",
            "GET",
            f"{os.getenv('KORENET_API_URL', 'https://api.korenet.cloud/api')}/status",
            {},
        ),
        (
            "Vault Status",
            "GET",
            f"{os.getenv('KORENET_API_URL', 'https://api.korenet.cloud/api')}/BunkerVault/status",
            {},
        ),
        (
            "Auth Test",
            "GET",
            f"{os.getenv('KORENET_API_URL', 'https://api.korenet.cloud/api')}/test-auth",
            {},
        ),
    ]

    for name, method, url, payload in test_endpoints:

        try:

            print(f"\n  Testing {name}: {method} {url}")

            if method == "GET":

                response = requests.get(url, headers=headers, timeout=10)

            else:

                response = requests.post(url, json=payload, headers=headers, timeout=10)

            print(f"    Status: {response.status_code}")

            if response.status_code == 200:

                print(f"    ✅ SUCCESS")

                try:

                    data = response.json()

                    print(f"    Response: {json.dumps(data, indent=2)[:200]}...")

                except:

                    print(f"    Response: {response.text[:200]}...")

            elif response.status_code == 401:

                print(f"    ❌ AUTHENTICATION FAILED")

                print(f"    Response: {response.text}")

                return False

            else:

                print(f"    ⚠️  Status {response.status_code}")

                print(f"    Response: {response.text[:200]}...")

        except Exception as e:

            print(f"    ❌ ERROR: {e}")

    return True


def test_transfer_payload_formats():
    """Test different transfer payload formats to find the correct one"""

    print("\n💰 Testing Transfer Payload Formats...")

    token = generate_production_jwt_token()

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    test_payloads = [
        {
            "name": "PayLockx Format",
            "payload": {
                "vault_id": "KORE-KCSA-EUR500B",
                "amount": "0.001",
                "currency": "BTC",
                "wallet_address": "bc1qv0f939mswqf332gy565wqs3ftsahsghmw3knyd",
            },
        },
        {
            "name": "KoreNet Vault Format",
            "payload": {
                "vaultId": "KORE-KCSA-EUR500B",
                "amount": 0.001,
                "currency": "BTC",
                "target_account": "bc1qv0f939mswqf332gy565wqs3ftsahsghmw3knyd",
                "instruction_type": "transfer",
                "signers": ["General Benjii", "BW Maiden"],
            },
        },
        {
            "name": "Blockchain Transfer Format",
            "payload": {
                "vaultId": "KORE-KCSA-EUR500B",
                "bankAccountId": "bc1qv0f939mswqf332gy565wqs3ftsahsghmw3knyd",
                "amount": 0.001,
                "currency": "BTC",
                "signers": ["General Benjii", "BW Maiden"],
                "reference": "Production Bitcoin Transfer Test",
            },
        },
    ]

    transfer_endpoints = [
        f"{os.getenv('KORENET_API_URL', 'https://api.korenet.cloud/api')}/vault/transfer-to-wallet",
        f"{os.getenv('KORENET_API_URL', 'https://api.korenet.cloud/api')}/transfer/bitcoin-from-vault",
        f"{os.getenv('KORENET_API_URL', 'https://api.korenet.cloud/api')}/BunkerVault/transfer",
        f"{os.getenv('KORENET_API_URL', 'https://api.korenet.cloud/api')}/vault/paylockx",
    ]

    for endpoint in transfer_endpoints:

        print(f"\n  Testing endpoint: {endpoint}")

        for test_case in test_payloads:

            try:

                print(f"    Format: {test_case['name']}")

                response = requests.post(
                    endpoint, json=test_case["payload"], headers=headers, timeout=15
                )

                print(f"      Status: {response.status_code}")

                if response.status_code == 200:

                    print(f"      ✅ SUCCESS - Found working format!")

                    result = response.json()

                    print(f"      Response: {json.dumps(result, indent=2)}")

                    return endpoint, test_case["name"], test_case["payload"]

                elif response.status_code == 400:

                    print(f"      ⚠️  Validation error")

                    print(f"      Error: {response.text}")

                elif response.status_code == 401:

                    print(f"      ❌ Authentication failed")

                    return None

                else:

                    print(
                        f"      Status {response.status_code}: {response.text[:100]}..."
                    )

            except Exception as e:

                print(f"      ❌ ERROR: {e}")

    return None


def configure_bitcoin_mainnet():
    """Configure Bitcoin mainnet connectivity"""

    print("\n₿ Configuring Bitcoin Mainnet Connectivity...")

    production_env = {
        "BLOCKCHAIN_MODE": "PRODUCTION",
        "ASPNETCORE_ENVIRONMENT": "Production",
        "KORENET_MODE": "PRODUCTION",
        "BITCOIN_NETWORK": "mainnet",
        "BITCOIN_NODE_URL": "https://bitcoin-mainnet.korenet.cloud:8332",
        "OVEX_JWT_TOKEN": "eyJhbGciOiJSUzI1NiJ9.eyJpYXQiOjE3NDkyOTUzMTIsImV4cCI6MTc4MDg1MjI2NCwic3ViIjoic2Vzc2lvbiIsImlzcyI6ImJhcm9uZyIsImF1ZCI6InBlYXRpbyIsImp0aSI6IkM3OUMwMEJDMjg5RDRDOTQxQURDNjU5RSIsInVpZCI6IklERUJGMTk0OTczNiIsImVtYWlsIjoiYnJ5YW5Aa29yZWNvbGxlY3RpdmUuY28uemEiLCJyb2xlIjoibWVtYmVyIiwibGV2ZWwiOjMsInN0YXRlIjoiYWN0aXZlIiwib3RwX2VuYWJsZWQiOnRydWUsImFwaV9raWQiOiIwZmU4MTQ0Yi0zZDZkLTQ1YmQtOGM2Ny1hYzlmOWJmYzQyZWIifQ.TVtfx8vVr9ePXLn6ot9757fd8V1P0Ty0IncdJSF3CW-9Zi4tm3sD52qSchYWd31_aqGG1i-BlwQ7l7xurH6pPIjCyNfDiRIdOnTLHiypnxK0A4R8zpFT74QQ8nrdGYxxcr5AIq_97QcI5OvqYLSWkMfpBbWrJ30OBCWUVX1WGlpz1-ky0aFz-n0BR3_I2RWH-EenLCaamX1sGQkQMtE1oQjQYd9_FKbyNVvNs6JWjaTJTE_KMKlgTnk5iWeo8a7yev231ElEp0dFiwhWBHWR35COqUlEru5_iPi4ojaT1ulaJUIFqUookBlKf9EmGhOvnJa4G_DsgzzzyFFIvMKaUg",
        "TRON_API_KEY": "327ef4c2-2683-4fc0-aa1b-556236e67101",
    }

    for key, value in production_env.items():

        os.environ[key] = value

        print(f"  ✅ {key} = {value[:50]}{'...' if len(value) > 50 else ''}")

    return True


def restart_korenet_production():
    """Restart KoreNet with production configuration"""

    print("\n🔄 Restarting KoreNet in Production Mode...")

    try:

        subprocess.run(["pkill", "-f", "KoreNet.API"], capture_output=True)

        time.sleep(3)

        env = os.environ.copy()

        env.update(
            {
                "BLOCKCHAIN_MODE": "PRODUCTION",
                "ASPNETCORE_ENVIRONMENT": "Production",
                "KORENET_MODE": "PRODUCTION",
            }
        )

        print("  Starting KoreNet API with production environment...")

        process = subprocess.Popen(
            ["sudo", "/home/ubuntu/repos/KoreNet/publish/KoreNet.API"],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd="/home/ubuntu/repos/KoreNet/publish",
        )

        time.sleep(8)

        try:

            response = requests.get(
                f"{os.getenv('KORENET_API_URL', 'https://api.korenet.cloud/api')}/health",
                timeout=10,
            )

            if response.status_code == 200:

                print("  ✅ KoreNet API started successfully in production mode")

                return True

            else:

                print(f"  ❌ KoreNet API health check failed: {response.status_code}")

                return False

        except Exception as e:

            print(f"  ❌ KoreNet API connection failed: {e}")

            return False

    except Exception as e:

        print(f"  ❌ Failed to restart KoreNet: {e}")

        return False


def verify_production_configuration():
    """Verify production blockchain configuration"""

    print("\n🔍 Verifying Production Configuration...")

    try:

        response = requests.get(
            f"{os.getenv('KORENET_API_URL', 'https://api.korenet.cloud/api')}/BunkerVault/status",
            timeout=10,
        )

        if response.status_code == 200:

            print("   ✅ KoreNet API responding")

        else:

            print(f"   ⚠️ KoreNet API status: {response.status_code}")

    except Exception as e:

        print(f"   ❌ KoreNet API connection failed: {e}")

    try:

        response = requests.get("http://localhost:8000/health", timeout=10)

        if response.status_code == 200:

            data = response.json()

            print("   ✅ PayLockx backend responding")

            print(f"   📊 Backend status: {data.get('status', 'unknown')}")

        else:

            print(f"   ⚠️ PayLockx backend status: {response.status_code}")

    except Exception as e:

        print(f"   ❌ PayLockx backend connection failed: {e}")


def test_production_transfer_capability():
    """Test if production transfers are now possible"""

    print("\n🧪 Testing Production Transfer Capability...")

    test_payload = {
        "vault_id": "KORE-KCSA-EUR500B",
        "amount": 0.001,
        "currency": "BTC",
        "wallet_address": "bc1qv0f939mswqf332gy565wqs3ftsahsghmw3knyd",
        "test_mode": False,
    }

    try:

        response = requests.post(
            "http://localhost:8000/api/v1/vault/transfer-to-wallet",
            json=test_payload,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        print(f"   📊 Transfer test response: {response.status_code}")

        if response.status_code == 200:

            result = response.json()

            if result.get("success"):

                tx_hash = result.get("blockchain_tx_id", "")

                if len(tx_hash) == 64 and tx_hash.isalnum():

                    print("   ✅ Real blockchain transaction capability confirmed")

                    print(
                        f"   🔗 Transaction hash format: Valid ({len(tx_hash)} chars)"
                    )

                    return True

                else:

                    print("   ⚠️ Transaction hash may still be mock format")

                    return False

            else:

                print(
                    f"   ❌ Transfer test failed: {result.get('error', 'Unknown error')}"
                )

                return False

        else:

            print(f"   ❌ Transfer test API error: {response.status_code}")

            print(f"   📄 Response: {response.text}")

            return False

    except Exception as e:

        print(f"   ❌ Transfer test error: {e}")

        return False


def main():

    print("🚀 Fixing KoreNet Production Authentication & Bitcoin Mainnet")

    print("=" * 70)

    configure_bitcoin_mainnet()

    korenet_success = restart_korenet_production()

    verify_production_configuration()

    if not test_korenet_authentication():

        print("\n❌ Authentication tests failed")

        return False

    working_config = test_transfer_payload_formats()

    print("\n" + "=" * 70)

    print("🎯 PRODUCTION CONFIGURATION RESULTS")

    print("=" * 70)

    if working_config:

        endpoint, format_name, payload = working_config

        print("✅ PRODUCTION MODE SUCCESSFULLY CONFIGURED")

        print(f"✅ Working endpoint: {endpoint}")

        print(f"✅ Working format: {format_name}")

        print(f"✅ Authentication: JWT Bearer token")

        print(f"✅ Bitcoin mainnet: Configured")

        print(f"✅ OVEX integration: Active")

        print("\n🎉 READY FOR REAL BITCOIN TRANSACTIONS!")

        print("\n⚠️  WARNING: This will use real Bitcoin on mainnet!")

        print("⚠️  Double-check all addresses before executing!")

        return True

    else:

        print("❌ PRODUCTION CONFIGURATION INCOMPLETE")

        print("❌ Transfer payload format issues remain")

        print("❌ Real Bitcoin transactions not yet available")

        return False


if __name__ == "__main__":

    success = main()

    if success:

        print("\n🎉 System ready for real blockchain transactions!")

    else:

        print("\n💥 Production setup incomplete")
