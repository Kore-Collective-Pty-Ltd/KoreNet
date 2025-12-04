#!/usr/bin/env python3
"""
Create BSUKI_wise Perpetual Sovereign Vault using gRPC Fabric service
Based on successful insecure gRPC transfer patterns
"""

import os
import sys
import json
import time
import hmac
import hashlib
import base64
import subprocess
import uuid
from datetime import datetime, timezone

DIRECT_IP = "4.236.240.87"
GRPC_PORT_INSECURE = "80"
SERVICE = "fabric.vault.v1.VaultService"


def get_korenet_prod_token():
    """Get KoreNet production token"""
    return os.getenv(
        "KORENET_PROD_TOKEN",
        "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3NTY5NzQwNzQsImlhdCI6MTc1NjgwMTI3NCwic3ViIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsIm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwidXNlcm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwicm9sZSI6InN1cGVyYWRtaW4iLCJyb2xlcyI6InRyYW5zZmVycy5yZWFkLHRyYW5zZmVycy53cml0ZSxrb3JldmF1bHQud3JpdGUiLCJwZXJtaXNzaW9ucyI6InZhdWx0OmNyZWF0ZSx2YXVsdDpyZWFkLHZhdWx0OnVwZGF0ZSx2YXVsdDpkZWxldGUsdHJhbnNmZXI6ZXhlY3V0ZSx0cmFuc2ZlcjpyZWFkLHRyYW5zZmVyOmFwcHJvdmUsYmxvY2tjaGFpbjphY2Nlc3MsYmxvY2tjaGFpbjptYWlubmV0LGJsb2NrY2hhaW46cHJvZHVjdGlvbixhZG1pbjphY2Nlc3MsdmF1bHRfYWRtaW46YWNjZXNzIiwidmF1bHRfYWNjZXNzIjpbIioiXSwiYmxvY2tjaGFpbl9tb2RlIjoiUFJPRFVDVElPTiJ9.M1PS-1Qb4K9GbW4aHwb4XbiklLuDYS3gGajdY8ciLYg",
    )


def generate_lick_signature(body, timestamp, hmac_key):
    """Generate LICK HMAC-SHA256 signature"""
    message = f"{body}{timestamp}"
    signature = hmac.new(
        hmac_key.encode("utf-8"), message.encode("utf-8"), hashlib.sha256
    ).digest()
    return base64.b64encode(signature).decode("utf-8")


def ensure_grpcurl_installed():
    """Ensure grpcurl is installed"""
    grpcurl_check = subprocess.run(["which", "grpcurl"], capture_output=True, text=True)
    if grpcurl_check.returncode != 0:
        print("⚠️  grpcurl not found. Installing grpcurl...")
        install_cmd = [
            "bash",
            "-c",
            "curl -sSL https://github.com/fullstorydev/grpcurl/releases/download/v1.8.9/grpcurl_1.8.9_linux_x86_64.tar.gz | tar -xz -C /tmp && sudo mv /tmp/grpcurl /usr/local/bin/",
        ]
        subprocess.run(install_cmd, check=True)
        print("✅ grpcurl installed successfully")


def execute_grpc_vault_operation(payload, method_name, description):
    """Execute gRPC vault operation with LICK authentication"""

    print(f"\n🚀 EXECUTING {description}")
    print("=" * 80)
    print(f"🎯 Method: {method_name}")
    print(f"📋 Vault: {payload.get('vaultName', 'BSUKI_wise')}")
    print("=" * 80)

    try:
        payload_file = f"/tmp/bsuki_vault_{method_name.lower()}_payload.json"
        with open(payload_file, "w") as f:
            json.dump(payload, f, indent=2)

        print(f"📄 Created payload file: {payload_file}")

        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        body_compact = json.dumps(payload, separators=(",", ":"))

        KORE_LICK_HMAC_KEY = (
            "KORE-LICK-HMAC-KEY-2024-PRODUCTION-GRADE-256-BIT-MINIMUM-LENGTH-REQUIRED"
        )
        signature = generate_lick_signature(body_compact, timestamp, KORE_LICK_HMAC_KEY)

        print(f"🔐 Generated LICK signature for timestamp: {timestamp}")

        jwt_token = get_korenet_prod_token()

        grpc_command = [
            "grpcurl",
            "-vv",
            "-plaintext",
            "-d",
            f"@{payload_file}",
            "-H",
            f"Authorization: Bearer {jwt_token}",
            "-H",
            f"x-lick-ts: {timestamp}",
            "-H",
            f"x-lick-sig: {signature}",
            "-H",
            f"idempotency-key: BSUKI-VAULT-{int(time.time())}",
            "-H",
            "x-sentinel-trace: bsuki:vault,sovereign:creation",
            "-H",
            "x-krpt-route: fabric_vault_v1",
            f"{DIRECT_IP}:{GRPC_PORT_INSECURE}",
            f"{SERVICE}.{method_name}",
        ]

        print("🚀 Executing insecure gRPC vault operation...")
        print(f"📡 Endpoint: {DIRECT_IP}:{GRPC_PORT_INSECURE} (plaintext)")
        print(f"🔧 Service: {SERVICE}.{method_name}")
        print(f"🔐 LICK Authentication: Enabled")

        result = subprocess.run(
            grpc_command, capture_output=True, text=True, timeout=60
        )

        print("\n📤 VAULT OPERATION RESULT")
        print("=" * 60)
        print(f"Return Code: {result.returncode}")

        if result.stdout:
            print("✅ STDOUT:")
            print(result.stdout)

        if result.stderr:
            print("⚠️  STDERR:")
            print(result.stderr)

        success = result.returncode == 0
        operation_data = None

        if success:
            print(f"\n🎉 {description} EXECUTED SUCCESSFULLY!")
            print("✅ Operation completed via Fabric gRPC vault service")

            try:
                if result.stdout and "{" in result.stdout:
                    response_data = json.loads(
                        result.stdout.split("{", 1)[1].rsplit("}", 1)[0] + "}"
                    )
                    operation_data = response_data
                    if "vault_id" in response_data:
                        print(f"🆔 Vault ID: {response_data['vault_id']}")
                    if "kore_id" in response_data:
                        print(f"🔗 Kore ID: {response_data['kore_id']}")
                    if "status" in response_data:
                        print(f"📊 Status: {response_data['status']}")
            except Exception as e:
                print(f"⚠️  Could not parse response JSON: {e}")
        else:
            print(f"\n❌ {description} EXECUTION FAILED")
            print("🔍 Check error details above for troubleshooting")

        if os.path.exists(payload_file):
            os.remove(payload_file)

        return success, operation_data

    except subprocess.TimeoutExpired:
        print("⏰ Operation request timed out after 60 seconds")
        return False, None
    except Exception as e:
        print(f"💥 Unexpected error during operation execution: {e}")
        return False, None


def create_bsuki_wise_sovereign_vault():
    """Create BSUKI_wise perpetual sovereign vault via gRPC"""

    vault_payload = {
        "ownerId": "BSUKI_WISE_SOVEREIGN",
        "initialBalance": 500000000000.0,
        "currency": "EUR",
        "vaultName": "BSUKI_wise Perpetual Sovereign Vault",
        "vaultType": "sovereign_perpetual_vault",
        "multiSigThreshold": 2,
        "authorizedSigners": ["General Benjii", "BW Maiden", "Luke Lee"],
        "jurisdiction": "BELGIUM",
        "weeklyLimit": 50000000000.0,
        "regulatoryComplianceLevel": "SOVEREIGN_GRADE",
        "enableEscrow": True,
        "enableSTP": True,
        "enableLedgerSync": True,
        "enableKoreNow": True,
        "enableKoreHQ": True,
        "enableKoreNation": True,
        "enableLedgerNanoSync": True,
        "enableExodusSync": True,
        "enableInfinityFeatures": True,
        "perpetualFeatures": True,
        "generateCallableBond": True,
        "productionMode": True,
    }

    return execute_grpc_vault_operation(
        vault_payload, "CreateSovereignVault", "BSUKI_WISE SOVEREIGN VAULT CREATION"
    )


def register_wise_accounts_grpc(vault_id):
    """Register Wise accounts via gRPC"""

    accounts = [
        {
            "name": "Bryan Wayne Maiden",
            "iban": "BE** **** **** ****",
            "swift": "TRWIBEB1XXX",
            "currency": "EUR",
        },
        {
            "name": "Luke Lee",
            "iban": "BE** **** **** ****",
            "swift": "TRWIBEB1XXX",
            "currency": "EUR",
        },
        {
            "name": "Blackstone UK Investments Limited",
            "iban": "GB13 TRWI 2308 0192 4614 00",
            "swift": "TRWIGB2LXXX",
            "currency": "GBP",
        },
        {
            "name": "Infinite Power Systems, LLC",
            "iban": "BE** **** **** ****",
            "swift": "TRWIBEB1XXX",
            "currency": "EUR",
        },
    ]

    registration_results = []

    for account in accounts:
        registration_payload = {
            "vaultId": vault_id,
            "bankName": "Wise",
            "swiftCode": account["swift"],
            "iban": account["iban"],
            "accountHolder": account["name"],
            "currency": account["currency"],
            "authorizedSigners": ["General Benjii", "BW Maiden"],
            "jurisdiction": "BELGIUM",
            "enableSTP": True,
            "enableLedgerSync": True,
            "productionMode": True,
        }

        success, data = execute_grpc_vault_operation(
            registration_payload,
            "RegisterBankAccount",
            f"WISE ACCOUNT REGISTRATION - {account['name']}",
        )

        registration_results.append(
            {"account": account["name"], "success": success, "data": data}
        )

    return registration_results


def pair_zaheer_card_grpc(vault_id):
    """Pair ZAHEER SHEIKH card via gRPC"""

    card_payload = {
        "vaultId": vault_id,
        "cardNumber": "****-****-****-0722",
        "expiryDate": "**/**",
        "cvv": "***",
        "cardholderName": "ZAHEER SHEIKH",
        "primaryFundingSource": True,
        "enableShadowBalance": True,
        "enableLedgerSync": True,
        "enableSTP": True,
        "productionMode": True,
    }

    return execute_grpc_vault_operation(
        card_payload, "PairExistingCard", "ZAHEER SHEIKH CARD PAIRING"
    )


def execute_joint_escrow_payments_grpc(vault_id):
    """Execute 7,777,777 EUR/USD payments via gRPC"""

    accounts = [
        {
            "name": "Bryan Wayne Maiden",
            "iban": "BE** **** **** ****",
            "swift": "TRWIBEB1XXX",
            "currency": "EUR",
        },
        {
            "name": "Luke Lee",
            "iban": "BE** **** **** ****",
            "swift": "TRWIBEB1XXX",
            "currency": "EUR",
        },
        {
            "name": "Blackstone UK Investments Limited",
            "iban": "GB13 TRWI 2308 0192 4614 00",
            "swift": "TRWIGB2LXXX",
            "currency": "GBP",
        },
        {
            "name": "Infinite Power Systems, LLC",
            "iban": "BE** **** **** ****",
            "swift": "TRWIBEB1XXX",
            "currency": "EUR",
        },
    ]

    payment_results = []

    for account in accounts:
        payment_payload = {
            "fromVaultId": vault_id,
            "toAccount": {
                "accountHolder": account["name"],
                "iban": account["iban"],
                "swiftBic": account["swift"],
                "currency": account["currency"],
            },
            "amount": 7777777.0,
            "currency": account["currency"],
            "reference": f"BSUKI_WISE_JOINT_ESCROW_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "flashSettle": True,
            "anchoring": True,
            "sourceBridge": "vale",
            "payoutRoute": (
                "boc->wise-eur" if account["currency"] == "EUR" else "boc->wise-gbp"
            ),
            "signers": ["General Benjii", "BW Maiden"],
            "approvedExecution": True,
            "dryRun": False,
            "jointEscrow": True,
            "escrowReleaseCondition": "CLEARED_AND_SETTLED",
        }

        success, data = execute_grpc_vault_operation(
            payment_payload,
            "ExecuteJointEscrowPayment",
            f"JOINT ESCROW PAYMENT - {account['name']} - {account['currency']} 7,777,777",
        )

        payment_results.append(
            {
                "account": account["name"],
                "amount": 7777777.0,
                "currency": account["currency"],
                "success": success,
                "data": data,
            }
        )

    return payment_results


def main():
    """Main execution function"""
    print("🏦 BSUKI_WISE PERPETUAL SOVEREIGN VAULT CREATION (gRPC)")
    print("=" * 100)
    print(f"⏰ Started at: {datetime.now(timezone.utc).isoformat()}Z")
    print(f"🌐 gRPC Endpoint: {DIRECT_IP}:{GRPC_PORT_INSECURE} (insecure/plaintext)")
    print(f"🔐 Authentication: LICK HMAC + JWT Bearer Token")
    print("=" * 100)

    ensure_grpcurl_installed()

    print("\n🏦 STEP 1: Creating BSUKI_wise Perpetual Sovereign Vault")
    vault_success, vault_data = create_bsuki_wise_sovereign_vault()

    if not vault_success:
        print("❌ Vault creation failed. Cannot proceed.")
        return False

    vault_id = (
        vault_data.get("vault_id", f"BSUKI_WISE_VAULT_{int(time.time())}")
        if vault_data
        else f"BSUKI_WISE_VAULT_{int(time.time())}"
    )
    print(f"✅ Vault ID: {vault_id}")

    print("\n🏦 STEP 2: Registering Wise Bank Accounts")
    registration_results = register_wise_accounts_grpc(vault_id)

    print("\n💳 STEP 3: Pairing ZAHEER SHEIKH Card")
    card_success, card_data = pair_zaheer_card_grpc(vault_id)

    print("\n💰 STEP 4: Executing Joint Escrow Payments")
    payment_results = execute_joint_escrow_payments_grpc(vault_id)

    print("\n" + "=" * 100)
    print("🎉 BSUKI_WISE VAULT SETUP SUMMARY")
    print("=" * 100)

    if vault_data:
        kore_id = vault_data.get("kore_id", vault_id)
        local_bank_id = vault_data.get(
            "local_bank_id", f"BSUKI_WISE_{datetime.now().strftime('%Y%m%d')}"
        )

        print(f"✅ Kore ID: {kore_id}")
        print(f"✅ Vault ID: {vault_id}")
        print(f"✅ Local Bank ID: {local_bank_id}")

    successful_registrations = sum(1 for r in registration_results if r["success"])
    successful_payments = sum(1 for p in payment_results if p["success"])

    print(
        f"📊 Account Registrations: {successful_registrations}/{len(registration_results)} successful"
    )
    print(
        f"💰 Joint Escrow Payments: {successful_payments}/{len(payment_results)} successful"
    )
    print(f"💳 Card Pairing: {'✅ Success' if card_success else '❌ Failed'}")

    return vault_success


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
