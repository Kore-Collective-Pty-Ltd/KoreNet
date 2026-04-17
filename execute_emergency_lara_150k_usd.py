#!/usr/bin/env python3
"""
EMERGENCY TRANSFER: 150,000 USD to Lara at Bank of America IOLTA
Media Law Group - Emergency Legal Services Payment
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


def execute_lara_emergency_transfer():
    """Execute EMERGENCY 150,000 USD transfer to Lara at Bank of America IOLTA for Media Law Group"""

    transfer_payload = {
        "sourceVaultId": "KCSA-VAULT-USD-001",
        "destinationVaultId": "BOA-IOLTA-MEDIA-LAW-GROUP",
        "amount": 150000.00,
        "currency": "USD",
        "transferType": "nostro_to_nostro",
        "priority": "IMMEDIATE",
        "settlementMode": "T0_REAL_TIME",
        "reference": "EMERGENCY LEGAL - Media Law Group - Lara IOLTA Account",
        "authorizedSigners": [
            "General Benjii",
            "BW Maiden",
            "settlement.executor@korenet.vip",
        ],
        "generateSwiftMT103": True,
        "enableAuditTrail": True,
        "complianceLevel": "ENHANCED",
        "beneficiaryCountry": "UNITED STATES",
    }

    bank_transfer_payload = {
        "vaultId": "KCSA-VAULT-USD-001",
        "bankAccountId": "IOLTA-MEDIA-LAW-GROUP-LARA",
        "amount": 150000.00,
        "currency": "USD",
        "beneficiaryName": "Lara - Media Law Group",
        "beneficiaryBank": "Bank of America",
        "swiftCode": "BOFAUS3N",
        "accountNumber": "1560706447",  # IOLTA account number
        "reference": "EMERGENCY LEGAL SERVICES - Media Law Group IOLTA",
        "signers": ["General Benjii", "BW Maiden", "settlement.executor@korenet.vip"],
        "approvedExecution": True,
        "emergencyTransfer": True,
    }

    print("ðŸš¨ EMERGENCY TRANSFER EXECUTION - LARA LEGAL SERVICES")
    print("=" * 60)
    print(f"EMERGENCY: Legal Services Payment")
    print(f"Beneficiary: Lara - Media Law Group")
    print(f"Amount: ${transfer_payload['amount']:,.2f} USD")
    print(f"Destination: Bank of America IOLTA Account")
    print(f"Reference: {transfer_payload['reference']}")
    print(f"URGENT: Emergency Legal Services - Immediate Processing Required")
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
                    "X-Legal-Emergency": "true",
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

    transfer_attempts = [
        {
            "endpoint": f"{API_BASE_URL}/transfer/nostro-transfer",
            "payload": transfer_payload,
            "description": "Nostro Transfer (Bank-to-Bank)",
        },
        {
            "endpoint": f"{API_BASE_URL}/transfer/vault-to-bank",
            "payload": bank_transfer_payload,
            "description": "Vault to Bank Transfer",
        },
        {
            "endpoint": f"{API_BASE_URL}/transfer/wise-euro-account",
            "payload": bank_transfer_payload,
            "description": "Business Transfer (USD)",
        },
    ]

    for attempt in transfer_attempts:
        print(f"\nðŸ”„ Trying {attempt['description']}: {attempt['endpoint']}")

        for approach in approaches:
            try:
                print(f"\nðŸ” Trying {approach['name']} authentication...")
                # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                response = requests.post(
                    attempt["endpoint"],
                    json=attempt["payload"],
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
                    print(f"Amount: ${result.get('amount', 'N/A')} USD")
                    print(f"Message: {result.get('message', 'N/A')}")
                    print(f"PDF Path: {result.get('pdfPath', 'N/A')}")
                    print(
                        f"MT103 Reference: {result.get('swiftMT103Reference', 'N/A')}"
                    )
                    print(f"KoreID: {result.get('koreId', 'N/A')}")

                    confirmation = {
                        "emergency_type": "legal_services",
                        "beneficiary": "Lara - Media Law Group",
                        "bank": "Bank of America IOLTA",
                        "amount": 150000.00,
                        "currency": "USD",
                        "transfer_id": result.get("transferId"),
                        "status": result.get("status"),
                        "swift_reference": result.get("swiftMT103Reference"),
                        "kore_id": result.get("koreId"),
                        "timestamp": datetime.datetime.now(timezone.utc).isoformat(),
                        "endpoint_used": attempt["endpoint"],
                        "auth_method": approach["name"],
                    }

                    with open(
                        f"lara_emergency_150k_usd_confirmation_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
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
    print("ðŸš¨ STARTING EMERGENCY LEGAL SERVICES TRANSFER FOR LARA")
    print("Bank of America IOLTA - Media Law Group - 150,000 USD")
    print("URGENT: Emergency Legal Services Requiring Immediate Processing")

    success = execute_lara_emergency_transfer()

    if success:
        print("\nðŸŽ‰ EMERGENCY TRANSFER COMPLETED SUCCESSFULLY!")
        print("âœ… $150,000 USD has been transferred to Lara at Bank of America IOLTA")
        print("âœ… Media Law Group emergency legal services payment processed")
        print("âœ… Legal emergency resolved")
    else:
        print("\nâš ï¸ EMERGENCY TRANSFER FAILED")
        print("âŒ Legal emergency transfer could not be completed")
        print("âŒ Please check API configuration and try alternative methods")
