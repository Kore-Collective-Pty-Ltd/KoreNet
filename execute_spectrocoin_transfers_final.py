#!/usr/bin/env python3
"""
Final attempt to execute 5M USDT and 5M USD transfers to SpectroCoin
Using the user-provided JWT token with the exact working payload structure from 1B USDT script
"""

import requests
import json
import datetime
import os
import sys


def execute_both_transfers():
    """Execute both 5M USDT and 5M USD transfers using the user token"""

    token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3NTY4MDIzNzEsImlhdCI6MTc1NjcxNTk3MSwic3ViIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsIm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwidXNlcm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwicm9sZSI6InN1cGVyYWRtaW4iLCJwZXJtaXNzaW9ucyI6InZhdWx0OmNyZWF0ZSx2YXVsdDpyZWFkLHZhdWx0OnVwZGF0ZSx2YXVsdDpkZWxldGUsdHJhbnNmZXI6ZXhlY3V0ZSx0cmFuc2ZlcjpyZWFkLHRyYW5zZmVyOmFwcHJvdmUsYmxvY2tjaGFpbjphY2Nlc3MsYmxvY2tjaGFpbjptYWlubmV0LGJsb2NrY2hhaW46cHJvZHVjdGlvbixhZG1pbjphY2Nlc3MsdmF1bHRfYWRtaW46YWNjZXNzIiwidmF1bHRfYWNjZXNzIjpbIioiXSwiYmxvY2tjaGFpbl9tb2RlIjoiUFJPRFVDVElPTiIsImh0dHA6Ly9zY2hlbWFzLnhtbHNvYXAub3JnL3dzLzIwMDUvMDUvaWRlbnRpdHkvY2xhaW1zL25hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiaHR0cDovL3NjaGVtYXMueG1sc29hcC5vcmcvd3MvMjAwNS8wNS9pZGVudGl0eS9jbGFpbXMvbmFtZWlkZW50aWZpZXIiOiJicnlhbkBrb3JlbmV0LmNsb3VkIn0.3dXpZoq4i-9Ytlswu65Gz7l_XamK-_XiU5UGUR8psFw"

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-KoreNet-Client": "spectrocoin-final/v1.0",
    }

    endpoints = [
        "https://api.korenet.cloud",
        "http://4.236.240.87",
        "http://4.156.27.147",
        "https://api.korenet.vip",
    ]

    transfers = [
        {
            "name": "5M USDT Transfer",
            "amount": 5000000.0,
            "currency": "USDT",
            "reference": f"SPECTROCOIN-USDT-{datetime.datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
        },
        {
            "name": "5M USD Transfer",
            "amount": 5000000.0,
            "currency": "USDT",  # USD converted to USDT via bridge
            "reference": f"SPECTROCOIN-USD-{datetime.datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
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
            "purpose": f"SpectroCoin {transfer['name']} via Vale Liquidity Bridge - Production",
            "priority": "High",
            "instruction_type": "crypto_transfer",
            "signers": ["Bryan Wayne Maiden", "General Benjii"],
            "reference": transfer["reference"],
            "blockchain_mode": "PRODUCTION",
            "bridge_mode": True,
            "spectrocoin_api_key": "080dcb335426fe26c886818bcce3d9017865b322d9d861508895062d393be9d3f4b01ddbfa482c77",
        }

        transfer_success = False

        for endpoint in endpoints:
            print(f"\n🔄 Trying endpoint: {endpoint}")

            try:
                response = requests.post(
                    f"{endpoint}/api/transfer/crypto-transfer",
                    json=payload,
                    headers=headers,
                    timeout=60,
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
                        "timestamp": datetime.datetime.utcnow().isoformat() + "Z",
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
                        "endpoint": endpoint,
                        "status": "completed",
                    }

                    with open(
                        f"spectrocoin_{transfer['currency'].lower()}_transfer_audit.json",
                        "a",
                    ) as f:
                        f.write(json.dumps(audit_entry) + "\n")

                    successful_transfers.append(transfer["name"])
                    transfer_success = True
                    break

                elif response.status_code == 400:
                    print(f"⚠️ Validation error (400): {response.text}")
                    break
                else:
                    print(
                        f"❌ Failed with status {response.status_code}: {response.text}"
                    )

            except Exception as e:
                print(f"❌ Error with {endpoint}: {e}")
                continue

        if not transfer_success:
            print(f"❌ {transfer['name']} failed on all endpoints")

    return successful_transfers


if __name__ == "__main__":
    print("🏦 KoreNet SpectroCoin Transfer Execution - Final Attempt")
    print("🔑 Using user-provided JWT token with production authentication")

    successful = execute_both_transfers()

    if successful:
        print(f"\n✅ SUCCESS! Completed transfers: {', '.join(successful)}")
        print("📊 Check audit logs for transaction details")
        print("🔗 Verify transactions on blockchain explorer")
    else:
        print("\n❌ All transfer attempts failed")
        print("🔍 Authentication or endpoint issues persist")
