#!/usr/bin/env python3

import hashlib
import hmac
import logging
import os
import sys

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


def get_auth_token():
    """Retrieve production token with better error handling"""
    token = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))
    if not token:
        logger.error("Missing KORENET_PROD_TOKEN environment variable")
        logger.info("To obtain token, run:")
        logger.info(
            "export KORENET_PROD_TOKEN=$(vault login -method=ldap username=your_user -format=json | jq -r '.auth.client_token')"
        )
        sys.exit(1)
    return token


def release_escrow():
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
    }

    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry_strategy))

    try:
        logger.info(f"Initiating transfer to {VAULT_URL}")
        response = session.post(VAULT_URL, json=payload, headers=headers, timeout=45)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        logger.error(f"Request failed: {str(e)}")
        if hasattr(e, "response") and e.response:
            logger.error(f"Response body: {e.response.text}")
        raise


def submit_to_production_rail(payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER")
    if not jwt_token:
        raise RuntimeError(
            "JWT_BEARER environment variable is required for production rail submission"
        )
    lick_key = os.getenv("JWT_SECRET", "")
    if not lick_key:
        raise RuntimeError(
            "JWT_SECRET environment variable is required for LICK signature generation"
        )
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(
        lick_key.encode(), canonical.encode(), hashlib.sha256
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
    return response.json()


if __name__ == "__main__":
    try:
        logger.info("Initiating $500K RTGS transfer...")
        result = release_escrow()
        logger.info(f"✅ Success: {result['transaction_id']}")
        logger.info(f"SWIFT Reference: {result['swift_ack']}")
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
