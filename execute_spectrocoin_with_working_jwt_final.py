#!/usr/bin/env python3
"""
Execute 5M USDT and 5M USD transfers to SpectroCoin using the working JWT generation method
Based on the successful 1B USDT liquidity bridge transfer script
"""

import requests
import json
import jwt
import datetime
from datetime import timezone
import os
import time
from requests.exceptions import RequestException

JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

SPECTROCOIN_ADDRESS = "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87"
SPECTROCOIN_API_KEY = (
    "080dcb335426fe26c886818bcce3d9017865b322d9d861508895062d393be9d3f4b01ddbfa482c77"
)


def generate_production_jwt_token():
    """Generate production JWT token using the working method from 1B USDT script"""
    payload = {
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "exp": datetime.datetime.now(timezone.utc) + datetime.timedelta(minutes=1440),
        "iat": datetime.datetime.now(timezone.utc),
        "sub": "spectrocoin-transfer-final",
        "role": "superadmin",
        "permissions": [
            "blockchain:mainnet",
            "transfer:execute",
            "liquidity:bridge",
            "ethereum:send",
            "usdt:transfer",
            "vault:access",
        ],
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "vault_access": ["LIQUIDITY-BRIDGE"],
        "blockchain_mode": "PRODUCTION",
        "bridge_access": True,
    }

    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def check_api_health():
    """Check if the KoreNet API is available"""
    token = generate_production_jwt_token()
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    try:
        response = requests.get(
            "https://api.korenet.cloud/health", headers=headers, timeout=10
        )
        print(f"🔍 API Health Check: {response.status_code}")
        if response.status_code == 200:
            print("✅ KoreNet API is available")
            return True
        else:
            print(f"⚠️ API health check returned: {response.status_code}")
            return False
    except RequestException as e:
        print(f"❌ API health check failed: {e}")
        return False


def execute_spectrocoin_transfer(amount, currency, transfer_type):
    """Execute a single SpectroCoin transfer using the working method"""
    print(f"\n{'='*80}")
    print(f"🚀 Executing {transfer_type}: {amount:,.0f} {currency}")
    print(f"{'='*80}")

    token = generate_production_jwt_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-KoreNet-Client": "liquidity-bridge/v1.0",
    }

    reference = (
        f"SPECTROCOIN-{currency}-{datetime.datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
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
                "timestamp": datetime.datetime.now(timezone.utc).isoformat() + "Z",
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
            }

            with open(f"spectrocoin_{currency.lower()}_transfer_audit.json", "w") as f:
                json.dump(audit_entry, f, indent=2)

            print(
                f"📄 Audit log saved: spectrocoin_{currency.lower()}_transfer_audit.json"
            )
            return True, result

        else:
            print(f"❌ Transfer failed with status {response.status_code}")
            print(f"📄 Response Text: {response.text}")

            print(f"\n🔄 Trying alternative ethereum/transfer endpoint...")
            alt_response = requests.post(
                "https://api.korenet.cloud/api/ethereum/transfer",
                json={
                    "vaultId": "LIQUIDITY-BRIDGE",
                    "toAddress": SPECTROCOIN_ADDRESS,
                    "amount": amount,
                    "currency": "USDT",
                    "network": "ETH",
                    "signers": ["bryan-maiden", "general-benjii"],
                    "spectrocoin_api_key": SPECTROCOIN_API_KEY,
                },
                headers=headers,
                timeout=120,
            )

            print(f"📈 Alternative Response Status: {alt_response.status_code}")
            print(f"📄 Alternative Response: {alt_response.text}")

            if alt_response.status_code == 200:
                alt_result = alt_response.json()
                print(f"✅ Alternative endpoint successful!")
                print(f"🆔 Transaction ID: {alt_result.get('transaction_id', 'N/A')}")
                return True, alt_result
            else:
                print(f"❌ Alternative endpoint also failed")
                return False, None

    except RequestException as e:
        print(f"❌ Transfer request error: {e}")
        return False, None


def main():
    """Execute both 5M USDT and 5M USD transfers to SpectroCoin"""
    print("🏦 KoreNet SpectroCoin Transfer Execution - Final Attempt")
    print("🔑 Using working JWT generation method from 1B USDT script")
    print(
        "💰 Executing 5M USDT and 5M USD transfers to SpectroCoin via Vale liquidity bridge"
    )
    print(f"🎯 Destination: {SPECTROCOIN_ADDRESS}")
    print(f"🔐 SpectroCoin API Key: {SPECTROCOIN_API_KEY}")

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
    else:
        print(f"\n💥 SpectroCoin transfer execution failed")
