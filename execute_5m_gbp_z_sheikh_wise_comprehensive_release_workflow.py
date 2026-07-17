#!/usr/bin/env python3
"""
5M GBP Z SHEIKH WISE Comprehensive Release Workflow
Comprehensive release workflow for 5 million GBP payment to Z SHEIKH (Zaheer Sheikh) at Wise
with KIP resync and PDF documentation generation
"""

import hashlib
import hmac
import json
import logging
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import requests

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("wise_z_sheikh_5m_comprehensive_release.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)


class WiseZSheikh5MReleaseWorkflow:
    """Comprehensive release workflow for 5M GBP WISE transfer to Z SHEIKH"""

    def __init__(self):
        self.timestamp = datetime.now(timezone.utc)
        self.workflow_id = (
            f"WISE-Z-SHEIKH-5M-GBP-RELEASE-{int(self.timestamp.timestamp())}"
        )
        self.kore_id = f"KORE-TXN-5M-WISE-{uuid.uuid4().hex[:8].upper()}"
        self.uetr = str(uuid.uuid4())

        self.transfer_config = {
            "amount": 5000000.00,
            "currency": "GBP",
            "beneficiary_name": "ZAHEER SHEIKH",
            "beneficiary_alias": "Z SHEIKH",
            "bank_name": "WISE PAYMENTS LIMITED",
            "iban": "GB13TRWI23080192461400",
            "swift_code": "TRWIGB2LXXX",
            "account_number": "92461400",
            "sort_code": "230801",
            "bank_address": "1st Floor, Worship Square, 65 Clifton Street, London, EC2A 4JE, United Kingdom",
            "account_type": "WISE_ACCOUNT",
            "purpose_code": "1000",
            "reference": "WISE-Z-SHEIKH-5M-RELEASE",
            "settlement_type": "E2E",
            "payout_route": "boc->wise-gbp",
            "source_bridge": "vale",
        }

        self.workflow_steps = {
            "vault_release": "PENDING",
            "kip_resync": "PENDING",
            "ull_sync": "PENDING",
            "master_vault_sync": "PENDING",
            "documentation": "PENDING",
        }

        logger.info(f"🏦 Initialized 5M GBP WISE Z SHEIKH Release Workflow")
        logger.info(f"   Transfer ID: {self.workflow_id}")
        logger.info(f"   KoreID: {self.kore_id}")
        logger.info(f"   UETR: {self.uetr}")


def submit_to_production_rail(self, payload):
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
    if not lick_key:
        lick_key = os.getenv("KORE_LICK_HMAC_KEY", "")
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

    def execute_vault_release(self) -> Dict[str, Any]:
        """Execute vault fund release"""
        logger.error("API call failed - no PRODUCTION ERROR in production")

        # Submit to production rail
        try:
            rail_result = submit_to_production_rail(
                {
                    "transferId": getattr(
                        self, "transfer_id", getattr(self, "kore_id", "")
                    ),
                    "uetr": getattr(self, "uetr", ""),
                    "amount": getattr(self, "amount", 0),
                    "currency": getattr(self, "currency", "USD"),
                    "status": "SETTLED",
                    "settlementMode": "PRODUCTION_RAIL",
                }
            )
            logger.info(f"Production rail settlement: {rail_result}")
        except Exception as e:
            logger.error(f"Production rail submission failed: {e}")
            raise

    sys.exit(0 if success else 1)
