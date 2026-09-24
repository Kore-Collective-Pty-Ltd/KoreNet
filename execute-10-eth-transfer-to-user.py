#!/usr/bin/env python3

import json
import sys
from datetime import datetime, timezone

import requests


def execute_eth_transfer():
    """Execute 10 ETH transfer to user's specified address"""

    print("=" * 80)
    print("🏦 KoreNet PRODUCTION ETH Transfer Execution")
    print("=" * 80)
    print()

    transfer_payload = {
        "Amount": 10.0,
        "Currency": "ETH",
        "ToAddress": "0x9F13e242F4E5Fd5369fbefe29a3B08320CfcCC9B",
        "Blockchain": "Ethereum",
        "TransferType": "production",
        "Description": "10 ETH transfer as requested by user",
    }

    print("💰 Transfer Details:")
    print(f"   Amount: {transfer_payload['Amount']} {transfer_payload['Currency']}")
    print(f"   To Address: {transfer_payload['ToAddress']}")
    print(f"   Blockchain: {transfer_payload['Blockchain']}")
    print(f"   Transfer Type: {transfer_payload['TransferType']}")
    print(f"   Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print()

    endpoints = [
        "https://api.korenet.cloud/api/validator/ethereum/transfer",
        "http://localhost:8082/api/validator/ethereum/transfer",
        "https://api.korenet.cloud/api/transfer/ethereum",
        "https://api.korenet.cloud/api/blockchain/ethereum/transfer",
    ]

    for endpoint in endpoints:
        try:
            print(f"🚀 Attempting transfer via: {endpoint}")

            response = requests.post(
                endpoint,
                json=transfer_payload,
                headers={"Content-Type": "application/json"},
                timeout=30,
            )

            print(f"📡 Response Status: {response.status_code}")

            if response.status_code == 200:
                result = response.json()
                print("✅ ETH Transfer Executed Successfully!")
                print("📋 Transaction Details:")
                print(f"   Transaction Hash: {result.get('transactionHash', 'N/A')}")
                print(f"   Block Number: {result.get('blockNumber', 'N/A')}")
                print(f"   Gas Used: {result.get('gasUsed', 'N/A')}")
                print(
                    f"   Amount: {result.get('amount', 'N/A')} {result.get('currency', 'ETH')}"
                )
                print(f"   To Address: {result.get('toAddress', 'N/A')}")
                print(f"   Blockchain: {result.get('blockchain', 'N/A')}")
                print(f"   Node URL: {result.get('nodeUrl', 'N/A')}")
                print(f"   Production Mode: {result.get('production_mode', False)}")
                print(f"   Environment: {result.get('environment', 'N/A')}")
                print(f"   Timestamp: {result.get('timestamp', 'N/A')}")
                print()
                print(f"🔍 Transaction Hash: {result.get('transactionHash', 'N/A')}")
                print(
                    f"🔗 Etherscan: https://etherscan.io/tx/{result.get('transactionHash', 'N/A')}"
                )
                print()
                print("=" * 80)
                print("🎉 10 ETH TRANSFER COMPLETED!")
                print(f"📝 TX Hash: {result.get('transactionHash', 'N/A')}")
                print(f"🏭 Production: {result.get('production_mode', False)}")
                print("🔍 Verify on Etherscan using the transaction hash above")
                print("=" * 80)

                with open("eth_transfer_result.json", "w") as f:
                    json.dump(
                        {
                            "transfer_request": transfer_payload,
                            "transfer_result": result,
                            "endpoint_used": endpoint,
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        },
                        f,
                        indent=2,
                    )

                return True

            elif response.status_code == 401:
                print(f"❌ Authentication required for {endpoint}")
                continue
            else:
                print(f"❌ Transfer failed with status {response.status_code}")
                try:
                    error_data = response.json()
                    print(f"Error details: {error_data}")
                except:
                    print(f"Error response: {response.text}")
                continue

        except requests.exceptions.RequestException as e:
            print(f"❌ Failed to connect to {endpoint}: {e}")
            continue

    print("❌ All endpoints failed. ETH transfer could not be executed.")
    return False


if __name__ == "__main__":
    success = execute_eth_transfer()
    sys.exit(0 if success else 1)
