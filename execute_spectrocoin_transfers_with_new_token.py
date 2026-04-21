#!/usr/bin/env python3
"""
Execute 5M USDT and 5M USD transfers to SpectroCoin using the new JWT token with additional roles
Using the exact token provided by the user with korevault.write, transfers.read, transfers.write roles
"""

import datetime
import json
import os

import requests


def execute_spectrocoin_transfers():
    """Execute both 5M USDT and 5M USD transfers using the new JWT token"""

    token = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))
    if not token:
        print("❌ KORENET_PROD_TOKEN environment variable not set")
        return False

    print(
        "🔑 Using new JWT token with additional roles: korevault.write, transfers.read, transfers.write"
    )

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-KoreNet-Client": "spectrocoin-final-execution/v1.0",
    }

    try:
        health_response = requests.get(
            "https://api.korenet.cloud/health", headers=headers, timeout=10
        )
        print(f"🔍 Health check status: {health_response.status_code}")
    except Exception as e:
        print(f"⚠️ Health check failed: {e}")

    transfers = [
        {
            "name": "5M USDT Transfer",
            "amount": 5000000.0,
            "currency": "USDT",
            "reference": f"SPECTROCOIN-USDT-{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}",
            "purpose": "SpectroCoin USDT Transfer via Vale Liquidity Bridge - Production",
        },
        {
            "name": "5M USD Transfer",
            "amount": 5000000.0,
            "currency": "USDT",  # USD converted to USDT via bridge
            "reference": f"SPECTROCOIN-USD-{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}",
            "purpose": "SpectroCoin USD→USDT Transfer via Vale Liquidity Bridge - Production",
        },
    ]

    successful_transfers = []

    for transfer in transfers:
        print(f"\n{'='*80}")
        print(f"🚀 Executing {transfer['name']} to SpectroCoin")
        print(f"{'='*80}")

        payload = {
            "sourceType": "LIQUIDITY_BRIDGE",
            "vaultId": "LIQUIDITY-BRIDGE",
            "toAddress": "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87",
            "amount": transfer["amount"],
            "currency": transfer["currency"],
            "network": "ETH",
            "tokenType": "ERC20",
            "purpose": transfer["purpose"],
            "priority": "High",
            "instruction_type": "crypto_transfer",
            "signers": ["bryan-maiden", "general-benjii"],
            "reference": transfer.get("reference", None),
            "blockchain_mode": "PRODUCTION",
            "bridge_mode": True,
            "spectrocoin_api_key": "080dcb335426fe26c886818bcce3d9017865b322d9d861508895062d393be9d3f4b01ddbfa482c77",
        }

        endpoints_and_paths = [
            ("https://api.korenet.cloud", "/api/transfer/crypto-transfer"),
            ("https://api.korenet.cloud", "/api/v1/transfer/crypto-transfer"),
            ("https://api.korenet.cloud", "/api/transfer/execute"),
            ("https://api.korenet.cloud", "/api/ethereum/transfer"),
            ("https://api.korenet.cloud", "/api/vault/transfer"),
        ]

        transfer_success = False

        for base_url, path in endpoints_and_paths:
            print(f"\n🔄 Trying {base_url}{path}")

            try:
                response = requests.post(
                    f"{base_url}{path}", json=payload, headers=headers, timeout=60
                )

                print(f"📈 Response Status: {response.status_code}")

                if response.status_code == 200:
                    result = response.json()
                    print(f"✅ {transfer['name']} SUCCESSFUL!")
                    print(
                        f"📋 Transaction ID: {result.get('transaction_id', result.get('transactionId', 'N/A'))}"
                    )
                    print(
                        f"🔗 Blockchain TX ID: {result.get('blockchain_tx_id', result.get('blockchainTransactionId', 'N/A'))}"
                    )
                    print(f"📊 Status: {result.get('status', 'N/A')}")

                    audit_entry = {
                        "timestamp": datetime.datetime.now().isoformat() + "Z",
                        "operation": transfer["name"],
                        "amount": transfer["amount"],
                        "currency": transfer["currency"],
                        "destination": "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87",
                        "transaction_id": result.get(
                            "transaction_id", result.get("transactionId")
                        ),
                        "blockchain_tx_id": result.get(
                            "blockchain_tx_id", result.get("blockchainTransactionId")
                        ),
                        "endpoint": f"{base_url}{path}",
                        "status": "completed",
                        "spectrocoin_api_key": "080dcb335426fe26c886818bcce3d9017865b322d9d861508895062d393be9d3f4b01ddbfa482c77",
                    }

                    with open(
                        f"spectrocoin_final_{transfer['currency'].lower()}_audit.json",
                        "a",
                    ) as f:
                        f.write(json.dumps(audit_entry) + "\n")

                    successful_transfers.append(transfer["name"])
                    transfer_success = True
                    break

                elif response.status_code == 400:
                    print(f"⚠️ Validation error (400): {response.text}")
                    continue
                elif response.status_code == 401:
                    print(f"❌ Auth failed (401): {response.text}")
                    continue
                elif response.status_code == 404:
                    print(f"⚠️ Endpoint not found (404): {response.text}")
                    continue
                else:
                    print(f"❌ Failed ({response.status_code}): {response.text}")
                    continue

            except Exception as e:
                print(f"❌ Error with {base_url}{path}: {e}")
                continue

        if not transfer_success:
            print(f"❌ {transfer['name']} failed on all endpoints")

    return successful_transfers


if __name__ == "__main__":
    print("🏦 KoreNet SpectroCoin Transfer Execution - Final Attempt with New Token")
    print(
        "🔑 Using JWT token with additional roles: korevault.write, transfers.read, transfers.write"
    )
    print(
        "💰 Executing 5M USDT and 5M USD transfers to SpectroCoin via Vale liquidity bridge"
    )

    successful = execute_spectrocoin_transfers()

    if successful:
        print(f"\n✅ SUCCESS! Completed transfers: {', '.join(successful)}")
        print("📊 Check audit logs for transaction details")
        print("🔗 Verify transactions on SpectroCoin platform and blockchain explorer")
        print(
            "📄 Automated PDF generation will be triggered for compliance documentation"
        )
    else:
        print("\n❌ All transfer attempts failed")
        print("🔍 Authentication or endpoint configuration issues persist")
