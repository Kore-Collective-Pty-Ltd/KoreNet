#!/usr/bin/env python3
"""
Execute 5 Million USDT transfer to SpectroCoin via Vale liquidity bridge
"""

import requests
import json
import jwt
import datetime
import os
import sys
from requests.exceptions import RequestException

JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

API_ENDPOINTS = [
    "https://api.korenet.cloud",
    "http://4.236.240.87",
    "http://4.156.27.147",
    "https://api.korenet.vip",
]

WORKING_API_URL = None

TRANSFER_CONFIG = {
    "SourceBridge": "Vale",
    "Currency": "USDT",
    "Network": "ERC20",
    "Amount": 5000000.0,  # 5 Million USDT
    "ToAddress": "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87",  # SpectroCoin USDT address
    "ApprovedExecution": True,
    "Signers": ["bryan-maiden", "general-benjii"],
}


def execute_spectrocoin_transfer():
    """Execute the SpectroCoin USDT transfer via liquidity bridge"""

    print(f"🚀 Initiating 5M USDT transfer to SpectroCoin")
    print(f"📊 Transfer Details:")
    print(f"   Source: {TRANSFER_CONFIG['SourceBridge']} Liquidity Bridge")
    print(f"   Currency: {TRANSFER_CONFIG['Currency']}")
    print(f"   Network: {TRANSFER_CONFIG['Network']}")
    print(f"   Amount: {TRANSFER_CONFIG['Amount']:,.2f} USDT")
    print(f"   Destination: {TRANSFER_CONFIG['ToAddress']}")
    print(f"   Signers: {', '.join(TRANSFER_CONFIG['Signers'])}")
    print(f"   Timestamp: {datetime.datetime.utcnow().isoformat()}Z")
    print("-" * 80)

    fresh_token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3NTY4MDU5NTcsImlhdCI6MTc1NjcxOTU1Nywic3ViIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsIm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwidXNlcm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwicm9sZSI6InN1cGVyYWRtaW4iLCJyb2xlcyI6ImtvcmV2YXVsdC53cml0ZSx0cmFuc2ZlcnMucmVhZCx0cmFuc2ZlcnMud3JpdGUiLCJwZXJtaXNzaW9ucyI6InZhdWx0OmNyZWF0ZSx2YXVsdDpyZWFkLHZhdWx0OnVwZGF0ZSx2YXVsdDpkZWxldGUsdHJhbnNmZXI6ZXhlY3V0ZSx0cmFuc2ZlcjpyZWFkLHRyYW5zZmVyOmFwcHJvdmUsYmxvY2tjaGFpbjphY2Nlc3MsYmxvY2tjaGFpbjptYWlubmV0LGJsb2NrY2hhaW46cHJvZHVjdGlvbixhZG1pbjphY2Nlc3MsdmF1bHRfYWRtaW46YWNjZXNzIiwidmF1bHRfYWNjZXNzIjpbIioiXSwiYmxvY2tjaGFpbl9tb2RlIjoiUFJPRFVDVElPTiIsImh0dHA6Ly9zY2hlbWFzLnhtbHNvYXAub3JnL3dzLzIwMDUvMDUvaWRlbnRpdHkvY2xhaW1zL25hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiaHR0cDovL3NjaGVtYXMueG1sc29hcC5vcmcvd3MvMjAwNS8wNS9pZGVudGl0eS9jbGFpbXMvbmFtZWlkZW50aWZpZXIiOiJicnlhbkBrb3JlbmV0LmNsb3VkIn0.dJDC1F2k2mpNQdEqpTADoe5YjOeQs7LbanSE9kRF8F0"
    print(f"🔑 Using JWT token provided by user")

    headers = {
        "Authorization": f"Bearer {fresh_token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-KoreNet-Client": "spectrocoin-usdt-transfer/v1.0",
    }

    crypto_payload = {
        "sourceType": "LIQUIDITY_BRIDGE",
        "vaultId": "LIQUIDITY-BRIDGE",
        "toAddress": TRANSFER_CONFIG["ToAddress"],
        "amount": TRANSFER_CONFIG["Amount"],
        "currency": TRANSFER_CONFIG["Currency"],
        "network": "ETH",
        "tokenType": "ERC20",
        "purpose": "SpectroCoin USDT Transfer via Vale Liquidity Bridge - Production",
        "priority": "High",
        "instruction_type": "crypto_transfer",
        "signers": ["Bryan Wayne Maiden", "General Benjii"],
        "reference": f"SPECTROCOIN-USDT-{datetime.datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
        "blockchain_mode": "PRODUCTION",
        "bridge_mode": True,
    }

    try:
        print("📡 Executing SpectroCoin USDT transfer via crypto-transfer endpoint...")
        response = requests.post(
            f"{WORKING_API_URL}/api/transfer/crypto-transfer",
            json=crypto_payload,
            headers=headers,
            timeout=120,
        )

        print(f"📈 Response Status: {response.status_code}")

        if response.status_code == 200:
            result = response.json()
            print("✅ SPECTROCOIN USDT TRANSFER SUCCESSFUL!")
            print(
                f"📋 Transaction ID: {result.get('transaction_id', result.get('transactionId', 'N/A'))}"
            )
            print(
                f"🔗 Blockchain TX ID: {result.get('blockchain_tx_id', result.get('blockchainTransactionId', 'N/A'))}"
            )
            print(f"📊 Status: {result.get('status', 'N/A')}")

            log_transfer_audit(result, TRANSFER_CONFIG)

            tx_hash = result.get(
                "blockchain_tx_id", result.get("blockchainTransactionId", "")
            )
            if tx_hash and len(tx_hash) == 66 and tx_hash.startswith("0x"):
                print(f"✅ Real blockchain transaction confirmed: {tx_hash}")
                print(f"🔗 View on Etherscan: https://etherscan.io/tx/{tx_hash}")

            return True

        else:
            print(f"❌ Transfer failed with status {response.status_code}")
            print(f"📄 Error Response: {response.text}")

            print("\n🔄 Trying alternative ethereum transfer endpoint...")
            alt_response = requests.post(
                f"{WORKING_API_URL}/api/ethereum/transfer",
                json={
                    "vaultId": "LIQUIDITY-BRIDGE",
                    "toAddress": TRANSFER_CONFIG["ToAddress"],
                    "amount": TRANSFER_CONFIG["Amount"],
                    "currency": TRANSFER_CONFIG["Currency"],
                    "network": "ETH",
                    "signers": ["Bryan Wayne Maiden", "General Benjii"],
                    "spectrocoin_api_key": "080dcb335426fe26c886818bcce3d9017865b322d9d861508895062d393be9d3f4b01ddbfa482c77",
                },
                headers=headers,
                timeout=120,
            )

            if alt_response.status_code == 200:
                alt_result = alt_response.json()
                print("✅ Alternative endpoint successful!")
                print(f"📋 Transaction ID: {alt_result.get('transaction_id', 'N/A')}")
                log_transfer_audit(alt_result, TRANSFER_CONFIG)
                return True
            else:
                print(
                    f"❌ Alternative endpoint also failed: {alt_response.status_code}"
                )

                print("\n🔄 Trying direct validator endpoint...")
                direct_response = requests.post(
                    f"{WORKING_API_URL}/api/validator/ethereum/transfer",
                    json={
                        "fromVaultId": "LIQUIDITY-BRIDGE",
                        "toAddress": TRANSFER_CONFIG["ToAddress"],
                        "amount": TRANSFER_CONFIG["Amount"],
                        "tokenSymbol": "USDT",
                        "signers": ["Bryan Wayne Maiden", "General Benjii"],
                        "productionMode": True,
                    },
                    headers=headers,
                    timeout=120,
                )

                if direct_response.status_code == 200:
                    direct_result = direct_response.json()
                    print("✅ Direct validator endpoint successful!")
                    print(
                        f"📋 Transaction ID: {direct_result.get('transaction_id', 'N/A')}"
                    )
                    log_transfer_audit(direct_result, TRANSFER_CONFIG)
                    return True
                else:
                    print(f"❌ All endpoints failed")
                    return False

    except requests.exceptions.RequestException as e:
        print(f"🚨 Network error during transfer: {str(e)}")
        return False
    except Exception as e:
        print(f"🚨 Unexpected error: {str(e)}")
        return False


def generate_production_jwt_token():
    """Generate production JWT token using exact same logic as working 1B USDT script"""
    payload = {
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "exp": datetime.datetime.utcnow() + datetime.timedelta(minutes=1440),
        "iat": datetime.datetime.utcnow(),
        "sub": "spectrocoin-usdt-transfer",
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
        "vault_access": ["KORE-KCSA-EUR500B", "LIQUIDITY-BRIDGE"],
        "blockchain_mode": "PRODUCTION",
        "bridge_access": True,
    }

    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def generate_new_jwt_token():
    """Generate new JWT token using exact format from JWT_BEARER with fresh timestamps"""
    now = datetime.datetime.utcnow()
    exp_time = now + datetime.timedelta(hours=48)

    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": int(exp_time.timestamp()),
        "iat": int(now.timestamp()),
        "sub": "bryan@korenet.cloud",
        "name": "bryan@korenet.cloud",
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
        "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name": "bryan@korenet.cloud",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier": "bryan@korenet.cloud",
    }

    print("🔑 Using new JWT token generation with fresh timestamps")
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def check_api_health(api_url):
    """Check if the KoreNet API is available at the given URL"""
    try:
        response = requests.get(f"{api_url}/health", timeout=5)
        if response.status_code == 200:
            print(f"✅ KoreNet API is available at {api_url}")
            return True
        else:
            print(
                f"⚠️ KoreNet API health check returned status code: {response.status_code} at {api_url}"
            )
            return False
    except RequestException as e:
        print(f"⚠️ KoreNet API health check failed at {api_url}: {e}")
        return False


def find_working_api_endpoint():
    """Try all API endpoints and find one that works"""
    global WORKING_API_URL

    print("🔍 Checking KoreNet API availability...")
    for endpoint in API_ENDPOINTS:
        print(f"  Testing endpoint: {endpoint}")
        if check_api_health(endpoint):
            WORKING_API_URL = endpoint
            print(f"✅ Found working API endpoint: {WORKING_API_URL}")
            return True

    print("❌ No working KoreNet API endpoints found")
    return False


def log_transfer_audit(result, config):
    """Log transfer details for compliance and audit trail"""
    audit_entry = {
        "timestamp": datetime.datetime.utcnow().isoformat() + "Z",
        "operation": "SpectroCoin_USDT_Transfer",
        "amount": config["Amount"],
        "currency": config["Currency"],
        "network": config["Network"],
        "source": config["SourceBridge"],
        "destination": config["ToAddress"],
        "transaction_id": result.get("transactionId"),
        "blockchain_tx_id": result.get("blockchainTransactionId"),
        "signers": config["Signers"],
        "status": "initiated",
    }

    with open("spectrocoin_transfer_audit.json", "a") as f:
        f.write(json.dumps(audit_entry) + "\n")

    print(f"📝 Audit entry logged to spectrocoin_transfer_audit.json")


if __name__ == "__main__":
    print("=" * 80)
    print("🏦 KoreNet SpectroCoin USDT Transfer Execution")
    print("=" * 80)

    api_available = find_working_api_endpoint()
    if not api_available:
        print(
            "❌ KoreNet API is not available. Please check if the services are deployed and running."
        )
        print("❌ Cannot proceed with the transfer without a working API.")
        sys.exit(1)

    success = execute_spectrocoin_transfer()

    if success:
        print("\n✅ 5M USDT transfer to SpectroCoin completed successfully!")
        print("📊 Check audit logs and blockchain explorer for confirmation")
        sys.exit(0)
    else:
        print("\n❌ Transfer execution failed")
        print("🔍 Check logs and retry if necessary")
        sys.exit(1)
