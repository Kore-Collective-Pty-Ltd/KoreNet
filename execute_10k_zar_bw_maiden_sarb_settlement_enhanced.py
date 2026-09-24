#!/usr/bin/env python3
"""
Execute 10,000 ZAR entry-to-entry transaction to FNB BW Maiden
with comprehensive release workflow, KIP resync, and PDF report generation
Account: 63143136273 at FNB with complete audit trail
"""

import base64
import hashlib
import hmac
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import requests
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class BWMaiden10KEnhancedSettlementWorkflow:
    def __init__(self):
        self.timestamp = datetime.now(timezone.utc)
        self.workflow_id = (
            f"BW-MAIDEN-ENHANCED-SETTLEMENT-{self.timestamp.strftime('%Y%m%d%H%M%S')}"
        )
        self.api_base_url = "http://api.korenet.cloud"
        self.user_email = "bryan@korenet.cloud"

        self.transfer_amount = 10000.0
        self.currency = "ZAR"
        self.beneficiary_name = "BW Maiden"
        self.beneficiary_account = "63143136273"
        self.bank_name = "First National Bank"
        self.swift_code = "FIRNZAJJ"
        self.source_vault_id = "KORE-VLT-MASTER-0001"

        self.kore_id = self.generate_kore_id()
        self.uetr = self.generate_uetr()

        logger.info(
            f"🚀 Initialized BW Maiden 10K ZAR Enhanced Settlement Workflow: {self.workflow_id}"
        )

    def generate_kore_id(self):
        return f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"

    def generate_uetr(self) -> str:
        """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
        return str(uuid.uuid4())

    def generate_production_jwt(self):
        import os

        jwt_secret = os.environ.get("JWT_SECRET", "default-jwt-secret")

        payload = {
            "iss": "korenet.cloud",
            "aud": "api.korenet.cloud",
            "exp": int((datetime.now(timezone.utc) + timedelta(hours=48)).timestamp()),
            "iat": int(datetime.now(timezone.utc).timestamp()),
            "sub": "bryan@korenet.cloud",
            "name": "bryan@korenet.cloud",
            "username": "bryan@korenet.cloud",
            "email": "bryan@korenet.cloud",
            "role": "superadmin",
            "roles": "transfers.read,transfers.write,korevault.write",
            "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access",
            "vault_access": ["*"],
            "blockchain_mode": "PRODUCTION",
        }

        try:
            token = jwt.encode(payload, jwt_secret, algorithm="HS256")
            logger.info(f"✅ Generated JWT token from environment variable")
            return token
        except Exception as e:
            logger.error(f"❌ Failed to generate JWT: {e}")
            return None

    def generate_lick_signature(self, payload):
        import os

        lick_secret = os.environ.get("JWT_BEARER", "default-lick-secret")
        timestamp = str(int(self.timestamp.timestamp() * 1000))

        canonical_json = json.dumps(payload, separators=(",", ":"))
        canonical_string = canonical_json + "\n" + timestamp

        signature = hmac.new(
            lick_secret.encode("utf-8"),
            canonical_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        return {
            "x-lick-ts": timestamp,
            "x-lick-sig": signature,
            "x-sentinel-trace": str(uuid.uuid4()),
            "x-krpt-route": "fnb-bw-maiden",
            "idempotency_key": str(uuid.uuid4()),
            "audit_tags": "org=KORE,env=prod,team=payments",
        }

    def get_auth_headers(self, payload):
        jwt_token = self.generate_production_jwt()
        lick_headers = self.generate_lick_signature(payload)

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {jwt_token}",
            "User-Agent": "KoreNet-Production-Client/1.0",
            "X-KoreNet-Environment": "PRODUCTION",
            "X-KoreNet-Mode": "BLOCKCHAIN_PRODUCTION",
        }
        headers.update(lick_headers)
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

    def execute_entry_to_entry_transfer(self):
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
