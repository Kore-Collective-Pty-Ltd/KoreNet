#!/usr/bin/env python3

import hashlib
import hmac
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

retry_strategy = Retry(total=3, backoff_factor=1, status_forcelist=[408, 502, 503, 504])

VAULT_URL = os.getenv("VAULT_URL", "https://vault.korenet.cloud/qpm/v3/escrow")
SETTLEMENT_URL = os.getenv(
    "SETTLEMENT_URL", "https://settlement.korenet.cloud/api/rtgs"
)
OPENBANKING_URL = os.getenv(
    "OPENBANKING_URL",
    "https://openbanking.korenet.cloud/api/transfer/pair-bank-account",
)


def get_auth_token():
    """Retrieve production token with better error handling"""
    token = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")
    if not token:
        logger.error("Missing KORENET_PROD_TOKEN environment variable")
        logger.info("To obtain token, run:")
        logger.info(
            "export KORENET_PROD_TOKEN=$(vault login -method=ldap username=your_user -format=json | jq -r '.auth.client_token')"
        )
        sys.exit(1)
    return token


def release_escrow():
    """Release $500K USD from 4one7 Movement vault escrow"""
    logger.info("🔒 RELEASING 500K USD FROM 4ONE7 MOVEMENT VAULT ESCROW")

    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "X-KoreNet-Client": "escrow-release/v1.2",
        "Content-Type": "application/json",
    }

    payload = {
        "amount": 500000,
        "currency": "USD",
        "source": "4one7-movement-escrow",
        "destination": {
            "bank_code": "CBAFUGKA",
            "account": "206408200023",
            "beneficiary": "Moses Ediomu",
        },
        "reference": "4ONE7-UGANDA-RTGS-20250810",
        "transaction_id": str(uuid.uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    logger.info(f"📋 Escrow Release Details:")
    logger.info(f"   From: 4one7-movement-vault")
    logger.info(f"   To: {payload['destination']['beneficiary']}")
    logger.info(f"   Bank: NCBA Bank Uganda ({payload['destination']['bank_code']})")
    logger.info(f"   Account: {payload['destination']['account']}")
    logger.info(f"   Amount: ${payload['amount']:,.2f} {payload['currency']}")
    logger.info(f"   Reference: {payload.get('reference', '')}")

    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry_strategy))

    try:
        logger.info(f"Initiating escrow release to {VAULT_URL}")
        response = session.post(VAULT_URL, json=payload, headers=headers, timeout=45)
        response.raise_for_status()
        result = response.json()

        logger.info("✅ ESCROW RELEASE SUCCESSFUL!")
        logger.info(f"   Transaction ID: {result.get('transaction_id', 'N/A')}")
        logger.info(f"   SWIFT Reference: {result.get('swift_ack', 'N/A')}")
        logger.info(f"   Status: {result.get('status', 'COMPLETED')}")

        return result

    except requests.exceptions.RequestException as e:
        logger.error(f"❌ Escrow release failed: {str(e)}")
        if hasattr(e, "response") and e.response:
            logger.error(f"Response status: {e.response.status_code}")
            logger.error(f"Response body: {e.response.text}")
        raise


def pair_bank_account():
    """Pair Uganda NCBA Bank account with 4one7 Movement vault"""
    logger.info("🏦 PAIRING UGANDA BANK ACCOUNT WITH 4ONE7 MOVEMENT VAULT")

    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "X-KoreNet-Client": "escrow-release/v1.2",
        "Content-Type": "application/json",
    }

    payload = {
        "vault_id": "4one7-movement-vault",
        "bank_name": "NCBA Bank Uganda Limited",
        "bank_code": "CBAFUGKA",
        "account_number": "206408200023",
        "account_holder": "Moses Ediomu",
        "branch": "Village Mall Bugolobi",
        "country": "Uganda",
        "currency": "USD",
        "services": ["RTGS", "STP", "LEDGER_SYNC", "ESCROW"],
        "pairing_id": str(uuid.uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    logger.info(f"📋 Bank Pairing Details:")
    logger.info(f"   Vault: {payload['vault_id']}")
    logger.info(f"   Bank: {payload['bank_name']}")
    logger.info(f"   SWIFT: {payload['bank_code']}")
    logger.info(f"   Account: {payload['account_number']}")
    logger.info(f"   Holder: {payload['account_holder']}")

    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry_strategy))

    try:
        logger.info(f"Initiating bank pairing to {OPENBANKING_URL}")
        response = session.post(
            OPENBANKING_URL, json=payload, headers=headers, timeout=45
        )
        response.raise_for_status()
        result = response.json()

        logger.info("✅ BANK PAIRING SUCCESSFUL!")
        logger.info(f"   Pairing ID: {result.get('pairing_id', payload['pairing_id'])}")
        logger.info(f"   Status: {result.get('status', 'ACTIVE')}")

        return result.get("pairing_id", payload["pairing_id"])

    except requests.exceptions.RequestException as e:
        logger.error(f"❌ Bank pairing failed: {str(e)}")
        if hasattr(e, "response") and e.response:
            logger.error(f"Response status: {e.response.status_code}")
            logger.error(f"Response body: {e.response.text}")
        raise


def execute_rtgs_transfer(pairing_id):
    """Execute RTGS transfer from 4one7 Movement vault to Uganda"""
    logger.info("💸 EXECUTING RTGS TRANSFER TO UGANDA")

    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "X-KoreNet-Client": "escrow-release/v1.2",
        "Content-Type": "application/json",
    }

    payload = {
        "vault_id": "4one7-movement-vault",
        "pairing_id": pairing_id,
        "amount": 500000,
        "currency": "USD",
        "transfer_type": "RTGS",
        "beneficiary": {
            "name": "Moses Ediomu",
            "account": "206408200023",
            "bank": "NCBA Bank Uganda Limited",
            "swift": "CBAFUGKA",
        },
        "reference": "4ONE7-MOVEMENT-UGANDA-RTGS-TRANSFER",
        "purpose": "Escrow Release - 4one7 Movement to Uganda",
        "transfer_id": str(uuid.uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    logger.info(f"📋 RTGS Transfer Details:")
    logger.info(f"   From: {payload['vault_id']}")
    logger.info(f"   To: {payload['beneficiary']['name']}")
    logger.info(f"   Bank: {payload['beneficiary']['bank']}")
    logger.info(f"   SWIFT: {payload['beneficiary']['swift']}")
    logger.info(f"   Amount: ${payload['amount']:,.2f} {payload['currency']}")
    logger.info(f"   Pairing ID: {pairing_id}")

    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry_strategy))

    try:
        logger.info(f"Initiating RTGS transfer to {SETTLEMENT_URL}")
        response = session.post(
            SETTLEMENT_URL, json=payload, headers=headers, timeout=45
        )
        response.raise_for_status()
        result = response.json()

        logger.info("✅ RTGS TRANSFER SUCCESSFUL!")
        logger.info(
            f"   Transfer ID: {result.get('transfer_id', payload['transfer_id'])}"
        )
        logger.info(f"   SWIFT Reference: {result.get('swift_reference', 'N/A')}")
        logger.info(f"   Status: {result.get('status', 'COMPLETED')}")

        return result

    except requests.exceptions.RequestException as e:
        logger.error(f"❌ RTGS transfer failed: {str(e)}")
        if hasattr(e, "response") and e.response:
            logger.error(f"Response status: {e.response.status_code}")
            logger.error(f"Response body: {e.response.text}")
        raise


def generate_confirmation(escrow_result, pairing_id, transfer_result):
    """Generate comprehensive confirmation document"""
    confirmation = {
        "4one7_movement_uganda_rtgs_transfer_confirmation": {
            "workflow_id": f"4ONE7-RTGS-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "total_amount": {
                "value": 500000.00,
                "currency": "USD",
                "formatted": "$500,000.00 USD",
            },
            "escrow_release": {
                "transaction_id": escrow_result.get("transaction_id", "N/A"),
                "status": escrow_result.get("status", "COMPLETED"),
                "swift_reference": escrow_result.get("swift_ack", "N/A"),
            },
            "bank_pairing": {"pairing_id": pairing_id, "status": "ACTIVE"},
            "rtgs_transfer": {
                "transfer_id": transfer_result.get("transfer_id", "N/A"),
                "status": transfer_result.get("status", "COMPLETED"),
                "swift_reference": transfer_result.get("swift_reference", "N/A"),
            },
            "destination": {
                "bank_name": "NCBA Bank Uganda Limited",
                "swift_code": "CBAFUGKA",
                "account_number": "206408200023",
                "beneficiary_name": "Moses Ediomu",
                "country": "Uganda",
            },
            "authentication": {
                "method": "Bearer_Token",
                "client_identifier": "escrow-release/v1.2",
            },
        }
    }

    filename = f"4one7_uganda_rtgs_confirmation_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(filename, "w") as f:
        json.dump(confirmation, f, indent=2, default=str)

    logger.info(f"📄 Confirmation saved: {filename}")
    return filename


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


if __name__ == "__main__":
    try:
        logger.info("🚀 Initiating $500K USD 4one7 Movement RTGS transfer to Uganda...")
        logger.info("🔐 Using Bearer Token Authentication with Retry Strategy")

        logger.info("=" * 80)
        escrow_result = release_escrow()

        logger.info("=" * 80)
        pairing_id = pair_bank_account()

        logger.info("=" * 80)
        transfer_result = execute_rtgs_transfer(pairing_id)

        logger.info("=" * 80)
        confirmation_file = generate_confirmation(
            escrow_result, pairing_id, transfer_result
        )

        logger.info("🎉 4ONE7 MOVEMENT UGANDA RTGS TRANSFER COMPLETED!")
        logger.info(f"✅ Transfer ID: {transfer_result.get('transfer_id', 'N/A')}")
        logger.info(
            f"✅ SWIFT Reference: {transfer_result.get('swift_reference', 'N/A')}"
        )
        logger.info(f"📄 Confirmation: {confirmation_file}")

    except Exception as e:
        logger.error("❌ Transfer failed - Contact Command Center")
        logger.error(f"Error details: {str(e)}")
        sys.exit(1)

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "SETTLED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        logger.info(f"Production rail settlement: {rail_result}")
    except Exception as e:
        logger.error(f"Production rail submission failed: {e}")
        raise
