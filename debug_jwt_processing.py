#!/usr/bin/env python3

import requests
import json
import os
import jwt
import uuid
import base64
import hashlib
from datetime import datetime, timedelta, timezone
from azure.keyvault.secrets import SecretClient
from azure.identity import DefaultAzureCredential


def test_jwt_processing_methods():
    """
    Test different JWT secret processing methods to match server-side logic
    """
    print("🔍 DEBUGGING JWT PROCESSING METHODS")
    print("=" * 60)

    jwt_secret_env = os.environ.get("JWT_SECRET", "")
    jwt_bearer_env = os.environ.get("JWT_BEARER", "")

    print(
        f"Environment JWT_SECRET: {jwt_secret_env[:20]}... (length: {len(jwt_secret_env)})"
    )
    print(
        f"Environment JWT_BEARER: {jwt_bearer_env[:50]}... (length: {len(jwt_bearer_env)})"
    )

    try:
        credential = DefaultAzureCredential()
        client = SecretClient(
            vault_url="https://koreconfigsa.vault.azure.net/", credential=credential
        )

        jwt_config_secret = client.get_secret("JWT")
        jwt_config = json.loads(jwt_config_secret.value)
        azure_jwt_secret = jwt_config["JWT"]["SecretKey"]

        print(
            f"Azure Key Vault JWT Secret: {azure_jwt_secret[:20]}... (length: {len(azure_jwt_secret)})"
        )

    except Exception as e:
        print(f"❌ Failed to get Azure JWT secret: {str(e)}")
        azure_jwt_secret = None

    korenet_jwt = os.getenv("KORENET_JWT_SECRET")
    secrets_to_test = [
        ("Environment JWT_SECRET", jwt_secret_env),
        ("Azure Key Vault JWT", azure_jwt_secret),
        ("Environment KORENET_JWT_SECRET", korenet_jwt),
    ]

    for secret_name, secret_value in secrets_to_test:
        if not secret_value:
            continue

        print(f"\n🧪 TESTING: {secret_name}")
        print("-" * 40)

        test_jwt_with_secret(secret_value, f"{secret_name} - Direct")

        try:
            decoded = base64.b64decode(secret_value)
            if len(decoded) not in [16, 24, 32]:
                hashed = hashlib.sha256(decoded).digest()
                test_jwt_with_secret(
                    base64.b64encode(hashed).decode(), f"{secret_name} - B64->Hash->B64"
                )
            else:
                test_jwt_with_secret(
                    base64.b64encode(decoded).decode(), f"{secret_name} - B64->B64"
                )
        except Exception as e:
            print(f"  ❌ Base64 processing failed: {str(e)}")

        try:
            utf8_bytes = secret_value.encode("utf-8")
            hashed = hashlib.sha256(utf8_bytes).digest()
            test_jwt_with_secret(
                base64.b64encode(hashed).decode(), f"{secret_name} - UTF8->Hash->B64"
            )
        except Exception as e:
            print(f"  ❌ UTF8 processing failed: {str(e)}")


def test_jwt_with_secret(secret, method_name):
    """
    Test JWT generation and API call with a specific secret processing method
    """
    try:
        payload = {
            "iss": "korenet.cloud",
            "aud": "api.korenet.cloud",
            "sub": "superadmin",
            "role": "superadmin",
            "permissions": ["transfer:execute", "vault:admin", "superadmin:override"],
            "superadmin": True,
            "iat": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(hours=1),
            "nbf": datetime.now(timezone.utc),
            "jti": str(uuid.uuid4()),
        }

        token = jwt.encode(payload, secret, algorithm="HS256")

        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }

        test_payload = {
            "sourceVaultId": "TEST-VAULT",
            "destinationVaultId": "TEST-DEST",
            "amount": 1.00,
            "currency": "EUR",
            "reference": "JWT-AUTH-TEST",
            "idempotencyKey": str(uuid.uuid4()),
        }

        response = requests.post(
            "https://api.korenet.cloud/api/transfer/nostro-transfer",
            json=test_payload,
            headers=headers,
            timeout=10,
        )

        print(f"  {method_name}: HTTP {response.status_code}")
        if response.status_code != 401:
            print(f"    ✅ SUCCESS! Response: {response.text[:100]}")
            return True
        else:
            print(f"    ❌ Still 401: {response.text[:50]}")

    except Exception as e:
        print(f"  {method_name}: ❌ Error: {str(e)}")

    return False


def test_existing_jwt_bearer():
    """
    Test the existing JWT_BEARER token to see if it works
    """
    print("\n🔍 TESTING EXISTING JWT_BEARER TOKEN")
    print("=" * 50)

    jwt_bearer = os.environ.get("JWT_BEARER", "")
    if not jwt_bearer:
        print("❌ No JWT_BEARER token available")
        return False

    headers = {
        "Authorization": f"Bearer {jwt_bearer}",
        "Content-Type": "application/json",
    }

    test_payload = {
        "sourceVaultId": "TEST-VAULT",
        "destinationVaultId": "TEST-DEST",
        "amount": 1.00,
        "currency": "EUR",
        "reference": "EXISTING-JWT-TEST",
        "idempotencyKey": str(uuid.uuid4()),
    }

    try:
        response = requests.post(
            "https://api.korenet.cloud/api/transfer/nostro-transfer",
            json=test_payload,
            headers=headers,
            timeout=10,
        )

        print(f"Existing JWT_BEARER: HTTP {response.status_code}")
        if response.status_code != 401:
            print(f"✅ SUCCESS! Response: {response.text[:100]}")
            return True
        else:
            print(f"❌ Still 401: {response.text[:50]}")

    except Exception as e:
        print(f"❌ Error testing existing JWT_BEARER: {str(e)}")

    return False


if __name__ == "__main__":
    existing_works = test_existing_jwt_bearer()

    test_jwt_processing_methods()

    print("\n" + "=" * 60)
    print("JWT PROCESSING DEBUG SUMMARY")
    print("=" * 60)
    print("If any method shows SUCCESS above, use that for emergency transfers")
    print("If all methods fail, the issue is server-side configuration")
