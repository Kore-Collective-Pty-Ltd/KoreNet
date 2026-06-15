#!/usr/bin/env python3
"""
Test the Investec nostro operations endpoint with LICK authentication
"""
import os
import json
import time
import hmac
import hashlib
import base64
import requests
from azure.identity import ClientSecretCredential
from azure.keyvault.secrets import SecretClient


def get_lick_key():
    """Retrieve LICK HMAC key from Azure Key Vault"""
    print("Retrieving LICK HMAC key from Azure Key Vault...")
    azure_sp = json.loads(os.getenv("Azure_Service_Principal"))
    credential = ClientSecretCredential(
        tenant_id=azure_sp["tenantId"],
        client_id=azure_sp["clientId"],
        client_secret=azure_sp["clientSecret"],
    )
    vault_url = "https://koreconfigsa.vault.azure.net"
    secret_client = SecretClient(vault_url=vault_url, credential=credential)

    try:
        secret = secret_client.get_secret("KORE-LICK-HMAC-KEY")
        print("✓ Retrieved KORE-LICK-HMAC-KEY from Key Vault")
        return secret.value
    except Exception as e:
        print(f"Failed to get KORE-LICK-HMAC-KEY: {e}")
        print("Trying alternative key name: KORE_LICK_HMAC_KEY")
        secret = secret_client.get_secret("KORE_LICK_HMAC_KEY")
        print("✓ Retrieved KORE_LICK_HMAC_KEY from Key Vault")
        return secret.value


def generate_lick_signature(hmac_key, body, timestamp):
    """Generate LICK HMAC-SHA256 signature"""
    if isinstance(hmac_key, str):
        if hmac_key.startswith("base64:"):
            hmac_key = hmac_key[7:]
        try:
            key = base64.b64decode(hmac_key)
        except:
            key = hmac_key.encode("utf-8")
    else:
        key = hmac_key

    message = body.encode("utf-8") + timestamp.encode("utf-8")
    signature = hmac.new(key, message, hashlib.sha256).hexdigest()

    return signature


def test_endpoint():
    """Test the Investec nostro operations endpoint"""
    print("=" * 80)
    print("TESTING INVESTEC NOSTRO OPERATIONS ENDPOINT")
    print("=" * 80)

    lick_key = get_lick_key()

    payload = {
        "accountNumber": "50023258486",
        "durationDays": 90,
        "includeSubLedgers": True,
    }

    body_json = json.dumps(payload, separators=(",", ":"))
    timestamp = str(int(time.time() * 1000))
    signature = generate_lick_signature(lick_key, body_json, timestamp)

    headers = {
        "Content-Type": "application/json",
        "x-lick-ts": timestamp,
        "x-lick-sig": signature,
    }

    url = "https://api.korenet.cloud/api/v1/kcsa/investec-nostro-operations/statement"

    print(f"\nTesting endpoint: {url}")
    print(f"LICK timestamp: {timestamp}")
    print(f"LICK signature: {signature[:20]}...")
    print(f"Request payload: {json.dumps(payload, indent=2)}")

    try:
        response = requests.post(url, headers=headers, data=body_json, timeout=30)

        print(f"\n{'='*80}")
        print(f"Response status: {response.status_code}")
        print(f"{'='*80}")

        if response.status_code == 200:
            data = response.json()
            print(f"Response body:\n{json.dumps(data, indent=2)}")

            print(f"\n{'='*80}")
            print("RESPONSE VALIDATION")
            print(f"{'='*80}")

            assert "accountNumber" in data, "Missing accountNumber"
            print("✓ accountNumber present")

            assert "currentBalance" in data, "Missing currentBalance"
            print("✓ currentBalance present")

            assert "transactions" in data, "Missing transactions"
            print(f"✓ transactions present ({len(data['transactions'])} transactions)")

            assert "subLedgers" in data, "Missing subLedgers"
            print(f"✓ subLedgers present ({len(data['subLedgers'])} subledgers)")

            if data.get("includeSubLedgers", True):
                assert len(data["subLedgers"]) > 0, "No subledgers returned"
                print(f"✓ Subledgers included as requested")

                for subledger in data["subLedgers"]:
                    print(
                        f"  - {subledger['subLedgerName']}: {subledger['currency']} {subledger['balance']:,.2f}"
                    )

            print(f"\n{'='*80}")
            print("✅ ENDPOINT TEST PASSED!")
            print(f"{'='*80}")
            return data
        else:
            print(f"Response body: {response.text}")
            print(f"\n{'='*80}")
            print(f"❌ ENDPOINT TEST FAILED - Status {response.status_code}")
            print(f"{'='*80}")
            return None

    except Exception as e:
        print(f"\n{'='*80}")
        print(f"❌ ENDPOINT TEST ERROR: {str(e)}")
        print(f"{'='*80}")
        raise


if __name__ == "__main__":
    test_endpoint()
