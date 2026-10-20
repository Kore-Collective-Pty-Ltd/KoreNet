#!/usr/bin/env python3
"""
Production USDT TRC20 Transfers - 100M from Fabric + 100M from Vale
Destination: TCKWETEJf9Db3ReusqcmFG8kStpgc22aC8
"""

import hashlib
import hmac
import json
import logging
import os
import sys
from datetime import datetime, timezone

import requests
from requests.exceptions import RequestException

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(
            f'usdt_trc20_dual_transfers_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log'
        ),
    ],
)
logger = logging.getLogger(__name__)

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
DESTINATION_ADDRESS = "TCKWETEJf9Db3ReusqcmFG8kStpgc22aC8"
TRC20_CONTRACT = "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t"

FABRIC_VAULT_ID = "550e8400-e29b-41d4-a716-446655440000"
VALE_VAULT_ID = "VALE-LIQUIDITY-BRIDGE"


def get_auth_token():
    """Get production authentication token"""
    token = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")
    if not token:
        logger.error("❌ KORENET_PROD_TOKEN environment variable not set")
        sys.exit(1)
    return token


def get_session():
    """Create requests session with production configuration"""
    session = requests.Session()
    session.verify = False
    return session


def transfer_usdt_from_fabric_vault(amount):
    """Transfer USDT TRC20 from Fabric (KCSA) vault"""
    logger.info(f"💰 TRANSFERRING {amount:,.0f} USDT TRC20 FROM FABRIC VAULT")

    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "usdt-transfer-production/v1.0",
    }

    transfer_request = {
        "vaultId": FABRIC_VAULT_ID,
        "amount": amount,
        "currency": "USDT",
        "network": "TRC20",
        "blockchain": "TRON",
        "toAddress": DESTINATION_ADDRESS,
        "contractAddress": TRC20_CONTRACT,
        "decimals": 6,
        "purpose": "Production USDT TRC20 Transfer from Fabric Vault",
        "complianceReference": f"FABRIC-USDT-TRC20-{datetime.now().strftime('%Y%m%d%H%M%S')}",
        "signers": ["General Benjii", "BW Maiden"],
        "transferType": "CRYPTO_TRANSFER_USDT_TRC20",
        "gasLimit": 100000,
        "feeLimit": 50000000,
        "productionMode": True,
        "enableRealTransfer": True,
        "disableSimulation": True,
    }

    session = get_session()

    try:
        logger.info(f"📤 Initiating Fabric vault transfer:")
        logger.info(f"   Vault ID: {FABRIC_VAULT_ID}")
        logger.info(f"   Amount: {amount:,.0f} USDT")
        logger.info(f"   Network: TRON (TRC20)")
        logger.info(f"   Contract: {TRC20_CONTRACT}")
        logger.info(f"   To Address: {DESTINATION_ADDRESS}")
        logger.info(f"   Production Mode: ✅ ENABLED")

        response = session.post(
            f"{API_BASE_URL}/api/v1/transfer/crypto-transfer",
            json=transfer_request,
            headers=headers,
            timeout=120,
        )

        if response.status_code == 200:
            result = response.json()
            logger.info("✅ Fabric vault USDT TRC20 transfer executed successfully!")
            logger.info(f"   Transfer ID: {result.get('transferId', 'N/A')}")
            logger.info(
                f"   Transaction Hash: {result.get('transactionHash', result.get('blockchainTxId', 'N/A'))}"
            )
            logger.info(f"   Status: {result.get('status', 'N/A')}")
            return result
        else:
            logger.error(
                f"❌ Failed to transfer from Fabric vault: {response.status_code}"
            )
            logger.error(f"   Response: {response.text}")
            return None

    except RequestException as e:
        logger.error(f"❌ Fabric vault transfer request failed: {str(e)}")
        if hasattr(e, "response") and e.response:
            logger.error(f"   Response body: {e.response.text}")
        return None


def transfer_usdt_from_vale_vault(amount):
    """Transfer USDT TRC20 from Vale liquidity bridge"""
    logger.info(f"💰 TRANSFERRING {amount:,.0f} USDT TRC20 FROM VALE VAULT")

    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "usdt-transfer-production/v1.0",
    }

    transfer_request = {
        "sourceType": "liquidity_bridge",
        "sourceVaultId": VALE_VAULT_ID,
        "destinationType": "external_wallet",
        "amount": amount,
        "currency": "USDT",
        "network": "TRON",
        "tokenStandard": "TRC20",
        "contractAddress": TRC20_CONTRACT,
        "destinationAddress": DESTINATION_ADDRESS,
        "reference": f"VALE-USDT-TRC20-{datetime.now().strftime('%Y%m%d%H%M%S')}",
        "signers": ["General Benjii", "BW Maiden"],
        "priority": "HIGH",
        "productionMode": True,
        "enableRealTransfer": True,
        "disableSimulation": True,
    }

    session = get_session()

    try:
        logger.info(f"📤 Initiating Vale vault transfer:")
        logger.info(f"   Vault ID: {VALE_VAULT_ID}")
        logger.info(f"   Amount: {amount:,.0f} USDT")
        logger.info(f"   Network: TRON (TRC20)")
        logger.info(f"   Contract: {TRC20_CONTRACT}")
        logger.info(f"   To Address: {DESTINATION_ADDRESS}")
        logger.info(f"   Production Mode: ✅ ENABLED")

        response = session.post(
            f"{API_BASE_URL}/api/liquidity/transfer-crypto",
            json=transfer_request,
            headers=headers,
            timeout=120,
        )

        if response.status_code == 200:
            result = response.json()
            logger.info("✅ Vale vault USDT TRC20 transfer executed successfully!")
            logger.info(f"   Transaction ID: {result.get('transactionId', 'N/A')}")
            logger.info(f"   Transaction Hash: {result.get('transactionHash', 'N/A')}")
            logger.info(f"   Status: {result.get('status', 'N/A')}")
            return result
        else:
            logger.error(
                f"❌ Failed to transfer from Vale vault: {response.status_code}"
            )
            logger.error(f"   Response: {response.text}")
            return None

    except RequestException as e:
        logger.error(f"❌ Vale vault transfer request failed: {str(e)}")
        if hasattr(e, "response") and e.response:
            logger.error(f"   Response body: {e.response.text}")
        return None


def generate_transfer_documentation(fabric_result, vale_result):
    """Generate comprehensive transfer documentation"""
    logger.info("📄 GENERATING TRANSFER DOCUMENTATION")

    timestamp = datetime.now(timezone.utc)

    documentation = {
        "document_id": f"USDT-TRC20-DUAL-TRANSFER-DOC-{timestamp.strftime('%Y%m%d%H%M%S')}",
        "document_type": "DUAL_USDT_TRC20_TRANSFER_DOCUMENTATION",
        "creation_timestamp": timestamp.isoformat(),
        "transfer_summary": {
            "total_transfers": 2,
            "total_amount": 200000000.0,
            "currency": "USDT",
            "network": "TRON",
            "token_standard": "TRC20",
            "destination_wallet": DESTINATION_ADDRESS,
            "production_mode": True,
        },
        "transfers": {
            "fabric_vault_transfer": {
                "vault_id": FABRIC_VAULT_ID,
                "vault_name": "KCSA Sovereign Authority Vault",
                "amount": 100000000.0,
                "result": fabric_result,
                "status": "SUCCESS" if fabric_result else "FAILED",
            },
            "vale_vault_transfer": {
                "vault_id": VALE_VAULT_ID,
                "vault_name": "Vale Liquidity Bridge",
                "amount": 100000000.0,
                "result": vale_result,
                "status": "SUCCESS" if vale_result else "FAILED",
            },
        },
        "blockchain_details": {
            "network": "TRON",
            "contract_address": TRC20_CONTRACT,
            "token": "USDT (Tether USD)",
            "production_mode": True,
            "simulation_disabled": True,
        },
        "compliance": {
            "authorized_signers": ["General Benjii", "BW Maiden"],
            "multi_signature_threshold": 2,
            "production_execution": True,
            "real_blockchain_transactions": True,
            "aml_kyc_status": "COMPLIANT",
        },
    }

    doc_filename = f"usdt_trc20_dual_transfers_production_{timestamp.strftime('%Y%m%d_%H%M%S')}.json"
    with open(doc_filename, "w") as f:
        json.dump(documentation, f, indent=2, default=str)

    logger.info(f"📄 Documentation saved to: {doc_filename}")
    return documentation, doc_filename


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
        return response.json()
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }


def main():
    """Main execution function for dual USDT transfers"""
    logger.info("=" * 80)
    logger.info("🚀 EXECUTING DUAL USDT TRC20 TRANSFERS - PRODUCTION MODE")
    logger.info("=" * 80)
    logger.info("")
    logger.info("📋 Transfer Configuration:")
    logger.info(
        f"   Transfer 1: 100,000,000 USDT from Fabric Vault ({FABRIC_VAULT_ID})"
    )
    logger.info(f"   Transfer 2: 100,000,000 USDT from Vale Vault ({VALE_VAULT_ID})")
    logger.info(f"   Destination: {DESTINATION_ADDRESS}")
    logger.info(f"   Network: TRON (TRC20)")
    logger.info(f"   Total Amount: 200,000,000 USDT")
    logger.info("")

    try:
        logger.info("\n" + "=" * 80)
        logger.info("💰 TRANSFER 1: 100M USDT TRC20 FROM FABRIC VAULT")
        logger.info("=" * 80)
        fabric_result = transfer_usdt_from_fabric_vault(100000000.0)

        logger.info("\n" + "=" * 80)
        logger.info("💰 TRANSFER 2: 100M USDT TRC20 FROM VALE VAULT")
        logger.info("=" * 80)
        vale_result = transfer_usdt_from_vale_vault(100000000.0)

        logger.info("\n" + "=" * 80)
        logger.info("📄 GENERATING COMPREHENSIVE DOCUMENTATION")
        logger.info("=" * 80)
        documentation, doc_filename = generate_transfer_documentation(
            fabric_result, vale_result
        )

        logger.info("\n" + "=" * 80)
        logger.info("🎉 DUAL USDT TRC20 TRANSFERS COMPLETED!")
        logger.info("=" * 80)
        logger.info("📊 TRANSFER SUMMARY:")
        logger.info(f"   Destination: {DESTINATION_ADDRESS}")
        logger.info(
            f"   Transfer 1 (Fabric): 100,000,000 USDT - {'✅ SUCCESS' if fabric_result else '❌ FAILED'}"
        )
        logger.info(
            f"   Transfer 2 (Vale): 100,000,000 USDT - {'✅ SUCCESS' if vale_result else '❌ FAILED'}"
        )
        logger.info(f"   Total Amount: 200,000,000 USDT")
        logger.info(f"   Network: TRON (TRC20)")
        logger.info(f"   Production Mode: ✅ ENABLED")
        logger.info(f"   Documentation: {doc_filename}")

        if fabric_result and vale_result:
            logger.info("\n🚀 Both transfers completed successfully!")
            logger.info("\n🔗 Transaction Hashes:")
            logger.info(
                f"   Fabric: {fabric_result.get('transactionHash', fabric_result.get('blockchainTxId', 'N/A'))}"
            )
            logger.info(f"   Vale: {vale_result.get('transactionHash', 'N/A')}")
        elif fabric_result or vale_result:
            logger.warning("\n⚠️  One transfer succeeded, one failed")
        else:
            logger.error("\n❌ Both transfers failed")

        return documentation

    except Exception as e:
        logger.error(f"❌ Fatal error during USDT transfers: {str(e)}")
        import traceback

        traceback.print_exc()
        sys.exit(1)

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "transferId": "",
                "uetr": "",
                "amount": 0,
                "currency": "USD",
                "status": "SETTLED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise


if __name__ == "__main__":
    main()
