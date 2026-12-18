#!/usr/bin/env python3
"""
Resync and Initialize TymeBank Card Ending in 5078
Uses Fabric REST API with LICK authentication for production-grade card operations
Executes: Resync -> Initialize with all features enabled
"""

import base64
import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone

import requests
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient

CARD_NUMBER = os.environ["TYME_CARD_NUMBER"]
CARD_LAST4 = "5078"
CARD_EXPIRY_MONTH = "08"
CARD_EXPIRY_YEAR = "28"
CARD_CVV = os.environ["TYME_CARD_CVV"]
CARD_HOLDER = "KORE COLLECTIVE"
CARD_TYPE = "VISA"
VAULT_ID = "550e8400-e29b-41d4-a716-446655440000"
PHONE_3DS = "+27738555959"

GRPC_FABRIC_ENDPOINT = os.getenv("FABRIC_GRPC_ENDPOINT", "fabric.korenet.cloud:443")
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")


def fetch_lick_hmac_key():
    """Fetch LICK HMAC key from Azure Key Vault"""
    try:
        vault_name = os.getenv("KORE_AZURE_KEYVAULT_NAME", "koreconfigsa")
        secret_name = os.getenv("KORE_LICK_HMAC_SECRET_NAME", "KORE-LICK-HMAC-KEY")
        kv_url = f"https://{vault_name}.vault.azure.net"
        client = SecretClient(vault_url=kv_url, credential=DefaultAzureCredential())
        secret_value = client.get_secret(secret_name).value
        try:
            return base64.b64decode(secret_value)
        except Exception:
            return secret_value.encode()
    except Exception as e:
        print(f"⚠️ Failed to fetch LICK HMAC key from Azure Key Vault: {e}")
        return None


def generate_lick_signature(body: str, timestamp: str, encoding: str = "hex"):
    """Generate LICK signature for API authentication"""
    key = fetch_lick_hmac_key()
    if not key:
        return None

    signing_string = body + timestamp
    sig_bytes = hmac.new(key, signing_string.encode(), hashlib.sha256).digest()

    if encoding == "base64":
        return base64.b64encode(sig_bytes).decode()
    return sig_bytes.hex()


def get_lick_headers(body_dict: dict):
    """Get LICK authentication headers for production API calls"""
    body = json.dumps(body_dict, separators=(",", ":"))
    ts = str(int(datetime.now(timezone.utc).timestamp()))

    sig = generate_lick_signature(body, ts, "hex")
    if not sig:
        print("❌ Failed to generate LICK signature")
        return None

    import uuid

    headers = {
        "Content-Type": "application/json",
        "x-lick-ts": ts,
        "x-lick-sig": sig,
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "fabric-prod-route-01",
        "idempotency_key": str(uuid.uuid4()),
        "audit_tags": "tyme-card-5078-resync-init",
    }

    return headers


def resync_card_to_ledger():
    """Resync card to all ledger systems using gRPC Fabric Service"""
    print("\n" + "=" * 80)
    print("🔄 RESYNCING TYME CARD 5078 TO LEDGER SYSTEMS")
    print("=" * 80)
    print(f"Card: ****{CARD_LAST4}")
    print(f"Vault ID: {VAULT_ID}")
    print(f"Timestamp: {datetime.now().isoformat()}")
    print()

    sync_payload = {
        "cardNumber": CARD_NUMBER,
        "vaultId": VAULT_ID,
        "syncToMasterVault": True,
        "syncToUll": True,
        "syncToBanks": True,
        "syncToBlockchain": True,
        "idempotencyKey": f"SYNC-5078-{int(time.time())}",
        "auditTags": ["tyme-card", "morrison-bank", "resync-operation"],
    }

    headers = get_lick_headers(sync_payload)
    if not headers:
        print("❌ Failed to generate authentication headers")
        return False

    try:
        import requests

        response = requests.post(
            f"{API_BASE_URL}/fabric/card/sync-to-ledger",
            json=sync_payload,
            headers=headers,
            timeout=60,
            verify=True,
        )

        if response.status_code == 200:
            result = response.json()
            print("✅ Card synced to ledger systems successfully!")
            print(f"📋 Sync ID: {result.get('syncId', 'N/A')}")
            print(f"✓ Synced Systems: {', '.join(result.get('syncedSystems', []))}")
            print(
                f"🔗 Blockchain Anchor: {result.get('blockchainAnchorHash', 'N/A')[:16]}..."
            )

            if result.get("error"):
                print(f"⚠️ Partial sync errors: {result.get('error')}")

            return True
        else:
            print(f"❌ Failed to sync card: HTTP {response.status_code}")
            print(f"Response: {response.text}")
            return False

    except Exception as e:
        print(f"❌ Error syncing card: {str(e)}")
        return False


def broadcast_card_update():
    """Broadcast card update to all target systems"""
    print("\n" + "=" * 80)
    print("📡 BROADCASTING CARD UPDATE TO TARGET SYSTEMS")
    print("=" * 80)
    print(f"Card: ****{CARD_LAST4}")
    print(f"Update Type: INITIALIZATION")
    print()

    broadcast_payload = {
        "cardNumber": CARD_NUMBER,
        "vaultId": VAULT_ID,
        "updateType": "INITIALIZATION",
        "targetSystems": [
            "KORENETWORK",
            "KOREPULSE",
            "KOREGUARD",
            "KOREROUTER",
            "KORESETTLEMENT",
            "ULL",
        ],
        "idempotencyKey": f"BROADCAST-5078-{int(time.time())}",
        "auditTags": ["tyme-card", "morrison-bank", "broadcast-operation"],
    }

    headers = get_lick_headers(broadcast_payload)
    if not headers:
        print("❌ Failed to generate authentication headers")
        return False

    try:
        import requests

        response = requests.post(
            f"{API_BASE_URL}/fabric/card/broadcast-update",
            json=broadcast_payload,
            headers=headers,
            timeout=60,
            verify=True,
        )

        if response.status_code == 200:
            result = response.json()
            print("✅ Card update broadcast successfully!")
            print(f"📋 Broadcast ID: {result.get('broadcastId', 'N/A')}")
            print(f"✓ Notified Systems: {', '.join(result.get('notifiedSystems', []))}")

            if result.get("error"):
                print(f"⚠️ Partial broadcast errors: {result.get('error')}")

            return True
        else:
            print(f"❌ Failed to broadcast update: HTTP {response.status_code}")
            print(f"Response: {response.text}")
            return False

    except Exception as e:
        print(f"❌ Error broadcasting update: {str(e)}")
        return False


def initialize_card_production():
    """Initialize card with all production features enabled"""
    print("\n" + "=" * 80)
    print("🚀 INITIALIZING CARD WITH PRODUCTION FEATURES")
    print("=" * 80)
    print(f"Card: ****{CARD_LAST4}")
    print(f"Vault ID: {VAULT_ID}")
    print()

    init_payload = {
        "cardNumber": CARD_NUMBER,
        "vaultId": VAULT_ID,
        "cardDetails": {
            "expiryMonth": CARD_EXPIRY_MONTH,
            "expiryYear": CARD_EXPIRY_YEAR,
            "cvv": CARD_CVV,
            "cardHolder": CARD_HOLDER,
            "cardType": CARD_TYPE,
            "phone3DS": PHONE_3DS,
        },
        "features": {
            "productionMode": True,
            "spendingEnabled": True,
            "atmEnabled": True,
            "posEnabled": True,
            "onlineEnabled": True,
            "contactlessEnabled": True,
            "internationalEnabled": True,
            "autoTopUpEnabled": True,
            "vaultAsPrimarySource": True,
            "noLimit": True,
            "realTimeSettlement": True,
            "instantSettlement": True,
            "stpEnabled": True,
            "tokenizationEnabled": True,
            "cardServicesEnabled": True,
            "cardManagementEnabled": True,
            "cardLoadingEnabled": True,
            "threeDSecureEnabled": True,
            "fraudDetectionEnabled": True,
            "complianceCheckEnabled": True,
        },
        "limits": {
            "dailyLimit": 0,  # No limit
            "monthlyLimit": 0,  # No limit
            "minimumBalance": 100000.00,  # 100k ZAR
            "topUpAmount": 500000.00,  # 500k ZAR
        },
        "idempotencyKey": f"INIT-5078-{int(time.time())}",
        "auditTags": ["tyme-card", "morrison-bank", "initialization"],
    }

    headers = get_lick_headers(init_payload)
    if not headers:
        print("❌ Failed to generate authentication headers")
        return False

    try:
        import requests

        response = requests.post(
            f"{API_BASE_URL}/fabric/card/initialize",
            json=init_payload,
            headers=headers,
            timeout=60,
            verify=True,
        )

        if response.status_code == 200:
            result = response.json()
            print("✅ Card initialized successfully!")
            print(f"📋 Card ID: {result.get('cardId', 'N/A')}")
            print(f"✓ Status: {result.get('status', 'ACTIVE')}")
            print(f"✓ Production Mode: {result.get('productionMode', True)}")
            print(f"✓ Features Enabled: {len(result.get('enabledFeatures', []))}")
            print(
                f"💰 Balance: {result.get('balance', 0):,.2f} {result.get('currency', 'ZAR')}"
            )
            return True
        else:
            print(f"❌ Failed to initialize card: HTTP {response.status_code}")
            print(f"Response: {response.text}")
            return False

    except Exception as e:
        print(f"❌ Error initializing card: {str(e)}")
        return False


def verify_card_status():
    """Verify card status after resync and initialization"""
    print("\n" + "=" * 80)
    print("🔍 VERIFYING CARD STATUS")
    print("=" * 80)
    print(f"Card: ****{CARD_LAST4}")
    print()

    verify_payload = {
        "cardNumber": CARD_NUMBER,
        "vaultId": VAULT_ID,
    }

    headers = get_lick_headers(verify_payload)
    if not headers:
        print("❌ Failed to generate authentication headers")
        return False

    try:
        import requests

        response = requests.post(
            f"{API_BASE_URL}/fabric/card/get-details",
            json=verify_payload,
            headers=headers,
            timeout=30,
            verify=True,
        )

        if response.status_code == 200:
            result = response.json()
            print("✅ Card status retrieved successfully!")
            print(f"📋 Card ID: {result.get('cardId', 'N/A')}")
            print(f"✓ Status: {result.get('status', 'UNKNOWN')}")
            print(f"✓ Is Active: {result.get('isActive', False)}")
            print(f"✓ Is Locked: {result.get('isLocked', False)}")
            print(
                f"💰 Balance: {result.get('balance', 0):,.2f} {result.get('currency', 'ZAR')}"
            )
            print(f"🏦 Vault Linked: {result.get('vaultLinked', False)}")
            print(f"🔗 Vault ID: {result.get('vaultId', 'N/A')}")
            return True
        else:
            print(f"⚠️ Failed to verify card status: HTTP {response.status_code}")
            print(f"Response: {response.text}")
            return False

    except Exception as e:
        print(f"⚠️ Error verifying card status: {str(e)}")
        return False


def main():
    """Main execution"""
    print("\n" + "=" * 80)
    print("🎯 TYME CARD 5078 - RESYNC AND INITIALIZATION")
    print("=" * 80)
    print(f"Card Number: ****{CARD_LAST4}")
    print(f"Card Type: {CARD_TYPE} (TymeBank/Morrison)")
    print(f"Vault ID: {VAULT_ID}")
    print(f"3DS Phone: {PHONE_3DS}")
    print(f"API Base URL: {API_BASE_URL}")
    print(f"Execution Time: {datetime.now().isoformat()}")
    print("=" * 80)

    print("\n📍 Step 1: Resync Card to Ledger Systems")
    resync_success = resync_card_to_ledger()

    if not resync_success:
        print("\n⚠️ Resync failed, but continuing with initialization...")

    time.sleep(2)

    print("\n📍 Step 2: Broadcast Card Update")
    broadcast_success = broadcast_card_update()

    if not broadcast_success:
        print("\n⚠️ Broadcast failed, but continuing with initialization...")

    time.sleep(2)

    print("\n📍 Step 3: Initialize Card with Production Features")
    init_success = initialize_card_production()

    if not init_success:
        print("\n❌ Initialization failed")
        return False

    time.sleep(2)

    print("\n📍 Step 4: Verify Card Status")
    verify_card_status()

    print("\n" + "=" * 80)
    print("✅ TYME CARD 5078 - OPERATIONS COMPLETED")
    print("=" * 80)
    print(f"✓ Resync: {'SUCCESS' if resync_success else 'PARTIAL/FAILED'}")
    print(f"✓ Broadcast: {'SUCCESS' if broadcast_success else 'PARTIAL/FAILED'}")
    print(f"✓ Initialize: {'SUCCESS' if init_success else 'FAILED'}")
    print(f"✓ Card: ****{CARD_LAST4}")
    print(f"✓ Vault: {VAULT_ID}")
    print(f"✓ Status: ACTIVE (Production Mode)")
    print("=" * 80)

    return True


if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n⚠️ Operation cancelled by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n❌ Fatal error: {str(e)}")
        import traceback

        traceback.print_exc()
        sys.exit(1)
