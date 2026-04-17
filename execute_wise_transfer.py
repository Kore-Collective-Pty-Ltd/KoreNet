#!/usr/bin/env python3
import datetime
import json
import os
from datetime import timezone

import jwt
import requests

JWT_SECRET = os.getenv("JWT_SECRET")
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"
JWT_EXPIRATION_MINUTES = 1440

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
if os.getenv("ENVIRONMENT") == "development":
    API_BASE_URL = "https://api.korenet.cloud/api"


def generate_jwt_token() -> str:
    """Generate a JWT token for authentication"""
    if not JWT_SECRET:
        return ""
    payload = {
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "exp": datetime.datetime.now(timezone.utc)
        + datetime.timedelta(minutes=JWT_EXPIRATION_MINUTES),
        "iat": datetime.datetime.now(timezone.utc),
        "sub": "automated-transfer-system",
        "role": "admin",
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def execute_wise_business_transfer():
    """Execute $50 USD transfer to infiinnitepowersystemsllc using Wise Business API"""

    transfer_payload = {
        "vaultId": "wise-vault-usd-001",
        "bankAccountId": os.getenv("WISE_EURO_ACCOUNT_ID", "458148146692943"),
        "amount": 50.00,
        "currency": "USD",
        "signers": ["Bryan Maiden"],
        "swiftCode": "TRWIBEB1XXX",
        "beneficiaryName": "infiinnitepowersystemsllc",
        "wiseApiToken": os.getenv("WISE_API"),
    }

    print("ðŸ¦ KoreNet Wise Business Transfer Execution")
    print("=" * 50)
    print(f"Amount: ${transfer_payload['amount']} {transfer_payload['currency']}")
    print(f"Recipient: {transfer_payload['beneficiaryName']}")
    print(f"Account ID: {transfer_payload['bankAccountId']}")
    print(f"SWIFT Code: {transfer_payload['swiftCode']}")
    print("=" * 50)

    jwt_token = generate_jwt_token()
    approaches = [
        (
            {
                "name": "JWT Token",
                "headers": {
                    "Authorization": f"Bearer {jwt_token}",
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
            }
            if jwt_token
            else None
        ),
        (
            {
                "name": "Production Token",
                "headers": {
                    "Authorization": f'Bearer {os.getenv("KORENET_PROD_TOKEN")}',
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
            }
            if os.getenv("KORENET_PROD_TOKEN")
            else None
        ),
        {"name": "Simple Headers", "headers": {"Content-Type": "application/json"}},
    ]
    approaches = [a for a in approaches if a]

    url = f"{API_BASE_URL}/transfer/wise-euro-account"

    for approach in approaches:
        try:
            print(f"\nðŸ” Trying {approach['name']} authentication...")
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            response = requests.post(
                url,
                json=transfer_payload,
                headers=approach["headers"],
                verify=True,
                timeout=30,
            )

            print(f"Status Code: {response.status_code}")

            if response.status_code == 200:
                result = response.json()
                print("âœ… TRANSFER SUCCESSFUL!")
                print(f"Transfer ID: {result.get('transferId', 'N/A')}")
                print(f"Status: {result.get('status', 'N/A')}")
                print(
                    f"Amount: ${result.get('amount', 'N/A')} {result.get('currency', 'N/A')}"
                )
                print(f"Destination: {result.get('destination', 'Wise Euro Account')}")
                print(f"Message: {result.get('message', 'N/A')}")
                return True
            elif response.status_code == 400:
                error_response = response.json() if response.content else {}
                print(f"âŒ TRANSFER FAILED - Bad Request")
                print(f"Error: {error_response.get('error', 'Unknown error')}")
            elif response.status_code == 401:
                print(f"âŒ AUTHENTICATION FAILED - Unauthorized")
            elif response.status_code == 404:
                print(f"âŒ ENDPOINT NOT FOUND - API may not be running")
            else:
                print(f"âŒ UNEXPECTED STATUS: {response.status_code}")
                if response.content:
                    print(f"Response: {response.text[:200]}")

        except requests.exceptions.RequestException as e:
            print(f"âŒ REQUEST ERROR with {approach['name']}: {str(e)}")

    print("\nâŒ ALL AUTHENTICATION METHODS FAILED")
    return False


def test_api_connectivity():
    """Test if the KoreNet API is accessible"""
    try:
        print("\nðŸ” Testing API connectivity...")
        # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
        health_response = requests.get(
            API_BASE_URL.replace("/api", "") + "/health", timeout=10, verify=True
        )
        print(f"Health check: {health_response.status_code}")

        if health_response.status_code == 200:
            print("âœ… API is accessible")
            return True
        else:
            print("âš ï¸ API health check returned non-200 status")
            return False

    except Exception as e:
        print(f"âŒ API connectivity test failed: {e}")
        return False


if __name__ == "__main__":
    print("Starting Wise Business Transfer for infiinnitepowersystemsllc...")

    if test_api_connectivity():
        success = execute_wise_business_transfer()

        if success:
            print("\nðŸŽ‰ TRANSFER COMPLETED SUCCESSFULLY!")
            print(
                "The $50 USD has been transferred to infiinnitepowersystemsllc via Wise Business API"
            )
        else:
            print(
                "\nâš ï¸ TRANSFER FAILED - Please check API configuration and credentials"
            )
    else:
        print("\nâŒ Cannot connect to KoreNet API - Transfer aborted")
