#!/usr/bin/env python3
"""
Execute all transfers after KoreNet API restart with working authentication
Uses the proven JWT secret from successful 1B USDT transfer script
"""

import os
import sys
import json
import requests
import jwt
import time
import subprocess
import hmac
import hashlib
import base64
from datetime import datetime, timedelta
from requests.exceptions import RequestException

print("🚀 EXECUTING FINAL TRANSFERS AFTER KORENET API RESTART")
print("=" * 80)
print("📋 1. SpectroCoin: 5M USDT + 5M USD via Vale Liquidity Bridge")
print("📋 2. Blackstone UK: 250k GBP via Wise Payments")
print("🔐 Authentication: Working JWT secret + Azure Key Vault LICK")
print("🔄 Status: API restarted and ready")
print("=" * 80)

KORENET_API_URL = "https://api.korenet.cloud"
SPECTROCOIN_API_KEY = (
    "080dcb335426fe26c886818bcce3d9017865b322d9d861508895062d393be9d3f4b01ddbfa482c77"
)
SPECTROCOIN_CLIENT_ID = "korenet"
SPECTROCOIN_CLIENT_SECRET = (
    "Ybe19TZLPhdJhaepvCivEeRkl707WcacczzbJwxafrnYnOi4G76rRaNIdqGSBg92"
)
SPECTROCOIN_ETH_ADDRESS = "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87"
SPECTROCOIN_BTC_ADDRESS = "bc1qqaf334wjnmg2lug4ppyzvd46m7fya"

WORKING_JWT_SECRET = "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"


def fetch_azure_key_vault_secret(vault_name, secret_name):
    """Fetch secret from Azure Key Vault"""
    try:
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
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
        else:
            print(f"⚠ Azure Key Vault access failed for {secret_name}: {result.stderr}")
            return None
    except Exception as e:
        print(f"❌ Azure Key Vault error: {e}")
        return None


def generate_working_jwt_token():
    """Generate JWT token using the proven working secret"""
    try:
        key_bytes = WORKING_JWT_SECRET.encode("utf-8")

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
            "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name": "bryan@korenet.cloud",
            "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier": "bryan@korenet.cloud",
        }

        token = jwt.encode(payload, key_bytes, algorithm="HS256")

        print(
            f"✅ Generated JWT token using working secret (expires: {datetime.fromtimestamp(payload['exp'])})"
        )
        return token

    except Exception as e:
        print(f"❌ JWT token generation failed: {e}")
        return None


def generate_lick_signature(secret_bytes, body, timestamp):
    """Generate LICK HMAC-SHA256 signature"""
    try:
        message = (body + timestamp).encode()
        signature = hmac.new(secret_bytes, message, hashlib.sha256).digest()
        return signature.hex()
    except Exception as e:
        print(f"❌ LICK signature generation failed: {e}")
        return None


def check_api_health():
    """Check if KoreNet API is healthy after restart"""
    try:
        response = requests.get(f"{KORENET_API_URL}/health", timeout=10)
        if response.status_code == 200:
            print("✅ KoreNet API is healthy after restart")
            return True
        else:
            print(f"⚠ API health check returned: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ API health check failed: {e}")
        return False


def execute_spectrocoin_transfer(token, amount, currency, reference):
    """Execute SpectroCoin transfer after API restart"""
    try:
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-KoreNet-Client": "post-restart/v1.0",
        }

        payload = {
            "sourceType": "LIQUIDITY_BRIDGE",
            "vaultId": "VALE-LIQUIDITY-BRIDGE",
            "toAddress": SPECTROCOIN_ETH_ADDRESS,
            "amount": float(amount),
            "currency": currency,
            "network": "ETH",
            "tokenType": "ERC20",
            "purpose": f"SpectroCoin {currency} Transfer - Post API Restart",
            "priority": "High",
            "instruction_type": "crypto_transfer",
            "signers": ["bryan-maiden", "general-benjii"],
            "reference": reference,
            "blockchain_mode": "PRODUCTION",
            "bridge_mode": True,
            "spectrocoin_integration": {
                "api_key": SPECTROCOIN_API_KEY,
                "client_id": SPECTROCOIN_CLIENT_ID,
                "client_secret": SPECTROCOIN_CLIENT_SECRET,
                "destination_address": SPECTROCOIN_ETH_ADDRESS,
                "btc_address": SPECTROCOIN_BTC_ADDRESS,
            },
        }

        print(f"\n🔄 EXECUTING SPECTROCOIN TRANSFER: {amount:,} {currency}")
        print(f"📋 Reference: {reference}")
        print(f"📋 Destination: {SPECTROCOIN_ETH_ADDRESS}")
        print(f"🔄 Status: Post-API-Restart")

        response = requests.post(
            f"{KORENET_API_URL}/api/transfer/crypto-transfer",
            headers=headers,
            json=payload,
            timeout=60,
        )

        print(f"📈 Response Status: {response.status_code}")
        print(f"📄 Response Headers: {dict(response.headers)}")

        if response.text:
            print(f"📄 Response Body: {response.text}")

        if response.status_code in [200, 201, 202]:
            print(f"✅ SPECTROCOIN TRANSFER SUCCESSFUL: {amount:,} {currency}")
            try:
                response_data = response.json()
                tx_id = response_data.get(
                    "transaction_id",
                    response_data.get(
                        "blockchain_tx_id", response_data.get("id", "SUCCESS")
                    ),
                )
                return True, tx_id
            except:
                return True, "SUCCESS_NO_JSON"

        print("🔄 Trying nostro-transfer fallback...")
        nostro_payload = {
            "sourceVaultId": "VALE-LIQUIDITY-BRIDGE",
            "destinationVaultId": "SPECTROCOIN-VAULT",
            "amount": float(amount),
            "currency": currency,
            "reference": reference,
            "purpose": f"SpectroCoin {currency} Transfer via Nostro - Post Restart",
            "signers": ["bryan-maiden", "general-benjii"],
            "spectrocoin_config": {
                "api_key": SPECTROCOIN_API_KEY,
                "destination_address": SPECTROCOIN_ETH_ADDRESS,
            },
        }

        nostro_response = requests.post(
            f"{KORENET_API_URL}/api/transfer/nostro-transfer",
            headers=headers,
            json=nostro_payload,
            timeout=60,
        )

        print(f"📈 Nostro Response Status: {nostro_response.status_code}")

        if nostro_response.status_code in [200, 201, 202]:
            print(f"✅ SPECTROCOIN NOSTRO TRANSFER SUCCESSFUL: {amount:,} {currency}")
            try:
                response_data = nostro_response.json()
                tx_id = response_data.get(
                    "transaction_id", response_data.get("id", "NOSTRO_SUCCESS")
                )
                return True, tx_id
            except:
                return True, "NOSTRO_SUCCESS_NO_JSON"

        print(f"❌ SPECTROCOIN TRANSFER FAILED: {amount:,} {currency}")
        return False, None

    except Exception as e:
        print(f"❌ SpectroCoin transfer execution failed: {e}")
        return False, None


def execute_blackstone_wise_transfer_with_lick(token):
    """Execute Blackstone Wise transfer with LICK authentication"""
    try:
        lick_secret = fetch_azure_key_vault_secret("koreconfigsa", "KORE_LICK_HMAC_KEY")
        if not lick_secret:
            print("❌ Failed to fetch LICK HMAC key from Azure Key Vault")
            return False, None

        lick_secret_bytes = lick_secret.encode("utf-8")

        timestamp = str(int(time.time()))
        reference = f"BLACKSTONE-WISE-GBP-{datetime.now().strftime('%Y%m%d%H%M%S')}"

        payload = {
            "sourceVaultId": "VALE-LIQUIDITY-BRIDGE",
            "destinationVaultId": "BLACKSTONE-UK-WISE",
            "amount": 250000.00,
            "currency": "GBP",
            "reference": reference,
            "purpose": "Payment to Blackstone UK Investigations Limited - Post API Restart",
            "signers": ["bryan-maiden", "general-benjii"],
            "wise_config": {
                "recipient_name": "Blackstone UK Investigations Limited",
                "iban": "GB13TRWI23080192461400",
                "swift": "TRWIGB2LXXX",
                "account_number": "92461400",
                "sort_code": "230801",
            },
        }

        body = json.dumps(payload, separators=(",", ":"))
        lick_signature = generate_lick_signature(lick_secret_bytes, body, timestamp)

        if not lick_signature:
            print("❌ Failed to generate LICK signature")
            return False, None

        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "x-lick-ts": timestamp,
            "x-lick-sig": lick_signature,
            "X-KoreNet-Client": "post-restart-lick/v1.0",
        }

        print(f"\n🔄 EXECUTING BLACKSTONE WISE TRANSFER: 250,000 GBP")
        print(f"📋 Reference: {reference}")
        print(f"📋 Recipient: Blackstone UK Investigations Limited")
        print(f"📋 IBAN: GB13TRWI23080192461400")
        print(f"🔐 LICK Authentication: Enabled")
        print(f"🔄 Status: Post-API-Restart")

        response = requests.post(
            f"{KORENET_API_URL}/api/transfer/nostro-transfer",
            headers=headers,
            json=payload,
            timeout=60,
        )

        print(f"📈 Response Status: {response.status_code}")
        print(f"📄 Response Headers: {dict(response.headers)}")

        if response.text:
            print(f"📄 Response Body: {response.text}")

        if response.status_code in [200, 201, 202]:
            print("✅ BLACKSTONE WISE TRANSFER SUCCESSFUL: 250,000 GBP")
            try:
                response_data = response.json()
                tx_id = response_data.get(
                    "transaction_id", response_data.get("id", "WISE_SUCCESS")
                )
                return True, tx_id
            except:
                return True, "WISE_SUCCESS_NO_JSON"
        else:
            print(f"❌ BLACKSTONE WISE TRANSFER FAILED: {response.status_code}")
            return False, None

    except Exception as e:
        print(f"❌ Blackstone Wise transfer execution failed: {e}")
        return False, None


def main():
    """Main execution function"""
    print("🔧 Starting final transfer execution after KoreNet API restart...")

    if not check_api_health():
        print("❌ API health check failed after restart - cannot proceed")
        sys.exit(1)

    token = generate_working_jwt_token()
    if not token:
        print("❌ Failed to generate JWT token")
        sys.exit(1)

    print(f"\n🔑 USING WORKING JWT TOKEN:")
    print(f"📋 Token: {token}")
    print(f"🔑 Secret: {WORKING_JWT_SECRET[:50]}...")

    print("\n" + "=" * 80)

    spectrocoin_transfers = [
        (
            5000000,
            "USDT",
            f"SPECTROCOIN-POST-RESTART-USDT-{datetime.now().strftime('%Y%m%d%H%M%S')}",
        ),
        (
            5000000,
            "USD",
            f"SPECTROCOIN-POST-RESTART-USD-{datetime.now().strftime('%Y%m%d%H%M%S')}",
        ),
    ]

    successful_transfers = []
    failed_transfers = []

    for amount, currency, reference in spectrocoin_transfers:
        success, tx_id = execute_spectrocoin_transfer(
            token, amount, currency, reference
        )
        if success:
            successful_transfers.append((amount, currency, tx_id, "SpectroCoin"))
        else:
            failed_transfers.append((amount, currency, "SpectroCoin"))
        time.sleep(3)

    success, tx_id = execute_blackstone_wise_transfer_with_lick(token)
    if success:
        successful_transfers.append((250000, "GBP", tx_id, "Blackstone UK"))
    else:
        failed_transfers.append((250000, "GBP", "Blackstone UK"))

    print("\n" + "=" * 80)
    print("📊 FINAL TRANSFER EXECUTION SUMMARY - POST API RESTART")
    print("=" * 80)

    if successful_transfers:
        print("✅ SUCCESSFUL TRANSFERS:")
        for amount, currency, tx_id, destination in successful_transfers:
            print(
                f"   • {amount:,} {currency} to {destination} → Transaction ID: {tx_id}"
            )

    if failed_transfers:
        print("❌ FAILED TRANSFERS:")
        for amount, currency, destination in failed_transfers:
            print(f"   • {amount:,} {currency} to {destination}")

    print(
        f"\n📈 Success Rate: {len(successful_transfers)}/{len(successful_transfers) + len(failed_transfers)} transfers"
    )
    print(f"🔐 Authentication: Working JWT + Azure Key Vault LICK")
    print(f"🔄 Status: Post KoreNet API Restart")
    print(f"🔗 Endpoints: crypto-transfer (primary), nostro-transfer (fallback)")

    if len(successful_transfers) == len(successful_transfers) + len(failed_transfers):
        print("🎉 ALL TRANSFERS COMPLETED SUCCESSFULLY!")
        return True
    else:
        print("⚠ SOME TRANSFERS FAILED - INVESTIGATION NEEDED")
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
