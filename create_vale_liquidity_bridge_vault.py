#!/usr/bin/env python3
"""
Create Vale Liquidity Bridge Vault
Multi-bank liquidity bridge connecting Citibank, Capitec, JP Morgan, and Bank of China
"""

import base64
import hashlib
import hmac
import json
import logging
import os
import time
import uuid
from datetime import datetime

import requests
from azure.identity import ClientSecretCredential
from azure.keyvault.secrets import SecretClient

API_BASE_URL = os.getenv("KORENET_API_URL", "https://4.157.37.241")

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

def get_lick_key():
    """Retrieve LICK HMAC key from Azure Key Vault"""
    try:
        if os.path.exists("/tmp/lick_key.txt"):
            with open("/tmp/lick_key.txt", "r") as f:
                lick_key = f.read().strip()
                logger.info("✅ Using cached LICK key")
                return lick_key

        creds_json = os.environ.get("Azure_Service_Principal", "{}")
        creds = json.loads(creds_json)

        credential = ClientSecretCredential(
            tenant_id=creds["tenantId"],
            client_id=creds["clientId"],
            client_secret=creds["clientSecret"],
        )

        vault_url = "https://koreconfigsa.vault.azure.net"
        client = SecretClient(vault_url=vault_url, credential=credential)

        secret = client.get_secret("KORE-LICK-HMAC-KEY")
        lick_key = secret.value

        with open("/tmp/lick_key.txt", "w") as f:
            f.write(lick_key)

        logger.info("✅ LICK key retrieved from Azure Key Vault")
        return lick_key

    except Exception as e:
        logger.error(f"❌ Failed to retrieve LICK key: {str(e)}")
        raise

def generate_lick_signature(body_str, timestamp):
    """Generate LICK HMAC-SHA256 signature"""
    lick_key = get_lick_key()

    try:
        key_bytes = base64.b64decode(lick_key)
    except:
        key_bytes = lick_key.encode("utf-8")

    signing_string = body_str + "\n" + timestamp
    signature = hmac.new(
        key_bytes, signing_string.encode("utf-8"), hashlib.sha256
    ).hexdigest()

    return signature

def get_auth_headers(body_dict=None):
    """Get production authentication headers with LICK signature"""
    token = os.getenv("KORENET_PROD_TOKEN")
    if not token:
        logger.error("❌ KORENET_PROD_TOKEN not found")
        raise ValueError("KORENET_PROD_TOKEN environment variable required")

    timestamp = str(int(time.time()))

    lick_sig = None
    if body_dict:
        body_str = json.dumps(body_dict, separators=(",", ":"))
        lick_sig = generate_lick_signature(body_str, timestamp)

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "vale-vault-creation/v1.0",
        "X-Production-Mode": "true",
        "X-Disable-Simulation": "true",
        "x-lick-ts": timestamp,
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "vault-creation",
        "idempotency-key": str(uuid.uuid4()),
    }

    if lick_sig:
        headers["x-lick-sig"] = lick_sig
        logger.info(f"🔐 LICK signature generated: {lick_sig[:16]}...")

    return headers

def create_vale_liquidity_bridge_vault():
    """Create Vale liquidity bridge vault as institutional reserve"""
    logger.info("🏦 CREATING VALE LIQUIDITY BRIDGE VAULT")
    logger.info("=" * 80)

    vault_payload = {
        "ownerId": "vale-liquidity-bridge",
        "initialBalance": 0.0,
        "vaultType": "institutional_reserve",
        "jurisdiction": "MultiJurisdiction",
        "weeklyLimit": 100000000.0,
        "authorizedSigners": ["bryan-maiden", "general-benjii"],
        "multiSigThreshold": 1,
        "regulatoryComplianceLevel": "institutional",
    }

    body_json = json.dumps(vault_payload, separators=(",", ":"))

    timestamp = str(int(time.time()))
    lick_sig = generate_lick_signature(body_json, timestamp)

    token = os.getenv("KORENET_PROD_TOKEN")
    if not token:
        logger.error("❌ KORENET_PROD_TOKEN not found")
        raise ValueError("KORENET_PROD_TOKEN environment variable required")

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "vale-vault-creation/v1.0",
        "X-Production-Mode": "true",
        "X-Disable-Simulation": "true",
        "x-lick-ts": timestamp,
        "x-lick-sig": lick_sig,
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "vault-creation",
        "idempotency-key": str(uuid.uuid4()),
        "Host": "api.korenet.cloud",
    }

    logger.info(f"🔐 LICK signature generated: {lick_sig[:16]}...")

    logger.info(f"📋 Vale Vault Configuration:")
    logger.info(f"   Owner ID: {vault_payload['ownerId']}")
    logger.info(f"   Vault Type: {vault_payload['vaultType']}")
    logger.info(f"   Initial Balance: USD {vault_payload['initialBalance']:,.2f}")
    logger.info(f"   Weekly Limit: USD {vault_payload['weeklyLimit']:,.2f}")
    logger.info(f"   Multi-Sig Threshold: {vault_payload['multiSigThreshold']}")
    logger.info(f"   Jurisdiction: {vault_payload['jurisdiction']}")
    logger.info(f"   Compliance Level: {vault_payload['regulatoryComplianceLevel']}")

    try:
        logger.info("📤 Sending vault creation request...")
        response = requests.post(
            f"{API_BASE_URL}/api/vault/create-institutional",
            data=body_json,
            headers=headers,
            timeout=90,
            verify=True,
        )

        logger.info(f"📥 Response Status: {response.status_code}")

        if response.status_code == 200:
            result = response.json() if response.text else {}
            vault_id = (
                result.get("vaultId")
                or result.get("VaultId")
                or "VALE-LIQUIDITY-BRIDGE"
            )
            logger.info(f"✅ Vale vault created successfully!")
            logger.info(f"   Vault ID: {vault_id}")
            logger.info(f"   KoreID: {result.get('koreId', 'N/A')}")
            return {"success": True, "vaultId": vault_id, "result": result}
        else:
            logger.error(f"❌ Vault creation failed: {response.status_code}")
            logger.error(f"   Response: {response.text}")
            return {"success": False, "error": response.text}

    except Exception as e:
        logger.error(f"❌ Exception during vault creation: {str(e)}")
        return {"success": False, "error": str(e)}

def verify_vault_exists():
    """Verify Vale vault was created successfully"""
    logger.info("\n🔍 VERIFYING VALE VAULT EXISTS")
    logger.info("=" * 80)

    headers = get_auth_headers(None)
    headers["Host"] = "api.korenet.cloud"

    try:
        response = requests.get(
            f"{API_BASE_URL}/api/vault", headers=headers, timeout=30, verify=True
        )

        if response.status_code == 200:
            vaults = response.json() if response.text else []
            vale_vaults = [
                v
                for v in vaults
                if "vale" in v.get("vaultId", "").lower()
                or "vale" in v.get("vaultName", "").lower()
            ]

            if vale_vaults:
                logger.info(f"✅ Found {len(vale_vaults)} Vale vault(s):")
                for vault in vale_vaults:
                    logger.info(
                        f"   - {vault.get('vaultId')}: {vault.get('vaultName', 'N/A')}"
                    )
                return True
            else:
                logger.warning("⚠️ No Vale vaults found")
                return False
        else:
            logger.error(f"❌ Failed to fetch vaults: {response.status_code}")
            return False

    except Exception as e:
        logger.error(f"❌ Exception during verification: {str(e)}")
        return False

def main():
    logger.info("🚀 VALE LIQUIDITY BRIDGE VAULT CREATION")
    logger.info(f"⏰ Started at: {datetime.now()}")
    logger.info("=" * 80)

    result = create_vale_liquidity_bridge_vault()

    if result["success"]:
        time.sleep(2)
        if verify_vault_exists():
            logger.info("\n✅ VALE VAULT CREATION COMPLETE")
            logger.info("   Ready for card pairing operations")
        else:
            logger.warning("\n⚠️ VALE VAULT CREATED BUT VERIFICATION FAILED")
            logger.warning("   Proceeding with card pairing may fail")
    else:
        logger.error("\n❌ VALE VAULT CREATION FAILED")
        logger.error("   Cannot proceed with card pairing")
        return False

    return result["success"]

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
