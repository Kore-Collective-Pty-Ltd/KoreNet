#!/usr/bin/env python3

import os
import sys
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

retry_strategy = Retry(
    total=3,
    backoff_factor=1,
    status_forcelist=[408, 502, 503, 504]
)

VAULT_URL = os.getenv("VAULT_URL", "https://vault.korenet.cloud/qpm/v3/escrow")
SETTLEMENT_URL = os.getenv("SETTLEMENT_URL", "https://settlement.korenet.cloud/api/rtgs")

def get_auth_token():
    """Retrieve production token with better error handling"""
    token = os.getenv("KORENET_PROD_TOKEN")
    if not token:
        logger.error("Missing KORENET_PROD_TOKEN environment variable")
        logger.info("To obtain token, run:")
        logger.info("export KORENET_PROD_TOKEN=$(vault login -method=ldap username=your_user -format=json | jq -r '.auth.client_token')")
        sys.exit(1)
    return token

def release_escrow():
    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "X-KoreNet-Client": "escrow-release/v1.2",
        "Content-Type": "application/json"
    }
    
    payload = {
        "amount": 500000,
        "currency": "USD",
        "source": "4one7-movement-escrow",
        "destination": {
            "bank_code": "CBAFUGKA",
            "account": "206408200023",
            "beneficiary": "Moses Ediomu"
        },
        "reference": "4ONE7-UGANDA-RTGS-20250810"
    }

    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry_strategy))

    try:
        logger.info(f"Initiating transfer to {VAULT_URL}")
        response = session.post(
            VAULT_URL,
            json=payload,
            headers=headers,
            timeout=45
        )
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        logger.error(f"Request failed: {str(e)}")
        if hasattr(e, 'response') and e.response:
            logger.error(f"Response body: {e.response.text}")
        raise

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
