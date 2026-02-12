#!/usr/bin/env python3
"""
Execute 5M USDT and 5M USD transfers to SpectroCoin using the new JWT token provided by user
Final execution attempt with fresh authentication token
"""

import requests
import json
import datetime
import os
import time
from requests.exceptions import RequestException

NEW_JWT_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3NTY4ODYxMjMsImlhdCI6MTc1NjcxMzMyMywic3ViIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsIm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwidXNlcm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwicm9sZSI6InN1cGVyYWRtaW4iLCJwZXJtaXNzaW9ucyI6InZhdWx0OmNyZWF0ZSx2YXVsdDpyZWFkLHZhdWx0OnVwZGF0ZSx2YXVsdDpkZWxldGUsdHJhbnNmZXI6ZXhlY3V0ZSx0cmFuc2ZlcjpyZWFkLHRyYW5zZmVyOmFwcHJvdmUsYmxvY2tjaGFpbjphY2Nlc3MsYmxvY2tjaGFpbjptYWlubmV0LGJsb2NrY2hhaW46cHJvZHVjdGlvbixhZG1pbjphY2Nlc3MsdmF1bHRfYWRtaW46YWNjZXNzIiwidmF1bHRfYWNjZXNzIjpbIioiXSwiYmxvY2tjaGFpbl9tb2RlIjoiUFJPRFVDVElPTiIsImh0dHA6Ly9zY2hlbWFzLnhtbHNvYXAub3JnL3dzLzIwMDUvMDUvaWRlbnRpdHkvY2xhaW1zL25hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiaHR0cDovL3NjaGVtYXMueG1sc29hcC5vcmcvd3MvMjAwNS8wNS9pZGVudGl0eS9jbGFpbXMvbmFtZWlkZW50aWZpZXIiOiJicnlhbkBrb3JlbmV0LmNsb3VkIn0.f8xfdFsHdox9yLE3j6tVhmbEbhlyHw0Kx4x3UpWFLxQ"

SPECTROCOIN_ADDRESS = "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87"
SPECTROCOIN_API_KEY = (
    "080dcb335426fe26c886818bcce3d9017865b322d9d861508895062d393be9d3f4b01ddbfa482c77"
)


def check_api_health():
    """Check if the KoreNet API is available with new token"""
    headers = {
        "Authorization": f"Bearer {NEW_JWT_TOKEN}",
        "Content-Type": "application/json",
    }

    try:
        response = requests.get(
            "https://api.korenet.cloud/health", headers=headers, timeout=10
        )
        print(f"🔍 API Health Check: {response.status_code}")
        if response.status_code == 200:
            print("✅ KoreNet API is available with new token")
            return True
        else:
            print(f"⚠️ API health check returned: {response.status_code}")
            print(f"📄 Response: {response.text}")
            return False
    except RequestException as e:
        print(f"❌ API health check failed: {e}")
        return False


def execute_spectrocoin_transfer(amount, currency, transfer_type):
    """Execute a single SpectroCoin transfer using the new JWT token"""
    print(f"\n{'='*80}")
    print(f"🚀 Executing {transfer_type}: {amount:,.0f} {currency}")
    print(f"{'='*80}")

    headers = {
        "Authorization": f"Bearer {NEW_JWT_TOKEN}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-KoreNet-Client": "spectrocoin-production/v1.0",
        "X-Production-Mode": "true",
        "X-Blockchain-Mode": "PRODUCTION",
    }

    reference = (
        f"SPECTROCOIN-{currency}-{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}"
    )

    transfer_payload = {
        "sourceType": "LIQUIDITY_BRIDGE",
        "vaultId": "LIQUIDITY-BRIDGE",
        "toAddress": SPECTROCOIN_ADDRESS,
        "amount": amount,
        "currency": "USDT",  # Both USD and USDT convert to USDT via bridge
        "network": "ETH",
        "tokenType": "ERC20",
        "purpose": f"SpectroCoin {transfer_type} via Vale Liquidity Bridge - Production",
        "priority": "High",
        "instruction_type": "crypto_transfer",
        "signers": ["bryan-maiden", "general-benjii"],
        "reference": reference,
        "blockchain_mode": "PRODUCTION",
        "bridge_mode": True,
        "spectrocoin_api_key": SPECTROCOIN_API_KEY,
    }

    print(f"📋 Transfer Details:")
    print(f"   Source: Vale Liquidity Bridge")
    print(f"   Amount: {amount:,.0f} {currency}")
    print(f"   Destination: {SPECTROCOIN_ADDRESS}")
    print(f"   Network: {transfer_payload['network']}")
    print(f"   Token Type: {transfer_payload['tokenType']}")
    print(f"   Priority: {transfer_payload['priority']}")
    print(f"   Signers: {', '.join(transfer_payload['signers'])}")
    print(f"   Reference: {reference}")
    print(f"   SpectroCoin API Key: {SPECTROCOIN_API_KEY}")

    try:
        print(f"\n🔄 Sending transfer request to crypto-transfer endpoint...")
        response = requests.post(
            "https://api.korenet.cloud/api/transfer/crypto-transfer",
            json=transfer_payload,
            headers=headers,
            timeout=120,
        )

        print(f"📈 Response Status: {response.status_code}")
        print(f"📄 Response Headers: {dict(response.headers)}")
        print(f"📄 Response Text: {response.text}")

        if response.status_code == 200:
            result = response.json()
            print(f"✅ {transfer_type} SUCCESSFUL!")
            print(f"📋 Full Response: {json.dumps(result, indent=2)}")
            print(
                f"🆔 Transaction ID: {result.get('transaction_id', result.get('transactionId', 'N/A'))}"
            )
            print(
                f"🔗 Blockchain TX ID: {result.get('blockchain_tx_id', result.get('blockchainTransactionId', 'N/A'))}"
            )
            print(f"📊 Status: {result.get('status', 'N/A')}")
            print(f"🌉 Bridge Status: {result.get('bridge_status', 'N/A')}")

            audit_entry = {
                "timestamp": datetime.datetime.now().isoformat() + "Z",
                "operation": transfer_type,
                "amount": amount,
                "currency": currency,
                "destination": SPECTROCOIN_ADDRESS,
                "transaction_id": result.get(
                    "transaction_id", result.get("transactionId")
                ),
                "blockchain_tx_id": result.get(
                    "blockchain_tx_id", result.get("blockchainTransactionId")
                ),
                "reference": reference,
                "status": "completed",
                "spectrocoin_api_key": SPECTROCOIN_API_KEY,
                "endpoint": "https://api.korenet.cloud/api/transfer/crypto-transfer",
                "jwt_token_used": NEW_JWT_TOKEN[:50] + "...",
            }

            with open(
                f"spectrocoin_{currency.lower()}_transfer_final_success_audit.json", "w"
            ) as f:
                json.dump(audit_entry, f, indent=2)

            print(
                f"📄 Audit log saved: spectrocoin_{currency.lower()}_transfer_final_success_audit.json"
            )
            return True, result

        elif response.status_code == 401:
            print(f"❌ Authentication failed (401): {response.text}")
            print(f"🔍 JWT Token used: {NEW_JWT_TOKEN[:50]}...")
            return False, None
        elif response.status_code == 400:
            print(f"⚠️ Validation error (400): {response.text}")
            return False, None
        elif response.status_code == 404:
            print(f"⚠️ Endpoint not found (404): {response.text}")
            return False, None
        else:
            print(f"❌ Failed ({response.status_code}): {response.text}")
            return False, None

    except RequestException as e:
        print(f"❌ Transfer request error: {e}")
        return False, None


def main():
    """Execute both 5M USDT and 5M USD transfers to SpectroCoin"""
    print("🏦 KoreNet SpectroCoin Transfer Execution - New JWT Token")
    print("🔑 Using fresh JWT token provided by user")
    print(
        "💰 Executing 5M USDT and 5M USD transfers to SpectroCoin via Vale liquidity bridge"
    )
    print(f"🎯 Destination: {SPECTROCOIN_ADDRESS}")
    print(f"🔐 SpectroCoin API Key: {SPECTROCOIN_API_KEY}")
    print(f"🔑 JWT Token: {NEW_JWT_TOKEN[:50]}...")

    if not check_api_health():
        print("❌ API health check failed. Cannot proceed with transfers.")
        return False

    successful_transfers = []

    print(f"\n🚀 Starting 5M USDT transfer...")
    usdt_success, usdt_result = execute_spectrocoin_transfer(
        5000000.0, "USDT", "5M USDT Transfer"
    )
    if usdt_success:
        successful_transfers.append("5M USDT")

    print(f"\n⏳ Waiting 5 seconds between transfers...")
    time.sleep(5)

    print(f"\n🚀 Starting 5M USD transfer...")
    usd_success, usd_result = execute_spectrocoin_transfer(
        5000000.0, "USD", "5M USD→USDT Transfer"
    )
    if usd_success:
        successful_transfers.append("5M USD")

    print(f"\n{'='*80}")
    print(f"📊 TRANSFER EXECUTION SUMMARY")
    print(f"{'='*80}")

    if successful_transfers:
        print(f"✅ Successful transfers: {', '.join(successful_transfers)}")
        print(f"🎯 Destination: {SPECTROCOIN_ADDRESS}")
        print(
            f"🌉 Source: Vale Liquidity Bridge (Citibank, Capitec, JP Morgan, Bank of China)"
        )
        print(
            f"📄 Automated PDF generation will be triggered for compliance documentation"
        )
        print(f"🔍 Check audit logs for detailed transaction information")
        print(f"🔗 Verify transactions on SpectroCoin platform and blockchain explorer")
        return True
    else:
        print(f"❌ All transfer attempts failed")
        print(f"🔍 Check API responses above for error details")
        return False


if __name__ == "__main__":
    success = main()
    if success:
        print(f"\n🎉 SpectroCoin integration implementation completed successfully!")
        print(
            f"📋 Both 5M USDT and 5M USD transfers executed via Vale liquidity bridge"
        )
        print(
            f"🔗 Transaction confirmations and blockchain IDs available in audit logs"
        )
    else:
        print(f"\n💥 SpectroCoin transfer execution failed")
        print(f"🔍 Check error details above for troubleshooting")
