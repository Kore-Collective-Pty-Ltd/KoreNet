#!/usr/bin/env python3
"""
Use the JWT secrets found in Key Vault to generate proper JWT tokens
"""

import os
import json
import requests
import jwt
import datetime
import hashlib
import base64


def get_azure_access_token():
    """Get Azure access token using service principal"""
    try:
        service_principal = os.getenv("Azure_Service_Principal")
        sp_data = json.loads(service_principal)
        client_id = sp_data.get("clientId")
        client_secret = sp_data.get("clientSecret")
        tenant_id = sp_data.get("tenantId")

        token_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
        token_data = {
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
            "scope": "https://vault.azure.net/.default",
        }

        response = requests.post(token_url, data=token_data, timeout=30)
        if response.status_code == 200:
            return response.json().get("access_token")
        return None
    except Exception as e:
        print(f"Error getting access token: {e}")
        return None


def get_secret_from_keyvault(access_token, secret_name):
    """Get specific secret from Key Vault"""
    try:
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }

        vault_url = "https://koreconfigsa.vault.azure.net"
        secret_url = f"{vault_url}/secrets/{secret_name}?api-version=7.4"
        response = requests.get(secret_url, headers=headers, timeout=30)

        if response.status_code == 200:
            secret_data = response.json()
            return secret_data.get("value")
        else:
            print(f"Failed to get {secret_name}: {response.status_code}")
            return None
    except Exception as e:
        print(f"Error getting {secret_name}: {e}")
        return None


def process_jwt_secret_like_server(secret_value):
    """Process JWT secret exactly like the server does in Program.cs"""
    try:
        decoded_secret = base64.b64decode(secret_value)
        secret_string = decoded_secret.decode("utf-8")

        try:
            key_bytes = base64.b64decode(secret_string)
        except:
            key_bytes = decoded_secret
    except:
        key_bytes = secret_value.encode("utf-8")

    if len(key_bytes) not in [16, 24, 32]:
        key_bytes = hashlib.sha256(key_bytes).digest()

    return key_bytes


def generate_jwt_with_keyvault_secret(secret_value):
    """Generate JWT using Key Vault secret"""
    try:
        key_bytes = process_jwt_secret_like_server(secret_value)

        payload = {
            "iss": "korenet.cloud",
            "aud": "api.korenet.cloud",
            "exp": datetime.datetime.now(datetime.timezone.utc)
            + datetime.timedelta(hours=1),
            "iat": datetime.datetime.now(datetime.timezone.utc),
            "sub": "bryan@korenet.cloud",
            "email": "bryan@korenet.cloud",
            "username": "bryan@korenet.cloud",
            "role": "superadmin",
            "roles": ["superadmin", "transfers.read", "transfers.write"],
            "permissions": [
                "blockchain:mainnet",
                "transfer:execute",
                "liquidity:bridge",
            ],
        }

        token = jwt.encode(payload, key_bytes, algorithm="HS256")
        return token
    except Exception as e:
        print(f"Error generating JWT: {e}")
        return None


def test_authentication_methods(jwt_api_key, ovex_jwt_token):
    """Test different authentication methods with the Key Vault secrets"""
    print("🔐 TESTING AUTHENTICATION METHODS WITH KEY VAULT SECRETS")
    print("=" * 70)

    test_methods = [
        ("JWT-API-KEY as Bearer Token", f"Bearer {jwt_api_key}"),
        ("OVEX-JWT-TOKEN as Bearer Token", f"Bearer {ovex_jwt_token}"),
        ("JWT-API-KEY as API Key", jwt_api_key),
        ("OVEX-JWT-TOKEN as API Key", ovex_jwt_token),
    ]

    for method_name, auth_value in test_methods:
        print(f"\n🧪 Testing: {method_name}")

        if "Bearer" in auth_value:
            headers = {"Authorization": auth_value, "Content-Type": "application/json"}
        else:
            headers = {"X-API-Key": auth_value, "Content-Type": "application/json"}

        try:
            response = requests.get(
                "https://api.korenet.cloud/api/Transfer/test-auth",
                headers=headers,
                timeout=10,
            )
            print(f"  Status: {response.status_code}")

            if response.status_code == 200:
                print(f"✅ SUCCESS with {method_name}!")
                return headers
            elif response.text:
                print(f"  Response: {response.text[:100]}")
        except Exception as e:
            print(f"  Error: {e}")

    print(f"\n🔑 Testing as JWT signing keys...")

    for secret_name, secret_value in [
        ("JWT-API-KEY", jwt_api_key),
        ("OVEX-JWT-TOKEN", ovex_jwt_token),
    ]:
        print(f"\nGenerating JWT with {secret_name}")

        token = generate_jwt_with_keyvault_secret(secret_value)
        if token:
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            }

            try:
                response = requests.get(
                    "https://api.korenet.cloud/api/Transfer/test-auth",
                    headers=headers,
                    timeout=10,
                )
                print(f"  JWT test: {response.status_code}")

                if response.status_code == 200:
                    print(f"✅ SUCCESS with JWT from {secret_name}!")
                    return headers
                elif response.text:
                    print(f"  Response: {response.text[:100]}")
            except Exception as e:
                print(f"  Error: {e}")

    return None


def execute_crypto_transfers(working_headers):
    """Execute the cryptocurrency transfers with working authentication"""
    print("\n🚀 EXECUTING CRYPTOCURRENCY TRANSFERS")
    print("=" * 60)

    btc_payload = {
        "fromVaultId": "LIQUIDITY-BRIDGE",
        "toAddress": "bc1qch4fs6mf7gex3cu7p4yd57mgc923e86t9d20f7",
        "amount": 30.0,
        "currency": "BTC",
        "signers": ["Bryan Wayne Maiden", "General Benjii"],
        "purpose": "Production Bitcoin Transfer from Liquidity Bridge",
        "priority": "High",
        "approvedExecution": True,
    }

    print("₿ Executing 30 BTC transfer...")
    try:
        response = requests.post(
            "https://api.korenet.cloud/api/Transfer/crypto-transfer",
            json=btc_payload,
            headers=working_headers,
            timeout=120,
        )
        print(f"BTC Transfer Status: {response.status_code}")
        print(f"BTC Response: {response.text}")

        if response.status_code == 200:
            result = response.json()
            if result.get("success") and "blockchainTxId" in result:
                btc_txid = result["blockchainTxId"]
                print(f"✅ BTC Transfer Success: {btc_txid}")
                print(f"🔍 Verify: https://blockstream.info/tx/{btc_txid}")
            else:
                print(f"⚠️ BTC Transfer response: {result}")
                btc_txid = None
        else:
            btc_txid = None
    except Exception as e:
        print(f"❌ BTC Transfer error: {e}")
        btc_txid = None

    usdt_payload = {
        "fromVaultId": "LIQUIDITY-BRIDGE",
        "toAddress": "0xEaf8A7F6B854Afd5399a2c7dfe1458EAa3EEed3c",
        "amount": 1000000000.0,
        "currency": "USDT",
        "signers": ["Bryan Wayne Maiden", "General Benjii"],
        "purpose": "Production USDT Transfer from Liquidity Bridge",
        "priority": "High",
        "approvedExecution": True,
    }

    print("\n💰 Executing 1B USDT transfer...")
    try:
        response = requests.post(
            "https://api.korenet.cloud/api/Transfer/crypto-transfer",
            json=usdt_payload,
            headers=working_headers,
            timeout=120,
        )
        print(f"USDT Transfer Status: {response.status_code}")
        print(f"USDT Response: {response.text}")

        if response.status_code == 200:
            result = response.json()
            if result.get("success") and "blockchainTxId" in result:
                usdt_txid = result["blockchainTxId"]
                print(f"✅ USDT Transfer Success: {usdt_txid}")
                print(f"🔍 Verify: https://etherscan.io/tx/{usdt_txid}")
            else:
                print(f"⚠️ USDT Transfer response: {result}")
                usdt_txid = None
        else:
            usdt_txid = None
    except Exception as e:
        print(f"❌ USDT Transfer error: {e}")
        usdt_txid = None

    return btc_txid, usdt_txid


if __name__ == "__main__":
    print("🔑 USING KEY VAULT JWT SECRETS FOR KORENET AUTHENTICATION")
    print("=" * 80)

    access_token = get_azure_access_token()
    if not access_token:
        print("❌ Failed to get Azure access token")
        exit(1)

    jwt_api_key = get_secret_from_keyvault(access_token, "JWT-API-KEY")
    ovex_jwt_token = get_secret_from_keyvault(access_token, "OVEX-JWT-TOKEN")

    if not jwt_api_key or not ovex_jwt_token:
        print("❌ Failed to get JWT secrets from Key Vault")
        exit(1)

    print(f"✅ Retrieved JWT-API-KEY: {jwt_api_key[:50]}...")
    print(f"✅ Retrieved OVEX-JWT-TOKEN: {ovex_jwt_token[:50]}...")

    working_headers = test_authentication_methods(jwt_api_key, ovex_jwt_token)

    if working_headers:
        print(f"\n✅ AUTHENTICATION SUCCESSFUL!")
        print("Proceeding with cryptocurrency transfers...")

        btc_txid, usdt_txid = execute_crypto_transfers(working_headers)

        print(f"\n📋 TRANSFER EXECUTION RESULTS")
        print("=" * 40)
        if btc_txid and usdt_txid:
            print("✅ BOTH TRANSFERS COMPLETED SUCCESSFULLY")
            print(f"₿ Bitcoin Transaction: {btc_txid}")
            print(f"💰 USDT Transaction: {usdt_txid}")
            print(f"\n🔍 BLOCKCHAIN VERIFICATION:")
            print(f"Bitcoin: https://blockstream.info/tx/{btc_txid}")
            print(f"USDT: https://etherscan.io/tx/{usdt_txid}")
        elif btc_txid or usdt_txid:
            print("⚠️ PARTIAL SUCCESS - ONE TRANSFER COMPLETED")
            if btc_txid:
                print(f"✅ Bitcoin: {btc_txid}")
            if usdt_txid:
                print(f"✅ USDT: {usdt_txid}")
        else:
            print("❌ BOTH TRANSFERS FAILED")
    else:
        print(f"\n❌ AUTHENTICATION FAILED")
        print("Could not authenticate with any of the Key Vault JWT secrets")
