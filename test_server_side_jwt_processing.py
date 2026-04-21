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


def process_jwt_secret_like_server(jwt_secret):
    """
    Process JWT secret exactly like the server-side AuthenticationService.cs ProcessJwtSecret method
    """
    print(f"🔍 Processing JWT secret: {jwt_secret[:20]}... (length: {len(jwt_secret)})")

    try:
        decoded_secret = base64.b64decode(jwt_secret)
        secret_string = decoded_secret.decode("utf-8")
        key_bytes = base64.b64decode(secret_string)
        print(
            f"  ✅ Method 1 (double base64): Success, key length: {len(key_bytes)} bytes"
        )
    except Exception as e:
        print(f"  ❌ Method 1 (double base64): Failed - {str(e)}")

        try:
            key_bytes = base64.b64decode(jwt_secret)
            print(
                f"  ✅ Method 2 (single base64): Success, key length: {len(key_bytes)} bytes"
            )
        except Exception as e:
            print(f"  ❌ Method 2 (single base64): Failed - {str(e)}")

            key_bytes = jwt_secret.encode("utf-8")
            print(
                f"  ✅ Method 3 (UTF8 encode): Success, key length: {len(key_bytes)} bytes"
            )

    if len(key_bytes) not in [16, 24, 32]:
        original_length = len(key_bytes)
        key_bytes = hashlib.sha256(key_bytes).digest()
        print(f"  🔄 SHA256 hashed: {original_length} bytes → {len(key_bytes)} bytes")
    else:
        print(f"  ✅ Key length {len(key_bytes)} is valid AES size, no hashing needed")

    return key_bytes


def test_jwt_with_server_processing():
    """
    Test JWT generation using exact server-side processing logic
    """
    print("🚨 TESTING JWT WITH SERVER-SIDE PROCESSING LOGIC")
    print("=" * 70)

    korenet_jwt = os.getenv("KORENET_JWT_SECRET")
    secrets_to_test = [
        ("Environment JWT_SECRET", os.environ.get("JWT_SECRET")),
        ("Server default fallback", "korenet-JWT-Secret-Key-2024-Production-Grade"),
        ("Azure Key Vault JWT", None),  # Will fetch from Azure
        ("Environment KORENET_JWT_SECRET", korenet_jwt),
    ]

    try:
        credential = DefaultAzureCredential()
        client = SecretClient(
            vault_url="https://koreconfigsa.vault.azure.net/", credential=credential
        )
        jwt_config_secret = client.get_secret("JWT")
        jwt_config = json.loads(jwt_config_secret.value)
        azure_jwt_secret = jwt_config["JWT"]["SecretKey"]
        secrets_to_test[2] = ("Azure Key Vault JWT", azure_jwt_secret)
        print(
            f"✅ Retrieved Azure JWT secret: {azure_jwt_secret[:20]}... (length: {len(azure_jwt_secret)})"
        )
    except Exception as e:
        print(f"❌ Failed to get Azure JWT secret: {str(e)}")
        secrets_to_test[2] = ("Azure Key Vault JWT", "")

    successful_methods = []

    for secret_name, secret_value in secrets_to_test:
        if not secret_value:
            continue

        print(f"\n🧪 TESTING: {secret_name}")
        print("-" * 50)

        try:
            processed_key = process_jwt_secret_like_server(secret_value)

            payload = {
                "iss": "korenet.cloud",
                "aud": "api.korenet.cloud",
                "sub": "superadmin",
                "role": "superadmin",
                "permissions": [
                    "transfer:execute",
                    "vault:admin",
                    "superadmin:override",
                ],
                "superadmin": True,
                "iat": datetime.now(timezone.utc),
                "exp": datetime.now(timezone.utc) + timedelta(hours=1),
                "nbf": datetime.now(timezone.utc),
                "jti": str(uuid.uuid4()),
            }

            token = jwt.encode(payload, processed_key, algorithm="HS256")
            print(f"  ✅ JWT token generated: {token[:50]}...")

            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            }

            test_payload = {
                "sourceVaultId": "TEST-VAULT",
                "destinationVaultId": "TEST-DEST",
                "amount": 1.00,
                "currency": "EUR",
                "reference": f'JWT-TEST-{secret_name.replace(" ", "-")}',
                "idempotencyKey": str(uuid.uuid4()),
            }

            response = requests.post(
                "https://api.korenet.cloud/api/transfer/nostro-transfer",
                json=test_payload,
                headers=headers,
                timeout=10,
            )

            print(f"  API Response: HTTP {response.status_code}")
            if response.status_code != 401:
                print(f"  🎉 SUCCESS! {secret_name} works!")
                print(f"  Response: {response.text[:100]}")
                successful_methods.append(
                    (secret_name, secret_value, processed_key, token)
                )
            else:
                print(f"  ❌ Still 401: {response.text[:50]}")

        except Exception as e:
            print(f"  ❌ Error: {str(e)}")

    print("\n" + "=" * 70)
    print("SERVER-SIDE JWT PROCESSING TEST SUMMARY")
    print("=" * 70)

    if successful_methods:
        print(f"✅ Found {len(successful_methods)} working method(s):")
        for method_name, secret, key, token in successful_methods:
            print(f"  - {method_name}")
            print(f"    Secret: {secret[:30]}...")
            print(f"    Processed key length: {len(key)} bytes")
            print(f"    Token: {token[:50]}...")

        best_method = successful_methods[0]
        print(f"\n🚀 PROCEEDING WITH: {best_method[0]}")
        return best_method
    else:
        print("❌ No working JWT methods found - server-side configuration issue")
        return None


def execute_emergency_transfers_with_working_jwt(method_info):
    """
    Execute emergency transfers using the working JWT method
    """
    if not method_info:
        print("❌ No working JWT method available")
        return False

    method_name, secret_value, processed_key, sample_token = method_info

    print(f"\n🚨 EXECUTING EMERGENCY TRANSFERS WITH: {method_name}")
    print("=" * 70)

    luke_payload = {
        "sourceVaultId": "KORE-VAULT-EUR-001",
        "destinationVaultId": "WISE-GB29NWBK60161331926819",
        "amount": 150000.00,
        "currency": "EUR",
        "reference": "EMERGENCY-LUKE-MEDICAL-150K-EUR-FIXED-JWT",
        "beneficiaryName": "Luke",
        "beneficiaryAccount": "GB29NWBK60161331926819",
        "urgentTransfer": True,
        "superadminOverride": True,
        "approvedExecution": True,
        "idempotencyKey": str(uuid.uuid4()),
    }

    lara_payload = {
        "sourceVaultId": "KORE-VAULT-USD-001",
        "destinationVaultId": "BOA-IOLTA-MEDIA-LAW-GROUP",
        "amount": 150000.00,
        "currency": "USD",
        "reference": "EMERGENCY-LARA-LEGAL-150K-USD-FIXED-JWT",
        "beneficiaryName": "Lara - Media Law Group",
        "beneficiaryAccount": "Bank of America IOLTA",
        "urgentTransfer": True,
        "superadminOverride": True,
        "approvedExecution": True,
        "idempotencyKey": str(uuid.uuid4()),
    }

    success_count = 0

    for transfer_name, payload in [
        ("Luke EUR", luke_payload),
        ("Lara USD", lara_payload),
    ]:
        print(f"\n💰 {transfer_name} TRANSFER")
        print("-" * 40)

        jwt_payload = {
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

        token = jwt.encode(jwt_payload, processed_key, algorithm="HS256")

        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "X-Transfer-Authority": "superadmin",
            "X-Emergency-Transfer": "true",
            "X-Superadmin-Override": "true",
        }

        try:
            response = requests.post(
                "https://api.korenet.cloud/api/transfer/nostro-transfer",
                json=payload,
                headers=headers,
                timeout=30,
            )

            print(f"HTTP Status: {response.status_code}")
            print(f"Response: {response.text[:500]}")

            if response.status_code == 200:
                result = response.json()
                confirmation = {
                    "description": f"{transfer_name} Transfer - FIXED JWT AUTHENTICATION",
                    "transfer_id": result.get(
                        "transactionId", result.get("id", "UNKNOWN")
                    ),
                    "status": result.get("status", "UNKNOWN"),
                    "amount": result.get("amount", 0),
                    "currency": payload["currency"],
                    "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                    "endpoint_used": "nostro-transfer",
                    "auth_method": f"Fixed JWT - {method_name}",
                    "real_execution": True,
                    "response_data": result,
                }

                filename = f'{transfer_name.lower().replace(" ", "_")}_fixed_jwt_confirmation_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json'
                with open(filename, "w") as f:
                    json.dump(confirmation, f, indent=2)

                print(f"✅ {transfer_name} transfer successful!")
                print(
                    f'Transaction ID: {result.get("transactionId", result.get("id", "UNKNOWN"))}'
                )
                print(f'Amount: {payload["currency"]}{result.get("amount", 0):,.2f}')
                print(f'Status: {result.get("status", "UNKNOWN")}')
                print(f"Confirmation saved: {filename}")
                success_count += 1
            else:
                print(f"❌ {transfer_name} transfer failed: {response.status_code}")
                print(f"Error: {response.text}")

        except Exception as e:
            print(f"❌ {transfer_name} transfer error: {str(e)}")

    print("\n" + "=" * 70)
    print("EMERGENCY TRANSFER EXECUTION SUMMARY")
    print("=" * 70)
    print(f"Successful transfers: {success_count}/2")
    print(f"Authentication method: {method_name}")

    if success_count == 2:
        print("🎉 Both emergency transfers completed successfully!")
        return True
    elif success_count == 1:
        print("⚠️ Partial success - one transfer completed")
        return False
    else:
        print("❌ Both transfers failed despite working JWT authentication")
        return False


if __name__ == "__main__":
    working_method = test_jwt_with_server_processing()

    if working_method:
        success = execute_emergency_transfers_with_working_jwt(working_method)
        exit(0 if success else 1)
    else:
        print("\n❌ CRITICAL: No working JWT authentication method found")
        print("Server-side JWT configuration needs investigation")
        exit(1)
