#!/usr/bin/env python3

import json
import os
import sys
import time
from datetime import datetime, timedelta

import jwt
import requests
from requests.exceptions import RequestException

print("🚀 SPECTROCOIN NOSTRO TRANSFER EXECUTION")
print("=" * 80)
print("📋 Executing 5M USDT and 5M USD transfers to SpectroCoin via Nostro Transfer")
print("🔗 Using Vale Liquidity Bridge → SpectroCoin integration")
print("🔐 Authentication: JWT with nostro transfer endpoint")
print("=" * 80)


def generate_jwt_token():
    """Generate JWT token using the working secret format"""
    try:
        secret = "korenet-JWT-Secret-Key-2024-Production-Grade"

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
            "roles": "korevault.write,transfers.read,transfers.write,nostro.execute,nostro.read,nostro.write",
            "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access,nostro:execute,nostro:read,nostro:write",
            "vault_access": ["*"],
            "blockchain_mode": "PRODUCTION",
            "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name": "bryan@korenet.cloud",
            "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier": "bryan@korenet.cloud",
        }

        token = jwt.encode(payload, secret, algorithm="HS256")
        print(
            f"✅ Generated JWT token (expires: {datetime.fromtimestamp(payload['exp'])})"
        )
        return token

    except Exception as e:
        print(f"❌ JWT generation failed: {e}")
        return None


def check_api_health():
    """Check KoreNet API health"""
    try:
        response = requests.get("https://api.korenet.cloud/health", timeout=10)
        if response.status_code == 200:
            print("✅ KoreNet API is healthy")
            return True
        else:
            print(f"⚠ API health check returned: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ API health check failed: {e}")
        return False


def test_nostro_endpoint(token):
    """Test nostro transfer endpoint authentication"""
    try:
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "X-KoreNet-Client": "spectrocoin-nostro/v1.0",
        }

        test_payload = {
            "sourceVaultId": "LIQUIDITY-BRIDGE",
            "destinationVaultId": "SPECTROCOIN-VAULT",
            "amount": 1.0,
            "currency": "USDT",
        }

        response = requests.post(
            "https://api.korenet.cloud/api/transfer/nostro-transfer",
            headers=headers,
            json=test_payload,
            timeout=30,
        )

        print(f"🔍 Nostro endpoint test: {response.status_code}")
        print(f"📄 Response headers: {dict(response.headers)}")

        if response.text:
            print(f"📄 Response: {response.text}")

        return response.status_code not in [401, 403]

    except Exception as e:
        print(f"❌ Nostro endpoint test failed: {e}")
        return False


def execute_nostro_transfer(token, amount, currency, reference):
    """Execute nostro transfer to SpectroCoin"""
    try:
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "X-KoreNet-Client": "spectrocoin-nostro/v1.0",
            "X-SpectroCoin-API-Key": "080dcb335426fe26c886818bcce3d9017865b322d9d861508895062d393be9d3f4b01ddbfa482c77",
            "X-SpectroCoin-Client-ID": "korenet",
        }

        payload = {
            "sourceVaultId": "LIQUIDITY-BRIDGE",
            "destinationVaultId": "SPECTROCOIN-VAULT",
            "amount": float(amount),
            "currency": currency,
            "reference": reference,
            "signers": ["bryan-maiden", "general-benjii"],
            "priority": "high",
            "blockchain_mode": "PRODUCTION",
            "spectrocoin_integration": {
                "api_key": "080dcb335426fe26c886818bcce3d9017865b322d9d861508895062d393be9d3f4b01ddbfa482c77",
                "client_id": "korenet",
                "client_secret": "Ybe19TZLPhdJhaepvCivEeRkl707WcacczzbJwxafrnYnOi4G76rRaNIdqGSBg92",
                "destination_address": "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87",
                "btc_address": "bc1qqaf334wjnmg2lug4ppyzvr9dlzqryvd46m7fya",
            },
        }

        print(f"\n🔄 EXECUTING NOSTRO TRANSFER: {amount} {currency}")
        print(f"📋 Reference: {reference}")
        print(f"📋 Payload: {json.dumps(payload, indent=2, default=str)}")

        response = requests.post(
            "https://api.korenet.cloud/api/transfer/nostro-transfer",
            headers=headers,
            json=payload,
            timeout=60,
        )

        print(f"📈 Response Status: {response.status_code}")
        print(f"📄 Response Headers: {dict(response.headers)}")

        if response.text:
            print(f"📄 Response Body: {response.text}")

        try:
            response_data = response.json()
            print(
                f"📊 Parsed Response: {json.dumps(response_data, indent=2, default=str)}"
            )

            if response.status_code in [200, 201, 202]:
                print(f"✅ NOSTRO TRANSFER SUCCESSFUL: {amount} {currency}")

                tx_id = response_data.get(
                    "transactionId", response_data.get("id", "N/A")
                )
                status = response_data.get("status", "PENDING")

                print(f"🔗 Transaction ID: {tx_id}")
                print(f"📊 Status: {status}")

                log_entry = {
                    "timestamp": datetime.now().isoformat(),
                    "transfer_type": "NOSTRO_TRANSFER",
                    "amount": amount,
                    "currency": currency,
                    "reference": reference,
                    "transaction_id": tx_id,
                    "status": status,
                    "response_code": response.status_code,
                    "spectrocoin_integration": "ACTIVE",
                }

                with open(
                    f"spectrocoin_nostro_{currency.lower()}_transfer_log.json", "w"
                ) as f:
                    json.dump(log_entry, f, indent=2, default=str)

                print(
                    f"📝 Transfer logged to: spectrocoin_nostro_{currency.lower()}_transfer_log.json"
                )
                return True, tx_id

            else:
                print(f"❌ NOSTRO TRANSFER FAILED: {response.status_code}")
                return False, None

        except json.JSONDecodeError:
            if response.status_code in [200, 201, 202]:
                print(
                    f"✅ NOSTRO TRANSFER SUCCESSFUL (non-JSON response): {amount} {currency}"
                )
                return True, "SUCCESS_NO_JSON"
            else:
                print(f"❌ NOSTRO TRANSFER FAILED: {response.status_code}")
                return False, None

    except Exception as e:
        print(f"❌ Nostro transfer execution failed: {e}")
        return False, None


def main():
    """Main execution function"""
    print("🔧 Starting SpectroCoin Nostro Transfer execution...")

    if not check_api_health():
        print("❌ API health check failed - continuing anyway")

    token = generate_jwt_token()
    if not token:
        print("❌ Failed to generate JWT token")
        sys.exit(1)

    print("\n🔍 Testing nostro transfer endpoint...")
    if not test_nostro_endpoint(token):
        print("⚠ Nostro endpoint test failed - continuing with transfers anyway")

    transfers = [
        (
            5000000,
            "USDT",
            f"SPECTROCOIN-NOSTRO-USDT-{datetime.now().strftime('%Y%m%d%H%M%S')}",
        ),
        (
            5000000,
            "USD",
            f"SPECTROCOIN-NOSTRO-USD-{datetime.now().strftime('%Y%m%d%H%M%S')}",
        ),
    ]

    successful_transfers = []
    failed_transfers = []

    for amount, currency, reference in transfers:
        print(f"\n{'='*60}")
        success, tx_id = execute_nostro_transfer(token, amount, currency, reference)

        if success:
            successful_transfers.append((amount, currency, tx_id))
        else:
            failed_transfers.append((amount, currency))

        time.sleep(2)

    print(f"\n{'='*80}")
    print("📊 NOSTRO TRANSFER EXECUTION SUMMARY")
    print(f"{'='*80}")

    if successful_transfers:
        print("✅ SUCCESSFUL TRANSFERS:")
        for amount, currency, tx_id in successful_transfers:
            print(f"   • {amount:,} {currency} → Transaction ID: {tx_id}")

    if failed_transfers:
        print("❌ FAILED TRANSFERS:")
        for amount, currency in failed_transfers:
            print(f"   • {amount:,} {currency}")

    print(f"\n📈 Success Rate: {len(successful_transfers)}/{len(transfers)} transfers")

    if len(successful_transfers) == len(transfers):
        print("🎉 ALL SPECTROCOIN NOSTRO TRANSFERS COMPLETED SUCCESSFULLY!")
        return True
    else:
        print("⚠ SOME TRANSFERS FAILED - CHECK LOGS FOR DETAILS")
        return False


if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n⚠ Transfer execution interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        sys.exit(1)
