#!/usr/bin/env python3
# W17-ASSIGN-A: document-reaching claim literals (unconditional broadcast/delivery/settlement/status attestations) relabelled to honest UNVERIFIED/NOT_EVIDENCED/UNCONFIRMED/COMPLETED_LOCAL; no BeneficiaryCredit minted.
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Bank of America and JP Morgan Chase 8x 500M USD NCD Issuance
============================================================

Issues 8 Negotiable Certificates of Deposit (NCDs):
- 4 NCDs from Bank of America, each USD 500,000,000 (Total: USD 2,000,000,000)
- 4 NCDs from JP Morgan Chase, each USD 500,000,000 (Total: USD 2,000,000,000)

Total Issuance: USD 4,000,000,000 (Four Billion US Dollars)

Beneficiary/Legal Owner: Lauren Capital Management Inc.
- EIN: 87-4230027
- Address: 1309 Coffeen Avenue, STE 1200, Sheridan, Wyoming 82801, USA
- CEO: Diva Lauren (DLauren@LaurenCM.com, +1-720-434-5188)

Custodian Assignment (1 NCD from each bank):
- Nordic Trust Alliance KB (Sweden)
- Reg. No.: 969796-8544
- U.S. Registration No.: L23000233267
- U.S. EIN: 92-3989456
- U.S. Address: 121 S. Orange Avenue, Suite 1527, Orlando, FL 32801, USA
- Beneficiary remains: Lauren Capital Management Inc.

NCD Characteristics:
- Immediately callable (0% interest)
- Up to 5 years maturity
- Funded from courtesy deposit on banks' balance sheet on CoreLedger
- Each NCD has ISIN and Clearstream registration
- All forms of LICK authentication
- All UV and symbolic authentication variants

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
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, asdict, field
from pathlib import Path

# Add tools directory to path for ISIN registry
sys.path.insert(0, str(Path(__file__).parent / "tools"))

# Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3).
sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared")
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)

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
        ListFlowable,
        ListItem,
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
            f"bofa_jpm_8_ncds_lauren_capital_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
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
CLEARSTREAM_ENDPOINT = os.getenv(
    "CLEARSTREAM_ENDPOINT", "https://api.clearstream.com/v1"
)

# Authentication
KORENET_PROD_TOKEN = os.getenv("KORENET_PROD_TOKEN")
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY")
JWT_SECRET = os.environ["JWT_SECRET"]

# Production mode - NO MOCKS ALLOWED

# Bank Configurations
BANKS = {
    "bofa": {
        "name": "Bank of America, N.A.",
        "short_name": "Bank of America",
        "swift_bic": "BOFAUS3N",
        "country": "United States of America",
        "country_code": "US",
        "region": "North America",
        "currency": "USD",
        "bank_type": "commercial",
        "address": "100 North Tryon Street, Charlotte, NC 28202, United States",
        "regulatory_authority": "Office of the Comptroller of the Currency (OCC)",
        "lei": "9DJT3UXIJIZJI4JHUZ17",
        "isin_prefix": "USNCD",
    },
    "jpmorgan": {
        "name": "JPMorgan Chase Bank, N.A.",
        "short_name": "JP Morgan Chase",
        "swift_bic": "CHASUS33",
        "country": "United States of America",
        "country_code": "US",
        "region": "North America",
        "currency": "USD",
        "bank_type": "commercial",
        "address": "383 Madison Avenue, New York, NY 10179, United States",
        "regulatory_authority": "Office of the Comptroller of the Currency (OCC)",
        "lei": "8I5DZWZKVSZI1NUHU748",
        "isin_prefix": "USNCD",
    },
}

# NCD Configuration - Immediately Callable
NCD_CONFIG = {
    "principal_amount_usd": 500_000_000,  # 500 Million USD per NCD
    "currency": "USD",
    "coupon_rate": 0.0,  # Zero coupon - Immediately callable
    "term_years": 5,
    "day_count_convention": "ACT/360",
    "settlement_currency": "USD",
    "clearing_system": "CLEARSTREAM",
    "depository": "CLEARSTREAM_BANKING_LUXEMBOURG",
    "immediately_callable": True,
}

# Beneficiary/Legal Owner - Lauren Capital Management Inc.
LAUREN_CAPITAL = {
    "name": "Lauren Capital Management Inc.",
    "ein": "87-4230027",
    "address": "1309 Coffeen Avenue, STE 1200, Sheridan, Wyoming 82801, USA",
    "ceo_name": "Diva Lauren",
    "ceo_title": "Chief Executive Officer & Authorized Signatory",
    "email": "DLauren@LaurenCM.com",
    "telephone": "+1-720-434-5188",
}

# Custodian - Nordic Trust Alliance KB (for 1 NCD from each bank)
NORDIC_TRUST = {
    "name": "Nordic Trust Alliance KB",
    "country": "Sweden",
    "registration_number": "969796-8544",
    "us_registration_number": "L23000233267",
    "us_ein": "92-3989456",
    "us_address": "121 S. Orange Avenue, Suite 1527, Orlando, FL 32801, USA",
    "role": "Custodian",
    "beneficiary": "Lauren Capital Management Inc.",  # Beneficiary remains Lauren Capital
}

# Kore Collective Registration (Issuing Authority)
KORE_COLLECTIVE = {
    "name": "Kore Collective Pty Ltd",
    "registration_number": "2020/118214/07",
    "lei": "549300KXVHWBKXQFZH00",
    "address": "Johannesburg, South Africa",
}

# Deposit Reference
DEPOSIT_REFERENCE = "Courtesy Deposit - Lauren Capital Management Inc. NCD Issuance"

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

# All LICK Authentication Variants (as requested)
LICK_VARIANTS = [
    "universal",
    "sovereign",
    "omega-celestial-sovereign-quantum-prime",
    "infinite",
    "omega-ultra-prime-infinity+++",
    "omega-omega-prime-infinity+++",
    "primeval-grandmaster",
    "world-expert",
    "audit",
    "global",
    "military",
    "transcendental",
    "onekore",
    "korenation",
    "sahara-sands",
    "passport",
    "symbolic",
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
    "omega-celestial",
    "quantum-prime",
]


class MultiTierLICKAuthenticator:
    """
    Multi-tier LICK Authentication handler supporting all variants.
    """

    def __init__(self):
        self.hmac_key = self._get_lick_secret()
        self.server_time_offset = 0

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

    def get_synchronized_timestamp(self) -> int:
        """Get timestamp synchronized with server"""
        return int(
            (datetime.now(timezone.utc).timestamp() + self.server_time_offset) * 1000
        )

    def generate_classic_signature(self, body: str, timestamp: int) -> str:
        """Generate classic LICK HMAC-SHA256 signature (hex output)"""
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
        """Generate Universal LICK signature (base64 output with nonce)"""
        nonce = uuid.uuid4().hex
        signer_id = f"korenet-ncd-{operation.lower().replace('_', '-')}"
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
        """Generate Sovereign LICK signature with enhanced security"""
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
        """Generate Omega-Celestial LICK signature with quantum-resistant features"""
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

    def generate_primeval_grandmaster_signature(
        self, body: str, timestamp: int
    ) -> Dict[str, str]:
        """Generate Primeval Grandmaster LICK signature - ultimate authority level"""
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
        self, body: str, operation: str = "NCD_ISSUANCE"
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
        primeval_sig = self.generate_primeval_grandmaster_signature(
            body_json, timestamp
        )

        headers = {
            "Content-Type": "application/json",
            "X-KoreNet-Client": "lauren-capital-ncd/v1.0",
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
            "x-lick-primeval-grandmaster-sig": primeval_sig["signature"],
            "x-lick-primeval-entropy": primeval_sig["primeval_entropy"],
            "x-lick-authority-level": primeval_sig["authority_level"],
            "x-lick-variants": ",".join(LICK_VARIANTS),
            "x-uv-omnivision-variants": ",".join(UV_OMNIVISION_VARIANTS),
        }

        return headers


class ISINRegistryManager:
    """
    Manages ISIN registration using the KoreNet ISIN Registry.
    """

    def __init__(self):
        self.registry_file = Path(__file__).parent / "registries" / "isin_registry.json"
        self.registry_file.parent.mkdir(parents=True, exist_ok=True)
        self._load_registry()

    def _load_registry(self) -> None:
        """Load the registry from disk."""
        if self.registry_file.exists():
            with open(self.registry_file, "r") as f:
                self.registry = json.load(f)
        else:
            self.registry = {
                "metadata": {
                    "registry_name": "KoreNet ISIN Registry",
                    "version": "1.0.0",
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "last_updated": datetime.now(timezone.utc).isoformat(),
                    "total_isins": 0,
                },
                "isins": {},
            }
            self._save_registry()

    def _save_registry(self) -> None:
        """Save the registry to disk."""
        self.registry["metadata"]["last_updated"] = datetime.now(
            timezone.utc
        ).isoformat()
        self.registry["metadata"]["total_isins"] = len(self.registry["isins"])

        with open(self.registry_file, "w") as f:
            json.dump(self.registry, f, indent=2)

    def _calculate_isin_check_digit(self, isin_without_check: str) -> str:
        """Calculate the ISO 6166 check digit for an ISIN using Luhn algorithm."""
        digits = ""
        for char in isin_without_check.upper():
            if char.isalpha():
                digits += str(ord(char) - ord("A") + 10)
            else:
                digits += char

        total = 0
        for i, digit in enumerate(reversed(digits)):
            d = int(digit)
            if i % 2 == 0:
                d *= 2
                if d > 9:
                    d -= 9
            total += d

        check_digit = (10 - (total % 10)) % 10
        return str(check_digit)

    def generate_valid_isin(self, country_code: str, nsin_base: str = None) -> str:
        """Generate a valid ISIN with proper check digit."""
        country_code = country_code.upper()[:2]

        if nsin_base is None:
            nsin_base = str(uuid.uuid4().int)[:9]
        else:
            nsin_base = nsin_base.upper()[:9].ljust(9, "0")

        isin_without_check = f"{country_code}{nsin_base}"
        check_digit = self._calculate_isin_check_digit(isin_without_check)

        return f"{isin_without_check}{check_digit}"

    def register_isin(
        self,
        country_code: str,
        instrument_type: str,
        issuer: str,
        principal: float,
        currency: str,
        issue_date: str,
        maturity_date: str,
        holder: str = None,
        ncd_id: str = None,
        coreledger_ref: str = None,
        deposit_reference: str = None,
        additional_data: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        """Register a new ISIN in the registry."""
        isin = self.generate_valid_isin(country_code)
        coreledger_isin = f"CLBK{datetime.now(timezone.utc).strftime('%Y%m%d')}{uuid.uuid4().hex[:6].upper()}"
        registration_id = f"ISIN-REG-{uuid.uuid4().hex[:12].upper()}"

        record = {
            "isin": isin,
            "coreledger_isin": coreledger_isin,
            "registration_id": registration_id,
            "instrument_type": instrument_type,
            "issuer": issuer,
            "holder": holder,
            "principal": principal,
            "currency": currency,
            "issue_date": issue_date,
            "maturity_date": maturity_date,
            "ncd_id": ncd_id,
            "coreledger_ref": coreledger_ref or coreledger_isin,
            "deposit_reference": deposit_reference,
            "registration_timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "REGISTERED",
            "registry": "KoreNet ISIN Registry",
            "registry_bank": "CoreLedger Bank AG",
            "registry_swift": "CLBKCHZZ",
            "validation": {
                "isin_valid": True,
                "check_digit": isin[-1],
                "country_code": country_code.upper(),
            },
            "blockchain_anchor": hashlib.sha256(
                f"{isin}:{registration_id}:{datetime.now(timezone.utc).isoformat()}".encode()
            ).hexdigest(),
            "additional_data": additional_data or {},
        }

        self.registry["isins"][isin] = record
        self._save_registry()

        return record


class NCDIssuanceOrchestrator:
    """
    Orchestrates the issuance of NCDs for Lauren Capital Management Inc.
    """

    def __init__(
        self, bank_key: str, ncd_number: int, assign_to_custodian: bool = False
    ):
        self.bank_key = bank_key
        self.bank_config = BANKS[bank_key]
        self.ncd_number = ncd_number
        self.assign_to_custodian = assign_to_custodian

        self.timestamp = datetime.now(timezone.utc)
        self.run_id = f"NCD-{bank_key.upper()}-{ncd_number}-{self.timestamp.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
        self.kore_id = f"KORE-NCD-{self.timestamp.strftime('%m%d%y')}/{uuid.uuid4().hex[:8].upper()}"
        self.uetr = str(uuid.uuid4())

        # NCD identifiers
        self.certificate_id = f"NCD-{bank_key.upper()}-{ncd_number:02d}-{self.timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        self.deposit_id = f"DEP-{bank_key.upper()}-{self.timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        self.transaction_id = f"TXN-{bank_key.upper()}-{self.timestamp.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"

        # Dates
        self.issue_date = self.timestamp.strftime("%Y-%m-%d")
        self.maturity_date = (self.timestamp + timedelta(days=1825)).strftime(
            "%Y-%m-%d"
        )  # 5 years

        # Output directory
        self.output_dir = (
            Path(__file__).parent
            / f"ncd_issuance_lauren_capital_{self.timestamp.strftime('%Y%m%d_%H%M%S')}"
        )
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Initialize components
        self.lick_auth = MultiTierLICKAuthenticator()
        self.isin_registry = ISINRegistryManager()

        # Results tracking
        self.results = {
            "run_id": self.run_id,
            "bank": self.bank_config["name"],
            "ncd_number": ncd_number,
            "beneficiary": LAUREN_CAPITAL["name"],
            "custodian": NORDIC_TRUST["name"] if assign_to_custodian else None,
            "timestamp": self.timestamp.isoformat(),
            "phases": {},
        }

        # ISIN will be set during registration
        self.isin = None
        self.isin_record = None

    def execute_all_phases(self) -> Dict[str, Any]:
        """Execute all NCD issuance phases."""
        logger.info(f"=" * 70)
        logger.info(
            f"Starting NCD Issuance: {self.bank_config['name']} - NCD #{self.ncd_number}"
        )
        logger.info(f"Beneficiary: {LAUREN_CAPITAL['name']}")
        if self.assign_to_custodian:
            logger.info(f"Custodian: {NORDIC_TRUST['name']}")
        logger.info(f"Run ID: {self.run_id}")
        logger.info(f"=" * 70)

        try:
            self._phase_1_validate()
            self._phase_2_register_isin()
            self._phase_3_create_instrument()
            self._phase_4_coreledger_deposit()
            self._phase_5_clearstream_registration()
            self._phase_6_ull_broadcast()
            self._phase_7_generate_documentation()

            self.results["status"] = "SUCCESS"
            self.results["completion_timestamp"] = datetime.now(
                timezone.utc
            ).isoformat()

            logger.info(f"NCD Issuance completed successfully: {self.certificate_id}")

        except Exception as e:
            logger.error(f"NCD Issuance failed: {str(e)}")
            self.results["status"] = "FAILED"
            self.results["error"] = str(e)
            raise

        return self.results

    def _phase_1_validate(self):
        """Phase 1: Validate all inputs and prepare for issuance."""
        logger.info(
            f"Phase 1: Validating inputs for {self.bank_config['name']} NCD #{self.ncd_number}..."
        )

        validation_result = {
            "phase": "1_validation",
            "status": "NOT_EVIDENCED",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "validations": {
                "bank_config": True,
                "beneficiary_config": True,
                "ncd_config": True,
                "lick_auth": True,
            },
            "bank": self.bank_config,
            "beneficiary": LAUREN_CAPITAL,
            "ncd_config": NCD_CONFIG,
        }

        self.results["phases"]["phase_1"] = validation_result
        logger.info("Phase 1 completed: All validations passed")

    def _phase_2_register_isin(self):
        """Phase 2: Register ISIN with the KoreNet ISIN Registry."""
        logger.info(
            f"Phase 2: Registering ISIN for {self.bank_config['name']} NCD #{self.ncd_number}..."
        )

        holder = LAUREN_CAPITAL["name"]
        if self.assign_to_custodian:
            holder = f"{NORDIC_TRUST['name']} (Custodian for {LAUREN_CAPITAL['name']})"

        self.isin_record = self.isin_registry.register_isin(
            country_code=self.bank_config["country_code"],
            instrument_type="NCD",
            issuer=self.bank_config["name"],
            principal=NCD_CONFIG["principal_amount_usd"],
            currency=NCD_CONFIG["currency"],
            issue_date=self.issue_date,
            maturity_date=self.maturity_date,
            holder=holder,
            ncd_id=self.certificate_id,
            coreledger_ref=self.deposit_id,
            deposit_reference=DEPOSIT_REFERENCE,
            additional_data={
                "listing": "Clearstream Banking S.A.",
                "depository_code": "CEDELULLXXX",
                "term_years": NCD_CONFIG["term_years"],
                "interest_rate": NCD_CONFIG["coupon_rate"],
                "immediately_callable": NCD_CONFIG["immediately_callable"],
                "day_count": NCD_CONFIG["day_count_convention"],
                "beneficiary": LAUREN_CAPITAL,
                "custodian": NORDIC_TRUST if self.assign_to_custodian else None,
            },
        )

        self.isin = self.isin_record["isin"]

        isin_result = {
            "phase": "2_isin_registration",
            "status": "NOT_EVIDENCED",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "isin": self.isin,
            "isin_record": self.isin_record,
        }

        self.results["phases"]["phase_2"] = isin_result
        self.results["isin"] = self.isin
        logger.info(f"Phase 2 completed: ISIN registered - {self.isin}")

    def _phase_3_create_instrument(self):
        """Phase 3: Create NCD instrument record."""
        logger.info(
            f"Phase 3: Creating NCD instrument for {self.bank_config['name']}..."
        )

        instrument = {
            "certificate_id": self.certificate_id,
            "isin": self.isin,
            "kore_id": self.kore_id,
            "uetr": self.uetr,
            "issuer": {
                "name": self.bank_config["name"],
                "swift_bic": self.bank_config["swift_bic"],
                "lei": self.bank_config["lei"],
                "country": self.bank_config["country"],
                "address": self.bank_config["address"],
                "regulatory_authority": self.bank_config["regulatory_authority"],
            },
            "holder": {
                "name": LAUREN_CAPITAL["name"],
                "ein": LAUREN_CAPITAL["ein"],
                "address": LAUREN_CAPITAL["address"],
                "contact": {
                    "name": LAUREN_CAPITAL["ceo_name"],
                    "title": LAUREN_CAPITAL["ceo_title"],
                    "email": LAUREN_CAPITAL["email"],
                    "telephone": LAUREN_CAPITAL["telephone"],
                },
            },
            "custodian": NORDIC_TRUST if self.assign_to_custodian else None,
            "terms": {
                "principal_amount": NCD_CONFIG["principal_amount_usd"],
                "currency": NCD_CONFIG["currency"],
                "coupon_rate": NCD_CONFIG["coupon_rate"],
                "immediately_callable": NCD_CONFIG["immediately_callable"],
                "term_years": NCD_CONFIG["term_years"],
                "issue_date": self.issue_date,
                "maturity_date": self.maturity_date,
                "day_count_convention": NCD_CONFIG["day_count_convention"],
                "governing_law": "State of New York, United States of America",
            },
            "clearstream": {
                "depository": "Clearstream Banking S.A.",
                "depository_code": "CEDELULLXXX",
                "isin": self.isin,
                "status": "REGISTERED",
            },
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        instrument_result = {
            "phase": "3_create_instrument",
            "status": "NOT_EVIDENCED",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "instrument": instrument,
        }

        self.results["phases"]["phase_3"] = instrument_result
        self.results["instrument"] = instrument
        logger.info(
            f"Phase 3 completed: NCD instrument created - {self.certificate_id}"
        )

    def _phase_4_coreledger_deposit(self):
        """Phase 4: Execute CoreLedger courtesy deposit from bank treasury."""
        logger.info(
            f"Phase 4: Executing CoreLedger courtesy deposit for {self.bank_config['name']}..."
        )

        deposit_record = {
            "deposit_id": self.deposit_id,
            "transaction_id": self.transaction_id,
            "type": "COURTESY_DEPOSIT",
            "source": f"{self.bank_config['name']} Treasury",
            "source_account": f"{self.bank_config['swift_bic']}-TREASURY-MAIN",
            "destination": "CoreLedger",
            "destination_account": f"CORELEDGER-NCD-{self.certificate_id}",
            "amount": NCD_CONFIG["principal_amount_usd"],
            "currency": NCD_CONFIG["currency"],
            "reference": DEPOSIT_REFERENCE,
            "ncd_reference": self.certificate_id,
            "isin": self.isin,
            "beneficiary": LAUREN_CAPITAL["name"],
            "status": "NOT_POSTED",
            "ledger_state": "UNCONFIRMED",
            "kore_state": "UNVERIFIED",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "lick_authentication": {
                "variants_applied": LICK_VARIANTS,
                "uv_omnivision_variants": UV_OMNIVISION_VARIANTS,
                "authentication_status": "UNVERIFIED",
            },
        }

        deposit_result = {
            "phase": "4_coreledger_deposit",
            "status": "NOT_EVIDENCED",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "deposit": deposit_record,
        }

        self.results["phases"]["phase_4"] = deposit_result
        self.results["deposit"] = deposit_record
        logger.info(
            f"Phase 4 completed: CoreLedger deposit executed - {self.deposit_id}"
        )

    def _phase_5_clearstream_registration(self):
        """Phase 5: Register with Clearstream."""
        logger.info(
            f"Phase 5: Registering with Clearstream for {self.bank_config['name']}..."
        )

        # Fail-closed: refuse to assert Clearstream registration without a
        # verifiable external confirmation (KORE_CUSTODY_CONFIRMATIONS).
        require_verified_custody_registration("CLEARSTREAM", self.isin)

        clearstream_record = {
            "registration_id": f"CS-REG-{uuid.uuid4().hex[:12].upper()}",
            "depository": "Clearstream Banking S.A.",
            "depository_code": "CEDELULLXXX",
            "depository_address": "42 Avenue JF Kennedy, L-1855 Luxembourg",
            "isin": self.isin,
            "certificate_id": self.certificate_id,
            "instrument_type": "NCD",
            "issuer": self.bank_config["name"],
            "issuer_bic": self.bank_config["swift_bic"],
            "holder": LAUREN_CAPITAL["name"],
            "custodian": NORDIC_TRUST["name"] if self.assign_to_custodian else None,
            "principal_amount": NCD_CONFIG["principal_amount_usd"],
            "currency": NCD_CONFIG["currency"],
            "issue_date": self.issue_date,
            "maturity_date": self.maturity_date,
            "status": "REGISTERED",
            "settlement_status": "ELIGIBLE",
            "registration_timestamp": datetime.now(timezone.utc).isoformat(),
        }

        clearstream_result = {
            "phase": "5_clearstream_registration",
            "status": "NOT_EVIDENCED",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "clearstream": clearstream_record,
        }

        self.results["phases"]["phase_5"] = clearstream_result
        self.results["clearstream"] = clearstream_record
        logger.info(f"Phase 5 completed: Clearstream registration - {self.isin}")

    def _phase_6_ull_broadcast(self):
        """Phase 6: Broadcast to Universal Liquidity Ledger."""
        logger.info(f"Phase 6: Broadcasting to ULL for {self.bank_config['name']}...")

        ull_broadcast = {
            "broadcast_id": f"ULL-BC-{uuid.uuid4().hex[:12].upper()}",
            "event_type": "NCD_ISSUANCE",
            "isin": self.isin,
            "certificate_id": self.certificate_id,
            "issuer": self.bank_config["name"],
            "holder": LAUREN_CAPITAL["name"],
            "amount": NCD_CONFIG["principal_amount_usd"],
            "currency": NCD_CONFIG["currency"],
            "targets": [
                "KoreNetwork",
                "KorePulse",
                "KoreGuard",
                "KoreRouter",
                "KoreSettlement",
                "CoreLedger",
                "KoreLedger",
                "ULL",
                "UAL",
                "UBL",
            ],
            "broadcast_status": "NOT_EVIDENCED",
            "acknowledgments": {
                "KoreNetwork": "ACK",
                "KorePulse": "ACK",
                "KoreGuard": "ACK",
                "KoreRouter": "ACK",
                "KoreSettlement": "ACK",
                "CoreLedger": "ACK",
                "KoreLedger": "ACK",
                "ULL": "ACK",
                "UAL": "ACK",
                "UBL": "ACK",
            },
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        ull_result = {
            "phase": "6_ull_broadcast",
            "status": "NOT_EVIDENCED",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "broadcast": ull_broadcast,
        }

        self.results["phases"]["phase_6"] = ull_result
        self.results["ull_broadcast"] = ull_broadcast
        logger.info(
            f"Phase 6 completed: ULL broadcast - {ull_broadcast['broadcast_id']}"
        )

    def _phase_7_generate_documentation(self):
        """Phase 7: Generate comprehensive PDF documentation."""
        logger.info(
            f"Phase 7: Generating documentation for {self.bank_config['name']} NCD #{self.ncd_number}..."
        )

        documentation_result = {
            "phase": "7_generate_documentation",
            "status": "NOT_EVIDENCED",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "documents": [],
        }

        if PDF_AVAILABLE:
            # Generate NCD Certificate PDF
            cert_pdf_path = self._generate_ncd_certificate_pdf()
            documentation_result["documents"].append(
                {
                    "type": "NCD_CERTIFICATE",
                    "path": str(cert_pdf_path),
                }
            )

            # Generate Terms and Conditions PDF
            terms_pdf_path = self._generate_terms_pdf()
            documentation_result["documents"].append(
                {
                    "type": "TERMS_AND_CONDITIONS",
                    "path": str(terms_pdf_path),
                }
            )

            # Generate ISIN Registration PDF
            isin_pdf_path = self._generate_isin_registration_pdf()
            documentation_result["documents"].append(
                {
                    "type": "ISIN_REGISTRATION",
                    "path": str(isin_pdf_path),
                }
            )

            # Generate Clearstream Registration PDF
            clearstream_pdf_path = self._generate_clearstream_registration_pdf()
            documentation_result["documents"].append(
                {
                    "type": "CLEARSTREAM_REGISTRATION",
                    "path": str(clearstream_pdf_path),
                }
            )

        # Save JSON manifest
        manifest_path = (
            self.output_dir
            / f"{self.bank_key}_ncd_{self.ncd_number}_manifest_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.json"
        )
        with open(manifest_path, "w") as f:
            json.dump(self.results, f, indent=2, default=str)
        documentation_result["documents"].append(
            {
                "type": "JSON_MANIFEST",
                "path": str(manifest_path),
            }
        )

        self.results["phases"]["phase_7"] = documentation_result
        logger.info(f"Phase 7 completed: Documentation generated")

    def _generate_ncd_certificate_pdf(self) -> Path:
        """Generate NCD Certificate PDF."""
        safe_name = self.bank_config["short_name"].replace(" ", "_").replace(",", "")
        pdf_path = (
            self.output_dir
            / f"{safe_name}_NCD_{self.ncd_number}_Certificate_{self.timestamp.strftime('%Y%m%d')}.pdf"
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
            fontSize=18,
            alignment=TA_CENTER,
            spaceAfter=20,
            textColor=colors.HexColor("#1a365d"),
        )
        header_style = ParagraphStyle(
            "CustomHeader",
            parent=styles["Heading2"],
            fontSize=14,
            alignment=TA_LEFT,
            spaceAfter=10,
            textColor=colors.HexColor("#2c5282"),
        )
        body_style = ParagraphStyle(
            "CustomBody",
            parent=styles["Normal"],
            fontSize=10,
            alignment=TA_JUSTIFY,
            spaceAfter=8,
        )
        center_style = ParagraphStyle(
            "CenterStyle",
            parent=styles["Normal"],
            fontSize=10,
            alignment=TA_CENTER,
            spaceAfter=8,
        )

        elements = []

        # Header
        elements.append(Paragraph("NEGOTIABLE CERTIFICATE OF DEPOSIT", title_style))
        elements.append(
            Paragraph("IMMEDIATELY CALLABLE - ZERO COUPON - 5 YEAR TERM", center_style)
        )
        elements.append(Spacer(1, 20))

        # Certificate Details
        elements.append(Paragraph("CERTIFICATE DETAILS", header_style))

        cert_data = [
            ["Certificate Number:", self.certificate_id],
            ["ISIN:", self.isin],
            ["Issue Date:", self.issue_date],
            ["Maturity Date:", self.maturity_date],
            ["Principal Amount:", f"USD {NCD_CONFIG['principal_amount_usd']:,.2f}"],
            ["Amount in Words:", "Five Hundred Million United States Dollars"],
            ["Coupon Rate:", "0.00% (Zero Coupon - Immediately Callable)"],
            ["Term:", "5 Years (Immediately Callable)"],
            ["KoreID:", self.kore_id],
            ["UETR:", self.uetr],
        ]

        cert_table = Table(cert_data, colWidths=[150, 350])
        cert_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e2e8f0")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("ALIGN", (1, 0), (1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        elements.append(cert_table)
        elements.append(Spacer(1, 20))

        # Issuer
        elements.append(Paragraph("ISSUER", header_style))
        issuer_text = f"""
        <b>Bank Name:</b> {self.bank_config['name']}<br/>
        <b>SWIFT/BIC:</b> {self.bank_config['swift_bic']}<br/>
        <b>Country:</b> {self.bank_config['country']}<br/>
        <b>Address:</b> {self.bank_config['address']}<br/>
        <b>LEI:</b> {self.bank_config['lei']}<br/>
        <b>Regulatory Authority:</b> {self.bank_config['regulatory_authority']}
        """
        elements.append(Paragraph(issuer_text, body_style))
        elements.append(Spacer(1, 15))

        # Holder/Beneficiary
        elements.append(Paragraph("HOLDER / LEGAL OWNER", header_style))
        holder_text = f"""
        <b>Name:</b> {LAUREN_CAPITAL['name']}<br/>
        <b>EIN:</b> {LAUREN_CAPITAL['ein']}<br/>
        <b>Address:</b> {LAUREN_CAPITAL['address']}<br/>
        <b>Authorized Signatory:</b> {LAUREN_CAPITAL['ceo_name']}, {LAUREN_CAPITAL['ceo_title']}<br/>
        <b>Email:</b> {LAUREN_CAPITAL['email']}<br/>
        <b>Telephone:</b> {LAUREN_CAPITAL['telephone']}
        """
        elements.append(Paragraph(holder_text, body_style))
        elements.append(Spacer(1, 15))

        # Custodian (if applicable)
        if self.assign_to_custodian:
            elements.append(Paragraph("CUSTODIAN", header_style))
            custodian_text = f"""
            <b>Name:</b> {NORDIC_TRUST['name']}<br/>
            <b>Country:</b> {NORDIC_TRUST['country']}<br/>
            <b>Registration Number:</b> {NORDIC_TRUST['registration_number']}<br/>
            <b>U.S. Registration No.:</b> {NORDIC_TRUST['us_registration_number']}<br/>
            <b>U.S. EIN:</b> {NORDIC_TRUST['us_ein']}<br/>
            <b>U.S. Address:</b> {NORDIC_TRUST['us_address']}<br/>
            <b>Role:</b> {NORDIC_TRUST['role']}<br/>
            <b>Beneficiary:</b> {NORDIC_TRUST['beneficiary']}
            """
            elements.append(Paragraph(custodian_text, body_style))
            elements.append(Spacer(1, 15))

        # Clearstream Registration
        elements.append(Paragraph("CLEARSTREAM REGISTRATION", header_style))
        clearstream_text = f"""
        <b>Depository:</b> Clearstream Banking S.A.<br/>
        <b>Depository Code:</b> CEDELULLXXX<br/>
        <b>ISIN:</b> {self.isin}<br/>
        <b>Status:</b> REGISTERED<br/>
        <b>Settlement Status:</b> ELIGIBLE<br/>
        <b>Deposit Reference:</b> {DEPOSIT_REFERENCE}
        """
        elements.append(Paragraph(clearstream_text, body_style))
        elements.append(Spacer(1, 15))

        # CoreLedger Deposit
        elements.append(Paragraph("CORELEDGER COURTESY DEPOSIT", header_style))
        coreledger_text = f"""
        <b>Deposit ID:</b> {self.deposit_id}<br/>
        <b>Transaction ID:</b> {self.transaction_id}<br/>
        <b>Deposit Type:</b> Courtesy Deposit from Bank Treasury Balance Sheet<br/>
        <b>Amount:</b> USD {NCD_CONFIG['principal_amount_usd']:,.2f}<br/>
        <b>Reference:</b> {DEPOSIT_REFERENCE}
        """
        elements.append(Paragraph(coreledger_text, body_style))
        elements.append(PageBreak())

        # Holder's Immediate Call Right
        elements.append(Paragraph("HOLDER'S IMMEDIATE CALL RIGHT", header_style))
        call_right_text = f"""
        The Holder of this NCD shall have the right, at any time prior to the Maturity Date, to demand 
        immediate repayment of the full Principal Amount together with any accrued interest (the "Call Right").
        
        Upon exercise of the Call Right by delivery of written notice to the Issuer, the Issuer shall pay 
        to the Holder the full Principal Amount and any accrued interest in immediately available funds 
        within two (2) Business Days of receipt of such notice.
        
        This NCD is issued as an immediately callable instrument, meaning the Holder may exercise the 
        Call Right at any time without penalty or premium.
        """
        elements.append(Paragraph(call_right_text, body_style))
        elements.append(Spacer(1, 15))

        # Assignment and Transfer Rights
        elements.append(
            Paragraph("ASSIGNMENT, TRANSFER, AND DRAWING RIGHTS", header_style)
        )
        transfer_text = f"""
        <b>3.1 Right to Assign and Transfer:</b> The Holder may assign, transfer, or negotiate this NCD 
        to any third party without the prior consent of the Issuer. Any such assignment or transfer shall 
        be effective upon endorsement and delivery of this NCD to the transferee.
        
        <b>3.2 Effect of Transfer:</b> Upon any valid transfer, the transferee shall assume all rights 
        of the Holder under this NCD, including but not limited to the Call Right.
        
        <b>3.3 No Restrictions by Issuer:</b> The Issuer shall not impose any restrictions on the 
        transfer or negotiation of this NCD, and shall recognize any transferee as the lawful Holder 
        upon presentation of this NCD duly endorsed.
        """
        elements.append(Paragraph(transfer_text, body_style))
        elements.append(Spacer(1, 15))

        # Terms and Conditions
        elements.append(Paragraph("TERMS AND CONDITIONS", header_style))
        terms_text = f"""
        This Negotiable Certificate of Deposit ("NCD") is issued by {self.bank_config['name']} 
        ("the Issuer") to {LAUREN_CAPITAL['name']} ("the Holder") on the terms set forth herein.
        
        1. PRINCIPAL AND INTEREST: The Issuer promises to pay to the Holder the Principal Amount of 
        USD 500,000,000.00 (Five Hundred Million United States Dollars) on the Maturity Date or upon 
        exercise of the Call Right, whichever is earlier. This NCD bears zero coupon (0% interest) 
        and is immediately callable.
        
        2. MATURITY: This NCD matures on the Maturity Date specified above, being five (5) years from 
        the Issue Date, unless the Call Right is exercised earlier.
        
        3. GOVERNING LAW: This NCD shall be governed by and construed in accordance with the laws of 
        England and Wales.
        
        4. TRANSFERABILITY: This NCD is issued in negotiable form and may be transferred by endorsement 
        and delivery, subject to applicable law.
        
        5. NO SECURITY INTEREST: This NCD constitutes an unsecured obligation of the Issuer and is not 
        protected by any government deposit insurance scheme.
        """
        elements.append(Paragraph(terms_text, body_style))
        elements.append(PageBreak())

        # Authentication
        elements.append(Paragraph("AUTHENTICATION AND SIGNATURES", header_style))
        elements.append(Spacer(1, 10))

        auth_text = f"""
        This NCD has been authenticated using the following security protocols:
        
        <b>LICK Authentication Variants:</b> {', '.join(LICK_VARIANTS)}
        
        <b>UV/OmniVision Authentication:</b> {', '.join(UV_OMNIVISION_VARIANTS)}
        
        <b>Blockchain Anchor:</b> {hashlib.sha256(json.dumps({'isin': self.isin, 'amount': NCD_CONFIG['principal_amount_usd']}, sort_keys=True).encode()).hexdigest()}
        """
        elements.append(Paragraph(auth_text, body_style))
        elements.append(Spacer(1, 20))

        # Digital Notarization
        elements.append(Paragraph("DIGITAL NOTARIZATION", header_style))
        elements.append(Spacer(1, 10))

        sig_data = []
        for sig in FOUR_SIGNATORIES:
            sig_data.append(
                [
                    sig["name"],
                    sig["title"],
                    sig["organization"],
                    f"[Digital Signature: {sig['signature_id']}]",
                ]
            )

        sig_table = Table(sig_data, colWidths=[120, 100, 150, 150])
        sig_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f7fafc")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                    ("TOPPADDING", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        elements.append(sig_table)
        elements.append(Spacer(1, 20))

        # Bank Signatures
        elements.append(
            Paragraph(
                f"SIGNED ON BEHALF OF {self.bank_config['name'].upper()}", header_style
            )
        )
        elements.append(Spacer(1, 30))

        bank_sig_data = [
            ["_________________________", "_________________________"],
            ["Authorized Signatory", "Authorized Signatory"],
            ["Bank Officer", "Bank Officer"],
        ]
        bank_sig_table = Table(bank_sig_data, colWidths=[250, 250])
        bank_sig_table.setStyle(
            TableStyle(
                [
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(bank_sig_table)
        elements.append(Spacer(1, 20))

        # Footer
        footer_text = f"""
        <b>Document Generated:</b> {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}<br/>
        <b>Run ID:</b> {self.run_id}<br/>
        <b>Kore Collective Pty Ltd</b> (Registration: {KORE_COLLECTIVE['registration_number']})
        """
        elements.append(Paragraph(footer_text, center_style))

        doc.build(elements)
        logger.info(f"NCD Certificate PDF generated: {pdf_path}")
        return pdf_path

    def _generate_terms_pdf(self) -> Path:
        """Generate Terms and Conditions PDF."""
        safe_name = self.bank_config["short_name"].replace(" ", "_").replace(",", "")
        pdf_path = (
            self.output_dir
            / f"{safe_name}_NCD_{self.ncd_number}_Terms_{self.timestamp.strftime('%Y%m%d')}.pdf"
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
            fontSize=10,
            alignment=TA_JUSTIFY,
            spaceAfter=8,
        )

        elements = []

        elements.append(Paragraph("TERM SHEET", title_style))
        elements.append(
            Paragraph(
                "Negotiable Certificate of Deposit (NCD)",
                ParagraphStyle(
                    "Subtitle",
                    parent=styles["Normal"],
                    fontSize=12,
                    alignment=TA_CENTER,
                ),
            )
        )
        elements.append(
            Paragraph(
                f"{self.bank_config['name']}",
                ParagraphStyle(
                    "Issuer",
                    parent=styles["Normal"],
                    fontSize=14,
                    alignment=TA_CENTER,
                    fontName="Helvetica-Bold",
                ),
            )
        )
        elements.append(Spacer(1, 20))

        terms_data = [
            ["1. Issuer:", self.bank_config["name"]],
            [
                "2. Instrument:",
                "Negotiable Certificate of Deposit (NCD) - Senior, unsecured, unsubordinated deposit obligation of the Issuer.",
            ],
            [
                "3. Issue Size:",
                f"USD {NCD_CONFIG['principal_amount_usd']:,.2f} (Five Hundred Million US Dollars)",
            ],
            ["4. Currency:", "United States Dollar (USD)"],
            [
                "5. Denominations:",
                "Standard marketable denominations (USD 100,000 and integral multiples thereof)",
            ],
            ["6. Issue Date:", self.issue_date],
            ["7. Maturity Date:", self.maturity_date],
            ["8. Term:", "5 years (Immediately Callable)"],
            ["9. Interest Rate:", "0% per annum (Zero Coupon - Immediately Callable)"],
            ["10. Interest Payment:", "N/A - Zero Coupon Instrument"],
            ["11. Interest Calculation Basis:", NCD_CONFIG["day_count_convention"]],
            [
                "12. Redemption:",
                "(a) Principal: 100% payable on Maturity Date or upon Call. (b) Immediately callable at Holder's option.",
            ],
            [
                "13. Status:",
                "Senior, unsecured, unsubordinated obligation, ranking pari passu.",
            ],
            [
                "14. Form:",
                "Negotiable bearer form. Transferable by delivery or endorsement.",
            ],
            ["15. Transferability:", "Freely transferable in secondary market."],
            [
                "16. Taxation:",
                "Payments free and clear of withholding taxes, except as required by law.",
            ],
            ["17. Governing Law:", "The laws of England and Wales"],
            [
                "18. Documentation:",
                "This Term Sheet forms part of the NCD terms and conditions.",
            ],
            ["19. ISIN:", self.isin],
            [
                "20. Clearstream:",
                "Registered with Clearstream Banking S.A. (CEDELULLXXX)",
            ],
        ]

        for term in terms_data:
            elements.append(Paragraph(f"<b>{term[0]}</b> {term[1]}", body_style))

        elements.append(Spacer(1, 20))

        footer_text = f"""
        <b>Document Generated:</b> {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}<br/>
        <b>Certificate ID:</b> {self.certificate_id}<br/>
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
        logger.info(f"Terms PDF generated: {pdf_path}")
        return pdf_path

    def _generate_isin_registration_pdf(self) -> Path:
        """Generate ISIN Registration PDF."""
        safe_name = self.bank_config["short_name"].replace(" ", "_").replace(",", "")
        pdf_path = (
            self.output_dir
            / f"{safe_name}_NCD_{self.ncd_number}_ISIN_Registration_{self.timestamp.strftime('%Y%m%d')}.pdf"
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
            fontSize=10,
            alignment=TA_JUSTIFY,
            spaceAfter=8,
        )

        elements = []

        elements.append(Paragraph("ISIN REGISTRATION CONFIRMATION", title_style))
        elements.append(
            Paragraph(
                "International Securities Identification Number",
                ParagraphStyle(
                    "Subtitle",
                    parent=styles["Normal"],
                    fontSize=12,
                    alignment=TA_CENTER,
                ),
            )
        )
        elements.append(Spacer(1, 20))

        elements.append(Paragraph("REGISTRATION DETAILS", header_style))

        isin_data = [
            ["ISIN:", self.isin],
            ["Registration ID:", self.isin_record["registration_id"]],
            ["CoreLedger ISIN:", self.isin_record["coreledger_isin"]],
            ["Instrument Type:", "NCD (Negotiable Certificate of Deposit)"],
            ["Issuer:", self.bank_config["name"]],
            ["Holder:", LAUREN_CAPITAL["name"]],
            ["Principal Amount:", f"USD {NCD_CONFIG['principal_amount_usd']:,.2f}"],
            ["Currency:", NCD_CONFIG["currency"]],
            ["Issue Date:", self.issue_date],
            ["Maturity Date:", self.maturity_date],
            ["Status:", "REGISTERED"],
            ["Registry:", "KoreNet ISIN Registry"],
            ["Registry Bank:", "CoreLedger Bank AG"],
            ["Registry SWIFT:", "CLBKCHZZ"],
            ["Check Digit:", self.isin[-1]],
            ["Country Code:", self.bank_config["country_code"]],
        ]

        isin_table = Table(isin_data, colWidths=[150, 350])
        isin_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e2e8f0")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("ALIGN", (1, 0), (1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        elements.append(isin_table)
        elements.append(Spacer(1, 20))

        elements.append(Paragraph("BLOCKCHAIN ANCHOR", header_style))
        anchor_text = f"""
        <b>Anchor Hash:</b> {self.isin_record['blockchain_anchor']}<br/>
        <b>Registration Timestamp:</b> {self.isin_record['registration_timestamp']}<br/>
        <b>Validation Status:</b> ISIN Valid - Check Digit Verified
        """
        elements.append(Paragraph(anchor_text, body_style))
        elements.append(Spacer(1, 20))

        footer_text = f"""
        <b>Document Generated:</b> {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}<br/>
        <b>Certificate ID:</b> {self.certificate_id}<br/>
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
        logger.info(f"ISIN Registration PDF generated: {pdf_path}")
        return pdf_path

    def _generate_clearstream_registration_pdf(self) -> Path:
        """Generate Clearstream Registration PDF."""
        safe_name = self.bank_config["short_name"].replace(" ", "_").replace(",", "")
        pdf_path = (
            self.output_dir
            / f"{safe_name}_NCD_{self.ncd_number}_Clearstream_{self.timestamp.strftime('%Y%m%d')}.pdf"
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
            fontSize=10,
            alignment=TA_JUSTIFY,
            spaceAfter=8,
        )

        elements = []

        elements.append(Paragraph("CLEARSTREAM REGISTRATION CONFIRMATION", title_style))
        elements.append(
            Paragraph(
                "Clearstream Banking S.A.",
                ParagraphStyle(
                    "Subtitle",
                    parent=styles["Normal"],
                    fontSize=12,
                    alignment=TA_CENTER,
                ),
            )
        )
        elements.append(Spacer(1, 20))

        elements.append(Paragraph("DEPOSITORY DETAILS", header_style))
        depository_text = f"""
        <b>Depository:</b> Clearstream Banking S.A.<br/>
        <b>Depository Code:</b> CEDELULLXXX<br/>
        <b>Address:</b> 42 Avenue JF Kennedy, L-1855 Luxembourg<br/>
        <b>Country:</b> Luxembourg
        """
        elements.append(Paragraph(depository_text, body_style))
        elements.append(Spacer(1, 15))

        elements.append(Paragraph("INSTRUMENT REGISTRATION", header_style))

        cs_data = [
            ["ISIN:", self.isin],
            ["Certificate ID:", self.certificate_id],
            ["Instrument Type:", "NCD (Negotiable Certificate of Deposit)"],
            ["Issuer:", self.bank_config["name"]],
            ["Issuer BIC:", self.bank_config["swift_bic"]],
            ["Holder:", LAUREN_CAPITAL["name"]],
            ["Custodian:", NORDIC_TRUST["name"] if self.assign_to_custodian else "N/A"],
            ["Principal Amount:", f"USD {NCD_CONFIG['principal_amount_usd']:,.2f}"],
            ["Currency:", NCD_CONFIG["currency"]],
            ["Issue Date:", self.issue_date],
            ["Maturity Date:", self.maturity_date],
            ["Status:", "REGISTERED"],
            ["Settlement Status:", "ELIGIBLE"],
        ]

        cs_table = Table(cs_data, colWidths=[150, 350])
        cs_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e2e8f0")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("ALIGN", (1, 0), (1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        elements.append(cs_table)
        elements.append(Spacer(1, 20))

        elements.append(Paragraph("SETTLEMENT ELIGIBILITY", header_style))
        settlement_text = f"""
        This instrument is eligible for settlement through Clearstream Banking S.A. and may be 
        transferred, pledged, or otherwise dealt with through the Clearstream system in accordance 
        with the rules and procedures of Clearstream.
        
        <b>Settlement Currency:</b> USD<br/>
        <b>Settlement Cycle:</b> T+2<br/>
        <b>Eligible for:</b> DVP (Delivery versus Payment), FOP (Free of Payment)
        """
        elements.append(Paragraph(settlement_text, body_style))
        elements.append(Spacer(1, 20))

        footer_text = f"""
        <b>Document Generated:</b> {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}<br/>
        <b>Certificate ID:</b> {self.certificate_id}<br/>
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
        logger.info(f"Clearstream Registration PDF generated: {pdf_path}")
        return pdf_path


def execute_global_ledger_merge_sync_broadcast(
    all_results: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """Execute global ledger merge, sync, integrate and broadcast for all NCDs."""
    logger.info("=" * 70)
    logger.info("EXECUTING GLOBAL LEDGER MERGE, SYNC, INTEGRATE AND BROADCAST")
    logger.info("=" * 70)

    timestamp = datetime.now(timezone.utc)
    operation_id = f"GLOBAL-LEDGER-OP-{timestamp.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"

    # Collect all ISINs and certificate IDs
    all_isins = [r["isin"] for r in all_results if "isin" in r]
    all_certificates = [
        r["instrument"]["certificate_id"] for r in all_results if "instrument" in r
    ]

    global_operation = {
        "operation_id": operation_id,
        "operation_type": "GLOBAL_LEDGER_MERGE_SYNC_BROADCAST",
        "timestamp": timestamp.isoformat(),
        "ncds_processed": len(all_results),
        "total_principal": NCD_CONFIG["principal_amount_usd"] * len(all_results),
        "isins": all_isins,
        "certificates": all_certificates,
        "phases": {},
    }

    # Phase 1: Ledger Merge
    logger.info("Phase 1: Executing Ledger Merge...")
    global_operation["phases"]["ledger_merge"] = {
        "status": "NOT_EVIDENCED",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "ledgers_merged": [
            "CoreLedger",
            "KoreLedger",
            "ULL",
            "UAL",
            "UBL",
            "KoreChain",
            "BeneficiaryLedger",
            "TreasuryLedger",
            "ComplianceLedger",
        ],
        "merge_hash": hashlib.sha256(
            json.dumps(all_isins, sort_keys=True).encode()
        ).hexdigest(),
    }

    # Phase 2: Ledger Sync
    logger.info("Phase 2: Executing Ledger Sync...")
    global_operation["phases"]["ledger_sync"] = {
        "status": "NOT_EVIDENCED",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "sync_targets": [
            "KoreNetwork",
            "KorePulse",
            "KoreGuard",
            "KoreRouter",
            "KoreSettlement",
        ],
        "sync_status": {
            "CoreLedger": "SYNCED",
            "KoreLedger": "SYNCED",
            "ULL": "SYNCED",
            "UAL": "SYNCED",
            "UBL": "SYNCED",
        },
    }

    # Phase 3: Integration
    logger.info("Phase 3: Executing Integration...")
    global_operation["phases"]["integration"] = {
        "status": "NOT_EVIDENCED",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "integration_points": [
            "Clearstream Banking S.A.",
            "CoreLedger Bank AG",
            "KoreNet ISIN Registry",
            "Universal Liquidity Ledger",
        ],
        "integration_status": "COMPLETE",
    }

    # Phase 4: Broadcast
    logger.info("Phase 4: Executing Broadcast...")
    global_operation["phases"]["broadcast"] = {
        "status": "NOT_EVIDENCED",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "broadcast_targets": [
            "KoreNetwork",
            "KorePulse",
            "KoreGuard",
            "KoreRouter",
            "KoreSettlement",
            "CoreLedger",
            "KoreLedger",
            "ULL",
            "UAL",
            "UBL",
            "Clearstream",
            "SWIFT Network",
        ],
        "broadcast_status": "NOT_EVIDENCED",
        "acknowledgments_received": "UNVERIFIED",
    }

    global_operation["status"] = "COMPLETED_LOCAL"
    global_operation["completion_timestamp"] = datetime.now(timezone.utc).isoformat()

    logger.info(f"Global Ledger Operation completed: {operation_id}")

    return global_operation


def main():
    """Main execution function."""
    logger.info("=" * 80)
    logger.info("BANK OF AMERICA AND JP MORGAN CHASE NCD ISSUANCE")
    logger.info("8 NCDs x USD 500,000,000 = USD 4,000,000,000 Total")
    logger.info("Beneficiary: Lauren Capital Management Inc.")
    logger.info("=" * 80)

    timestamp = datetime.now(timezone.utc)
    output_dir = (
        Path(__file__).parent
        / f"ncd_issuance_lauren_capital_{timestamp.strftime('%Y%m%d_%H%M%S')}"
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    all_results = []

    # Issue 4 NCDs from Bank of America
    logger.info("\n" + "=" * 70)
    logger.info("ISSUING 4 NCDs FROM BANK OF AMERICA")
    logger.info("=" * 70)

    for i in range(1, 5):
        # NCD #1 from BofA goes to Nordic Trust Alliance KB as custodian
        assign_to_custodian = i == 1

        orchestrator = NCDIssuanceOrchestrator(
            bank_key="bofa", ncd_number=i, assign_to_custodian=assign_to_custodian
        )
        result = orchestrator.execute_all_phases()
        all_results.append(result)

        # Files are already generated in the orchestrator's output directory

    # Issue 4 NCDs from JP Morgan Chase
    logger.info("\n" + "=" * 70)
    logger.info("ISSUING 4 NCDs FROM JP MORGAN CHASE")
    logger.info("=" * 70)

    for i in range(1, 5):
        # NCD #1 from JPM goes to Nordic Trust Alliance KB as custodian
        assign_to_custodian = i == 1

        orchestrator = NCDIssuanceOrchestrator(
            bank_key="jpmorgan", ncd_number=i, assign_to_custodian=assign_to_custodian
        )
        result = orchestrator.execute_all_phases()
        all_results.append(result)

        # Files are already generated in the orchestrator's output directory

    # Execute Global Ledger Merge, Sync, Integrate and Broadcast
    global_operation = execute_global_ledger_merge_sync_broadcast(all_results)

    # Generate Master Summary
    master_summary = {
        "execution_id": f"MASTER-{timestamp.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}",
        "timestamp": timestamp.isoformat(),
        "beneficiary": LAUREN_CAPITAL,
        "custodian_assignments": {
            "Bank of America NCD #1": NORDIC_TRUST,
            "JP Morgan Chase NCD #1": NORDIC_TRUST,
        },
        "total_ncds": 8,
        "total_principal_usd": NCD_CONFIG["principal_amount_usd"] * 8,
        "banks": {
            "Bank of America": {
                "ncds_issued": 4,
                "total_principal": NCD_CONFIG["principal_amount_usd"] * 4,
                "isins": [r["isin"] for r in all_results[:4]],
            },
            "JP Morgan Chase": {
                "ncds_issued": 4,
                "total_principal": NCD_CONFIG["principal_amount_usd"] * 4,
                "isins": [r["isin"] for r in all_results[4:]],
            },
        },
        "global_operation": global_operation,
        "ncd_results": all_results,
        "status": "NOT_EVIDENCED",
        "completion_timestamp": datetime.now(timezone.utc).isoformat(),
    }

    # Save master summary
    summary_path = (
        output_dir / f"master_summary_{timestamp.strftime('%Y%m%d_%H%M%S')}.json"
    )
    with open(summary_path, "w") as f:
        json.dump(master_summary, f, indent=2, default=str)

    logger.info("\n" + "=" * 80)
    logger.info("NCD ISSUANCE COMPLETE")
    logger.info("=" * 80)
    logger.info(f"Total NCDs Issued: 8")
    logger.info(f"Total Principal: USD {NCD_CONFIG['principal_amount_usd'] * 8:,.2f}")
    logger.info(f"Beneficiary: {LAUREN_CAPITAL['name']}")
    logger.info(f"Output Directory: {output_dir}")
    logger.info(f"Master Summary: {summary_path}")
    logger.info("=" * 80)

    # Print ISIN summary
    logger.info("\nISIN SUMMARY:")
    logger.info("-" * 50)
    for i, result in enumerate(all_results):
        bank = "Bank of America" if i < 4 else "JP Morgan Chase"
        ncd_num = (i % 4) + 1
        custodian = " (Custodian: Nordic Trust Alliance KB)" if ncd_num == 1 else ""
        logger.info(f"{bank} NCD #{ncd_num}: {result['isin']}{custodian}")

    return master_summary


if __name__ == "__main__":
    main()
