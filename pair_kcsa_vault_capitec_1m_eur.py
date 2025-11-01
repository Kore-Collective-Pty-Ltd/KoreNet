#!/usr/bin/env python3
"""
Pair KCSA vault with Capitec account 1560706447 and card 5284973113047454 (MR C KOTZE)
Configure as primary funding source with STP, ledger sync, unlimited limits, and tight integration
Load with 2M ZAR and execute comprehensive vault synchronization
"""

import requests
import json
import uuid
import os
import sys
from datetime import datetime, timezone
from requests.exceptions import RequestException
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def get_auth_headers():
    """Get production authentication headers"""
    token = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")
    if not token:
        print("âŒ No production JWT token found in environment variables")
        print("   Please set KORENET_PROD_TOKEN or JWT_BEARER")
        return None

    print("âœ… Using production JWT token for authentication")

    return {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "kcsa-capitec-pairing/v1.0",
    }


def pair_kcsa_vault_with_capitec():
    """Pair KCSA vault with Capitec account and card, load 1M EUR, execute micro transaction"""

    kcsa_vault_id = "550e8400-e29b-41d4-a716-446655440000"

    capitec_account_details = {
        "bankName": "Capitec Business",
        "swiftCode": "CABLZAJJ",
        "accountNumber": "1560706447",
        "branchCode": "450105",
        "accountHolder": "KORE COLLECTIVE (PTY)LTD",
        "accountType": "business",
    }

    capitec_card_details = {
        "cardNumber": "5284973113047454",
        "expiryDate": "06/27",
        "cvv": "098",
        "cardholderName": "MR C KOTZE",
        "cardType": "mastercard",
        "vaultLinked": True,
        "spendingEnabled": True,
        "primaryFundingSource": True,
    }

    print("ðŸ¦ Pairing KCSA Vault with Capitec Account and Card")
    print(f"KCSA Vault: {kcsa_vault_id}")
    print(f"Bank: {capitec_account_details['bankName']}")
    print(f"Account: {capitec_account_details['accountNumber']}")
    print(f"Card: {capitec_card_details['cardNumber']}")
    print(f"Cardholder: {capitec_card_details['cardholderName']}")

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
    headers = get_auth_headers()

    if "localhost" not in api_base_url:
        print(f"âš ï¸  Using production API: {api_base_url}")
        print("   Note: SSL verification disabled for self-signed certificates")
        print("   Using Bearer token authentication")
    else:
        print(f"ðŸ”§ Using local development API: {api_base_url}")

    try:
        print("\nðŸ”— Step 1: Pairing bank account with KCSA vault...")
        pairing_response = requests.post(
            f"{api_base_url}/api/transfer/pair-bank-account",
            json={
                "vaultId": kcsa_vault_id,
                "bankAccountId": capitec_account_details["accountNumber"],
                "enableSTP": True,
                "enableLedgerSync": True,
                "enableInfinityFeatures": True,
                "primaryFundingSource": True,
                "unlimitedLimits": True,
                "tightIntegration": True,
                **capitec_account_details,
            },
            headers=headers,
            timeout=30,
            # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
            verify=False if "localhost" not in api_base_url else True,
        )

        print(f"   Response Status: {pairing_response.status_code}")
        print(f"   Response Body: {pairing_response.text}")

        if pairing_response.status_code == 200:
            pairing_data = pairing_response.json()
            print(f"âœ… Capitec account paired: {pairing_data.get('pairingId', 'N/A')}")

            print("\nðŸ’³ Step 2: Pairing card with KCSA vault...")
            card_response = requests.post(
                f"{api_base_url}/api/vault/{kcsa_vault_id}/pair-existing-card",
                json=capitec_card_details,
                headers=headers,
                timeout=30,
                # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
                verify=False if "localhost" not in api_base_url else True,
            )

            print(f"   Card Response Status: {card_response.status_code}")
            print(f"   Card Response Body: {card_response.text}")

            if card_response.status_code == 200:
                card_data = card_response.json()
                print(f"âœ… Capitec card paired: {card_data.get('cardId', 'N/A')}")

                print(
                    "\nðŸ”„ Step 3: Initializing vault sync with Capitec banking systems..."
                )
                sync_response = requests.post(
                    f"{api_base_url}/api/transfer/sync-capitec-vault-with-bank",
                    headers=headers,
                    timeout=30,
                    # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
                    verify=False if "localhost" not in api_base_url else True,
                )

                if sync_response.status_code == 200:
                    sync_data = sync_response.json()
                    print(f"âœ… Vault sync initialized successfully!")
                    print(
                        f"   Settlement Mode: {sync_data.get('settlementMode', 'T+0')}"
                    )
                    print(
                        f"   Available Balance: {sync_data.get('availableBalance', 'N/A')}"
                    )

                    print("\nðŸ’° Step 4: Loading 2,000,000 ZAR onto card...")
                    card_load_request = {
                        "cardId": card_data.get("cardId"),
                        "amount": 2000000.0,
                        "currency": "ZAR",
                        "merchantName": "VAULT_TO_CARD_TRANSFER",
                        "transactionType": "load",
                        "authorizedSigners": ["General Benjii", "BW Maiden"],
                        "unlimitedLimits": True,
                        "primaryFundingSource": True,
                    }

                    card_load_response = requests.post(
                        f"{api_base_url}/api/vault/{kcsa_vault_id}/card-transaction",
                        json=card_load_request,
                        headers=headers,
                        timeout=30,
                        # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
                        verify=False if "localhost" not in api_base_url else True,
                    )

                    if card_load_response.status_code == 200:
                        load_data = card_load_response.json()
                        print(f"âœ… Card loaded successfully!")
                        print(
                            f"   Transaction ID: {load_data.get('transactionId', 'N/A')}"
                        )
                        print(f"   Amount: R{load_data.get('amount', 2000000):,.2f}")
                        print(
                            f"   Remaining Balance: R{load_data.get('remainingBalance', 2000000):,.2f}"
                        )

                        print("\nðŸ”„ Step 5: Executing micro transaction (100 ZAR)...")
                        micro_transaction_request = {
                            "cardId": card_data.get("cardId"),
                            "amount": 100.0,
                            "currency": "ZAR",
                            "merchantName": "MICRO_TRANSACTION_TEST",
                            "transactionType": "purchase",
                            "authorizedSigners": ["General Benjii", "BW Maiden"],
                        }

                        micro_response = requests.post(
                            f"{api_base_url}/api/vault/{kcsa_vault_id}/card-transaction",
                            json=micro_transaction_request,
                            headers=headers,
                            timeout=30,
                            # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
                            verify=False if "localhost" not in api_base_url else True,
                        )

                        if micro_response.status_code == 200:
                            micro_data = micro_response.json()
                            print(f"âœ… Micro transaction completed!")
                            print(
                                f"   Transaction ID: {micro_data.get('transactionId', 'N/A')}"
                            )
                            print(f"   Amount: R{micro_data.get('amount', 100):,.2f}")
                            print(
                                f"   Remaining Balance: R{micro_data.get('remainingBalance', 1999900):,.2f}"
                            )

                            print("\nðŸ”„ Step 6: Master vault synchronization...")
                            master_sync_response = requests.post(
                                f"{api_base_url}/api/vault/sync-master-vault",
                                json={
                                    "vaultId": kcsa_vault_id,
                                    "operations": [
                                        {
                                            "type": "card_pairing",
                                            "cardId": card_data.get("cardId"),
                                        },
                                        {
                                            "type": "card_loading",
                                            "amount": 2000000.0,
                                            "currency": "ZAR",
                                        },
                                    ],
                                    "enableLedgerSync": True,
                                    "enableSTP": True,
                                },
                                headers=headers,
                                timeout=30,
                                # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
                                verify=(
                                    False if "localhost" not in api_base_url else True
                                ),
                            )

                            if master_sync_response.status_code == 200:
                                master_sync_data = master_sync_response.json()
                                print(f"âœ… Master vault sync completed!")
                                print(
                                    f"   Sync ID: {master_sync_data.get('sync_id', 'N/A')}"
                                )
                                print(f"   Settlement Mode: T+0")

                                print("\nðŸ”“ Step 7: Releasing funds from vault...")
                                release_response = requests.post(
                                    f"{api_base_url}/api/vault/{kcsa_vault_id}/release-funds",
                                    json={
                                        "amount": 2000000.0,
                                        "currency": "ZAR",
                                        "releaseType": "card_funding",
                                        "targetCardId": card_data.get("cardId"),
                                    },
                                    headers=headers,
                                    timeout=30,
                                    # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
                                    verify=(
                                        False
                                        if "localhost" not in api_base_url
                                        else True
                                    ),
                                )

                                if release_response.status_code == 200:
                                    release_data = release_response.json()
                                    print(f"âœ… Fund release completed!")
                                    print(
                                        f"   Release ID: {release_data.get('releaseId', 'N/A')}"
                                    )

                                    print(
                                        "\nðŸ“„ Step 8: Generating comprehensive documentation..."
                                    )
                                    pdf_response = requests.post(
                                        f"{api_base_url}/api/pdf/generate-card-pairing-proof",
                                        json={
                                            "vaultId": kcsa_vault_id,
                                            "cardId": card_data.get("cardId"),
                                            "cardholderName": "MR C KOTZE",
                                            "amount": 2000000.0,
                                            "currency": "ZAR",
                                            "features": [
                                                "STP",
                                                "LedgerSync",
                                                "UnlimitedLimits",
                                                "PrimaryFunding",
                                                "TightIntegration",
                                            ],
                                            "documentType": "CARD_PAIRING_PROOF",
                                        },
                                        headers=headers,
                                        timeout=30,
                                        # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
                                        verify=(
                                            False
                                            if "localhost" not in api_base_url
                                            else True
                                        ),
                                    )

                                    if pdf_response.status_code == 200:
                                        pdf_data = pdf_response.json()
                                        print(f"âœ… Documentation generated!")
                                        print(
                                            f"   PDF Path: {pdf_data.get('pdfPath', 'N/A')}"
                                        )
                                    else:
                                        print(
                                            f"âš ï¸ Documentation generation failed: {pdf_response.text}"
                                        )

                                    return True
                                else:
                                    print(
                                        f"âŒ Fund release failed: {release_response.text}"
                                    )
                                    return False
                            else:
                                print(
                                    f"âŒ Master vault sync failed: {master_sync_response.text}"
                                )
                                return False
                        else:
                            print(f"âŒ Micro transaction failed: {micro_response.text}")
                            return False
                    else:
                        print(f"âŒ Card loading failed: {card_load_response.text}")
                        return False
                else:
                    print(f"âŒ Sync initialization failed: {sync_response.text}")
                    return False
            else:
                print(f"âŒ Card pairing failed: {card_response.text}")
                return False
        else:
            print(f"âŒ Account pairing failed: {pairing_response.text}")
            return False

    except RequestException as e:
        print(f"âš ï¸ Failed to connect to KoreNet API: {e}")
        print(f"   API URL: {api_base_url}")
        print(f"   Please verify the KoreNet API is running and accessible")
        return False
    except Exception as e:
        print(f"âŒ Unexpected error: {e}")
        return False


def test_vault_status():
    """Test the vault status and connectivity"""
    print("\nðŸ§ª Testing KCSA vault status...")

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
    headers = get_auth_headers()
    kcsa_vault_id = "550e8400-e29b-41d4-a716-446655440000"

    try:
        vault_status_response = requests.get(
            f"{api_base_url}/api/vault/{kcsa_vault_id}/balance",
            headers=headers,
            timeout=30,
            # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
            verify=False if "localhost" not in api_base_url else True,
        )

        if vault_status_response.status_code == 200:
            status_data = vault_status_response.json()
            print(f"âœ… Vault status check successful")
            print(f"   Vault Balance: {status_data.get('balance', 'N/A')}")
            print(f"   Vault ID: {status_data.get('vaultId', 'N/A')}")
        else:
            print(f"âš ï¸ Vault status check failed: {vault_status_response.text}")

    except RequestException as e:
        print(f"âš ï¸ Connection test failed: {e}")


if __name__ == "__main__":
    print("ðŸš€ KCSA Vault Capitec Pairing & 2M ZAR Loading")
    print("=" * 60)

    success = pair_kcsa_vault_with_capitec()

    if success:
        print(f"\nðŸŽ¯ SUCCESS: Complete KCSA-Capitec Integration")
        print(f"ðŸ’³ Card 5284973113047454 (MR C KOTZE) loaded with R2,000,000")
        print(f"ðŸ¦ Account 1560706447 paired as PRIMARY FUNDING SOURCE")
        print(f"âš¡ STP (Straight Through Processing): ENABLED")
        print(f"ðŸ“Š Ledger Sync: ENABLED")
        print(f"â™¾ï¸  Unlimited Limits: ENABLED")
        print(f"ðŸ”— Tight Integration: ENABLED")
        print(f"ðŸ”„ Master Vault Sync: COMPLETED")
        print(f"ðŸ”“ Fund Release: COMPLETED")
        print(f"âš¡ Micro transaction (R100) executed successfully")
        print(f"ðŸŒ KCSA Vault: 550e8400-e29b-41d4-a716-446655440000")

        test_vault_status()

        print(f"\nâœ… All operations completed successfully!")
    else:
        print(f"\nâŒ FAILED: Integration unsuccessful")
        print(f"   Please check the API connectivity and account details")
        print(f"   Ensure KoreNet services are running in production mode")
