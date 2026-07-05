#!/usr/bin/env python3
"""Test alternative KoreNet endpoints for card resync operations"""

import json
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import requests
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient


def fetch_jwt_token_from_azure():
    """Fetch JWT token from koreconfigsa Azure Key Vault"""
    try:
        vault_name = "koreconfigsa"
        secret_name = "JWT-API-KEY"
        kv_url = f"https://{vault_name}.vault.azure.net"
        client = SecretClient(vault_url=kv_url, credential=DefaultAzureCredential())
        secret_value = client.get_secret(secret_name).value
        print("âœ… Successfully retrieved JWT token from koreconfigsa Azure Key Vault")
        return secret_value
    except Exception as e:
        print(f"âš ï¸ Failed to fetch JWT token from Azure Key Vault: {e}")
        return None


def test_nostro_transfer():
    """Test nostro transfer endpoint"""
    print("ðŸ”„ Testing nostro transfer endpoint")

    token = fetch_jwt_token_from_azure()
    if not token:
        return False

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "x-sentinel-trace": str(uuid.uuid4()),
        "idempotency_key": str(uuid.uuid4()),
    }

    payload = {
        "sourceVaultId": "KV-MASTER-ZAR-500B",
        "destinationVaultId": "KV-CAPITEC-ZAR-1M",
        "amount": 1000000,
        "currency": "ZAR",
        "reference": "Card resync nostro transfer",
        "signers": ["bryan-maiden"],
    }

    print(f"ðŸ“¦ Nostro payload: {json.dumps(payload, indent=2)}")

    try:
        response = requests.post(
            "https://api.korenet.cloud/api/transfer/nostro-transfer",
            headers=headers,
            json=payload,
            timeout=30,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )

        print(f"ðŸ“Š Status: {response.status_code}")
        if response.text:
            try:
                response_json = response.json()
                print(f"ðŸ“„ Response: {json.dumps(response_json, indent=2)}")
            except:
                print(f"ðŸ“„ Response: {response.text}")

        return response.status_code == 200

    except Exception as e:
        print(f"âŒ Nostro transfer failed: {e}")
        return False


def test_vault_to_vault():
    """Test vault-to-vault transfer endpoint"""
    print("\nðŸ”„ Testing vault-to-vault transfer endpoint")

    token = fetch_jwt_token_from_azure()
    if not token:
        return False

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "x-sentinel-trace": str(uuid.uuid4()),
        "idempotency_key": str(uuid.uuid4()),
    }

    payload = {
        "fromVaultId": "KV-MASTER-ZAR-500B",
        "toVaultId": "KV-CAPITEC-ZAR-1M",
        "amount": 1000000,
        "currency": "ZAR",
        "signers": ["bryan-maiden"],
    }

    print(f"ðŸ“¦ Vault-to-vault payload: {json.dumps(payload, indent=2)}")

    try:
        response = requests.post(
            "https://api.korenet.cloud/api/transfer/vault-to-vault",
            headers=headers,
            json=payload,
            timeout=30,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )

        print(f"ðŸ“Š Status: {response.status_code}")
        if response.text:
            try:
                response_json = response.json()
                print(f"ðŸ“„ Response: {json.dumps(response_json, indent=2)}")
            except:
                print(f"ðŸ“„ Response: {response.text}")

        return response.status_code == 200

    except Exception as e:
        print(f"âŒ Vault-to-vault transfer failed: {e}")
        return False


def test_pair_bank_account():
    """Test pair bank account endpoint"""
    print("\nðŸ”„ Testing pair bank account endpoint")

    token = fetch_jwt_token_from_azure()
    if not token:
        return False

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "x-sentinel-trace": str(uuid.uuid4()),
        "idempotency_key": str(uuid.uuid4()),
    }

    payload = {
        "vaultId": "KV-CAPITEC-ZAR-1M",
        "bankAccountId": "1053597150",
        "bankName": "Capitec Bank",
        "accountNumber": "1053597150",
        "accountHolder": "KoreNet Vault Custody",
        "swiftCode": "CABLZAJJ",
    }

    print(f"ðŸ“¦ Bank pairing payload: {json.dumps(payload, indent=2)}")

    try:
        response = requests.post(
            "https://api.korenet.cloud/api/transfer/pair-bank-account",
            headers=headers,
            json=payload,
            timeout=30,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )

        print(f"ðŸ“Š Status: {response.status_code}")
        if response.text:
            try:
                response_json = response.json()
                print(f"ðŸ“„ Response: {json.dumps(response_json, indent=2)}")
            except:
                print(f"ðŸ“„ Response: {response.text}")

        return response.status_code == 200

    except Exception as e:
        print(f"âŒ Bank pairing failed: {e}")
        return False


if __name__ == "__main__":
    print("ðŸ§ª Testing Alternative KoreNet Endpoints")
    print("=" * 60)

    results = []

    success1 = test_nostro_transfer()
    results.append(("nostro-transfer", success1))

    success2 = test_vault_to_vault()
    results.append(("vault-to-vault", success2))

    success3 = test_pair_bank_account()
    results.append(("pair-bank-account", success3))

    print("\n" + "=" * 60)
    print("ðŸ“Š ALTERNATIVE ENDPOINT TEST RESULTS")
    print("=" * 60)

    for endpoint, success in results:
        status = "âœ… SUCCESS" if success else "âŒ FAILED"
        print(f"{endpoint}: {status}")

    successful_tests = sum(1 for _, success in results if success)
    total_tests = len(results)

    print(f"\nðŸŽ¯ Overall Result: {successful_tests}/{total_tests} endpoints working")

    if successful_tests > 0:
        print("âœ… Found working alternative endpoints for card resync operations")
    else:
        print("âŒ All alternative endpoints failed - may need server-side execution")
