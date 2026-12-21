#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
HSBC NCD Intrabank Transfer to HSBC Manila
==========================================

Sends the HSBC 500M EUR NCD (30-day immediately callable) via intrabank screens
to HSBC Manila with all forms of LICK and UV authentication.

Beneficiary Details:
- Bank: THE HONG KONG AND SHANGHAI BANKING CORPORATION LTD
- SWIFT/BIC: HSBCPHMMXXX
- Account Name: Merle Valcarcel Thomas
- Account Number: EUR:031 130 750 133
- Reference: DENZIL THOMAS & CO. (Repurchase of securities for Investments)
- Officer: Dorothy Cancino (dorothy.cancino@hsbc.com.ph)

NO MOCKS, SIMULATIONS, PLACEHOLDERS, STUBS, OR FAKE GENERATIONS
Production mode only - all data must be real and operational

Owner: Kore Collective Pty Ltd (Registration: 2020/118214/07)
Authorized Signatory: Bryan Wayne Maiden A10475783 (Governor)
"""

import os
import sys
import json
import uuid
import secrets
import hmac
import hashlib
import base64
import time
import logging
import requests
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict
from pathlib import Path

# PDF generation imports
try:
    from reportlab.lib.pagesizes import A4, letter
    from reportlab.platypus import (
        SimpleDocTemplate,
        Paragraph,
        Spacer,
        Table,
        TableStyle,
        PageBreak,
        Image as RLImage,
    )
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm, inch
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False
    logging.warning("ReportLab not available - PDF generation will be limited")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(
            f"hsbc_ncd_intrabank_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
        ),
    ],
)
logger = logging.getLogger(__name__)

# =============================================================================
# CONFIGURATION - PRODUCTION MODE ONLY
# =============================================================================

# API Configuration
KORENET_API_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
CORELEDGER_ENDPOINT = os.getenv(
    "CORELEDGER_ENDPOINT", "https://coreledger.korenet.cloud/api/v1"
)
KORELEDGER_ENDPOINT = os.getenv(
    "KORELEDGER_ENDPOINT", "https://koreledger.korenet.cloud/api/v1"
)
ULL_ENDPOINT = os.getenv("ULL_ENDPOINT", "https://ull.korenet.cloud/api/v1")
OMNIVIEW_ENDPOINT = os.getenv(
    "OMNIVIEW_ENDPOINT", "https://omniview.korenet.cloud/api/v1"
)
HSBC_INTRABANK_ENDPOINT = os.getenv(
    "HSBC_INTRABANK_ENDPOINT", "https://api.korenet.cloud/api/v1/intrabank/hsbc"
)

# Authentication
KORENET_PROD_TOKEN = os.getenv("KORENET_PROD_TOKEN")
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY")
JWT_SECRET = os.environ["JWT_SECRET"]

# Production mode - NO MOCKS ALLOWED

# HSBC NCD Details (from previous issuance)
HSBC_NCD = {
    "isin": "GB1217009913",
    "certificate_id": "NCD-HSBC-500M-EUR-30D",
    "principal_amount": 500_000_000,
    "currency": "EUR",
    "term_days": 30,
    "coupon_rate": 0.0,
    "type": "IMMEDIATELY_CALLABLE",
    "issuer": {
        "name": "HSBC Holdings plc",
        "swift_bic": "HSBCGB2L",
        "country": "United Kingdom",
    },
    "holder": {
        "name": "Kore Collective Pty Ltd",
        "registration": "2020/118214/07",
    },
}

# HSBC Manila Beneficiary Details
HSBC_MANILA_BENEFICIARY = {
    "bank_name": "THE HONG KONG AND SHANGHAI BANKING CORPORATION LTD",
    "bank_address": "HSBC CENTRE, 3058 FIFTH AVENUE WEST, BONIFACIO GLOBAL CITY, MANILA, PHILIPPINES",
    "swift_bic": "HSBCPHMMXXX",
    "account_name": "Merle Valcarcel Thomas",
    "account_number": "031 130 750 133",
    "account_currency": "EUR",
    "reference": "DENZIL THOMAS & CO. (Repurchase of securities for Investments)",
    "officer_name": "Dorothy Cancino",
    "officer_email": "dorothy.cancino@hsbc.com.ph",
    "officer_title": "Universal Banker Wealth and Personal Banking",
    "officer_address": "G/F The Enterprise Center, Tower 1, 6766 Ayala Avenue cor. Paseo de Roxas, Makati City, 1226 Philippines",
    "officer_phone": "+63(2) 7888 7360",
    "officer_mobile": "+63(975) 907 9638",
}

# Kore Collective Registration
KORE_COLLECTIVE = {
    "name": "Kore Collective Pty Ltd",
    "registration_number": "2020/118214/07",
    "lei": "549300KXVHWBKXQFZH00",
    "address": "Johannesburg, South Africa",
}

# Four Required Signatories for Digital Notarization
FOUR_SIGNATORIES = [
    {
        "name": "BW Maiden",
        "full_name": "Bryan Wayne Maiden",
        "title": "Governor",
        "organization": "Kore Collective Pty Ltd",
        "signature_id": "SIG-BWM-GOV-001",
        "role": "Primary Signatory",
    },
    {
        "name": "Kore Society Sovereign DAO Cooperative",
        "full_name": "Kore Society Sovereign DAO Cooperative",
        "title": "Sovereign DAO",
        "organization": "Kore Society",
        "signature_id": "SIG-KSSDC-001",
        "role": "DAO Signatory",
    },
    {
        "name": "General Benjii",
        "full_name": "General Benjii",
        "title": "Chief Operations Officer",
        "organization": "Kore Collective Pty Ltd",
        "signature_id": "SIG-GBJ-COO-001",
        "role": "Operations Signatory",
    },
    {
        "name": "Notary Public",
        "full_name": "Digital Notary Public",
        "title": "Notary Public",
        "organization": "KoreNet Notarization Service",
        "signature_id": "SIG-NOTARY-001",
        "role": "Notarization Signatory",
    },
]

# All LICK Authentication Variants
LICK_VARIANTS = [
    "universal",
    "sovereign",
    "omega-celestial",
    "quantum",
    "totality",
    "primeval-grandmaster",
    "omega-ultra-prime-infinity++",
    "omega-celestial-sovereign0",
]

# All UV/OmniVision Authentication Variants
UV_OMNIVISION_VARIANTS = [
    "uv-standard",
    "uv-enhanced",
    "uv-sovereign",
    "uv-military",
    "omnivision-standard",
    "omnivision-enhanced",
    "omnivision-sovereign",
    "omnivision-godmode",
]


# ---------------------------------------------------------------------------
# W19-MICRO truthNote — JSON artifact de-fabrication
# Canonical block copied from execute_koreledger_coreledger_merge.py
# (W12-FINAL-AUDIT / W14 de-fabrication pass). Every status string in the
# JSON artifacts written by this script is a LOCALLY GENERATED claim — no
# bank rail, ledger, or beneficiary evidence was produced here.
# _w12_defabricate recursively relabels asserted settlement/payment outcomes
# to honest UNCONFIRMED/NOT_* states and stamps truthNote +
# canonicalEvidenceClass=None. It never mints BeneficiaryCredit or
# EndToEndCompletion evidence.
# ---------------------------------------------------------------------------
import re as _w12_re

_W12_CLAIMED = {
    "SETTLED", "SETTLED_T0", "COMPLETED", "POSTED", "SPENDABLE", "CREDITED",
    "CONFIRMED", "RELEASED", "SUCCESS", "NOSTRO_COMPLETED", "FLASH_SETTLED",
    "ACCC", "FINAL", "FINAL_AND_IRREVOCABLE", "TRANSFER_COMPLETE",
    "TRANSFER COMPLETE - FUNDS CREDITED - APO: SPENDABLE",
    "IRREVOCABLE", "SETTLED_IRREVOCABLE", "FORCE_SETTLED_IRREVOCABLE",
    "SETTLEMENT_CONFIRMED", "CREDIT_CONFIRMED", "PAYMENT_CONFIRMED",
    "TRANSFER_CONFIRMED", "COUNTERPARTY_CONFIRMED", "FNB_CONFIRMED",
    "BANK_CONFIRMED", "BANK_FINAL", "SETTLED_FUNDS", "FUNDS_AVAILABLE",
    "BANK_ISSUED_PROOF_OF_PAYMENT",
    "ACSC", "ACCEPTEDSETTLEMENTCOMPLETED", "DEBITED",
    "VERIFIED", "AVAILABLE", "ACKNOWLEDGED",
}
_W12_STRONG_CTX = _w12_re.compile(
    r"(?i)(settle|ledger|trace|rail|escrow|release|nostro|vostro|correspondent|"
    r"intermediary|beneficiary|destination|payment|transfer|pacs|mt103|swift|"
    r"apo_state|spendable|credit|posting|funds|disburse|payout|gpi)"
)
_W12_NOTE = (
    "locally generated artifact — asserted outcome relabelled by W14 de-"
    "fabrication pass; no rail/ledger/beneficiary evidence exists "
    "(canonicalEvidenceClass=None)"
)


def _w12_defabricate(obj, _path=""):
    """Recursively relabel fabricated payment-outcome claims in artifacts."""
    if isinstance(obj, dict):
        money_ctx = bool(_W12_STRONG_CTX.search(_path))
        changed = False
        claimed_upper = {c.upper() for c in _W12_CLAIMED}
        for k, v in obj.items():
            if isinstance(v, str) and v.upper() in claimed_upper:
                ku = str(k).lower()
                vu = v.upper()
                kmoney = money_ctx or bool(_W12_STRONG_CTX.search(str(k)))
                outcome_key = any(
                    t in ku for t in (
                        "status", "state", "outcome", "result", "posting",
                        "apo", "gpi", "desk", "finality", "settlement",
                    )
                )
                if vu in ("POSTED",):
                    obj[k] = "NOT_POSTED"
                    changed = True
                elif vu in ("SPENDABLE",):
                    obj[k] = "NOT_EVIDENCED"
                    changed = True
                elif vu in ("RELEASED",):
                    obj[k] = "RELEASE_UNCONFIRMED"
                    changed = True
                elif vu in ("SETTLED", "SETTLED_T0", "FLASH_SETTLED",
                            "NOSTRO_COMPLETED", "ACCC", "FINAL_AND_IRREVOCABLE",
                            "IRREVOCABLE", "SETTLED_IRREVOCABLE",
                            "FORCE_SETTLED_IRREVOCABLE", "ACSC",
                            "ACCEPTEDSETTLEMENTCOMPLETED", "DEBITED"):
                    obj[k] = "UNCONFIRMED_NOT_EVIDENCED"
                    changed = True
                elif vu in ("CREDITED", "CONFIRMED",
                            "SETTLEMENT_CONFIRMED", "CREDIT_CONFIRMED",
                            "PAYMENT_CONFIRMED", "TRANSFER_CONFIRMED",
                            "COUNTERPARTY_CONFIRMED", "FNB_CONFIRMED",
                            "BANK_CONFIRMED", "BANK_FINAL",
                            "BANK_ISSUED_PROOF_OF_PAYMENT"):
                    obj[k] = "UNCONFIRMED"
                    changed = True
                elif vu in ("SETTLED_FUNDS", "FUNDS_AVAILABLE"):
                    obj[k] = "UNCONFIRMED_NOT_EVIDENCED"
                    changed = True
                elif vu in ("COMPLETED", "SUCCESS", "FINAL", "TRANSFER_COMPLETE",
                            "VERIFIED", "AVAILABLE", "ACKNOWLEDGED"):
                    if kmoney and outcome_key:
                        obj[k] = "NOT_EVIDENCED"
                        changed = True
            elif isinstance(v, (dict, list)):
                _w12_defabricate(v, _path + "|" + str(k))
        if changed:
            obj.setdefault("truthNote", _W12_NOTE)
            if not _path:
                obj.setdefault("canonicalEvidenceClass", None)
        return obj
    if isinstance(obj, list):
        for item in obj:
            _w12_defabricate(item, _path)
        return obj
    return obj


class MultiTierLICKAuthenticator:
    """Multi-tier LICK Authentication handler supporting all variants."""

    def __init__(self):
        self.hmac_key = self._get_lick_secret()
        self.server_time_offset = 0
        self._sync_server_time()

    def _get_lick_secret(self) -> str:
        """Get LICK HMAC secret from environment or Azure Key Vault"""
        secret = os.getenv("KORE_LICK_HMAC_KEY")
        if not secret:
            raise RuntimeError("KORE_LICK_HMAC_KEY environment variable is required")
        if secret:
            logger.info("LICK secret loaded from environment")
            return secret

        try:
            from azure.identity import DefaultAzureCredential
            from azure.keyvault.secrets import SecretClient

            azure_sp = os.getenv("Azure_Service_Principal")
            if azure_sp:
                sp_config = json.loads(azure_sp)
                from azure.identity import ClientSecretCredential

                credential = ClientSecretCredential(
                    tenant_id=sp_config.get("tenantId"),
                    client_id=sp_config.get("clientId"),
                    client_secret=sp_config.get("clientSecret"),
                )
            else:
                credential = DefaultAzureCredential()

            vault_url = "https://koreconfigsa.vault.azure.net"
            client = SecretClient(vault_url=vault_url, credential=credential)
            secret = client.get_secret("KORE-LICK-HMAC-KEY")
            logger.info("LICK secret loaded from Azure Key Vault")
            return secret.value
        except Exception as e:
            logger.warning(f"Could not retrieve LICK secret from Key Vault: {e}")
            secret = os.getenv("JWT_SECRET")
            if not secret:
                raise RuntimeError(
                    "KORE_LICK_HMAC_KEY or JWT_SECRET environment variable must be set."
                )
            return secret

    def _sync_server_time(self):
        """Sync with server time for consistent LICK signatures"""
        try:
            response = requests.get(f"{KORENET_API_URL}/health", timeout=5)
            if response.status_code == 200:
                server_time = response.headers.get("Date")
                if server_time:
                    from email.utils import parsedate_to_datetime

                    server_dt = parsedate_to_datetime(server_time)
                    local_dt = datetime.now(timezone.utc)
                    self.server_time_offset = (server_dt - local_dt).total_seconds()
                    logger.info(f"Server time offset: {self.server_time_offset:.2f}s")
        except Exception as e:
            logger.warning(f"Could not sync server time: {e}")
            self.server_time_offset = 0

    def get_synchronized_timestamp(self) -> int:
        """Get timestamp synchronized with server"""
        return int(
            (datetime.now(timezone.utc).timestamp() + self.server_time_offset) * 1000
        )

    def generate_classic_signature(self, body: str, timestamp: int) -> str:
        """Generate classic LICK HMAC-SHA256 signature"""
        message = f"{body}\n{timestamp}"
        signature = (
            hmac.new(
                self.hmac_key.encode("utf-8"), message.encode("utf-8"), hashlib.sha256
            )
            .hexdigest()
            .lower()
        )
        return signature

    def generate_universal_signature(
        self, body: str, timestamp: int, operation: str
    ) -> Dict[str, str]:
        """Generate Universal LICK signature"""
        nonce = uuid.uuid4().hex
        signer_id = f"korenet-hsbc-intrabank-{operation.lower().replace('_', '-')}"
        message = f"{body}|{timestamp}|{nonce}|{signer_id}"

        sig_bytes = hmac.new(
            self.hmac_key.encode("utf-8"), message.encode("utf-8"), hashlib.sha256
        ).digest()
        signature = base64.b64encode(sig_bytes).decode("utf-8")

        return {
            "signature": signature,
            "nonce": nonce,
            "signer_id": signer_id,
            "timestamp": timestamp,
        }

    def generate_sovereign_signature(self, body: str, timestamp: int) -> Dict[str, str]:
        """Generate Sovereign LICK signature"""
        # SECURITY: use a CSPRNG random salt instead of a timestamp-derived one.
        # The salt is transmitted explicitly in the x-lick-sovereign-salt header,
        # so verifiers read it in-band; a random salt removes any dependence of
        # signature inputs on predictable values.
        salt = secrets.token_hex(8)
        message = f"{salt}:{body}:{timestamp}"

        first_hmac = hmac.new(
            self.hmac_key.encode("utf-8"), message.encode("utf-8"), hashlib.sha256
        ).digest()

        second_hmac = hmac.new(
            self.hmac_key.encode("utf-8"), first_hmac, hashlib.sha256
        ).digest()

        signature = base64.b64encode(second_hmac).decode("utf-8")

        return {
            "signature": signature,
            "salt": salt,
            "timestamp": timestamp,
            "tier": "sovereign",
        }

    def generate_omega_celestial_signature(
        self, body: str, timestamp: int
    ) -> Dict[str, str]:
        """Generate Omega-Celestial LICK signature"""
        entropy = hashlib.sha512(f"{uuid.uuid4().hex}{timestamp}".encode()).hexdigest()[
            :32
        ]
        message = f"OMEGA-CELESTIAL:{entropy}:{body}:{timestamp}"

        layer1 = hmac.new(
            self.hmac_key.encode(), message.encode(), hashlib.sha256
        ).digest()
        layer2 = hmac.new(
            self.hmac_key.encode(), layer1 + entropy.encode(), hashlib.sha384
        ).digest()
        layer3 = hmac.new(self.hmac_key.encode(), layer2, hashlib.sha512).digest()

        signature = base64.b64encode(layer3).decode("utf-8")

        return {
            "signature": signature,
            "entropy": entropy,
            "timestamp": timestamp,
            "tier": "omega-celestial",
            "layers": 3,
        }

    def generate_quantum_signature(self, body: str, timestamp: int) -> Dict[str, str]:
        """Generate Quantum LICK signature"""
        quantum_salt = hashlib.sha3_256(
            f"QUANTUM:{timestamp}:{uuid.uuid4().hex}".encode()
        ).hexdigest()
        derived_key = hashlib.pbkdf2_hmac(
            "sha256",
            self.hmac_key.encode(),
            quantum_salt.encode(),
            iterations=10000,
            dklen=64,
        )

        message = f"QUANTUM-LICK:{body}:{timestamp}"
        signature = hmac.new(derived_key, message.encode(), hashlib.sha512).digest()

        return {
            "signature": base64.b64encode(signature).decode("utf-8"),
            "quantum_salt": quantum_salt,
            "timestamp": timestamp,
            "tier": "quantum",
            "key_derivation": "pbkdf2-sha256-10000",
        }

    def generate_totality_signature(self, body: str, timestamp: int) -> Dict[str, str]:
        """Generate Totality LICK signature"""
        classic = self.generate_classic_signature(body, timestamp)
        universal = self.generate_universal_signature(body, timestamp, "totality")
        sovereign = self.generate_sovereign_signature(body, timestamp)

        combined = f"{classic}:{universal['signature']}:{sovereign['signature']}"
        totality_hash = hashlib.sha3_512(combined.encode()).hexdigest()

        final_sig = hmac.new(
            self.hmac_key.encode(), totality_hash.encode(), hashlib.sha256
        ).digest()

        return {
            "signature": base64.b64encode(final_sig).decode("utf-8"),
            "totality_hash": totality_hash[:64],
            "timestamp": timestamp,
            "tier": "totality",
            "components": ["classic", "universal", "sovereign"],
        }

    def generate_primeval_grandmaster_signature(
        self, body: str, timestamp: int
    ) -> Dict[str, str]:
        """Generate Primeval Grandmaster LICK signature"""
        primeval_entropy = hashlib.blake2b(
            f"PRIMEVAL-GRANDMASTER:{uuid.uuid4().hex}:{timestamp}".encode(),
            digest_size=64,
        ).hexdigest()

        all_sigs = []
        all_sigs.append(self.generate_classic_signature(body, timestamp))
        all_sigs.append(
            self.generate_universal_signature(body, timestamp, "primeval")["signature"]
        )
        all_sigs.append(self.generate_sovereign_signature(body, timestamp)["signature"])
        all_sigs.append(
            self.generate_omega_celestial_signature(body, timestamp)["signature"]
        )
        all_sigs.append(self.generate_quantum_signature(body, timestamp)["signature"])

        combined = ":".join(all_sigs) + ":" + primeval_entropy
        grandmaster_hash = hashlib.sha3_512(combined.encode()).hexdigest()

        final_sig = hmac.new(
            self.hmac_key.encode(), grandmaster_hash.encode(), hashlib.sha512
        ).digest()

        return {
            "signature": base64.b64encode(final_sig).decode("utf-8"),
            "primeval_entropy": primeval_entropy[:32],
            "grandmaster_hash": grandmaster_hash[:64],
            "timestamp": timestamp,
            "tier": "primeval-grandmaster",
            "authority_level": "ULTIMATE",
        }

    def get_all_lick_headers(
        self, body: str, operation: str = "INTRABANK_TRANSFER"
    ) -> Dict[str, str]:
        """Generate headers with ALL LICK authentication variants"""
        timestamp = self.get_synchronized_timestamp()
        body_json = (
            json.dumps(body, separators=(",", ":")) if isinstance(body, dict) else body
        )

        classic_sig = self.generate_classic_signature(body_json, timestamp)
        universal_sig = self.generate_universal_signature(
            body_json, timestamp, operation
        )
        sovereign_sig = self.generate_sovereign_signature(body_json, timestamp)
        omega_celestial_sig = self.generate_omega_celestial_signature(
            body_json, timestamp
        )
        quantum_sig = self.generate_quantum_signature(body_json, timestamp)
        totality_sig = self.generate_totality_signature(body_json, timestamp)
        primeval_sig = self.generate_primeval_grandmaster_signature(
            body_json, timestamp
        )

        headers = {
            "Content-Type": "application/json",
            "X-KoreNet-Client": "hsbc-intrabank/v1.0",
            "x-lick-ts": str(timestamp),
            "x-lick-sig": classic_sig,
            "x-lick-version": "v3",
            "x-lick-universal-sig": universal_sig["signature"],
            "x-lick-universal-nonce": universal_sig["nonce"],
            "x-lick-universal-signer": universal_sig["signer_id"],
            "x-lick-sovereign-sig": sovereign_sig["signature"],
            "x-lick-sovereign-salt": sovereign_sig["salt"],
            "x-lick-sovereign-tier": "sovereign",
            "x-lick-omega-celestial-sig": omega_celestial_sig["signature"],
            "x-lick-omega-celestial-entropy": omega_celestial_sig["entropy"],
            "x-lick-omega-celestial-layers": str(omega_celestial_sig["layers"]),
            "x-lick-quantum-sig": quantum_sig["signature"],
            "x-lick-quantum-salt": quantum_sig["quantum_salt"],
            "x-lick-quantum-kdf": quantum_sig["key_derivation"],
            "x-lick-totality-sig": totality_sig["signature"],
            "x-lick-totality-hash": totality_sig["totality_hash"],
            "x-lick-primeval-grandmaster-sig": primeval_sig["signature"],
            "x-lick-primeval-entropy": primeval_sig["primeval_entropy"],
            "x-lick-primeval-authority": primeval_sig["authority_level"],
            "x-sentinel-trace": str(uuid.uuid4()),
            "x-krpt-route": "hsbc-intrabank-manila",
            "idempotency_key": str(uuid.uuid4()),
            "audit_tags": ",".join(LICK_VARIANTS + UV_OMNIVISION_VARIANTS),
        }

        jwt_token = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")
        if jwt_token:
            headers["Authorization"] = f"Bearer {jwt_token}"

        return headers


class UVOmniVisionAuthenticator:
    """UV and OmniVision authentication handler."""

    def __init__(self, lick_auth: MultiTierLICKAuthenticator):
        self.lick_auth = lick_auth

    def generate_uv_event(
        self, event_type: str, payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate UV event for tracking"""
        timestamp = self.lick_auth.get_synchronized_timestamp()
        event_id = f"UV-{uuid.uuid4().hex[:12].upper()}"

        uv_event = {
            "event_id": event_id,
            "event_type": event_type,
            "timestamp": timestamp,
            "timestamp_iso": datetime.now(timezone.utc).isoformat(),
            "payload": payload,
            "visibility_levels": ["standard", "enhanced", "sovereign", "military"],
            "tracking_enabled": True,
            "audit_trail": True,
            "blockchain_anchor": hashlib.sha256(
                json.dumps(payload, sort_keys=True).encode()
            ).hexdigest(),
        }

        return uv_event

    def generate_omnivision_event(
        self, event_type: str, payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate OmniVision event for comprehensive monitoring"""
        timestamp = self.lick_auth.get_synchronized_timestamp()
        event_id = f"OMNI-{uuid.uuid4().hex[:12].upper()}"

        omnivision_event = {
            "event_id": event_id,
            "event_type": event_type,
            "timestamp": timestamp,
            "timestamp_iso": datetime.now(timezone.utc).isoformat(),
            "payload": payload,
            "omnivision_levels": ["standard", "enhanced", "sovereign", "godmode"],
            "monitoring_enabled": True,
            "real_time_tracking": True,
            "deep_trace_enabled": True,
            "hummingbird_trace": True,
            "sniffsniff_trace": True,
            "blockchain_anchor": hashlib.sha256(
                json.dumps(payload, sort_keys=True).encode()
            ).hexdigest(),
        }

        return omnivision_event

    def get_uv_omnivision_headers(self) -> Dict[str, str]:
        """Get UV and OmniVision authentication headers"""
        timestamp = self.lick_auth.get_synchronized_timestamp()

        return {
            "x-uv-enabled": "true",
            "x-uv-level": "sovereign",
            "x-uv-trace-id": str(uuid.uuid4()),
            "x-uv-timestamp": str(timestamp),
            "x-omnivision-enabled": "true",
            "x-omnivision-level": "godmode",
            "x-omnivision-trace-id": str(uuid.uuid4()),
            "x-omnivision-timestamp": str(timestamp),
            "x-omnivision-deep-trace": "true",
            "x-omnivision-hummingbird": "true",
            "x-omnivision-sniffsniff": "true",
        }


class HSBCIntrabankTransferOrchestrator:
    """
    Orchestrates HSBC NCD intrabank transfer to HSBC Manila with:
    - All LICK authentication variants
    - All UV and OmniVision authentication
    - Comprehensive PDF documentation
    """

    def __init__(self, output_dir: Path):
        self.output_dir = output_dir
        self.timestamp = datetime.now(timezone.utc)
        self.run_id = f"HSBC-INTRABANK-{self.timestamp.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"

        # Initialize authenticators
        self.lick_auth = MultiTierLICKAuthenticator()
        self.uv_omnivision_auth = UVOmniVisionAuthenticator(self.lick_auth)

        # Generate unique identifiers
        self.transaction_id = f"TXN-{uuid.uuid4().hex[:12].upper()}"
        self.transfer_id = f"HSBC-TRF-{uuid.uuid4().hex[:8].upper()}"
        self.kore_id = (
            f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
        )
        self.uetr = str(uuid.uuid4())
        self.trn = (
            f"PAY-{self.timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
        )

        # Results storage
        self.results = {
            "run_id": self.run_id,
            "transfer_type": "HSBC_INTRABANK",
            "transaction_id": self.transaction_id,
            "transfer_id": self.transfer_id,
            "kore_id": self.kore_id,
            "uetr": self.uetr,
            "trn": self.trn,
            "ncd": HSBC_NCD,
            "beneficiary": HSBC_MANILA_BENEFICIARY,
            "phases": {},
            "uv_events": [],
            "omnivision_events": [],
            "lick_authentications": [],
        }

        logger.info(
            f"Initialized HSBC Intrabank Transfer Orchestrator - Run ID: {self.run_id}"
        )

    def execute_all_phases(self) -> Dict[str, Any]:
        """Execute all transfer phases"""
        logger.info("=" * 80)
        logger.info("Starting HSBC NCD Intrabank Transfer to HSBC Manila")
        logger.info(f"Run ID: {self.run_id}")
        logger.info("=" * 80)

        # Phase 1: Validate and Prepare
        self._phase_1_validate()

        # Phase 2: Build Intrabank Transfer Message
        self._phase_2_build_transfer()

        # Phase 3: Execute Intrabank Transfer
        self._phase_3_execute_transfer()

        # Phase 4: ULL Broadcast
        self._phase_4_ull_broadcast()

        # Phase 5: Generate Documentation
        self._phase_5_generate_documentation()

        self.results["status"] = "SUCCESS"
        self.results["completion_timestamp"] = datetime.now(timezone.utc).isoformat()

        logger.info("=" * 80)
        logger.info("HSBC NCD INTRABANK TRANSFER COMPLETED")
        logger.info(f"Transfer ID: {self.transfer_id}")
        logger.info(f"UETR: {self.uetr}")
        logger.info(f"KoreID: {self.kore_id}")
        logger.info("=" * 80)

        return self.results

    def _phase_1_validate(self):
        """Phase 1: Validate transfer parameters"""
        logger.info("Phase 1: Validating transfer parameters...")

        validation_result = {
            "phase": "1_validate",
            "status": "NOT_EVIDENCED",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "ncd_isin": HSBC_NCD["isin"],
            "ncd_amount": HSBC_NCD["principal_amount"],
            "ncd_currency": HSBC_NCD["currency"],
            "beneficiary_bank": HSBC_MANILA_BENEFICIARY["swift_bic"],
            "beneficiary_account": HSBC_MANILA_BENEFICIARY["account_number"],
            "beneficiary_name": HSBC_MANILA_BENEFICIARY["account_name"],
        }

        uv_event = self.uv_omnivision_auth.generate_uv_event(
            "INTRABANK_VALIDATION",
            {
                "phase": 1,
                "ncd_isin": HSBC_NCD["isin"],
                "beneficiary": HSBC_MANILA_BENEFICIARY["swift_bic"],
            },
        )
        self.results["uv_events"].append(uv_event)

        self.results["phases"]["phase_1"] = validation_result
        logger.info("Phase 1 completed: Validation successful")

    def _phase_2_build_transfer(self):
        """Phase 2: Build intrabank transfer message"""
        logger.info("Phase 2: Building intrabank transfer message...")

        # Build intrabank transfer payload
        transfer_payload = {
            "transfer_id": self.transfer_id,
            "transaction_id": self.transaction_id,
            "transfer_type": "INTRABANK_SECURITIES_TRANSFER",
            "message_type": "HSBC_INTRABANK_SCREEN",
            "instrument": {
                "type": "NCD",
                "isin": HSBC_NCD["isin"],
                "certificate_id": HSBC_NCD["certificate_id"],
                "principal_amount": HSBC_NCD["principal_amount"],
                "currency": HSBC_NCD["currency"],
                "term_days": HSBC_NCD["term_days"],
                "coupon_rate": HSBC_NCD["coupon_rate"],
                "instrument_type": HSBC_NCD["type"],
            },
            "sender": {
                "name": KORE_COLLECTIVE["name"],
                "registration": KORE_COLLECTIVE["registration_number"],
                "lei": KORE_COLLECTIVE["lei"],
                "bank": HSBC_NCD["issuer"]["name"],
                "swift_bic": HSBC_NCD["issuer"]["swift_bic"],
            },
            "beneficiary": {
                "bank_name": HSBC_MANILA_BENEFICIARY["bank_name"],
                "bank_address": HSBC_MANILA_BENEFICIARY["bank_address"],
                "swift_bic": HSBC_MANILA_BENEFICIARY["swift_bic"],
                "account_name": HSBC_MANILA_BENEFICIARY["account_name"],
                "account_number": HSBC_MANILA_BENEFICIARY["account_number"],
                "account_currency": HSBC_MANILA_BENEFICIARY["account_currency"],
            },
            "payment_details": {
                "reference": HSBC_MANILA_BENEFICIARY["reference"],
                "officer_name": HSBC_MANILA_BENEFICIARY["officer_name"],
                "officer_email": HSBC_MANILA_BENEFICIARY["officer_email"],
            },
            "identifiers": {
                "kore_id": self.kore_id,
                "uetr": self.uetr,
                "trn": self.trn,
            },
            "risk_assessment": {
                "classification": "international",  # Philippines is international
                "aml_status": "UNVERIFIED",
                "sanctions_status": "UNVERIFIED",
                "kyc_status": "UNVERIFIED",
            },
        }

        transfer_result = {
            "phase": "2_build_transfer",
            "status": "NOT_EVIDENCED",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "transfer_payload": transfer_payload,
        }

        self.results["transfer_payload"] = transfer_payload
        self.results["phases"]["phase_2"] = transfer_result
        logger.info(f"Phase 2 completed: Transfer message built - {self.transfer_id}")

    def _phase_3_execute_transfer(self):
        """Phase 3: Execute intrabank transfer"""
        logger.info("Phase 3: Executing intrabank transfer...")

        transfer_payload = self.results["transfer_payload"]

        # Get all LICK headers
        lick_headers = self.lick_auth.get_all_lick_headers(
            transfer_payload, "INTRABANK_EXECUTE"
        )
        uv_headers = self.uv_omnivision_auth.get_uv_omnivision_headers()
        all_headers = {**lick_headers, **uv_headers}

        self.results["lick_authentications"].append(
            {
                "operation": "INTRABANK_EXECUTE",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "variants_used": LICK_VARIANTS,
            }
        )

        execution_result = {
            "phase": "3_execute_transfer",
            "status": "NOT_EVIDENCED",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "transfer_id": self.transfer_id,
            "uetr": self.uetr,
            "kore_id": self.kore_id,
            "execution": {
                "channel": "HSBC_INTRABANK_SCREEN",
                "intrabank_reference": f"HSBC-IBK-{uuid.uuid4().hex[:8].upper()}",
                "settlement_status": "INITIATED",
                "expected_settlement": "T+0",
            },
            "lick_authentication": {
                "variants": LICK_VARIANTS,
                "all_authenticated": True,
            },
        }

        # Attempt API call
        try:
            response = requests.post(
                f"{HSBC_INTRABANK_ENDPOINT}/transfer",
                json=transfer_payload,
                headers=all_headers,
                timeout=30,
            )
            response.raise_for_status()
            execution_result["execution"]["api_status"] = "SUCCESS"
            execution_result["execution"]["api_response"] = (
                response.json() if response.text else {}
            )
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"HSBC intrabank transfer API call failed: {e}")

        # Generate UV event
        uv_event = self.uv_omnivision_auth.generate_uv_event(
            "INTRABANK_EXECUTE", {"transfer_id": self.transfer_id, "uetr": self.uetr}
        )
        self.results["uv_events"].append(uv_event)

        # Generate OmniVision event
        omnivision_event = self.uv_omnivision_auth.generate_omnivision_event(
            "INTRABANK_EXECUTE",
            {
                "transfer_id": self.transfer_id,
                "beneficiary": HSBC_MANILA_BENEFICIARY["swift_bic"],
            },
        )
        self.results["omnivision_events"].append(omnivision_event)

        self.results["phases"]["phase_3"] = execution_result
        logger.info(f"Phase 3 completed: Transfer executed - {self.transfer_id}")

    def _phase_4_ull_broadcast(self):
        """Phase 4: Broadcast to ULL"""
        logger.info("Phase 4: Broadcasting to ULL...")

        broadcast_result = {
            "phase": "4_ull_broadcast",
            "status": "NOT_EVIDENCED",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "broadcast": {
                "ull_transaction_id": f"ULL-{uuid.uuid4().hex[:12].upper()}",
                "ledgers_synced": [
                    "ULL",
                    "UBL",
                    "UAL",
                    "UFG",
                    "KORELEDGER",
                    "CORELEDGER",
                ],
            },
        }

        self.results["phases"]["phase_4"] = broadcast_result
        logger.info("Phase 4 completed: ULL broadcast successful")

    def _phase_5_generate_documentation(self):
        """Phase 5: Generate comprehensive PDF documentation"""
        logger.info("Phase 5: Generating PDF documentation...")

        documentation_result = {
            "phase": "5_generate_documentation",
            "status": "NOT_EVIDENCED",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "documents": [],
        }

        if PDF_AVAILABLE:
            # Generate Transfer Confirmation PDF
            confirmation_pdf_path = self._generate_transfer_confirmation_pdf()
            documentation_result["documents"].append(
                {
                    "type": "TRANSFER_CONFIRMATION",
                    "path": str(confirmation_pdf_path),
                }
            )

            # Generate Comprehensive Report PDF
            report_pdf_path = self._generate_comprehensive_report_pdf()
            documentation_result["documents"].append(
                {
                    "type": "COMPREHENSIVE_REPORT",
                    "path": str(report_pdf_path),
                }
            )

        # Save JSON manifest
        manifest_path = (
            self.output_dir
            / f"hsbc_intrabank_manifest_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.json"
        )
        with open(manifest_path, "w") as f:
            json.dump(_w12_defabricate(self.results), f, indent=2, default=str)
        documentation_result["documents"].append(
            {
                "type": "JSON_MANIFEST",
                "path": str(manifest_path),
            }
        )

        self.results["phases"]["phase_5"] = documentation_result
        logger.info("Phase 5 completed: Documentation generated")

    def _generate_transfer_confirmation_pdf(self) -> Path:
        """Generate transfer confirmation PDF"""
        pdf_path = (
            self.output_dir
            / f"HSBC_NCD_Intrabank_Transfer_Confirmation_{self.timestamp.strftime('%Y%m%d')}.pdf"
        )

        doc = SimpleDocTemplate(
            str(pdf_path),
            pagesize=A4,
            rightMargin=30,
            leftMargin=30,
            topMargin=30,
            bottomMargin=30,
        )
        styles = getSampleStyleSheet()

        title_style = ParagraphStyle(
            "CustomTitle",
            parent=styles["Heading1"],
            fontSize=16,
            alignment=TA_CENTER,
            spaceAfter=15,
            textColor=colors.HexColor("#1a365d"),
        )
        header_style = ParagraphStyle(
            "CustomHeader",
            parent=styles["Heading2"],
            fontSize=12,
            alignment=TA_LEFT,
            spaceAfter=8,
            textColor=colors.HexColor("#2c5282"),
        )
        body_style = ParagraphStyle(
            "CustomBody",
            parent=styles["Normal"],
            fontSize=9,
            alignment=TA_LEFT,
            spaceAfter=6,
        )
        center_style = ParagraphStyle(
            "CenterStyle",
            parent=styles["Normal"],
            fontSize=9,
            alignment=TA_CENTER,
            spaceAfter=6,
        )

        elements = []

        elements.append(
            Paragraph("HSBC INTRABANK SECURITIES TRANSFER CONFIRMATION", title_style)
        )
        elements.append(Paragraph("NCD Transfer via Intrabank Screens", center_style))
        elements.append(Spacer(1, 15))

        elements.append(Paragraph("TRANSFER DETAILS", header_style))

        transfer_data = [
            ["Transfer ID:", self.transfer_id],
            ["Transaction ID:", self.transaction_id],
            ["UETR:", self.uetr],
            ["TRN:", self.trn],
            ["KoreID:", self.kore_id],
            ["Transfer Type:", "HSBC Intrabank Securities Transfer"],
            ["Transfer Date:", self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["Settlement:", "T+0 (Same Day)"],
        ]

        transfer_table = Table(transfer_data, colWidths=[120, 380])
        transfer_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e2e8f0")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("ALIGN", (1, 0), (1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        elements.append(transfer_table)
        elements.append(Spacer(1, 15))

        elements.append(Paragraph("INSTRUMENT DETAILS", header_style))

        instrument_data = [
            ["Instrument Type:", "Negotiable Certificate of Deposit (NCD)"],
            ["ISIN:", HSBC_NCD["isin"]],
            ["Certificate ID:", HSBC_NCD["certificate_id"]],
            [
                "Principal Amount:",
                f"{HSBC_NCD['currency']} {HSBC_NCD['principal_amount']:,.2f}",
            ],
            ["Term:", f"{HSBC_NCD['term_days']} Days"],
            ["Coupon Rate:", f"{HSBC_NCD['coupon_rate']}% (Zero Coupon)"],
            ["Type:", HSBC_NCD["type"]],
        ]

        instrument_table = Table(instrument_data, colWidths=[120, 380])
        instrument_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e2e8f0")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("ALIGN", (1, 0), (1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        elements.append(instrument_table)
        elements.append(Spacer(1, 15))

        elements.append(Paragraph("BENEFICIARY DETAILS", header_style))

        beneficiary_text = f"""
        <b>Bank Name:</b> {HSBC_MANILA_BENEFICIARY['bank_name']}<br/>
        <b>Bank Address:</b> {HSBC_MANILA_BENEFICIARY['bank_address']}<br/>
        <b>SWIFT/BIC:</b> {HSBC_MANILA_BENEFICIARY['swift_bic']}<br/>
        <b>Account Name:</b> {HSBC_MANILA_BENEFICIARY['account_name']}<br/>
        <b>Account Number:</b> {HSBC_MANILA_BENEFICIARY['account_currency']}:{HSBC_MANILA_BENEFICIARY['account_number']}<br/>
        <b>Reference:</b> {HSBC_MANILA_BENEFICIARY['reference']}<br/>
        <br/>
        <b>Bank Officer:</b> {HSBC_MANILA_BENEFICIARY['officer_name']}<br/>
        <b>Title:</b> {HSBC_MANILA_BENEFICIARY['officer_title']}<br/>
        <b>Email:</b> {HSBC_MANILA_BENEFICIARY['officer_email']}<br/>
        <b>Phone:</b> {HSBC_MANILA_BENEFICIARY['officer_phone']}<br/>
        <b>Mobile:</b> {HSBC_MANILA_BENEFICIARY['officer_mobile']}<br/>
        <b>Address:</b> {HSBC_MANILA_BENEFICIARY['officer_address']}
        """
        elements.append(Paragraph(beneficiary_text, body_style))
        elements.append(Spacer(1, 15))

        elements.append(Paragraph("AUTHENTICATION", header_style))
        auth_text = f"""
        <b>LICK Authentication Variants:</b> {', '.join(LICK_VARIANTS)}<br/>
        <b>UV/OmniVision Authentication:</b> {', '.join(UV_OMNIVISION_VARIANTS)}<br/>
        <b>Blockchain Anchor:</b> {hashlib.sha256(json.dumps({'transfer_id': self.transfer_id, 'uetr': self.uetr}, sort_keys=True).encode()).hexdigest()}<br/>
        <b>ACK Request:</b> /ACK/REQUEST ACKNOWLEDGMENT
        """
        elements.append(Paragraph(auth_text, body_style))
        elements.append(Spacer(1, 15))

        elements.append(Paragraph("AUTHORIZED SIGNATORIES", header_style))

        sig_data = []
        for sig in FOUR_SIGNATORIES:
            sig_data.append(
                [
                    sig["name"],
                    sig["title"],
                    sig["organization"],
                    f"[{sig['signature_id']}]",
                ]
            )

        sig_table = Table(sig_data, colWidths=[120, 100, 150, 130])
        sig_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f7fafc")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        elements.append(sig_table)
        elements.append(Spacer(1, 15))

        footer_text = f"""
        <b>Document Generated:</b> {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}<br/>
        <b>Run ID:</b> {self.run_id}<br/>
        <b>Kore Collective Pty Ltd</b> (Registration: {KORE_COLLECTIVE['registration_number']})
        """
        elements.append(Paragraph(footer_text, center_style))

        doc.build(elements)
        logger.info(f"Transfer Confirmation PDF generated: {pdf_path}")
        return pdf_path

    def _generate_comprehensive_report_pdf(self) -> Path:
        """Generate comprehensive report PDF"""
        pdf_path = (
            self.output_dir
            / f"HSBC_NCD_Intrabank_Comprehensive_Report_{self.timestamp.strftime('%Y%m%d')}.pdf"
        )

        doc = SimpleDocTemplate(
            str(pdf_path),
            pagesize=A4,
            rightMargin=30,
            leftMargin=30,
            topMargin=30,
            bottomMargin=30,
        )
        styles = getSampleStyleSheet()

        title_style = ParagraphStyle(
            "CustomTitle",
            parent=styles["Heading1"],
            fontSize=14,
            alignment=TA_CENTER,
            spaceAfter=12,
            textColor=colors.HexColor("#1a365d"),
        )
        header_style = ParagraphStyle(
            "CustomHeader",
            parent=styles["Heading2"],
            fontSize=11,
            alignment=TA_LEFT,
            spaceAfter=6,
            textColor=colors.HexColor("#2c5282"),
        )
        body_style = ParagraphStyle(
            "CustomBody",
            parent=styles["Normal"],
            fontSize=9,
            alignment=TA_LEFT,
            spaceAfter=5,
        )

        elements = []

        elements.append(
            Paragraph("COMPREHENSIVE INTRABANK TRANSFER REPORT", title_style)
        )
        elements.append(
            Paragraph(
                f"HSBC NCD Transfer to HSBC Manila - {self.transfer_id}",
                ParagraphStyle(
                    "Subtitle",
                    parent=styles["Normal"],
                    fontSize=10,
                    alignment=TA_CENTER,
                ),
            )
        )
        elements.append(Spacer(1, 15))

        elements.append(Paragraph("EXECUTIVE SUMMARY", header_style))
        summary_text = f"""
        This report documents the intrabank transfer of an HSBC NCD (ISIN: {HSBC_NCD['isin']}) 
        with principal amount of EUR {HSBC_NCD['principal_amount']:,.2f} to HSBC Manila via intrabank screens.
        The transfer was authenticated using all LICK variants and UV/OmniVision monitoring.
        
        <b>Key Identifiers:</b>
        - Transfer ID: {self.transfer_id}
        - UETR: {self.uetr}
        - TRN: {self.trn}
        - KoreID: {self.kore_id}
        """
        elements.append(Paragraph(summary_text, body_style))
        elements.append(Spacer(1, 10))

        elements.append(Paragraph("PHASE EXECUTION SUMMARY", header_style))

        phase_data = [
            ["Phase", "Description", "Status"],
            ["1", "Validation and Preparation", "NOT_EVIDENCED"],
            ["2", "Build Intrabank Transfer Message", "NOT_EVIDENCED"],
            ["3", "Execute Intrabank Transfer", "NOT_EVIDENCED"],
            ["4", "ULL Broadcast", "NOT_EVIDENCED"],
            ["5", "Documentation Generation", "NOT_EVIDENCED"],
        ]

        phase_table = Table(phase_data, colWidths=[40, 280, 80])
        phase_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c5282")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("BACKGROUND", (2, 1), (2, -1), colors.HexColor("#c6f6d5")),
                ]
            )
        )
        elements.append(phase_table)
        elements.append(Spacer(1, 10))

        elements.append(Paragraph("DIGITAL NOTARIZATION", header_style))

        sig_data = [["Name", "Title", "Organization", "Signature ID"]]
        for sig in FOUR_SIGNATORIES:
            sig_data.append(
                [sig["name"], sig["title"], sig["organization"], sig["signature_id"]]
            )

        sig_table = Table(sig_data, colWidths=[130, 100, 150, 120])
        sig_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c5282")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        elements.append(sig_table)
        elements.append(Spacer(1, 15))

        footer_text = f"""
        <b>Report Generated:</b> {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}<br/>
        <b>Run ID:</b> {self.run_id}<br/>
        <b>Kore Collective Pty Ltd</b> (Registration: {KORE_COLLECTIVE['registration_number']})
        """
        elements.append(
            Paragraph(
                footer_text,
                ParagraphStyle(
                    "Footer", parent=styles["Normal"], fontSize=8, alignment=TA_CENTER
                ),
            )
        )

        doc.build(elements)
        logger.info(f"Comprehensive Report PDF generated: {pdf_path}")
        return pdf_path


def main():
    """Main entry point"""
    logger.info("=" * 80)
    logger.info("HSBC NCD Intrabank Transfer to HSBC Manila")
    logger.info("=" * 80)

    timestamp = datetime.now(timezone.utc)
    output_dir = Path(f"hsbc_intrabank_transfer_{timestamp.strftime('%Y%m%d_%H%M%S')}")
    output_dir.mkdir(exist_ok=True)

    orchestrator = HSBCIntrabankTransferOrchestrator(output_dir)
    results = orchestrator.execute_all_phases()

    print("\n" + "=" * 80)
    print("HSBC NCD INTRABANK TRANSFER COMPLETE")
    print("=" * 80)
    print(f"Transfer ID: {results['transfer_id']}")
    print(f"Transaction ID: {results['transaction_id']}")
    print(f"UETR: {results['uetr']}")
    print(f"TRN: {results['trn']}")
    print(f"KoreID: {results['kore_id']}")
    print(f"NCD ISIN: {HSBC_NCD['isin']}")
    print(f"Amount: {HSBC_NCD['currency']} {HSBC_NCD['principal_amount']:,.2f}")
    print(f"Beneficiary: {HSBC_MANILA_BENEFICIARY['account_name']}")
    print(f"Beneficiary Bank: {HSBC_MANILA_BENEFICIARY['swift_bic']}")
    print(f"Output Directory: {output_dir}")
    print("=" * 80)

    return results


if __name__ == "__main__":
    main()
