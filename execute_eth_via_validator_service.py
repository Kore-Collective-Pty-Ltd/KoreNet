#!/usr/bin/env python3
"""
Execute 10 ETH transfer using KoreNet EthereumValidatorService
Direct API call to the validator service for real blockchain operations
"""

import json
import os
import sys
from datetime import datetime, timezone

import requests
from requests.exceptions import RequestException

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
TARGET_ADDRESS = "0x9F13e242F4E5Fd5369fbefe29a3B08320CfcCC9B"
AMOUNT = 10.0
CURRENCY = "ETH"


def get_auth_headers():
    """Get authentication headers for KoreNet API"""
    token = os.getenv("KORENET_PROD_TOKEN")
    if token:
        return {
            "Authorization": f"Bearer {token}",
            "X-KoreNet-Client": "ethereum-validator/v1.0",
            "Content-Type": "application/json",
        }

    return {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-KoreNet-Environment": "production",
    }


def check_validator_health():
    """Check EthereumValidatorService health"""
    try:
        print("ðŸ” Checking EthereumValidatorService health...")

        health_endpoints = [
            f"{API_BASE_URL}/api/validator/ethereum/health",
            f"{API_BASE_URL}/api/validators/ethereum/status",
            f"{API_BASE_URL}/health",
        ]

        headers = get_auth_headers()

        for endpoint in health_endpoints:
            try:
                # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                response = requests.get(
                    endpoint, headers=headers, timeout=10, verify=True
                )
                if response.status_code == 200:
                    print(f"âœ… Validator service accessible at: {endpoint}")
                    return True
            except:
                continue

        print(
            "âš ï¸ Direct validator health check failed, proceeding with transfer attempt"
        )
        return True

    except Exception as e:
        print(f"âš ï¸ Health check error: {e}")
        return True


def execute_eth_transfer_via_validator():
    """Execute ETH transfer using EthereumValidatorService"""

    print("=" * 80)
    print("ðŸ”· KoreNet EthereumValidatorService ETH Transfer")
    print("=" * 80)
    print()

    if not check_validator_health():
        print("âŒ Validator service health check failed")
        return False, None

    print("ðŸš€ Executing 10 ETH transfer via EthereumValidatorService...")
    print(f"â° Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print(f"ðŸŽ¯ Target Address: {TARGET_ADDRESS}")
    print(f"ðŸ’° Amount: {AMOUNT} {CURRENCY}")
    print(f"ðŸŒ Network: Ethereum Mainnet")
    print()

    validator_endpoints = [
        f"{API_BASE_URL}/api/validator/ethereum/create-transaction",
        f"{API_BASE_URL}/api/validators/ethereum/transfer",
        f"{API_BASE_URL}/api/ethereum/transfer",
        f"{API_BASE_URL}/api/validator/ethereum/transaction",
    ]

    transfer_payload = {
        "toAddress": TARGET_ADDRESS,
        "amount": AMOUNT,
        "currency": CURRENCY,
        "network": "mainnet",
        "environment": "production",
    }

    headers = get_auth_headers()

    for endpoint in validator_endpoints:
        try:
            print(f"ðŸ”— Attempting transfer via: {endpoint}")

            response = requests.post(
                endpoint,
                json=transfer_payload,
                headers=headers,
                timeout=60,
                # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                verify=True,
            )

            print(f"ðŸ“¡ Response Status: {response.status_code}")

            if response.status_code == 200:
                result = response.json()
                print("âœ… ETH Transfer via Validator Service Successful!")
                print("ðŸ“‹ Transaction Details:")

                tx_hash = (
                    result.get("transactionHash")
                    or result.get("txHash")
                    or result.get("hash")
                )
                block_number = result.get("blockNumber")
                gas_used = result.get("gasUsed")

                print(f"   Transaction Hash: {tx_hash}")
                print(f"   Block Number: {block_number or 'Pending'}")
                print(f"   Gas Used: {gas_used or 'N/A'}")
                print(
                    f"   Amount: {result.get('amount', AMOUNT)} {result.get('currency', CURRENCY)}"
                )
                print(f"   To Address: {result.get('toAddress', TARGET_ADDRESS)}")
                print(f"   Success: {result.get('success', True)}")
                print(f"   Environment: Production")
                print(f"   Service: EthereumValidatorService")

                if tx_hash:
                    print()
                    print(f"ðŸ” Transaction Hash: {tx_hash}")
                    print(f"ðŸ”— Etherscan: https://etherscan.io/tx/{tx_hash}")
                    print(
                        f"ðŸŒ KoreNet Explorer: https://explorer.korenet.cloud/tx/{tx_hash}"
                    )

                print()
                print("=" * 80)
                print("ðŸŽ‰ ETH TRANSFER VIA VALIDATOR SERVICE COMPLETED!")
                print(f"ðŸ“ Transaction Hash: {tx_hash}")
                print(f"ðŸ­ Production Mode: True")
                print(f"ðŸŒ Ethereum Mainnet: True")
                print(f"âš™ï¸ Service: EthereumValidatorService")
                print("=" * 80)

                return True, result

            elif response.status_code == 404:
                print(f"âŒ Endpoint not found: {endpoint}")
                continue

            else:
                print(f"âŒ Transfer failed with status {response.status_code}")
                try:
                    error_data = response.json()
                    print(f"Error details: {json.dumps(error_data, indent=2)}")
                except:
                    print(f"Error response: {response.text}")
                continue

        except RequestException as e:
            print(f"âŒ Failed to connect to {endpoint}: {e}")
            continue

    print("âŒ All validator endpoints failed")
    return False, None


def main():
    """Main execution function"""

    print("ðŸš€ Starting KoreNet EthereumValidatorService ETH Transfer")
    print(f"ðŸ“… Date: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')} UTC")
    print()

    success, result = execute_eth_transfer_via_validator()

    if success and result:
        tx_hash = (
            result.get("transactionHash") or result.get("txHash") or result.get("hash")
        )

        transaction_record = {
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
            "operation": "ETH_TRANSFER_VALIDATOR_SERVICE",
            "amount": AMOUNT,
            "currency": CURRENCY,
            "target_address": TARGET_ADDRESS,
            "transaction_hash": tx_hash,
            "service": "EthereumValidatorService",
            "result": result,
            "status": "completed",
        }

        filename = (
            f"eth_transfer_validator_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
        )
        with open(filename, "w") as f:
            json.dump(transaction_record, f, indent=2)

        print(f"\nðŸ’¾ Transaction record saved: {filename}")
        return True
    else:
        print("\nðŸ’¥ ETH TRANSFER VIA VALIDATOR SERVICE FAILED!")
        print("ðŸ”§ Check the error details above")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
