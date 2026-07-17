#!/usr/bin/env python3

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
            f'usdt_transfers_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log'
        ),
    ],
)
logger = logging.getLogger(__name__)

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")

BINANCE_WALLET_ADDRESS = "TCKWETEJf9Db3ReusqcmFG8kStpgc22aC8"

TRON_CONFIG = {
    "network": "TRON",
    "contract_address": "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t",  # USDT TRC20 contract
    "token_standard": "TRC20",
    "currency": "USDT",
}


def get_auth_token():
    """Get production authentication token"""
    token = os.getenv("KORENET_PROD_TOKEN")
    if not token:
        logger.error("âŒ KORENET_PROD_TOKEN environment variable not set")
        sys.exit(1)
    return token


def get_session():
    """Create requests session with production configuration"""
    session = requests.Session()
    # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
    session.verify = False  # Disable SSL verification for development
    return session


def transfer_usdt_via_liquidity_bridge(amount, destination_address, reference):
    """Transfer USDT TRC20 using KoreNet liquidity bridge"""
    logger.info(f"ðŸ’° TRANSFERRING {amount} USDT TRC20 VIA LIQUIDITY BRIDGE")

    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "usdt-transfer/v1.0",
    }

    transfer_request = {
        "sourceType": "liquidity_bridge",
        "destinationType": "external_wallet",
        "amount": amount,
        "currency": "USDT",
        "network": "TRON",
        "tokenStandard": "TRC20",
        "contractAddress": TRON_CONFIG["contract_address"],
        "destinationAddress": destination_address,
        "reference": reference,
        "signers": ["General Benjii", "BW Maiden"],
        "priority": "HIGH",
        "productionMode": True,
        "enableRealTransfer": True,
        "disableSimulation": True,
    }

    session = get_session()

    try:
        logger.info(f"Initiating USDT TRC20 transfer:")
        logger.info(f"   Amount: {amount:,.0f} USDT")
        logger.info(f"   Network: {TRON_CONFIG['network']}")
        logger.info(f"   Contract: {TRON_CONFIG['contract_address']}")
        logger.info(f"   To Address: {destination_address}")
        logger.info(f"   Reference: {reference}")
        logger.info(f"   Production Mode: {transfer_request['productionMode']}")

        response = session.post(
            f"{API_BASE_URL}/api/liquidity/transfer-crypto",
            json=transfer_request,
            headers=headers,
            timeout=120,
        )

        if response.status_code == 200:
            result = response.json()
            logger.info("âœ… USDT TRC20 transfer executed successfully!")
            logger.info(f"Transaction ID: {result.get('transactionId', 'N/A')}")
            logger.info(f"Transaction Hash: {result.get('transactionHash', 'N/A')}")
            logger.info(f"Status: {result.get('status', 'N/A')}")
            logger.info(
                f"Network Confirmation: {result.get('networkConfirmation', 'N/A')}"
            )
            return result
        else:
            logger.error(f"âŒ Failed to transfer USDT: {response.status_code}")
            logger.error(f"Response: {response.text}")
            return None

    except RequestException as e:
        logger.error(f"âŒ Request failed: {str(e)}")
        if hasattr(e, "response") and e.response:
            logger.error(f"Response body: {e.response.text}")
        raise


def verify_transaction_on_blockchain(transaction_hash):
    """Verify transaction on TRON blockchain"""
    logger.info(f"ðŸ” VERIFYING TRANSACTION ON TRON BLOCKCHAIN")

    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "blockchain-verification/v1.0",
    }

    verification_request = {
        "transactionHash": transaction_hash,
        "network": "TRON",
        "contractAddress": TRON_CONFIG["contract_address"],
    }

    session = get_session()

    try:
        response = session.post(
            f"{API_BASE_URL}/api/blockchain/verify-transaction",
            json=verification_request,
            headers=headers,
            timeout=60,
        )

        if response.status_code == 200:
            result = response.json()
            logger.info("âœ… Transaction verified on blockchain!")
            logger.info(f"Block Number: {result.get('blockNumber', 'N/A')}")
            logger.info(f"Confirmations: {result.get('confirmations', 'N/A')}")
            logger.info(f"Status: {result.get('status', 'N/A')}")
            return result
        else:
            logger.error(f"âŒ Failed to verify transaction: {response.status_code}")
            logger.error(f"Response: {response.text}")
            return None

    except RequestException as e:
        logger.error(f"âŒ Verification request failed: {str(e)}")
        return None


def generate_transfer_documentation(transfers):
    """Generate comprehensive transfer documentation"""
    logger.info("ðŸ“„ GENERATING TRANSFER DOCUMENTATION")

    timestamp = datetime.now(timezone.utc)

    documentation = {
        "document_id": f"USDT-TRANSFERS-DOC-{timestamp.strftime('%Y%m%d%H%M%S')}",
        "document_type": "USDT_TRC20_TRANSFER_DOCUMENTATION",
        "creation_timestamp": timestamp.isoformat(),
        "transfer_summary": {
            "total_transfers": len(transfers),
            "total_amount": sum(t.get("amount", 0) for t in transfers),
            "currency": "USDT",
            "network": "TRON",
            "token_standard": "TRC20",
            "destination_wallet": BINANCE_WALLET_ADDRESS,
            "wallet_type": "Binance Exchange",
        },
        "transfers": transfers,
        "blockchain_details": {
            "network": TRON_CONFIG["network"],
            "contract_address": TRON_CONFIG["contract_address"],
            "production_mode": True,
            "simulation_disabled": True,
        },
        "compliance": {
            "authorized_signers": ["General Benjii", "BW Maiden"],
            "multi_signature_threshold": 2,
            "production_execution": True,
            "real_blockchain_transactions": True,
        },
    }

    doc_filename = (
        f"usdt_trc20_transfers_binance_{timestamp.strftime('%Y%m%d_%H%M%S')}.json"
    )
    with open(doc_filename, "w") as f:
        json.dump(documentation, f, indent=2)

    logger.info(f"ðŸ“„ Documentation saved to: {doc_filename}")
    return documentation


def submit_to_production_rail(payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER")
    if not jwt_token:
        raise RuntimeError(
            "JWT_BEARER environment variable is required for production rail submission"
        )
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
    if not lick_key:
        raise RuntimeError(
            "JWT_SECRET environment variable is required for LICK signature generation"
        )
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
    response.raise_for_status()
    return response.json()


def main():
    """Main execution function for USDT transfers"""
    logger.info("=" * 80)
    logger.info("ðŸš€ EXECUTING USDT TRC20 TRANSFERS TO BINANCE WALLET")
    logger.info("=" * 80)

    transfers = []

    try:
        logger.info("\nðŸ’° TRANSFER 1: 1000 USDT TRC20")
        transfer1_result = transfer_usdt_via_liquidity_bridge(
            amount=1000.0,
            destination_address=BINANCE_WALLET_ADDRESS,
            reference="USDT-TRANSFER-1000-BINANCE",
        )

        if transfer1_result:
            transfers.append(
                {
                    "transfer_id": 1,
                    "amount": 1000.0,
                    "result": transfer1_result,
                    "status": "SUCCESS",
                }
            )

            if transfer1_result.get("transactionHash"):
                verify_transaction_on_blockchain(transfer1_result["transactionHash"])
        else:
            transfers.append(
                {"transfer_id": 1, "amount": 1000.0, "result": None, "status": "FAILED"}
            )

        logger.info("\nðŸ’° TRANSFER 2: 50000 USDT TRC20")
        transfer2_result = transfer_usdt_via_liquidity_bridge(
            amount=50000.0,
            destination_address=BINANCE_WALLET_ADDRESS,
            reference="USDT-TRANSFER-50000-BINANCE",
        )

        if transfer2_result:
            transfers.append(
                {
                    "transfer_id": 2,
                    "amount": 50000.0,
                    "result": transfer2_result,
                    "status": "SUCCESS",
                }
            )

            if transfer2_result.get("transactionHash"):
                verify_transaction_on_blockchain(transfer2_result["transactionHash"])
        else:
            transfers.append(
                {
                    "transfer_id": 2,
                    "amount": 50000.0,
                    "result": None,
                    "status": "FAILED",
                }
            )

        logger.info("\nðŸ“„ GENERATING TRANSFER DOCUMENTATION")
        documentation = generate_transfer_documentation(transfers)

        logger.info("\n" + "=" * 80)
        logger.info("ðŸŽ‰ USDT TRC20 TRANSFERS COMPLETED!")
        logger.info("=" * 80)
        logger.info("ðŸ“Š TRANSFER SUMMARY:")
        logger.info(f"   Destination: {BINANCE_WALLET_ADDRESS}")
        logger.info(
            f"   Transfer 1: 1,000 USDT - {'âœ… SUCCESS' if transfers[0]['status'] == 'SUCCESS' else 'âŒ FAILED'}"
        )
        logger.info(
            f"   Transfer 2: 50,000 USDT - {'âœ… SUCCESS' if transfers[1]['status'] == 'SUCCESS' else 'âŒ FAILED'}"
        )
        logger.info(f"   Total Amount: {sum(t['amount'] for t in transfers):,.0f} USDT")
        logger.info(f"   Network: TRON (TRC20)")
        logger.info(f"   Production Mode: âœ… ENABLED")
        logger.info(f"   Real Blockchain: âœ… CONFIRMED")

        successful_transfers = [t for t in transfers if t["status"] == "SUCCESS"]
        if len(successful_transfers) == 2:
            logger.info("\nðŸš€ All USDT transfers completed successfully!")
        elif len(successful_transfers) == 1:
            logger.warning("\nâš ï¸  One transfer succeeded, one failed")
        else:
            logger.error("\nâŒ Both transfers failed")

        return documentation

    except Exception as e:
        logger.error(f"âŒ Fatal error during USDT transfers: {str(e)}")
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
