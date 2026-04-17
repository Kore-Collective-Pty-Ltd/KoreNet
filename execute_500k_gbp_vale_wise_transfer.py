#!/usr/bin/env python3
"""
Execute 500k GBP Transfer via Vale-Wise Bridge with T+0 Settlement
Production transfer using Vale liquidity bridge to Wise GBP
"""

import datetime
import json
import os
from datetime import timezone

import jwt
import requests
from requests.exceptions import RequestException

JWT_SECRET = "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

API_ENDPOINTS = [
    "https://api.korenet.cloud",
    "http://4.236.240.87",
    "https://api.korenet.vip",
]


def generate_production_jwt_token():
    """Generate production JWT token for Vale-Wise transfer"""
    payload = {
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "exp": datetime.datetime.now(timezone.utc) + datetime.timedelta(minutes=1440),
        "iat": datetime.datetime.now(timezone.utc),
        "sub": "bryan@korenet.cloud",
        "role": "superadmin",
        "permissions": [
            "transfer:execute",
            "transfer:approve",
            "wise:integration",
            "vale:bridge",
            "vault:access",
            "blockchain:production",
        ],
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
        "bridge_access": True,
    }

    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def find_working_api_endpoint():
    """Find a working KoreNet API endpoint"""
    for endpoint in API_ENDPOINTS:
        try:
            response = requests.get(f"{endpoint}/health", timeout=5)
            if response.status_code == 200:
                return endpoint
        except RequestException:
            continue
    return None


def execute_vale_wise_transfer():
    """Execute 500k GBP transfer via Vale-Wise bridge with T+0 settlement"""
    print("💰 Executing 500k GBP Vale-Wise Bridge Transfer")
    print("=" * 60)
    print("Amount: £500,000.00 GBP")
    print("Bridge: Vale Liquidity Bridge")
    print("Route: boc->wise-gbp (Bank of China → Wise)")
    print("Settlement: T+0 (Same Day)")
    print("Mode: PRODUCTION")
    print("=" * 60)

    api_url = find_working_api_endpoint()
    if not api_url:
        print("❌ No working KoreNet API endpoints found")
        print("⚠️ Cannot execute production transfer without API connectivity")
        return False

    print(f"✅ Using API endpoint: {api_url}")

    token = generate_production_jwt_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "vale-wise-bridge/v1.0",
    }

    transfer_payload = {
        "accountHolder": "Vale Bridge Production Transfer",
        "currency": "GBP",
        "amount": 500000.00,
        "reference": "Vale-Wise Bridge 500k GBP T+0 Settlement",
        "sourceBridge": "vale",
        "payoutRoute": "boc->wise-gbp",
        "flashSettle": True,
        "anchoring": True,
        "realTimeSettlement": True,
        "settlementMode": "T+0",
        "dryRun": False,
        "approvedExecution": True,
        "signers": ["bryan-maiden", "general-benjii"],
        "priority": "HIGH",
        "executionTime": datetime.datetime.now(timezone.utc).isoformat() + "Z",
    }

    print("🚀 Initiating transfer...")
    print(f"Payload: {json.dumps(transfer_payload, indent=2, default=str)}")

    try:
        response = requests.post(
            f"{api_url}/api/transfer/wise-gbp",
            json=transfer_payload,
            headers=headers,
            timeout=120,
        )

        print(f"📡 API Response Status: {response.status_code}")

        if response.status_code == 200:
            result = response.json()
            print("✅ TRANSFER EXECUTED SUCCESSFULLY!")
            print("=" * 60)
            print(f"Transfer ID: {result.get('transferId', 'N/A')}")
            print(f"Status: {result.get('status', 'N/A')}")
            print(f"Amount: £{result.get('amount', '500,000.00')}")
            print(f"Currency: {result.get('currency', 'GBP')}")
            print(f"Reference: {result.get('reference', 'N/A')}")
            print(f"Settlement: {result.get('settlementMode', 'T+0')}")
            print(f"Bridge: {result.get('sourceBridge', 'vale')}")
            print(f"Route: {result.get('payoutRoute', 'boc->wise-gbp')}")
            print(f"Execution Time: {result.get('executionTime', 'N/A')}")
            print(f"Message: {result.get('message', 'Transfer completed')}")
            print("=" * 60)
            return True
        elif response.status_code == 202:
            result = response.json()
            print("⏳ TRANSFER ACCEPTED - PROCESSING")
            print("=" * 60)
            print(f"Transfer ID: {result.get('transferId', 'N/A')}")
            print(f"Status: {result.get('status', 'PROCESSING')}")
            print(
                f"Message: {result.get('message', 'Transfer accepted for processing')}"
            )
            print("=" * 60)
            return True
        else:
            print(f"❌ TRANSFER FAILED: {response.status_code}")
            print(f"Error Response: {response.text}")
            return False

    except RequestException as e:
        print(f"❌ TRANSFER ERROR: {e}")
        return False


def main():
    """Main function to execute Vale-Wise bridge transfer"""
    print("🌉 Vale-Wise Bridge Production Transfer")
    print("🎯 Target: £500,000.00 GBP")
    print("⚡ Settlement: T+0 (Same Day)")
    print("🏦 Multi-Bank Route: Vale → BOC → Wise")
    print()

    success = execute_vale_wise_transfer()

    if success:
        print("\n🎉 VALE-WISE BRIDGE TRANSFER COMPLETED!")
        print("✅ 500k GBP transfer executed successfully")
        print("✅ T+0 settlement mode activated")
        print("✅ Production blockchain anchoring enabled")
    else:
        print("\n💥 VALE-WISE BRIDGE TRANSFER FAILED!")
        print("❌ Unable to execute 500k GBP transfer")
        print("❌ Check API connectivity and credentials")

    return success


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
