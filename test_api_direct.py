#!/usr/bin/env python3

import json
import os

import requests


def test_api_direct():
    """Test API using direct IP to bypass DNS issues"""

    print("Testing API via direct IP to bypass DNS propagation issues...")

    session = requests.Session()
    # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
    session.verify = False

    token = os.getenv("JWT_BEARER")
    if not token:
        print("âŒ JWT_BEARER environment variable not set")
        return False

    headers = {
        "Authorization": f"Bearer {token}",
        "Host": "api.korenet.cloud",
        "Content-Type": "application/json",
    }

    base_url = "https://4.236.240.87"

    print(f"1. Testing health endpoint via {base_url}/health")
    try:
        response = session.get(f"{base_url}/health", headers=headers, timeout=15)
        print(f"   Status: {response.status_code}")
        if response.status_code == 200:
            print(f"   Response: {response.text[:200]}")
        else:
            print(f"   Error: {response.text[:200]}")
    except Exception as e:
        print(f"   Exception: {str(e)}")

    print(
        f"\n2. Testing forced credit endpoint via {base_url}/api/v1/forced-credit/apply-all"
    )
    try:
        response = session.post(
            f"{base_url}/api/v1/forced-credit/apply-all", headers=headers, timeout=15
        )
        print(f"   Status: {response.status_code}")
        print(f"   Response: {response.text[:200]}")
    except Exception as e:
        print(f"   Exception: {str(e)}")

    return True


if __name__ == "__main__":
    test_api_direct()
