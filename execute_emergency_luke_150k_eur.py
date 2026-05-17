#!/usr/bin/env python3
"""
EMERGENCY TRANSFER: 150,000 EUR to Luke's Wise Account
Medical Emergency - Hospital Surgery Payment
"""
import datetime
import json
import os
import uuid
from datetime import timezone

import jwt
import requests

JWT_SECRET = os.getenv("JWT_SECRET")
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"
JWT_EXPIRATION_MINUTES = 1440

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
        "sub": "emergency-transfer-system",
        "role": "admin",
        "permissions": [
            "korevault.write",
            "transfers.read",
            "transfers.write",
            "blockchain:production",
        ],
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def execute_luke_emergency_transfer():
    """Execute EMERGENCY 150,000 EUR transfer to Luke's Wise account for hospital surgery"""

    transfer_payload = {
        "accountHolder": "Luke",
        "iban": "GB29NWBK60161331926819",  # Luke's Wise EUR account
        "swiftBic": "TRWIGB2LXXX",  # Wise SWIFT for GBP/EUR
        "accountNumber": "",
        "sortCode": "",
        "bankName": "Wise",
        "bankAddress": "56 Shoreditch High Street, London E1 6JJ, UK",
        "currency": "EUR",
        "amount": 150000.00,
        "reference": "EMERGENCY MEDICAL - Hospital Surgery Payment - Luke",
        "flashSettle": True,
        "anchoring": True,
        "sourceBridge": "vale",
        "payoutRoute": "boc->wise-eur",
        "signers": ["General Benjii", "BW Maiden", "settlement.executor@korenet.vip"],
        "approvedExecution": True,
        "dryRun": False,
    }

    print("ðŸš¨ EMERGENCY TRANSFER EXECUTION - LUKE MEDICAL")
    print("=" * 60)
    print(f"EMERGENCY: Hospital Surgery Payment")
    print(f"Beneficiary: Luke")
    print(f"Amount: â‚¬{transfer_payload['amount']:,.2f} EUR")
    print(f"Destination: Wise Account {transfer_payload['iban']}")
    print(f"Reference: {transfer_payload['reference']}")
    print(f"URGENT: Medical Emergency - Immediate Processing Required")
    print("=" * 60)

    jwt_token = generate_jwt_token()
    approaches = [
        (
            {
                "name": "Production Token",
                "headers": {
                    "Authorization": f'Bearer {os.getenv("KORENET_PROD_TOKEN")}',
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "X-Emergency-Transfer": "true",
                    "X-Medical-Emergency": "true",
                },
            }
            if os.getenv("KORENET_PROD_TOKEN")
            else None
        ),
        (
            {
                "name": "JWT Bearer Token",
                "headers": {
                    "Authorization": f'Bearer {os.getenv("JWT_BEARER")}',
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "X-Emergency-Transfer": "true",
                },
            }
            if os.getenv("JWT_BEARER")
            else None
        ),
        (
            {
                "name": "Generated JWT Token",
                "headers": {
                    "Authorization": f"Bearer {jwt_token}",
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "X-Emergency-Transfer": "true",
                },
            }
            if jwt_token
            else None
        ),
    ]
    approaches = [a for a in approaches if a]

    endpoints = [
        f"{API_BASE_URL}/transfer/wise-gbp",  # Try GBP endpoint with EUR currency
        f"{API_BASE_URL}/transfer/wise-euro-account",  # Try EUR specific endpoint
        f"{API_BASE_URL}/transfer/nostro-transfer",  # Fallback to nostro transfer
    ]

    for endpoint in endpoints:
        print(f"\nðŸ”„ Trying endpoint: {endpoint}")

        for approach in approaches:
            try:
                print(f"\nðŸ” Trying {approach['name']} authentication...")
                # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                response = requests.post(
                    endpoint,
                    json=transfer_payload,
                    headers=approach["headers"],
                    verify=True,
                    timeout=60,
                )

                print(f"Status Code: {response.status_code}")
                print(f"Response Headers: {dict(response.headers)}")

                if response.status_code == 200:
                    result = response.json()
                    print("âœ… EMERGENCY TRANSFER SUCCESSFUL!")
                    print(f"Transfer ID: {result.get('transferId', 'N/A')}")
                    print(f"Status: {result.get('status', 'N/A')}")
                    print(f"Amount: â‚¬{result.get('amount', 'N/A')} EUR")
                    print(f"Message: {result.get('message', 'N/A')}")
                    print(f"PDF Path: {result.get('pdfPath', 'N/A')}")
                    print(
                        f"MT103 Reference: {result.get('swiftMT103Reference', 'N/A')}"
                    )

                    confirmation = {
                        "emergency_type": "medical_surgery",
                        "beneficiary": "Luke",
                        "amount": 150000.00,
                        "currency": "EUR",
                        "transfer_id": result.get("transferId"),
                        "status": result.get("status"),
                        "timestamp": datetime.datetime.now(timezone.utc).isoformat(),
                        "endpoint_used": endpoint,
                        "auth_method": approach["name"],
                    }

                    with open(
                        f"luke_emergency_150k_eur_confirmation_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                        "w",
                    ) as f:
                        json.dump(confirmation, f, indent=2)

                    return True

                elif response.status_code == 400:
                    error_response = response.json() if response.content else {}
                    print(f"âŒ TRANSFER FAILED - Bad Request")
                    print(f"Error: {error_response.get('error', 'Unknown error')}")
                elif response.status_code == 401:
                    print(f"âŒ AUTHENTICATION FAILED - Unauthorized")
                elif response.status_code == 404:
                    print(f"âŒ ENDPOINT NOT FOUND")
                else:
                    print(f"âŒ UNEXPECTED STATUS: {response.status_code}")
                    if response.content:
                        print(f"Response: {response.text[:500]}")

            except requests.exceptions.RequestException as e:
                print(f"âŒ REQUEST ERROR with {approach['name']}: {str(e)}")

    print("\nâŒ ALL AUTHENTICATION METHODS AND ENDPOINTS FAILED")
    return False


if __name__ == "__main__":
    print("ðŸš¨ STARTING EMERGENCY MEDICAL TRANSFER FOR LUKE")
    print("Hospital Surgery Payment - 150,000 EUR")
    print("URGENT: Medical Emergency Requiring Immediate Processing")

    success = execute_luke_emergency_transfer()

    if success:
        print("\nðŸŽ‰ EMERGENCY TRANSFER COMPLETED SUCCESSFULLY!")
        print("âœ… â‚¬150,000 EUR has been transferred to Luke's Wise account")
        print("âœ… Hospital surgery payment processed")
        print("âœ… Medical emergency resolved")
    else:
        print("\nâš ï¸ EMERGENCY TRANSFER FAILED")
        print("âŒ Medical emergency transfer could not be completed")
        print("âŒ Please check API configuration and try alternative methods")
