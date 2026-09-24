#!/usr/bin/env python3
"""
Execute 5M USDT and 5M USD transfers to SpectroCoin using PayLockx production key
Direct API approach focusing on completing financial operations
"""

import datetime
import json
import os
from datetime import timezone

import requests


def execute_transfers_with_paylockx():
    """Execute both transfers using PayLockx production key authentication"""

    paylockx_key = "plx_live_sk_abcdef1234567890"

    headers_paylockx = {
        "Authorization": f"Bearer {paylockx_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-PayLockx-Client": "spectrocoin-transfer/v1.0",
        "X-KoreNet-Client": "paylockx-direct/v1.0",
    }

    headers_apikey = {
        "X-API-Key": paylockx_key,
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-PayLockx-Client": "spectrocoin-transfer/v1.0",
    }

    headers_paylockx_auth = {
        "PayLockx-API-Key": paylockx_key,
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-PayLockx-Client": "spectrocoin-transfer/v1.0",
    }

    endpoints = ["https://api.korenet.cloud", "http://4.236.240.87"]

    transfers = [
        {
            "name": "5M USDT Transfer",
            "amount": 5000000.0,
            "currency": "USDT",
            "reference": f"SPECTROCOIN-USDT-{datetime.datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
        },
        {
            "name": "5M USD Transfer",
            "amount": 5000000.0,
            "currency": "USDT",  # USD converted to USDT
            "reference": f"SPECTROCOIN-USD-{datetime.datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
        },
    ]

    successful_transfers = []

    for transfer in transfers:
        print(f"\n{'='*80}")
        print(f"🚀 Executing {transfer['name']} with PayLockx Authentication")
        print(f"{'='*80}")

        payload = {
            "sourceType": "LIQUIDITY_BRIDGE",
            "vaultId": "LIQUIDITY-BRIDGE",
            "toAddress": "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87",
            "amount": transfer["amount"],
            "currency": transfer["currency"],
            "network": "ETH",
            "tokenType": "ERC20",
            "purpose": f"SpectroCoin {transfer['name']} via Vale Liquidity Bridge - PayLockx Auth",
            "priority": "High",
            "instruction_type": "crypto_transfer",
            "signers": ["bryan-maiden", "general-benjii"],
            "reference": transfer.get("reference", None),
            "blockchain_mode": "PRODUCTION",
            "bridge_mode": True,
            "spectrocoin_api_key": "080dcb335426fe26c886818bcce3d9017865b322d9d861508895062d393be9d3f4b01ddbfa482c77",
            "paylockx_key": paylockx_key,
        }

        transfer_success = False

        for endpoint in endpoints:
            print(f"\n🔄 Trying endpoint: {endpoint}")

            header_sets = [
                ("Bearer Token", headers_paylockx),
                ("API Key Header", headers_apikey),
                ("PayLockx Auth Header", headers_paylockx_auth),
            ]

            for auth_name, headers in header_sets:
                print(f"  🔑 Testing {auth_name} authentication...")

                try:
                    response = requests.post(
                        f"{endpoint}/api/transfer/crypto-transfer",
                        json=payload,
                        headers=headers,
                        timeout=30,
                    )

                    print(f"  📈 Response Status: {response.status_code}")

                    if response.status_code == 200:
                        result = response.json()
                        print(f"✅ {transfer['name']} SUCCESSFUL with {auth_name}!")
                        print(
                            f"📋 Transaction ID: {result.get('transaction_id', result.get('transactionId', 'N/A'))}"
                        )
                        print(
                            f"🔗 Blockchain TX ID: {result.get('blockchain_tx_id', result.get('blockchainTransactionId', 'N/A'))}"
                        )

                        audit_entry = {
                            "timestamp": datetime.datetime.now(timezone.utc).isoformat()
                            + "Z",
                            "operation": transfer["name"],
                            "amount": transfer["amount"],
                            "currency": transfer["currency"],
                            "destination": "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87",
                            "transaction_id": result.get(
                                "transaction_id", result.get("transactionId")
                            ),
                            "blockchain_tx_id": result.get(
                                "blockchain_tx_id",
                                result.get("blockchainTransactionId"),
                            ),
                            "endpoint": endpoint,
                            "auth_method": auth_name,
                            "status": "completed",
                        }

                        with open(
                            f"spectrocoin_paylockx_{transfer['currency'].lower()}_audit.json",
                            "a",
                        ) as f:
                            f.write(json.dumps(audit_entry, default=str) + "\n")

                        successful_transfers.append(transfer["name"])
                        transfer_success = True
                        break

                    elif response.status_code == 400:
                        print(f"  ⚠️ Validation error (400): {response.text}")
                        break
                    elif response.status_code == 401:
                        print(f"  ❌ Auth failed (401): {response.text}")
                    else:
                        print(f"  ❌ Failed ({response.status_code}): {response.text}")

                except Exception as e:
                    print(f"  ❌ Error with {auth_name}: {e}")
                    continue

            if transfer_success:
                break

        if not transfer_success:
            print(f"❌ {transfer['name']} failed with all authentication methods")

    return successful_transfers


if __name__ == "__main__":
    print("🏦 KoreNet SpectroCoin Transfer - PayLockx Authentication")
    print("🔑 Using PayLockx production key for direct API authentication")
    print("💰 Executing 5M USDT and 5M USD transfers to SpectroCoin")

    successful = execute_transfers_with_paylockx()

    if successful:
        print(f"\n✅ SUCCESS! Completed transfers: {', '.join(successful)}")
        print("📊 Check audit logs for transaction details")
        print("🔗 Verify transactions on SpectroCoin platform")
    else:
        print("\n❌ All transfer attempts failed with PayLockx authentication")
        print("🔍 May need alternative authentication method or API access")
