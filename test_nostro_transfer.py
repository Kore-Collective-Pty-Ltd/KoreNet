#!/usr/bin/env python3
"""Test nostro transfer endpoint with different authentication methods"""

import json
import os
import uuid
from datetime import datetime, timezone

import requests


def test_nostro_with_jwt():
    """Test nostro transfer with JWT authentication"""
    print("ðŸ” Testing nostro transfer with JWT authentication")

    token = (
        os.getenv("KORENET_PROD_TOKEN")
        or "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3NTY5NzM5ODIsImlhdCI6MTc1NjgwMTE4Miwic3ViIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsIm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwidXNlcm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwicm9sZSI6InN1cGVyYWRtaW4iLCJyb2xlcyI6InRyYW5zZmVycy5yZWFkLHRyYW5zZmVycy53cml0ZSxrb3JldmF1bHQud3JpdGUiLCJwZXJtaXNzaW9ucyI6InZhdWx0OmNyZWF0ZSx2YXVsdDpyZWFkLHZhdWx0OnVwZGF0ZSx2YXVsdDpkZWxldGUsdHJhbnNmZXI6ZXhlY3V0ZSx0cmFuc2ZlcjpyZWFkLHRyYW5zZmVyOmFwcHJvdmUsYmxvY2tjaGFpbjphY2Nlc3MsYmxvY2tjaGFpbjptYWlubmV0LGJsb2NrY2hhaW46cHJvZHVjdGlvbixhZG1pbjphY2Nlc3MsdmF1bHRfYWRtaW46YWNjZXNzIiwidmF1bHRfYWNjZXNzIjpbIioiXSwiYmxvY2tjaGFpbl9tb2RlIjoiUFJPRFVDVElPTiJ9.-uEyEFkh8GBBYFmGP_Tbst-oPUP2o63n6aZR4tnlT0Y"
    )

    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    payload = {
        "sourceVaultId": "KV-MASTER-EUR-500B",
        "destinationVaultId": "KV-CAPITEC-ZAR-1M",
        "amount": 1000000,
        "currency": "ZAR",
        "reference": "Test nostro transfer",
        "signers": ["bryan-maiden"],
    }

    print("\nðŸŒ Testing with domain: api.korenet.cloud")
    try:
        response = requests.post(
            "https://api.korenet.cloud/api/transfer/nostro-transfer",
            headers=headers,
            json=payload,
            timeout=30,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )
        print(f"Status: {response.status_code}")
        if response.text:
            print(f"Response: {response.text[:500]}")
    except Exception as e:
        print(f"Domain test failed: {e}")

    print("\nðŸŒ Testing with direct IP: 4.236.240.87")
    try:
        response = requests.post(
            "https://4.236.240.87/api/transfer/nostro-transfer",
            headers={**headers, "Host": "api.korenet.cloud"},
            json=payload,
            timeout=30,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )
        print(f"Status: {response.status_code}")
        if response.text:
            print(f"Response: {response.text[:500]}")
    except Exception as e:
        print(f"IP test failed: {e}")


def test_available_endpoints():
    """Test what endpoints are available"""
    print("\nðŸ” Testing available endpoints")

    token = (
        os.getenv("KORENET_PROD_TOKEN")
        or "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3NTY5NzM5ODIsImlhdCI6MTc1NjgwMTE4Miwic3ViIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsIm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwidXNlcm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwicm9sZSI6InN1cGVyYWRtaW4iLCJyb2xlcyI6InRyYW5zZmVycy5yZWFkLHRyYW5zZmVycy53cml0ZSxrb3JldmF1bHQud3JpdGUiLCJwZXJtaXNzaW9ucyI6InZhdWx0OmNyZWF0ZSx2YXVsdDpyZWFkLHZhdWx0OnVwZGF0ZSx2YXVsdDpkZWxldGUsdHJhbnNmZXI6ZXhlY3V0ZSx0cmFuc2ZlcjpyZWFkLHRyYW5zZmVyOmFwcHJvdmUsYmxvY2tjaGFpbjphY2Nlc3MsYmxvY2tjaGFpbjptYWlubmV0LGJsb2NrY2hhaW46cHJvZHVjdGlvbixhZG1pbjphY2Nlc3MsdmF1bHRfYWRtaW46YWNjZXNzIiwidmF1bHRfYWNjZXNzIjpbIioiXSwiYmxvY2tjaGFpbl9tb2RlIjoiUFJPRFVDVElPTiJ9.-uEyEFkh8GBBYFmGP_Tbst-oPUP2o63n6aZR4tnlT0Y"
    )

    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    endpoints_to_test = [
        "/api",
        "/api/v1",
        "/api/transfer",
        "/api/transfer/nostro-transfer",
        "/api/vault",
        "/swagger",
        "/swagger/index.html",
    ]

    for endpoint in endpoints_to_test:
        try:
            response = requests.get(
                f"https://api.korenet.cloud{endpoint}",
                headers=headers,
                timeout=10,
                # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                verify=True,
            )
            print(f"{endpoint}: {response.status_code}")
            if response.status_code == 200 and response.text:
                print(f"  Content preview: {response.text[:100]}...")
        except Exception as e:
            print(f"{endpoint}: ERROR - {e}")


if __name__ == "__main__":
    print("ðŸ§ª Testing Nostro Transfer Authentication")
    print("=" * 50)

    test_nostro_with_jwt()
    test_available_endpoints()
