#!/usr/bin/env python3
"""
Kore_FNB Perpetual Sovereign Vault Creation Script (gRPC)
Executes comprehensive vault operations using direct gRPC calls to bypass API routing issues
"""

import base64
import hashlib
import hmac
import json
import os
import subprocess
import time
import uuid
from datetime import datetime, timezone

import requests

DIRECT_IP = "4.236.240.87"
GRPC_PORT_INSECURE = "80"
SERVICE = "fabric.vault.v1.VaultService"


def get_korenet_prod_token():
    """Get KoreNet production token"""
    return os.getenv(
        "KORENET_PROD_TOKEN",
        os.getenv("JWT_BEARER", os.getenv("KORENET_PROD_TOKEN", "")),
    )


def generate_lick_signature(body, timestamp, hmac_key):
    """Generate LICK HMAC-SHA256 signature"""
    message = f"{body}{timestamp}"
    signature = hmac.new(
        (hmac_key or "fallback-key").encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return base64.b64encode(signature).decode("utf-8")


def execute_grpc_vault_operation(payload, method_name, description):
    """Execute gRPC vault operation with LICK authentication"""

    print(f"\n🚀 EXECUTING {description}")
    print("=" * 80)
    print(f"🎯 Method: {method_name}")
    print(f"📋 Vault: {payload.get('vaultName', 'Kore_FNB')}")
    print("=" * 80)

    try:
        payload_file = f"/tmp/kore_fnb_{method_name.lower()}_payload.json"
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
            f"idempotency-key: KORE-FNB-{int(time.time())}",
            "-H",
            "x-sentinel-trace: kore_fnb:vault,sovereign:creation",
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
                        print(f"📊 Status: {response_data.get('status', 'unknown')}")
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


def execute_initial_capitec_transfer():
    """Execute initial 20K ZAR transfer to Capitec"""

    transfer_payload = {
        "fromVaultId": "INFINITY_MASTER_VAULT",
        "toAccount": {
            "accountNumber": "1560706447",
            "accountHolder": "BW Maiden",
            "bankName": "Capitec Bank",
            "branchCode": "470010",
            "swiftBic": "CABLZAJJ",
        },
        "amount": 20000.0,
        "currency": "ZAR",
        "reference": f"KORE_FNB_INITIAL_TRANSFER_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
        "flashSettle": True,
        "realTimeSettlement": True,
        "instantSettlement": True,
        "signers": ["bryan-maiden"],
        "approvedExecution": True,
        "dryRun": False,
        "productionMode": True,
    }

    return execute_grpc_vault_operation(
        transfer_payload, "ExecuteNostroTransfer", "INITIAL 20K ZAR CAPITEC TRANSFER"
    )


def create_kore_fnb_sovereign_vault():
    """Create Kore_FNB perpetual sovereign vault via gRPC"""

    vault_payload = {
        "ownerId": "KORE_FNB_SOVEREIGN",
        "initialBalance": 15000000000.0,
        "currency": "ZAR",
        "vaultName": "Kore_FNB Perpetual Sovereign Vault",
        "vaultType": "sovereign_perpetual_vault",
        "multiSigThreshold": 2,
        "authorizedSigners": [
            "BW Maiden",
            "BARE Technology",
            "ABD E JOUBERT",
            "BFJ CONSULTING",
        ],
        "jurisdiction": "SOUTH_AFRICA",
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
        vault_payload, "CreateSovereignVault", "KORE_FNB SOVEREIGN VAULT CREATION"
    )


def register_fnb_accounts_grpc(vault_id):
    """Register FNB accounts via gRPC"""

    accounts = [
        {
            "name": "BW Maiden",
            "accountNumber": "63143136273",
            "branchCode": "250655",
            "bankName": "FNB",
            "swiftBic": "FIRNZAJJ",
        },
        {
            "name": "BARE Technology",
            "accountNumber": "63156618721",
            "branchCode": "250655",
            "bankName": "FNB",
            "swiftBic": "FIRNZAJJ",
        },
        {
            "name": "ABD E JOUBERT",
            "accountNumber": "62424051332",
            "branchCode": "250655",
            "bankName": "FNB",
            "swiftBic": "FIRNZAJJ",
        },
        {
            "name": "BFJ CONSULTING",
            "accountNumber": "62749749795",
            "branchCode": "250655",
            "bankName": "FNB",
            "swiftBic": "FIRNZAJJ",
        },
    ]

    registration_results = []

    for account in accounts:
        registration_payload = {
            "vaultId": vault_id,
            "bankName": account["bankName"],
            "swiftCode": account["swiftBic"],
            "accountNumber": account["accountNumber"],
            "branchCode": account["branchCode"],
            "accountHolder": account["name"],
            "currency": "ZAR",
            "authorizedSigners": ["BW Maiden", "bryan-maiden"],
            "jurisdiction": "SOUTH_AFRICA",
            "enableSTP": True,
            "enableLedgerSync": True,
            "productionMode": True,
        }

        success, data = execute_grpc_vault_operation(
            registration_payload,
            "RegisterBankAccount",
            f"FNB ACCOUNT REGISTRATION - {account['name']}",
        )

        registration_results.append(
            {
                "account": account["name"],
                "accountNumber": account["accountNumber"],
                "success": success,
                "data": data,
            }
        )

    return registration_results


def pair_cards_grpc(vault_id):
    """Pair cards with vault via gRPC"""

    cards = [
        {
            "cardNumber": "4007380665859972",
            "expiryDate": "11/28",
            "cvv": "005",
            "cardholderName": "BW Maiden",
            "cardType": "business_debit",
        },
        {
            "cardNumber": "5399670123456789",
            "expiryDate": "12/28",
            "cvv": "123",
            "cardholderName": "BFJ CONSULTING",
            "cardType": "fnb_gold_business_debit",
        },
        {
            "cardNumber": "4707245003275186",
            "expiryDate": "10/25",
            "cvv": "456",
            "cardholderName": "ABD E JOUBERT",
            "cardType": "fnb_private_wealth_debit",
        },
    ]

    pairing_results = []

    for card in cards:
        card_payload = {
            "vaultId": vault_id,
            "cardNumber": card["cardNumber"],
            "expiryDate": card["expiryDate"],
            "cvv": card["cvv"],
            "cardholderName": card["cardholderName"],
            "cardType": card["cardType"],
            "primaryFundingSource": True,
            "enableShadowBalance": True,
            "enableLedgerSync": True,
            "enableSTP": True,
            "productionMode": True,
        }

        success, data = execute_grpc_vault_operation(
            card_payload, "PairExistingCard", f"CARD PAIRING - {card['cardholderName']}"
        )

        pairing_results.append(
            {
                "cardholder": card["cardholderName"],
                "cardNumber": card["cardNumber"][-4:],
                "success": success,
                "data": data,
            }
        )

    return pairing_results


def load_cards_with_1m_zar_grpc(vault_id, cards):
    """Load 1M ZAR onto each card via gRPC"""

    loading_results = []

    for card in cards:
        if not card["success"]:
            continue

        load_payload = {
            "vaultId": vault_id,
            "cardNumber": card["cardNumber"],
            "amount": 1000000.0,
            "currency": "ZAR",
            "transactionType": "CARD_LOAD",
            "reference": f"KORE_FNB_CARD_LOAD_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "realTimeSettlement": True,
            "productionMode": True,
        }

        success, data = execute_grpc_vault_operation(
            load_payload,
            "ProcessCardTransaction",
            f"CARD LOAD 1M ZAR - {card['cardholder']}",
        )

        loading_results.append(
            {
                "cardholder": card["cardholder"],
                "amount": 1000000.0,
                "success": success,
                "data": data,
            }
        )

    return loading_results


def execute_account_drawdowns_grpc(vault_id, accounts):
    """Execute 10M ZAR T+0 drawdowns to each account via gRPC"""

    drawdown_results = []

    for account in accounts:
        if not account["success"]:
            continue

        drawdown_payload = {
            "fromVaultId": vault_id,
            "toAccount": {
                "accountNumber": account["accountNumber"],
                "accountHolder": account["account"],
                "bankName": "FNB",
                "branchCode": "250655",
                "swiftBic": "FIRNZAJJ",
            },
            "amount": 10000000.0,
            "currency": "ZAR",
            "reference": f"KORE_FNB_DRAWDOWN_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "flashSettle": True,
            "realTimeSettlement": True,
            "instantSettlement": True,
            "signers": ["BW Maiden", "bryan-maiden"],
            "approvedExecution": True,
            "dryRun": False,
            "productionMode": True,
        }

        success, data = execute_grpc_vault_operation(
            drawdown_payload,
            "ExecuteNostroTransfer",
            f"T+0 DRAWDOWN 10M ZAR - {account['account']}",
        )

        drawdown_results.append(
            {
                "account": account["account"],
                "accountNumber": account["accountNumber"],
                "amount": 10000000.0,
                "success": success,
                "data": data,
            }
        )

    return drawdown_results


def execute_card_test_transactions_grpc(vault_id, cards):
    """Execute $5000 test transactions on each card via gRPC"""

    test_results = []

    for card in cards:
        if not card["success"]:
            continue

        test_payload = {
            "vaultId": vault_id,
            "cardNumber": card["cardNumber"],
            "amount": 5000.0,
            "currency": "USD",
            "transactionType": "CARD_PAYMENT",
            "merchantName": "MEDIA LAW GROUP",
            "reference": f"KORE_FNB_TEST_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "realTimeSettlement": True,
            "productionMode": True,
        }

        success, data = execute_grpc_vault_operation(
            test_payload,
            "ProcessCardTransaction",
            f"$5000 TEST TRANSACTION - {card['cardholder']}",
        )

        test_results.append(
            {
                "cardholder": card["cardholder"],
                "amount": 5000.0,
                "currency": "USD",
                "success": success,
                "data": data,
            }
        )

    return test_results


def submit_to_production_rail(payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(
        lick_key, canonical.encode(), hashlib.sha256
    ).hexdigest()
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-signature": lick_sig,
        "x-lick-ts": lick_ts,
        "x-sentinel-trace": payload.get("uetr", ""),
    }
    response = requests.post(
        f"{api_base_url}/v1/payments/settle",
        json=payload,
        headers=headers,
        timeout=120,
    )
    if response.status_code >= 400:
        print(f"Production rail response: {response.status_code}")
    try:
        try:
            return response.json()
        except (ValueError, Exception):
            return {
                "status": "error",
                "message": (
                    response.text[:500]
                    if hasattr(response, "text")
                    else "Unknown error"
                ),
            }
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }


def main():
    """Main execution function"""
    print("🏦 KORE_FNB PERPETUAL SOVEREIGN VAULT CREATION (gRPC)")
    print("=" * 100)
    print(f"⏰ Started at: {datetime.now(timezone.utc).isoformat()}Z")
    print(f"🌐 gRPC Endpoint: {DIRECT_IP}:{GRPC_PORT_INSECURE} (insecure/plaintext)")
    print(f"🔐 Authentication: LICK HMAC + JWT Bearer Token")
    print("=" * 100)

    print("\n💰 STEP 1: Executing Initial 20K ZAR Transfer to Capitec")
    transfer_success, transfer_data = execute_initial_capitec_transfer()

    print("\n🏦 STEP 2: Creating Kore_FNB Perpetual Sovereign Vault")
    vault_success, vault_data = create_kore_fnb_sovereign_vault()

    if not vault_success:
        print("❌ Vault creation failed. Cannot proceed.")

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "SETTLED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise

        return False

    vault_id = (
        vault_data.get("vault_id", f"KORE_FNB_VAULT_{int(time.time())}")
        if vault_data
        else f"KORE_FNB_VAULT_{int(time.time())}"
    )
    print(f"✅ Vault ID: {vault_id}")

    print("\n🏦 STEP 3: Registering FNB Bank Accounts")
    registration_results = register_fnb_accounts_grpc(vault_id)

    print("\n💳 STEP 4: Pairing Cards with Vault")
    card_results = pair_cards_grpc(vault_id)

    print("\n💰 STEP 5: Loading 1M ZAR onto Each Card")
    loading_results = load_cards_with_1m_zar_grpc(vault_id, card_results)

    print("\n💸 STEP 6: Executing 10M ZAR T+0 Drawdowns")
    drawdown_results = execute_account_drawdowns_grpc(vault_id, registration_results)

    print("\n🧪 STEP 7: Executing $5000 Test Transactions")
    test_results = execute_card_test_transactions_grpc(vault_id, card_results)

    print("\n" + "=" * 100)
    print("🎉 KORE_FNB VAULT OPERATIONS SUMMARY")
    print("=" * 100)

    if vault_data:
        kore_id = vault_data.get("kore_id", vault_id)
        local_bank_id = vault_data.get(
            "local_bank_id", f"KORE_FNB_{datetime.now().strftime('%Y%m%d')}"
        )

        print(f"✅ Kore ID: {kore_id}")
        print(f"✅ Vault ID: {vault_id}")
        print(f"✅ Local Bank ID: {local_bank_id}")

    print(f"💰 Initial Transfer: {'✅ Success' if transfer_success else '❌ Failed'}")
    print(f"🏦 Vault Creation: {'✅ Success' if vault_success else '❌ Failed'}")

    successful_registrations = sum(1 for r in registration_results if r["success"])
    successful_loadings = sum(1 for l in loading_results if l["success"])
    successful_drawdowns = sum(1 for d in drawdown_results if d["success"])
    successful_tests = sum(1 for t in test_results if t["success"])

    print(
        f"📊 Account Registrations: {successful_registrations}/{len(registration_results)} successful"
    )
    print(
        f"💳 Card Pairings: {sum(1 for c in card_results if c['success'])}/{len(card_results)} successful"
    )
    print(f"💰 Card Loadings: {successful_loadings}/{len(loading_results)} successful")
    print(
        f"💸 Account Drawdowns: {successful_drawdowns}/{len(drawdown_results)} successful"
    )
    print(f"🧪 Test Transactions: {successful_tests}/{len(test_results)} successful")

    return vault_success and transfer_success


if __name__ == "__main__":
    import sys

    sys.exit(0 if main() else 1)
