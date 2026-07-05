#!/usr/bin/env python3
"""Debug payload validation issues with KoreNet API"""

import json
import uuid
from datetime import datetime, timezone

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
        return secret_value
    except Exception as e:
        print(f"Failed to fetch JWT token: {e}")
        return None

def test_minimal_payload():
    """Test with minimal required payload"""
    print("ðŸ§ª Testing minimal payload validation")

    token = fetch_jwt_token_from_azure()
    if not token:
        return False

    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    payload = {
        "koreId": f"KORE-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
        "amount": 1000000,
        "currency": "ZAR",
        "targetAccount": "1053597150",
    }

    print(f"ðŸ“¦ Minimal payload: {json.dumps(payload, indent=2)}")

    try:
        response = requests.post(
            "https://api.korenet.cloud/api/KoreNow/process-payment",
            headers=headers,
            json=payload,
            timeout=30,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )

        print(f"ðŸ“Š Status: {response.status_code}")
        if response.text:
            print(f"ðŸ“„ Response: {response.text}")

        return response.status_code == 200

    except Exception as e:
        print(f"âŒ Request failed: {e}")
        return False

def test_extended_payload():
    """Test with extended payload including optional fields"""
    print("\nðŸ§ª Testing extended payload validation")

    token = fetch_jwt_token_from_azure()
    if not token:
        return False

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-Production-Mode": "true",
        "X-Disable-Simulation": "true",
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "fabric-prod-route-01",
        "idempotency_key": str(uuid.uuid4()),
    }

    payload = {
        "koreId": f"KORE-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
        "amount": 1000000,
        "currency": "ZAR",
        "targetAccount": "1053597150",
        "reference": "Card resync production transfer",
        "accountHolder": "KoreNet Vault Custody",
        "bankName": "Capitec Bank",
        "swiftCode": "CABLZAJJ",
        "settlementMode": "T+0",
        "productionMode": True,
        "disableSimulation": True,
    }

    print(f"ðŸ“¦ Extended payload: {json.dumps(payload, indent=2)}")

    try:
        response = requests.post(
            "https://api.korenet.cloud/api/KoreNow/process-payment",
            headers=headers,
            json=payload,
            timeout=30,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )

        print(f"ðŸ“Š Status: {response.status_code}")
        if response.text:
            print(f"ðŸ“„ Response: {response.text}")

        return response.status_code == 200

    except Exception as e:
        print(f"âŒ Request failed: {e}")
        return False

def test_different_endpoints():
    """Test different API endpoints for comparison"""
    print("\nðŸ§ª Testing different endpoints")

    token = fetch_jwt_token_from_azure()
    if not token:
        return False

    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    endpoints = [
        {
            "url": "https://api.korenet.cloud/api/health",
            "method": "GET",
            "payload": None,
        },
        {
            "url": "https://api.korenet.cloud/api/transfer/nostro-transfer",
            "method": "POST",
            "payload": {
                "sourceVaultId": "KV-MASTER-ZAR-500B",
                "destinationVaultId": "KV-CAPITEC-ZAR-1M",
                "amount": 1000000,
                "currency": "ZAR",
                "reference": "Test transfer",
                "signers": ["bryan-maiden"],
            },
        },
        {
            "url": "https://api.korenet.cloud/api/transfer/vault-to-vault",
            "method": "POST",
            "payload": {
                "fromVaultId": "KV-MASTER-ZAR-500B",
                "toVaultId": "KV-CAPITEC-ZAR-1M",
                "amount": 1000000,
                "currency": "ZAR",
                "signers": ["bryan-maiden"],
            },
        },
    ]

    results = []
    for endpoint in endpoints:
        try:
            if endpoint["method"] == "GET":
                # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                response = requests.get(
                    endpoint["url"], headers=headers, timeout=10, verify=True
                )
            else:
                # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                response = requests.post(
                    endpoint["url"],
                    headers=headers,
                    json=endpoint["payload"],
                    timeout=30,
                    verify=True,
                )

            print(f"ðŸ”— {endpoint['url']}: {response.status_code}")
            if response.text and len(response.text) < 200:
                print(f"   Response: {response.text}")

            results.append((endpoint["url"], response.status_code))

        except Exception as e:
            print(f"âŒ {endpoint['url']}: {e}")
            results.append((endpoint["url"], "ERROR"))

    return results

if __name__ == "__main__":
    print("ðŸ” KoreNet Payload Validation Debugging")
    print("=" * 60)

    success1 = test_minimal_payload()

    success2 = test_extended_payload()

    endpoint_results = test_different_endpoints()

    print("\n" + "=" * 60)
    print("ðŸ“Š PAYLOAD VALIDATION DEBUG RESULTS")
    print("=" * 60)

    print(f"Minimal payload: {'âœ… SUCCESS' if success1 else 'âŒ FAILED'}")
    print(f"Extended payload: {'âœ… SUCCESS' if success2 else 'âŒ FAILED'}")

    print("\nEndpoint accessibility:")
    for url, status in endpoint_results:
        status_str = f"âœ… {status}" if str(status).startswith("2") else f"âŒ {status}"
        print(f"  {url.split('/')[-1]}: {status_str}")

    if success1 or success2:
        print("\nâœ… Found working payload format - validation issue resolved")
    else:
        print("\nâŒ All payload formats failed - may need server-side execution")
