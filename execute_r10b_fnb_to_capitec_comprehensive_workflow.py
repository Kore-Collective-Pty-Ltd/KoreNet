#!/usr/bin/env python3
"""
Execute R10B FNB to Capitec transfer with T+0 KIP settlement and account reactivation
Comprehensive workflow including LICK authentication, ULL broadcast, and regulatory compliance
"""

import datetime
import hashlib
import hmac
import json
import logging
import os
import subprocess
import uuid
from typing import Any, Dict, List

import requests
from requests.exceptions import RequestException

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class R10BFNBToCapitecWorkflow:
    def __init__(self):
        self.api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
        self.grpc_endpoint = os.getenv("GRPC_ENDPOINT", "4.236.240.87:80")
        self.user_email = "bryan@korechain.cloud"
        self.source_account = "63065703960"
        self.source_vault_id = "FNB-ZAR-Vault-63065703960"
        self.destination_account = "1051447178"
        self.reactivation_account = "1560706447"
        self.transfer_amount = 10000000000.00
        self.currency = "ZAR"

        self.capitec_details = {
            "accountNumber": "1051447178",
            "accountHolder": "NKEZA TRADING AND PROJ",
            "bankName": "Capitec Bank",
            "swiftCode": "CABLZAJJ",
            "branchCode": "470010",
            "accountType": "Business",
        }

        self.reactivation_details = {
            "accountNumber": "1560706447",
            "accountHolder": "bryan@korechain.cloud",
            "bankName": "Capitec Bank",
            "swiftCode": "CABLZAJJ",
            "branchCode": "470010",
            "accountType": "Personal",
        }

    def generate_kore_id(self) -> str:
        return f"KORE-{datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d%H%M%S')}-R10B"

    def generate_uetr(self) -> str:
        """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
        return str(uuid.uuid4())

    def generate_lick_signature(self, body: str, timestamp: str) -> str:
        """Generate LICK HMAC signature using Azure Key Vault secret"""
        try:
            lick_key = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
            if not lick_key:
                logger.warning("LICK key not found in environment, using fallback")
                raise RuntimeError(
                    "[PRODUCTION ENFORCEMENT] KORE_LICK_HMAC_KEY is required. No fallback signatures allowed."
                )

            canonical_string = f"{body}\n{timestamp}"
            signature = hmac.new(
                lick_key.encode("utf-8"),
                canonical_string.encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
            return signature
        except Exception as e:
            logger.error(f"Failed to generate LICK signature: {e}")
            raise RuntimeError(
                "[PRODUCTION ENFORCEMENT] KORE_LICK_HMAC_KEY is required. No fallback signatures allowed."
            )

    def get_auth_headers(self, payload: Dict[str, Any] = None) -> Dict[str, str]:
        """Generate authentication headers with LICK signature"""
        headers = {
            "Content-Type": "application/json",
            "X-KoreNet-Client": "r10b-transfer/v1.0",
            "User-Agent": "KoreNet-R10B-Transfer/1.0",
        }

        jwt_token = os.getenv(
            "JWT_BEARER", os.getenv("KORENET_PROD_TOKEN", "")
        ) or os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))
        if jwt_token:
            headers["Authorization"] = f"Bearer {jwt_token}"

        if payload is not None:
            timestamp = str(int(datetime.datetime.now().timestamp()))
            body = json.dumps(payload, separators=(",", ":"))
            signature = self.generate_lick_signature(body, timestamp)

            headers.update(
                {
                    "x-lick-ts": timestamp,
                    "x-lick-sig": signature,
                    "x-sentinel-trace": str(uuid.uuid4()),
                    "x-krpt-route": "r10b-transfer",
                    "idempotency_key": str(uuid.uuid4()),
                    "audit_tags": "R10B,CAPITEC,T+0,KIP",
                }
            )

        return headers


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
        raise RuntimeError(
            "LICK HMAC key unavailable from sovereign shim. Refusing to sign."
        )
    if not lick_key:
        lick_key = os.getenv("KORE_LICK_HMAC_KEY", "")
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(lick_key, canonical.encode(), hashlib.sha256).hexdigest()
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

    def execute_comprehensive_workflow(self) -> Dict[str, Any]:
        """Execute the complete R10B transfer and reactivation workflow"""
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

    exit(0 if success else 1)
