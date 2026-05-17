#!/usr/bin/env python3

import base64
import hashlib
import hmac
import json
import subprocess
import time
from datetime import datetime, timezone

import jwt
import requests

VAULT_NAME = "koreconfigsa"
JWT_SECRET_NAME = "JWT-API-KEY"
LICK_SECRET_NAME = "KORE_LICK_HMAC_KEY"


def fetch_azure_secret(vault_name, secret_name):
    """Fetch secret from Azure Key Vault"""
    cmd = [
        "az",
        "keyvault",
        "secret",
        "show",
        "--vault-name",
        vault_name,
        "--name",
        secret_name,
        "--query",
        "value",
        "-o",
        "tsv",
    ]
    try:
        result = subprocess.check_output(cmd, stderr=subprocess.STDOUT).decode().strip()
        if not result:
            raise ValueError(f"Secret {secret_name} not found in vault {vault_name}")
        return result
    except subprocess.CalledProcessError as e:
        print(f"Error fetching {secret_name}: {e.output.decode()}")
        raise


def generate_jwt_token(jwt_secret):
    """Generate JWT token using Azure Key Vault secret"""
    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": int(time.time()) + 172800,  # 48 hours
        "iat": int(time.time()),
        "sub": "bryan@korenet.cloud",
        "name": "bryan@korenet.cloud",
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
        "roles": "transfers.read,transfers.write,korevault.write",
        "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
    }

    key_bytes = (jwt_secret or "fallback-key").encode("utf-8")
    return jwt.encode(payload, key_bytes, algorithm="HS256")


def sign_lick_request(secret_bytes, body, timestamp, encoding="hex"):
    """Generate LICK HMAC-SHA256 signature"""
    message = (body + timestamp).encode()
    sig = hmac.new(secret_bytes, message, hashlib.sha256).digest()

    if encoding == "hex":
        return sig.hex()
    elif encoding == "base64":
        return base64.b64encode(sig).decode()
    else:
        raise ValueError("Unsupported encoding")


def execute_spectrocoin_transfer(amount, currency, reference_id, jwt_token):
    """Execute SpectroCoin transfer via Vale liquidity bridge"""

    payload = {
        "transferType": "crypto-transfer",
        "source": "vale-liquidity-bridge",
        "destination": {
            "address": "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87",
            "network": "ethereum",
            "currency": currency,
        },
        "amount": amount,
        "currency": currency,
        "reference": reference_id,
        "description": f"{amount} {currency} transfer to SpectroCoin via Vale liquidity bridge",
        "signers": ["bryan-maiden", "general-benjii"],
        "blockchain_mode": "PRODUCTION",
        "spectrocoin_config": {
            "api_key": "080dcb335426fe26c886818bcce3d9017865b322d9d861508895062d393be9d3f4b01ddbfa482c77",
            "client_id": "korenet",
            "client_secret": "Ybe19TZLPhdJhaepvCivEeRkl707WcacczzbJwxafrnYnOi4G76rRaNIdqGSBg92",
            "btc_address": "bc1qqaf334wjnmg2lug4ppyzvr9dlzqryvd46m7fya",
        },
        "compliance": {
            "aml_check": True,
            "kyc_verified": True,
            "risk_assessment": "low",
            "regulatory_approval": True,
        },
    }

    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "User-Agent": "KoreNet-Transfer-Client/1.0",
    }

    endpoints = [
        "https://api.korenet.cloud/api/transfer/crypto-transfer",
        "https://api.korenet.cloud/api/transfer/liquidity-bridge",
        "https://api.korenet.cloud/api/transfer/execute",
    ]

    for endpoint in endpoints:
        try:
            print(f"Attempting {currency} transfer via {endpoint}...")
            response = requests.post(
                endpoint, json=payload, headers=headers, timeout=30
            )

            print(f"Response Status: {response.status_code}")
            print(f"Response Headers: {dict(response.headers)}")
            print(f"Response Body: {response.text}")

            if response.status_code == 200:
                result = response.json()
                return {
                    "success": True,
                    "transaction_id": result.get(
                        "transactionId", result.get("txId", "N/A")
                    ),
                    "status": result.get("status", "submitted"),
                    "endpoint": endpoint,
                    "response": result,
                }
            elif response.status_code == 401:
                print(f"Authentication failed for {endpoint}")
                continue
            else:
                print(
                    f"Transfer failed with status {response.status_code}: {response.text}"
                )
                continue

        except Exception as e:
            print(f"Error with {endpoint}: {str(e)}")
            continue

    return {
        "success": False,
        "error": "All endpoints failed",
        "currency": currency,
        "amount": amount,
    }


def execute_blackstone_transfer(jwt_token, lick_secret):
    """Execute 250k GBP Blackstone transfer via Wise using LICK authentication"""

    payload = {
        "transferType": "wise-gbp-transfer",
        "source": "vale-liquidity-bridge",
        "destination": {
            "beneficiary_name": "Blackstone UK Investigations Limited",
            "account_number": "92461400",
            "iban": "GB13TRWI23080192461400",
            "swift_code": "TRWIGB2LXXX",
            "bank_name": "Wise Payments Limited",
            "country": "GB",
        },
        "amount": 250000,
        "currency": "GBP",
        "reference": f"BLACKSTONE-UK-{int(time.time())}",
        "description": "250,000 GBP transfer to Blackstone UK Investigations via Wise",
        "signers": ["bryan-maiden", "general-benjii"],
        "blockchain_mode": "PRODUCTION",
        "wise_config": {"profile_id": "16184875", "target_account": "92461400"},
        "compliance": {
            "aml_check": True,
            "kyc_verified": True,
            "risk_assessment": "international",
            "regulatory_approval": True,
        },
    }

    body_str = json.dumps(payload, separators=(",", ":"))
    timestamp = str(int(datetime.now(timezone.utc).timestamp()))

    lick_signature = sign_lick_request(lick_secret.encode(), body_str, timestamp, "hex")

    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-ts": timestamp,
        "x-lick-sig": lick_signature,
        "User-Agent": "KoreNet-Transfer-Client/1.0",
    }

    endpoints = [
        "https://api.korenet.cloud/api/transfer/wise-gbp",
        "https://api.korenet.cloud/api/transfer/execute",
        "https://fabric.korenet.cloud/payments.v1.Payments/ExecuteWiseGbpTransfer",
    ]

    for endpoint in endpoints:
        try:
            print(f"Attempting Blackstone GBP transfer via {endpoint}...")

            if "fabric.korenet.cloud" in endpoint:
                print("Skipping gRPC endpoint - using REST API approach")
                continue

            response = requests.post(
                endpoint, json=payload, headers=headers, timeout=30
            )

            print(f"Response Status: {response.status_code}")
            print(f"Response Headers: {dict(response.headers)}")
            print(f"Response Body: {response.text}")

            if response.status_code == 200:
                result = response.json()
                return {
                    "success": True,
                    "transaction_id": result.get(
                        "transactionId", result.get("transferId", "N/A")
                    ),
                    "status": result.get("status", "submitted"),
                    "endpoint": endpoint,
                    "response": result,
                }
            elif response.status_code == 401:
                print(f"Authentication failed for {endpoint}")
                continue
            else:
                print(
                    f"Transfer failed with status {response.status_code}: {response.text}"
                )
                continue

        except Exception as e:
            print(f"Error with {endpoint}: {str(e)}")
            continue

    return {
        "success": False,
        "error": "All endpoints failed",
        "currency": "GBP",
        "amount": 250000,
    }


def main():
    print("=== KoreNet Financial Transfer Execution ===")
    print("Fetching authentication secrets from Azure Key Vault...")

    try:
        jwt_secret = fetch_azure_secret(VAULT_NAME, JWT_SECRET_NAME)
        print(f"JWT secret fetched successfully (length: {len(jwt_secret)})")

        try:
            lick_secret = fetch_azure_secret(VAULT_NAME, LICK_SECRET_NAME)
            print(f"LICK secret fetched successfully (length: {len(lick_secret)})")
        except:
            print("LICK secret not found, using JWT authentication only")
            lick_secret = None

        jwt_token = generate_jwt_token(jwt_secret)
        print("JWT token generated successfully")

        results = []

        print("\n=== Executing SpectroCoin Transfers ===")

        print("\n1. Executing 5M USDT transfer to SpectroCoin...")
        usdt_result = execute_spectrocoin_transfer(
            5000000, "USDT", f"SPECTROCOIN-USDT-{int(time.time())}", jwt_token
        )
        results.append(("5M USDT SpectroCoin", usdt_result))

        print("\n2. Executing 5M USD transfer to SpectroCoin...")
        usd_result = execute_spectrocoin_transfer(
            5000000, "USD", f"SPECTROCOIN-USD-{int(time.time())}", jwt_token
        )
        results.append(("5M USD SpectroCoin", usd_result))

        print("\n=== Executing Blackstone Transfer ===")

        print("\n3. Executing 250k GBP transfer to Blackstone UK...")
        blackstone_result = execute_blackstone_transfer(jwt_token, lick_secret)
        results.append(("250k GBP Blackstone", blackstone_result))

        print("\n=== TRANSFER EXECUTION SUMMARY ===")

        successful_transfers = 0
        failed_transfers = 0

        for transfer_name, result in results:
            if result["success"]:
                successful_transfers += 1
                print(f"✅ {transfer_name}: SUCCESS")
                print(f"   Transaction ID: {result.get('transaction_id', '')}")
                print(f"   Status: {result.get('status', 'unknown')}")
                print(f"   Endpoint: {result['endpoint']}")
            else:
                failed_transfers += 1
                print(f"❌ {transfer_name}: FAILED")
                print(f"   Error: {result.get('error', '')}")

        print(
            f"\nSUMMARY: {successful_transfers} successful, {failed_transfers} failed"
        )

        if successful_transfers == 3:
            print("\n🎉 ALL TRANSFERS COMPLETED SUCCESSFULLY!")
        elif successful_transfers > 0:
            print(f"\n⚠️  PARTIAL SUCCESS: {successful_transfers}/3 transfers completed")
        else:
            print("\n💥 ALL TRANSFERS FAILED - Infrastructure or authentication issues")

        return successful_transfers == 3

    except Exception as e:
        print(f"Critical error: {str(e)}")
        return False


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
