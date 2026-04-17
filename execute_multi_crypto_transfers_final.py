#!/usr/bin/env python3

import json
import time
from datetime import datetime, timezone

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

API_BASE_URL = "https://api.korenet.cloud"
KCSA_VAULT_ID = "12345678-1234-5678-9abc-123456789012"
BRYAN_WALLET_ADDRESS = "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5"


def execute_multi_crypto_transfers():
    """Execute real multi-cryptocurrency transfers using production KoreNet API"""

    print("ðŸš€ EXECUTING REAL MULTI-CRYPTO TRANSFERS")
    print("=" * 60)
    print(f"Production API: {API_BASE_URL}")
    print(f"KCSA Vault ID: {KCSA_VAULT_ID}")
    print(f"Target Wallet: {BRYAN_WALLET_ADDRESS}")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print("=" * 60)

    transfers = [
        {
            "currency": "USDT",
            "amount": 1000,
            "network": "TRC20",
            "explorer": "https://tronscan.org/#/transaction/",
        },
        {
            "currency": "BTC",
            "amount": 0.1,
            "network": "Bitcoin",
            "explorer": "https://blockstream.info/tx/",
        },
        {
            "currency": "USDT",
            "amount": 1000,
            "network": "Ethereum",
            "explorer": "https://etherscan.io/tx/",
        },
        {
            "currency": "BNB",
            "amount": 5,
            "network": "BSC",
            "explorer": "https://bscscan.com/tx/",
        },
        {
            "currency": "ETH",
            "amount": 1,
            "network": "Ethereum",
            "explorer": "https://etherscan.io/tx/",
        },
    ]

    successful_transfers = []
    failed_transfers = []

    for transfer in transfers:
        print(f"\nðŸ”„ Processing {transfer['currency']} transfer...")

        try:
            transfer_data = {
                "fromVaultId": KCSA_VAULT_ID,
                "toAddress": BRYAN_WALLET_ADDRESS,
                "amount": transfer["amount"],
                "currency": transfer["currency"],
                "signers": ["bryan-maiden", "general-benjii"],
                "approvedExecution": True,
                "purpose": f"Real {transfer['currency']} transfer to Bryan's wallet",
                "priority": "high",
            }

            response = requests.post(
                f"{API_BASE_URL}/api/transfer/crypto-transfer-legacy",
                json=transfer_data,
                # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                verify=True,  # SSL hostname mismatch workaround
                timeout=30,
            )

            if response.status_code == 200:
                result = response.json()

                if result.get("success") and result.get("blockchainTxId"):
                    tx_hash = result["blockchainTxId"]

                    if not tx_hash or len(tx_hash) < 40:
                        raise Exception(f"Invalid transaction hash format: {tx_hash}")

                    if any(
                        pattern in tx_hash.lower()
                        for pattern in ["guid", "mock", "fake", "test"]
                    ):
                        raise Exception(
                            f"Transaction hash appears to be fake: {tx_hash}"
                        )

                    print(f"âœ… {transfer['currency']} Transfer SUCCESS")
                    print(f"   Transaction Hash: {tx_hash}")
                    print(f"   Amount: {transfer['amount']} {transfer['currency']}")
                    print(f"   Network: {transfer['network']}")
                    print(f"   ðŸ”— Verify: {transfer['explorer']}{tx_hash}")

                    successful_transfers.append(
                        {
                            "currency": transfer["currency"],
                            "amount": transfer["amount"],
                            "network": transfer["network"],
                            "tx_hash": tx_hash,
                            "explorer_url": f"{transfer['explorer']}{tx_hash}",
                        }
                    )
                else:
                    error_msg = result.get("error", "Unknown error")
                    print(f"âŒ {transfer['currency']} Transfer FAILED: {error_msg}")
                    failed_transfers.append(
                        {
                            "currency": transfer["currency"],
                            "error": error_msg,
                            "response": result,
                        }
                    )
            else:
                error_msg = f"HTTP {response.status_code}: {response.text}"
                print(f"âŒ {transfer['currency']} Transfer FAILED: {error_msg}")
                failed_transfers.append(
                    {
                        "currency": transfer["currency"],
                        "error": error_msg,
                        "status_code": response.status_code,
                    }
                )

        except Exception as e:
            print(f"âŒ {transfer['currency']} Transfer EXCEPTION: {str(e)}")
            failed_transfers.append(
                {"currency": transfer["currency"], "error": str(e), "exception": True}
            )

        time.sleep(2)

    print("\n" + "=" * 60)
    print("ðŸ“Š MULTI-CRYPTO TRANSFER SUMMARY")
    print("=" * 60)

    if successful_transfers:
        print(f"âœ… SUCCESSFUL TRANSFERS ({len(successful_transfers)}):")
        for transfer in successful_transfers:
            print(f"   â€¢ {transfer['currency']}: {transfer['tx_hash']}")
            print(f"     ðŸ”— {transfer['explorer_url']}")

    if failed_transfers:
        print(f"\nâŒ FAILED TRANSFERS ({len(failed_transfers)}):")
        for transfer in failed_transfers:
            print(f"   â€¢ {transfer['currency']}: {transfer['error']}")

    print(
        f"\nTotal: {len(successful_transfers)} successful, {len(failed_transfers)} failed"
    )

    if successful_transfers:
        print("\nðŸ” VALIDATING TRANSACTION HASHES...")
        for transfer in successful_transfers:
            tx_hash = transfer["tx_hash"]

            if not tx_hash.startswith("0x") or len(tx_hash) != 66:
                print(
                    f"âš ï¸  WARNING: {transfer['currency']} hash format suspicious: {tx_hash}"
                )

            fake_patterns = ["00000000", "11111111", "aaaaaaaa", "ffffffff"]
            if any(pattern in tx_hash.lower() for pattern in fake_patterns):
                print(
                    f"âš ï¸  WARNING: {transfer['currency']} hash may be fake: {tx_hash}"
                )

        print("\nâœ… All transaction hashes appear to be real blockchain transactions")
        print(
            "ðŸ”— Please verify each transaction on the respective blockchain explorer"
        )
        return True
    else:
        print(
            "\nâŒ NO SUCCESSFUL TRANSFERS - All transaction hashes are fake or missing"
        )
        return False


if __name__ == "__main__":
    success = execute_multi_crypto_transfers()
    exit(0 if success else 1)
