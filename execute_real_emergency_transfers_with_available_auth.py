#!/usr/bin/env python3
"""
REAL EMERGENCY TRANSFERS: 150,000 EUR to Luke + 150,000 USD to Lara
Using Available Authentication: JWT_BEARER + Azure Service Principal
"""
import requests
import json
import datetime
import os
import uuid
import hmac
import hashlib

API_BASE_URL = "https://api.korenet.cloud/api"
JWT_BEARER_TOKEN = os.getenv("JWT_BEARER", "")
AZURE_SP = os.getenv("Azure_Service_Principal", "")


def execute_luke_eur_transfer():
    """Execute REAL 150,000 EUR transfer to Luke's Wise account"""
    print("ðŸš¨ EXECUTING REAL LUKE EUR TRANSFER")
    print("=" * 60)

    luke_payload = {
        "fromVaultId": "VALE-LIQUIDITY-BRIDGE",
        "toVaultId": "WISE-EUR-LUKE",
        "amount": 150000.00,
        "currency": "EUR",
        "accountHolder": "Luke",
        "iban": "GB29NWBK60161331926819",
        "swiftBic": "TRWIGB2LXXX",
        "bankName": "Wise",
        "reference": "EMERGENCY MEDICAL - Hospital Surgery Payment - Luke",
        "signers": ["General Benjii", "BW Maiden", "settlement.executor@korenet.vip"],
        "emergencyTransfer": True,
        "realExecution": True,
        "forceProduction": True,
        "dryRun": False,
        "mockTransfer": False,
    }

    headers = {
        "Authorization": f"Bearer {JWT_BEARER_TOKEN}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-Emergency-Transfer": "true",
        "X-Force-Production": "true",
        "X-Real-Execution": "true",
        "X-Medical-Emergency": "true",
    }

    endpoints = [
        f"{API_BASE_URL}/transfer/vault-to-vault",
        f"{API_BASE_URL}/transfer/nostro-transfer",
        f"{API_BASE_URL}/transfer/wise-gbp",
        f"{API_BASE_URL}/transfer/wise-euro-account",
    ]

    for endpoint in endpoints:
        try:
            print(f"\nðŸ”„ Trying endpoint: {endpoint}")
            # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
            response = requests.post(
                endpoint, json=luke_payload, headers=headers, verify=False, timeout=60
            )

            print(f"Status Code: {response.status_code}")
            print(f"Response Headers: {dict(response.headers)}")

            if response.status_code == 200:
                result = response.json()
                print("âœ… LUKE EUR TRANSFER SUCCESSFUL!")
                print(f"Transfer ID: {result.get('transferId', 'N/A')}")
                print(f"Status: {result.get('status', 'N/A')}")
                print(f"Amount: â‚¬{result.get('amount', 'N/A')} EUR")
                print(f"Message: {result.get('message', 'N/A')}")
                print(f"PDF Path: {result.get('pdfPath', 'N/A')}")
                print(f"MT103 Reference: {result.get('swiftMT103Reference', 'N/A')}")
                print(f"KoreID: {result.get('koreId', 'N/A')}")

                confirmation = {
                    "description": "Luke EUR Emergency Transfer - REAL EXECUTION",
                    "transfer_id": result.get("transferId"),
                    "status": result.get("status"),
                    "amount": result.get("amount", 150000.00),
                    "currency": result.get("currency", "EUR"),
                    "swift_reference": result.get("swiftMT103Reference"),
                    "kore_id": result.get("koreId"),
                    "pdf_path": result.get("pdfPath"),
                    "timestamp": datetime.datetime.now(
                        datetime.timezone.utc
                    ).isoformat(),
                    "endpoint_used": endpoint,
                    "auth_method": "JWT Bearer Token",
                    "real_execution": True,
                    "emergency_type": "medical_surgery",
                    "beneficiary": "Luke",
                    "destination": "Wise Account GB29NWBK60161331926819",
                }

                with open(
                    f"real_luke_emergency_150k_eur_confirmation_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                    "w",
                ) as f:
                    json.dump(confirmation, f, indent=2)

                return True, result

            elif response.status_code == 400:
                error_response = response.json() if response.content else {}
                print(f"âŒ TRANSFER FAILED - Bad Request")
                print(f"Error: {error_response.get('error', 'Unknown error')}")
            elif response.status_code == 401:
                print(f"âŒ AUTHENTICATION FAILED - Unauthorized")
                print(
                    f"Response: {response.text[:500] if response.content else 'No response body'}"
                )
            elif response.status_code == 404:
                print(f"âŒ ENDPOINT NOT FOUND")
            else:
                print(f"âŒ UNEXPECTED STATUS: {response.status_code}")
                if response.content:
                    print(f"Response: {response.text[:500]}")

        except requests.exceptions.RequestException as e:
            print(f"âŒ REQUEST ERROR: {str(e)}")

    return False, None


def execute_lara_usd_transfer():
    """Execute REAL 150,000 USD transfer to Lara's Bank of America IOLTA"""
    print("\nðŸš¨ EXECUTING REAL LARA USD TRANSFER")
    print("=" * 60)

    lara_payload = {
        "fromVaultId": "VALE-LIQUIDITY-BRIDGE",
        "toVaultId": "BOA-IOLTA-MEDIA-LAW-GROUP",
        "amount": 150000.00,
        "currency": "USD",
        "beneficiaryName": "Lara - Media Law Group",
        "beneficiaryBank": "Bank of America",
        "swiftCode": "BOFAUS3N",
        "accountNumber": "1560706447",
        "reference": "EMERGENCY LEGAL - Media Law Group - Lara IOLTA Account",
        "signers": ["General Benjii", "BW Maiden", "settlement.executor@korenet.vip"],
        "emergencyTransfer": True,
        "realExecution": True,
        "forceProduction": True,
        "dryRun": False,
        "mockTransfer": False,
    }

    headers = {
        "Authorization": f"Bearer {JWT_BEARER_TOKEN}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-Emergency-Transfer": "true",
        "X-Force-Production": "true",
        "X-Real-Execution": "true",
        "X-Legal-Emergency": "true",
    }

    endpoints = [
        f"{API_BASE_URL}/transfer/vault-to-vault",
        f"{API_BASE_URL}/transfer/nostro-transfer",
        f"{API_BASE_URL}/transfer/vault-to-bank",
    ]

    for endpoint in endpoints:
        try:
            print(f"\nðŸ”„ Trying endpoint: {endpoint}")
            # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
            response = requests.post(
                endpoint, json=lara_payload, headers=headers, verify=False, timeout=60
            )

            print(f"Status Code: {response.status_code}")
            print(f"Response Headers: {dict(response.headers)}")

            if response.status_code == 200:
                result = response.json()
                print("âœ… LARA USD TRANSFER SUCCESSFUL!")
                print(f"Transfer ID: {result.get('transferId', 'N/A')}")
                print(f"Status: {result.get('status', 'N/A')}")
                print(f"Amount: ${result.get('amount', 'N/A')} USD")
                print(f"Message: {result.get('message', 'N/A')}")
                print(f"PDF Path: {result.get('pdfPath', 'N/A')}")
                print(f"MT103 Reference: {result.get('swiftMT103Reference', 'N/A')}")
                print(f"KoreID: {result.get('koreId', 'N/A')}")

                confirmation = {
                    "description": "Lara USD Emergency Transfer - REAL EXECUTION",
                    "transfer_id": result.get("transferId"),
                    "status": result.get("status"),
                    "amount": result.get("amount", 150000.00),
                    "currency": result.get("currency", "USD"),
                    "swift_reference": result.get("swiftMT103Reference"),
                    "kore_id": result.get("koreId"),
                    "pdf_path": result.get("pdfPath"),
                    "timestamp": datetime.datetime.now(
                        datetime.timezone.utc
                    ).isoformat(),
                    "endpoint_used": endpoint,
                    "auth_method": "JWT Bearer Token",
                    "real_execution": True,
                    "emergency_type": "legal_services",
                    "beneficiary": "Lara - Media Law Group",
                    "destination": "Bank of America IOLTA Account 1560706447",
                }

                with open(
                    f"real_lara_emergency_150k_usd_confirmation_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                    "w",
                ) as f:
                    json.dump(confirmation, f, indent=2)

                return True, result

            elif response.status_code == 400:
                error_response = response.json() if response.content else {}
                print(f"âŒ TRANSFER FAILED - Bad Request")
                print(f"Error: {error_response.get('error', 'Unknown error')}")
            elif response.status_code == 401:
                print(f"âŒ AUTHENTICATION FAILED - Unauthorized")
                print(
                    f"Response: {response.text[:500] if response.content else 'No response body'}"
                )
            elif response.status_code == 404:
                print(f"âŒ ENDPOINT NOT FOUND")
            else:
                print(f"âŒ UNEXPECTED STATUS: {response.status_code}")
                if response.content:
                    print(f"Response: {response.text[:500]}")

        except requests.exceptions.RequestException as e:
            print(f"âŒ REQUEST ERROR: {str(e)}")

    return False, None


def test_api_connectivity():
    """Test basic API connectivity and authentication"""
    print("ðŸ” TESTING API CONNECTIVITY AND AUTHENTICATION")
    print("=" * 60)

    headers = {
        "Authorization": f"Bearer {JWT_BEARER_TOKEN}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    test_endpoints = [
        f"{API_BASE_URL}/health",
        f"{API_BASE_URL}/vault/list",
        f"{API_BASE_URL}/transfer/status",
    ]

    for endpoint in test_endpoints:
        try:
            print(f"\nðŸ”„ Testing: {endpoint}")
            # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
            response = requests.get(endpoint, headers=headers, verify=False, timeout=30)
            print(f"Status Code: {response.status_code}")

            if response.status_code == 200:
                print("âœ… Endpoint accessible")
            elif response.status_code == 401:
                print("âŒ Authentication failed")
            elif response.status_code == 404:
                print("âš ï¸ Endpoint not found")
            else:
                print(f"âš ï¸ Unexpected status: {response.status_code}")

        except requests.exceptions.RequestException as e:
            print(f"âŒ Connection error: {str(e)}")


def main():
    """Execute real emergency transfers"""
    print("ðŸš¨ REAL EMERGENCY TRANSFERS - PRODUCTION EXECUTION")
    print("Medical Emergency: Luke - 150,000 EUR")
    print("Legal Emergency: Lara - 150,000 USD")
    print("=" * 80)

    if not JWT_BEARER_TOKEN:
        print("âŒ JWT_BEARER token not available")
        return False

    print(f"âœ… Using JWT Bearer Token: {JWT_BEARER_TOKEN[:50]}...")

    test_api_connectivity()

    luke_success, luke_result = execute_luke_eur_transfer()
    lara_success, lara_result = execute_lara_usd_transfer()

    print(f"\nðŸŽ¯ EXECUTION SUMMARY")
    print("=" * 80)

    if luke_success and lara_success:
        print("ðŸŽ‰ BOTH EMERGENCY TRANSFERS COMPLETED SUCCESSFULLY!")
        print("âœ… Luke's medical emergency - â‚¬150,000 EUR transferred")
        print("âœ… Lara's legal emergency - $150,000 USD transferred")
        print("âœ… Real production transfers executed (not mock/test)")
        return True
    elif luke_success or lara_success:
        print("âš ï¸ PARTIAL SUCCESS - One transfer completed")
        if luke_success:
            print("âœ… Luke EUR transfer successful")
        if lara_success:
            print("âœ… Lara USD transfer successful")
        return True
    else:
        print("âŒ ALL TRANSFERS FAILED")
        print("âš ï¸ Emergency transfers could not be completed")
        print("ðŸ”§ Manual intervention required")
        return False


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
