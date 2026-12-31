#!/usr/bin/env python3
"""
Register Aloysius Christopher Obinna Grandson at Investec
"""

import hashlib
import hmac
import json
import os
import sys
from datetime import datetime, timezone

import requests

REPO_ROOT = os.environ.get(
    "KORENET_REPO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)

KORENET_API_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
INVESTEC_ONBOARDING_ENDPOINT = (
    f"{KORENET_API_URL}/api/investec/InvestecOnboarding/register"
)
JWT_BEARER = os.getenv("KORENET_PROD_TOKEN")
if not JWT_BEARER:
    raise RuntimeError(
        "KORENET_PROD_TOKEN environment variable is not set. Cannot proceed without a valid production token."
    )
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY") or os.getenv("LICK_HMAC_SECRET")
if not LICK_HMAC_KEY:
    raise RuntimeError(
        "KORE_LICK_HMAC_KEY or LICK_HMAC_SECRET environment variable must be set."
    )


def generate_lick_signature(method, path, body_json, timestamp):
    """Generate LICK HMAC-SHA256 signature"""
    message = f"{method}|{path}|{body_json}|{timestamp}"
    key_bytes = hashlib.sha256(LICK_HMAC_KEY.encode()).digest()
    signature = hmac.new(key_bytes, message.encode(), hashlib.sha256).hexdigest()
    return signature


def main():
    """Register Aloysius Christopher Obinna Grandson"""
    print("=" * 80)
    print("REGISTERING ALOYSIUS CHRISTOPHER OBINNA GRANDSON AT INVESTEC")
    print("=" * 80)
    print(f"API Endpoint: {INVESTEC_ONBOARDING_ENDPOINT}")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print("=" * 80)

    payload = {
        "entityName": "Aloysius Christopher Obinna Grandson",
        "tradingAs": "",
        "accountType": 1,  # Personal
        "email": "aloysius.grandson@korenet.cloud",
        "phoneNumber": "+27 11 123 4567",
        "address": {
            "street": "123 Main Street",
            "city": "Johannesburg",
            "province": "Gauteng",
            "postalCode": "2000",
            "country": "South Africa",
        },
        "kyc": {
            "passportNumber": "A13350216",
            "identificationNumber": None,
            "dateOfBirth": None,
            "nationality": "Nigerian",
            "registrationNumber": None,
            "dateOfIncorporation": None,
            "taxNumber": None,
            "beneficialOwners": [],
            "directors": [],
            "politicallyExposed": False,
            "sourceOfFunds": "Personal Income",
            "businessPurpose": "Personal Banking",
        },
        "limitLevel": 28,
        "creditLineAmount": 1000000000,
        "creditLineCurrency": "ZAR",
        "authorizedSigners": ["Aloysius Christopher Obinna Grandson"],
        "multiSigThreshold": 1,
        "supportedCurrencies": ["ZAR", "USD", "EUR", "GBP"],
    }

    timestamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    body_json = json.dumps(payload, separators=(",", ":"))
    path = "/api/investec/InvestecOnboarding/register"
    signature = generate_lick_signature("POST", path, body_json, timestamp)

    headers = {
        "Authorization": f"Bearer {JWT_BEARER}",
        "Content-Type": "application/json",
        "X-LICK-Timestamp": timestamp,
        "X-LICK-Signature": signature,
        "X-LICK-Universal": "true",
        "X-LICK-Sovereign": "true",
    }

    print("\nRegistering account...")
    try:
        response = requests.post(
            INVESTEC_ONBOARDING_ENDPOINT, json=payload, headers=headers, timeout=30
        )

        if response.status_code in [200, 201, 202]:
            result = response.json()
            print(f"\n✓ Registration successful!")
            print(f"  Account Number: {result.get('accountNumber', 'N/A')}")
            print(f"  KoreID: {result.get('koreId', 'N/A')}")
            print(f"  Account ID: {result.get('accountId', 'N/A')}")
            print(f"  Bank: {result.get('bankName', 'Investec Bank Limited')}")

            timestamp_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            output_file = (
                REPO_ROOT + f"/aloysius_grandson_registration_{timestamp_str}.json"
            )
            with open(output_file, "w") as f:
                json.dump(
                    {
                        "entity": "Aloysius Christopher Obinna Grandson",
                        "type": "Personal",
                        "region": "ZA",
                        "success": True,
                        "result": result,
                    },
                    f,
                    indent=2,
                )

            print(f"\nResults saved to: {output_file}")
            print("=" * 80)
            return 0
        else:
            print(f"\n✗ Registration failed: {response.status_code}")
            print(f"  Response: {response.text}")
            return 1
    except Exception as e:
        print(f"\n✗ Exception: {str(e)}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
