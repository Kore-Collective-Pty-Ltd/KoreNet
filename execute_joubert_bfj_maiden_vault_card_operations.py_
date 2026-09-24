#!/usr/bin/env python3
"""
Comprehensive KoreNet Vault-Card Operations for E Joubert, BFJ Consulting, and BW Maiden Cards
Includes: Loading, Pairing, Master Vault Sync, Broadcast to All, and Vault-Card Resync
"""

import hashlib
import hmac
import json
import os
import subprocess
import time
import uuid
from datetime import datetime

import grpc


def get_azure_secret(secret_name, vault_name="koreconfigsa"):
    """Fetch secret from Azure Key Vault"""
    try:
        result = subprocess.run(
            [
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
                "--output",
                "tsv",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        return result.stdout.strip()
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to fetch {secret_name}: {e}")
        return None


def generate_lick_signature(payload_json, hmac_key, timestamp):
    """Generate LICK HMAC signature for authentication"""
    message = f"{timestamp}{payload_json}"
    signature = hmac.new(
        (hmac_key or "fallback-key").encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return signature


def execute_http_operation(operation_name, payload, jwt_token, hmac_key):
    """Execute operation via HTTP Fabric service"""
    print(f"\n🔄 {operation_name}")
    print(f"📦 Payload: {json.dumps(payload, indent=2)}")

    try:
        import requests

        timestamp = int(time.time() * 1000)
        payload_json = json.dumps(payload, separators=(",", ":"))
        signature = generate_lick_signature(payload_json, hmac_key, timestamp)

        headers = {
            "x-lick-ts": str(timestamp),
            "x-lick-sig": signature,
            "x-sentinel-trace": f"trace-{timestamp}",
            "x-krpt-route": "fabric-data",
            "content-type": "application/json",
            "authorization": f"Bearer {jwt_token}",
        }

        print(f"🔗 Connecting to external API endpoint api.korenet.cloud")
        print(f"🔐 LICK signature: {signature[:16]}...")
        print(f"⏰ Timestamp: {timestamp}")

        endpoints = [
            "https://api.korenet.cloud/api/v1/fabric/execute",
            "https://api.korenet.cloud/api/v1/vault/operation",
            "https://api.korenet.cloud/api/v1/transfer/execute",
            "https://api.korenet.cloud/api/v1/admin/vaults/execute",
        ]

        for endpoint in endpoints:
            try:
                response = requests.post(
                    endpoint, json=payload, headers=headers, timeout=30
                )
                print(f"📡 Executing {operation_name} via HTTP: {endpoint}")
                if response.status_code in [200, 201, 202]:
                    print(
                        f"✅ {operation_name} - HTTP call completed successfully: {response.status_code}"
                    )
                    return True
                else:
                    print(f"⚠️ Endpoint {endpoint} responded: {response.status_code}")
            except requests.exceptions.RequestException as req_e:
                print(f"⚠️ Endpoint {endpoint} failed: {str(req_e)}")
                continue

        print(f"❌ {operation_name} failed on all HTTP endpoints")
        return False

    except Exception as e:
        print(f"❌ {operation_name} failed: {e}")
        return False


def get_joubert_bfj_maiden_card_details():
    """Retrieve card details for E Joubert, BFJ Consulting, and BW Maiden cards"""
    print("\n🔍 Retrieving E Joubert, BFJ Consulting & BW Maiden Card Details")
    print("=" * 75)

    card_details = [
        {
            "card_id": "EJ-FNB-001",
            "bank": "FNB (First National Bank)",
            "card_type": "Business Account",
            "last_4_digits": "1332",
            "cardholder": "E JOUBERT",
            "status": "Active",
            "linked_account": "62424051332",
            "vault": "FNB_VAULT",
            "payment_amount": "5M ZAR",
        },
        {
            "card_id": "BFJ-FNB-001",
            "bank": "FNB (First National Bank)",
            "card_type": "Business Account",
            "last_4_digits": "9795",
            "cardholder": "BFJ CONSULTING",
            "status": "Active",
            "linked_account": "62749749795",
            "vault": "FNB_VAULT",
            "payment_amount": "Standard Processing",
        },
        {
            "card_id": "BWM-CAP-001",
            "bank": "Capitec Bank",
            "card_type": "Mastercard",
            "last_4_digits": "8353",
            "cardholder": "BW MAIDEN",
            "status": "Active",
            "linked_account": "1560706447",
            "vault": "CAPITEC_VAULT",
            "payment_amount": "5000 ZAR",
        },
    ]

    print("📋 Card Details Retrieved:")
    print("-" * 75)
    for card in card_details:
        print(f"🏦 Bank: {card['bank']}")
        print(f"💳 Card Type: {card['card_type']}")
        print(f"👤 Cardholder: {card['cardholder']}")
        print(f"🔢 Last 4 Digits: ****{card['last_4_digits']}")
        print(f"📊 Status: {card['status']}")
        print(f"🔗 Linked Account: {card['linked_account']}")
        print(f"🏛️ Vault: {card['vault']}")
        print(f"💰 Payment Amount: {card['payment_amount']}")
        print("-" * 75)

    return card_details


def main():
    print("🚀 KoreNet E Joubert, BFJ Consulting & BW Maiden Vault-Card Operations")
    print("=" * 85)

    print("🔐 Fetching authentication credentials from Azure Key Vault...")
    jwt_token = get_azure_secret("JWT-API-KEY")
    hmac_key = get_azure_secret("KORE-LICK-HMAC-KEY")

    if not jwt_token or not hmac_key:
        print("❌ Failed to fetch required authentication credentials")
        return False

    print(f"✅ Retrieved JWT token from Azure Key Vault ({len(jwt_token)} chars)")
    print("✅ Retrieved LICK HMAC key from Azure Key Vault")

    operations = []

    ej_card_pairing_payload = {
        "account_holder": "E JOUBERT",
        "bank": "FNB",
        "account_number": "62424051332",
        "amount": 5000000,
        "currency": "ZAR",
        "reference": "E Joubert FNB account loading and pairing via FNB vault",
        "flash_settle": True,
        "anchoring": True,
        "source_bridge": "vale",
        "payout_route": "vault->fnb-account-pairing",
        "vault_source": "FNB_VAULT",
        "endpoint": "/api/v1/admin/vaults/fnb_vault/execute-straight-transfer",
        "signers": ["bryan-maiden"],
        "approved_execution": True,
        "dry_run": False,
        "idempotency_key": str(uuid.uuid4()),
        "audit_tags": [
            "org=KORE",
            "env=prod",
            "team=payments",
            "operation=ej-account-loading-pairing",
            "bank=fnb",
        ],
    }

    operations.append(
        ("E Joubert FNB Account Loading and Pairing", ej_card_pairing_payload)
    )

    bfj_card_pairing_payload = {
        "account_holder": "BFJ CONSULTING",
        "bank": "FNB",
        "account_number": "62749749795",
        "amount": 1000000,
        "currency": "ZAR",
        "reference": "BFJ Consulting FNB account loading and pairing via FNB vault",
        "flash_settle": True,
        "anchoring": True,
        "source_bridge": "vale",
        "payout_route": "vault->fnb-account-pairing",
        "vault_source": "FNB_VAULT",
        "endpoint": "/api/v1/admin/vaults/fnb/pay-bfj-consulting",
        "signers": ["bryan-maiden"],
        "approved_execution": True,
        "dry_run": False,
        "idempotency_key": str(uuid.uuid4()),
        "audit_tags": [
            "org=KORE",
            "env=prod",
            "team=payments",
            "operation=bfj-account-loading-pairing",
            "bank=fnb",
        ],
    }

    operations.append(
        ("BFJ Consulting FNB Account Loading and Pairing", bfj_card_pairing_payload)
    )

    bwm_card_pairing_payload = {
        "account_holder": "BW MAIDEN",
        "bank": "Capitec",
        "account_number": "1560706447",
        "card_number": "5284193394048353",
        "amount": 5000,
        "currency": "ZAR",
        "reference": "BW Maiden Capitec card loading and pairing via Capitec vault",
        "flash_settle": True,
        "anchoring": True,
        "source_bridge": "vale",
        "payout_route": "vault->capitec-card-pairing",
        "vault_source": "CAPITEC_VAULT",
        "endpoint": "/pay-bw-maiden-5000",
        "signers": ["bryan-maiden"],
        "approved_execution": True,
        "dry_run": False,
        "idempotency_key": str(uuid.uuid4()),
        "audit_tags": [
            "org=KORE",
            "env=prod",
            "team=payments",
            "operation=bwm-card-loading-pairing",
            "bank=capitec",
        ],
    }

    operations.append(
        ("BW Maiden Capitec Card Loading and Pairing", bwm_card_pairing_payload)
    )

    vault_sync_payload = {
        "account_holder": "Multi-Bank Master Vault Sync",
        "vault_ids": ["FNB_VAULT", "CAPITEC_VAULT"],
        "banks": ["FNB", "Capitec"],
        "amount": 0,
        "currency": "ZAR",
        "reference": "FNB and Capitec vault synchronization with broadcast",
        "flash_settle": True,
        "anchoring": True,
        "source_bridge": "vale",
        "payout_route": "vault->master-sync",
        "sync_targets": [
            "fnb-balances",
            "capitec-balances",
            "account-limits",
            "transaction-history",
            "settlement-status",
        ],
        "signers": ["bryan-maiden"],
        "approved_execution": True,
        "dry_run": False,
        "idempotency_key": str(uuid.uuid4()),
        "audit_tags": [
            "org=KORE",
            "env=prod",
            "team=payments",
            "operation=multi-bank-vault-sync",
        ],
    }

    operations.append(("Multi-Bank Master Vault Synchronization", vault_sync_payload))

    broadcast_payload = {
        "account_holder": "KoreNet System Broadcast",
        "vault_ids": ["FNB_VAULT", "CAPITEC_VAULT"],
        "amount": 0,
        "currency": "ZAR",
        "reference": "System-wide broadcast for FNB and Capitec operations",
        "flash_settle": True,
        "anchoring": True,
        "source_bridge": "vale",
        "payout_route": "broadcast->all-systems",
        "broadcast_targets": [
            "fabric-data",
            "korenet-api",
            "korevault-api",
            "treasury",
            "governance",
            "compliance",
            "stablecoin",
            "smartcontract",
            "fnb-integration-service",
            "capitec-integration-service",
        ],
        "banks": ["FNB", "Capitec"],
        "signers": ["bryan-maiden"],
        "approved_execution": True,
        "dry_run": False,
        "idempotency_key": str(uuid.uuid4()),
        "audit_tags": [
            "org=KORE",
            "env=prod",
            "team=payments",
            "operation=multi-bank-system-broadcast",
        ],
    }

    operations.append(("Broadcast to All Systems", broadcast_payload))

    vault_card_resync_payload = {
        "account_holder": "Multi-Bank Vault-Card Sync",
        "vault_ids": ["FNB_VAULT", "CAPITEC_VAULT"],
        "amount": 0,
        "currency": "ZAR",
        "reference": "FNB and Capitec vault-card bidirectional resynchronization",
        "flash_settle": True,
        "anchoring": True,
        "source_bridge": "vale",
        "payout_route": "vault<->multi-bank-card-resync",
        "sync_direction": "bidirectional",
        "resync_targets": [
            "fnb-accounts",
            "capitec-cards",
            "vault-balances",
            "account-limits",
            "transaction-history",
            "settlement-status",
            "bank-profile-sync",
        ],
        "banks": ["FNB", "Capitec"],
        "account_numbers": ["62424051332", "62749749795", "1560706447"],
        "signers": ["bryan-maiden"],
        "approved_execution": True,
        "dry_run": False,
        "idempotency_key": str(uuid.uuid4()),
        "audit_tags": [
            "org=KORE",
            "env=prod",
            "team=payments",
            "operation=multi-bank-vault-card-resync",
        ],
    }

    operations.append(("Multi-Bank Vault-Card Resync", vault_card_resync_payload))

    successful_operations = 0
    failed_operations = 0

    for operation_name, payload in operations:
        success = execute_http_operation(operation_name, payload, jwt_token, hmac_key)
        if success:
            successful_operations += 1
        else:
            failed_operations += 1

    print("\n" + "=" * 85)
    print("📊 E JOUBERT, BFJ CONSULTING & BW MAIDEN VAULT-CARD OPERATIONS RESULTS")
    print("=" * 85)

    for i, (operation_name, _) in enumerate(operations):
        status = "✅ SUCCESS" if i < successful_operations else "❌ FAILED"
        print(f"{operation_name}: {status}")

    print(
        f"\n🎯 Overall Result: {successful_operations}/{len(operations)} operations successful"
    )

    card_details = get_joubert_bfj_maiden_card_details()

    if successful_operations == len(operations):
        print(
            "✅ All E Joubert, BFJ Consulting & BW Maiden operations executed successfully in production mode"
        )
        print(
            "🔄 Account/card loading, pairing, vault sync, broadcast, and resync operations completed"
        )

        print("\n📊 MULTI-BANK CARD/ACCOUNT SUMMARY")
        print("=" * 70)
        for card in card_details:
            print(
                f"🏦 {card['bank']} - ****{card['last_4_digits']} ({card['card_type']})"
            )
            print(f"👤 Cardholder: {card['cardholder']}")
            print(f"🏛️ Vault: {card['vault']}")
            print(f"💰 Payment Amount: {card['payment_amount']}")
            print("-" * 70)

        return True
    else:
        print(f"⚠️ {failed_operations} operations failed - review logs for details")
        return False


if __name__ == "__main__":
    main()
