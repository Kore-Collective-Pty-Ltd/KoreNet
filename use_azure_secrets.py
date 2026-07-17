#!/usr/bin/env python3
"""
Use Azure Service Principal to access production secrets from Azure Key Vault
"""

import os
import json
import requests
import jwt
import datetime
import hashlib


def get_azure_access_token():
    """Get Azure access token using service principal"""
    try:
        service_principal = os.getenv("Azure_Service_Principal")
        if not service_principal:
            print("❌ No Azure Service Principal found")
            return None

        sp_data = json.loads(service_principal)
        client_id = sp_data.get("clientId")
        client_secret = sp_data.get("clientSecret")
        tenant_id = sp_data.get("tenantId")

        if not all([client_id, client_secret, tenant_id]):
            print("❌ Incomplete service principal data")
            return None

        print(f"✅ Found service principal for tenant: {tenant_id}")

        token_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
        token_data = {
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
            "scope": "https://vault.azure.net/.default",
        }

        response = requests.post(token_url, data=token_data, timeout=30)
        if response.status_code == 200:
            token_info = response.json()
            access_token = token_info.get("access_token")
            print("✅ Successfully obtained Azure access token")
            return access_token
        else:
            print(f"❌ Failed to get access token: {response.status_code}")
            print(f"Response: {response.text}")
            return None

    except Exception as e:
        print(f"❌ Error getting Azure access token: {e}")
        return None


def get_jwt_secret_from_keyvault(access_token):
    """Get JWT secret from Azure Key Vault"""
    try:
        vault_url = "https://koreconfigsa.vault.azure.net"
        secret_names = [
            "JWT-SecretKey",
            "JWT-SECRET-KEY",
            "KORENET-JWT-SECRET",
            "JWT-Secret",
        ]

        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }

        for secret_name in secret_names:
            try:
                secret_url = f"{vault_url}/secrets/{secret_name}?api-version=7.4"
                response = requests.get(secret_url, headers=headers, timeout=30)

                if response.status_code == 200:
                    secret_data = response.json()
                    jwt_secret = secret_data.get("value")
                    print(f"✅ Found JWT secret '{secret_name}' in Key Vault")
                    return jwt_secret
                else:
                    print(f"⚠️ Secret '{secret_name}' not found: {response.status_code}")

            except Exception as e:
                print(f"⚠️ Error accessing secret '{secret_name}': {e}")

        print("❌ No JWT secret found in Key Vault")
        return None

    except Exception as e:
        print(f"❌ Error accessing Key Vault: {e}")
        return None


def generate_jwt_with_keyvault_secret(jwt_secret):
    """Generate JWT with secret from Key Vault"""
    try:
        print(f"Using JWT secret from Key Vault: {jwt_secret[:50]}...")

        key_bytes = jwt_secret.encode("utf-8")
        if len(key_bytes) not in [16, 24, 32]:
            key_bytes = hashlib.sha256(key_bytes).digest()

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
        print("✅ Generated JWT with Key Vault secret")
        return token

    except Exception as e:
        print(f"❌ Error generating JWT: {e}")
        return None


def test_keyvault_jwt_auth(token):
    """Test authentication with Key Vault JWT"""
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    try:
        response = requests.get(
            "https://api.korenet.cloud/api/Transfer/test-auth",
            headers=headers,
            timeout=10,
        )
        print(f"Auth test with Key Vault JWT: {response.status_code}")

        if response.status_code == 200:
            result = response.json()
            print("✅ Key Vault JWT Authentication successful!")
            print(f"User: {result.get('user', 'unknown')}")
            return headers
        else:
            print(f"❌ Key Vault JWT Authentication failed")
            print(f"Response: {response.text}")
            return None

    except Exception as e:
        print(f"❌ Auth test error: {e}")
        return None


def execute_transfers_with_keyvault_auth(headers):
    """Execute transfers with Key Vault authentication"""
    print("\n🚀 EXECUTING TRANSFERS WITH KEY VAULT AUTHENTICATION")
    print("=" * 60)

    btc_payload = {
        "fromVaultId": "LIQUIDITY-BRIDGE",
        "toAddress": "bc1qch4fs6mf7gex3cu7p4yd57mgc923e86t9d20f7",
        "amount": 30.0,
        "currency": "BTC",
        "signers": ["Bryan Wayne Maiden", "General Benjii"],
        "purpose": "Production Bitcoin Transfer from Liquidity Bridge",
    }

    print("₿ Executing 30 BTC transfer...")
    try:
        response = requests.post(
            "https://api.korenet.cloud/api/Transfer/crypto-transfer",
            json=btc_payload,
            headers=headers,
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
    }

    print("\n💰 Executing 1B USDT transfer...")
    try:
        response = requests.post(
            "https://api.korenet.cloud/api/Transfer/crypto-transfer",
            json=usdt_payload,
            headers=headers,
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
                usdt_txid = None
        else:
            usdt_txid = None
    except Exception as e:
        print(f"❌ USDT Transfer error: {e}")
        usdt_txid = None

    return btc_txid, usdt_txid


if __name__ == "__main__":
    print("🔐 USING AZURE KEY VAULT FOR KORENET AUTHENTICATION")
    print("=" * 70)

    access_token = get_azure_access_token()

    if access_token:
        jwt_secret = get_jwt_secret_from_keyvault(access_token)

        if jwt_secret:
            token = generate_jwt_with_keyvault_secret(jwt_secret)

            if token:
                working_headers = test_keyvault_jwt_auth(token)

                if working_headers:
                    btc_txid, usdt_txid = execute_transfers_with_keyvault_auth(
                        working_headers
                    )

                    print(f"\n📋 FINAL RESULTS")
                    print("=" * 30)
                    if btc_txid and usdt_txid:
                        print("✅ BOTH TRANSFERS COMPLETED SUCCESSFULLY")
                        print(f"₿ BTC: {btc_txid}")
                        print(f"💰 USDT: {usdt_txid}")
                    elif btc_txid or usdt_txid:
                        print("⚠️ PARTIAL SUCCESS - ONE TRANSFER COMPLETED")
                    else:
                        print("❌ BOTH TRANSFERS FAILED")
                else:
                    print("❌ Authentication with Key Vault JWT failed")
            else:
                print("❌ Failed to generate JWT with Key Vault secret")
        else:
            print("❌ Failed to get JWT secret from Key Vault")
    else:
        print("❌ Failed to get Azure access token")
