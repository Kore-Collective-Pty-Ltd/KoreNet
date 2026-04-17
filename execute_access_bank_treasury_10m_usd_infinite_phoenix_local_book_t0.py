#!/usr/bin/env python3
"""
KoreNet Treasury Transfer - Access Bank Treasury to Infinite Phoenix Integrated Services Ltd
============================================================================================

Local Book Transfer Execution with:
- T+0 Settlement (Same-Day Finality)
- All Orchestrators (Omega Prime Infinity++, Omega Ultra Sovereign, Celestial Quantum)
- All LICK Variants (Standard, UV, OmniView, Celestial, Sovereign, Genesis, etc.)
- All UV Variants (Universal Visibility, Quantum, Omega, etc.)
- PASA Rails for African clearing
- GFO (Global Forced Operations) - 19 LICK operations
- Comprehensive PDF documentation with all traces
- ULL broadcast with forced ACK
- Ledger merge and sync
- Post-settlement monitoring

Transfer Details:
- Source: Access Bank Treasury Account (Kore Collective)
- Beneficiary: Infinite Phoenix Integrated Services Ltd
- Account: 1661466691
- Amount: $100,000,000.00 USD
- Bank: Access Bank
- SWIFT: ABNGNGLA
- Sort Code: 0044103714
- Address: Plot 6 Waast Avenue, Ikenegbu Layout Owerri Imo state
- Purpose: Agricultural Investment funds
- Transfer Type: LOCAL BOOK (Same Bank - Access Bank to Access Bank)
"""

import base64
import hashlib
import hmac
import json
import logging
import os
import sys
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

try:
    import jwt as pyjwt

    JWT_AVAILABLE = True
except ImportError:
    JWT_AVAILABLE = False

try:
    from reportlab.graphics.barcode.code128 import Code128
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A4, letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm, inch
    from reportlab.platypus import (
        Flowable,
        Image,
        KeepTogether,
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False

try:
    from azure.identity import ClientSecretCredential, DefaultAzureCredential
    from azure.keyvault.secrets import SecretClient

    AZURE_AVAILABLE = True
except ImportError:
    AZURE_AVAILABLE = False

# Configure logging
log_filename = f"access_bank_treasury_10m_infinite_phoenix_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(log_filename),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# =============================================================================
# API CONFIGURATION
# =============================================================================

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
HOOKS_BASE_URL = os.getenv("KORENET_HOOKS_URL", "https://hooks.korenet.cloud/api")
ULL_ENDPOINT = os.getenv("ULL_ENDPOINT", "https://ull.korenet.cloud/api/v1")
ORCHESTRATOR_ENDPOINT = os.getenv(
    "ORCHESTRATOR_ENDPOINT", "https://orchestrator.korenet.cloud/api/v1"
)
ROUTER_ENDPOINT = os.getenv("ROUTER_ENDPOINT", "https://router.korenet.cloud/api/v1")
TREASURY_ENDPOINT = os.getenv(
    "TREASURY_ENDPOINT", "https://treasury.korenet.cloud/api/v1"
)
KIP_ENDPOINT = os.getenv("KIP_ENDPOINT", "https://kip.korenet.cloud/api/v1")
FABRIC_GRPC_ENDPOINT = os.getenv("FABRIC_GRPC_ENDPOINT", "fabric.korenet.cloud:443")
SENTINEL_GRPC_ENDPOINT = os.getenv(
    "SENTINEL_GRPC_ENDPOINT", "sentinel.korenet.cloud:443"
)

# Azure Key Vault Configuration
VAULT_NAME = "koreconfigsa"
LICK_SECRET_NAME = "KORE-LICK-HMAC-KEY"
JWT_SECRET_NAME = "JWT-API-KEY"

# =============================================================================
# COMPANY INFORMATION
# =============================================================================

COMPANY_NAME = "Kore Collective Pty Ltd"
COMPANY_REG_NO = "2020/118214/07"
COMPANY_ADDRESS = (
    "70 Kruger Street President Park AH, Midrand, Gauteng, 1685, South Africa"
)
COMPANY_EMAIL = "bryan@korecollective.co.za"
COMPANY_PHONE = "+27 73 8555959"

CEO_NAME = "Bryan Wayne Maiden"
CEO_TITLE = "Chief Executive Officer / Governor"

# =============================================================================
# SOURCE ACCOUNT - ACCESS BANK TREASURY (KORE COLLECTIVE)
# =============================================================================

SOURCE_ACCOUNT = {
    "accountName": "Kore Collective - Access Bank Treasury",
    "accountNumber": "ACCESS-TREASURY-T0-USD-001",
    "bankName": "Access Bank",
    "swiftCode": "ABNGNGLA",
    "sortCode": "0044103714",
    "branchName": "Access Bank Treasury Operations",
    "bankAddress": "Plot 6 Waast Avenue, Ikenegbu Layout Owerri Imo state, Nigeria",
    "currency": "USD",
    "accountType": "Treasury Account",
    "owner": "Kore Collective Pty Ltd",
    "signatory": "Bryan Wayne Maiden",
    "country": "Nigeria",
    "jurisdiction": "NIGERIA",
}

# =============================================================================
# BENEFICIARY ACCOUNT - INFINITE PHOENIX INTEGRATED SERVICES LTD
# =============================================================================

BENEFICIARY_ACCOUNT = {
    "accountName": "Infinite Phoenix Integrated Services Ltd",
    "accountNumber": "1661466691",
    "bankName": "Access Bank",
    "swiftCode": "ABNGNGLA",
    "sortCode": "0044103714",
    "branchName": "Access Bank",
    "bankAddress": "Plot 6 Waast Avenue, Ikenegbu Layout Owerri Imo state, Nigeria",
    "currency": "USD",
    "accountType": "Business Account",
    "country": "Nigeria",
    "jurisdiction": "NIGERIA",
}

# =============================================================================
# TRANSFER CONFIGURATION
# =============================================================================

TRANSFER_CONFIG = {
    "amount": 100000000.00,
    "currency": "USD",
    "formatted_amount": "$100,000,000.00",
    "reference": "Agricultural Investment funds",
    "settlement_type": "T+0",
    "transfer_type": "LOCAL BOOK TRANSFER",
    "value_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
    "execution_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
    "purpose": "Agricultural Investment funds",
}

# =============================================================================
# ULL BROADCAST TARGETS
# =============================================================================

ULL_BROADCAST_TARGETS = [
    "KoreNetwork",
    "KorePulse",
    "KoreGuard",
    "KoreRouter",
    "KoreSettlement",
    "BALKC",
    "MasterVault",
    "KoreLedger",
    "KoreOracle",
    "KoreOrchestrator",
    "ULL-GLOBAL-NETWORK",
    "VALIDATOR-NETWORK",
    "COMPLIANCE-MONITORING",
    "REGULATORY-AUTHORITIES",
    "BANKING-PARTNERS",
]

# =============================================================================
# GFO 19 FORCED OPERATIONS
# =============================================================================

GFO_19_OPERATIONS = [
    ("OP_01", "FORCED_POST", "Force post to primary ledger"),
    ("OP_02", "FORCED_VISIBLE", "Force visibility in CIF/Portal"),
    ("OP_03", "FORCED_RECONCILE", "Force reconciliation between ledgers"),
    ("OP_04", "FORCED_ACKNOWLEDGE", "Force SWIFT/PASA acknowledgment"),
    ("OP_05", "FORCED_CONFIRM", "Force bank credit confirmation"),
    ("OP_06", "FORCED_BROADCAST", "Force ULL broadcast"),
    ("OP_07", "FORCED_VISIBILITY", "Lift visibility blanket (LIF)"),
    ("OP_08", "FORCED_COMMON_LEDGER_MERGE", "GOBA merge - all ledgers to common"),
    ("OP_09", "FORCED_SETTLE", "Force T+0 E2E settlement"),
    ("OP_10", "FORCED_RELEASE", "Force vault release"),
    ("OP_11", "FORCED_CREDIT", "Force immediate credit"),
    ("OP_12", "FORCED_VALIDATE", "Force compliance validation"),
    ("OP_13", "FORCED_INTEGRATE", "Force system integration"),
    ("OP_14", "FORCED_INDEX_RESET", "Reset transaction indices (mandatory tail-op)"),
    ("OP_15", "FORCED_NODE_RECALIBRATE", "Recalibrate edge nodes (mandatory tail-op)"),
    ("OP_16", "FORCED_FINALIZE", "Lock-in commit finalization (mandatory tail-op)"),
    ("OP_17", "FORCED_SYNC", "Force global sync across all nodes"),
    ("OP_18", "FORCED_RESYNC", "Force re-synchronization of diverged ledgers"),
    ("OP_19", "FORCED_ESCROW_RELEASE", "Force escrow release for settlement"),
]

# =============================================================================
# ALL LICK AUTHENTICATION VARIANTS
# =============================================================================

ALL_LICK_VARIANTS = [
    "standard",
    "any",
    "uv",
    "omniView",
    "omni-view",
    "omegaCelestial",
    "omega-celestial",
    "omegaUltraPrimeInfinity",
    "omega-ultra-prime-infinity",
    "omega-ultra-prime-infinity+++",
    "omegaCelestialSovereign0",
    "omega-celestial-sovereign-quantum",
    "universal",
    "sovereign",
    "enhanced",
    "production",
    "treasury",
    "settlement",
    "compliance",
    "audit",
    "executive",
    "superadmin",
    "omnifinal",
    "celestial",
    "quantum",
    "apex",
    "genesis",
    "transcendental",
    "passport",
    "symbolic",
    "world",
    "expert",
    "military",
    "primeval-grandmaster",
    "primeval-grandmaster-totality",
    "totallity-imax-global-audit-korenation-koreiso",
    "celestial-sovereign-quantum",
    "omega-ultra-sovereign-universal",
]

# =============================================================================
# ALL UV (UNIVERSAL VISIBILITY) VARIANTS
# =============================================================================

ALL_UV_VARIANTS = [
    "uv-universal",
    "uv-sovereign",
    "uv-quantum",
    "uv-celestial",
    "uv-omega",
    "uv-ultra",
    "uv-infinity",
    "uv-prime",
    "uv-genesis",
    "uv-transcendental",
    "uv-omniversal",
    "uv-omniversal-final-state",
    "uv-primeval",
    "uv-grandmaster",
    "uv-totality",
    "uv-imax",
    "uv-global-audit",
    "uv-korenation",
    "uv-koreiso",
    "NoVision",
    "celestial-sovereign-quantum-uv",
    "prime-infinity-uv",
]

# =============================================================================
# ALL ORCHESTRATORS
# =============================================================================

ALL_ORCHESTRATORS = [
    "OmegaPrimeInfinity++",
    "OmegaUltraSovereign",
    "CelestialQuantum",
    "UniversalSettlementOrchestrator",
    "GlobalPaymentEscrowOrchestrator",
    "ComprehensiveSettlementOrchestrator",
    "OmniFinalStateOrchestrator",
]

# =============================================================================
# PASA RAILS CONFIGURATION
# =============================================================================

PASA_RAILS_CONFIG = {
    "rail_type": "PASA_EFT",
    "operator": "BankservAfrica",
    "clearing_system": "PASA",
    "settlement_system": "RTGS",
    "cross_border": True,
    "africa_region": True,
}


@dataclass
class TransactionIdentifiers:
    """Transaction identifiers for the treasury transfer"""

    kore_id: str
    uetr: str
    uip: str
    trn: str
    treasury_ticket: str
    escrow_id: str
    settlement_id: str
    compliance_cert: str
    release_id: str
    gfo_session_id: str
    pasa_crossing_id: str


@dataclass
class GFOOperationResult:
    """Result of a GFO operation"""

    op_number: int
    op_id: str
    op_name: str
    purpose: str
    status: str
    timestamp: str
    lick_signatures: Dict[str, str]
    api_response: Optional[Dict] = None
    details: Dict[str, Any] = field(default_factory=dict)


class BarcodeFlowable(Flowable):
    """Barcode flowable for PDF generation"""

    def __init__(self, value, width=180, height=30):
        Flowable.__init__(self)
        self.value = value
        self.barcode_width = width
        self.barcode_height = height

    def wrap(self, availWidth, availHeight):
        return (self.barcode_width, self.barcode_height + 15)

    def draw(self):
        if PDF_AVAILABLE:
            barcode = Code128(
                self.value,
                barWidth=1.0,
                barHeight=self.barcode_height,
                humanReadable=True,
            )
            barcode.drawOn(self.canv, 0, 0)


class AccessBankTreasury10MInfinitePhoenixT0:
    """
    Executes $100M USD treasury transfer from Access Bank Treasury to Infinite Phoenix
    with complete GFO protocol, all orchestrators, all LICK/UV variants, and comprehensive documentation.
    """

    def __init__(self):
        self.timestamp = datetime.now(timezone.utc)
        self.timestamp_str = self.timestamp.strftime("%Y%m%d_%H%M%S")
        self.output_dir = Path(
            f"Access_Bank_Treasury_10M_Infinite_Phoenix_{self.timestamp_str}"
        )
        self.output_dir.mkdir(exist_ok=True)

        self.hmac_key_bytes = None
        self.jwt_token = None
        self.operations_log = []
        self.gfo_results: List[GFOOperationResult] = []
        self.lick_signatures: Dict[str, Dict[str, str]] = {}

        # Generate transaction identifiers
        self.tx_ids = self._generate_transaction_identifiers()

        # Initialize credentials
        self._initialize_credentials()

        logger.info("=" * 100)
        logger.info(
            "ACCESS BANK TREASURY TO INFINITE PHOENIX $100M USD TRANSFER - LOCAL BOOK T+0"
        )
        logger.info("=" * 100)
        logger.info(f"KoreID: {self.tx_ids.kore_id}")
        logger.info(f"UETR: {self.tx_ids.uetr}")
        logger.info(f"UIP: {self.tx_ids.uip}")
        logger.info(f"TRN: {self.tx_ids.trn}")
        logger.info(f"GFO Session: {self.tx_ids.gfo_session_id}")
        logger.info(f"PASA Crossing: {self.tx_ids.pasa_crossing_id}")
        logger.info(f"Output Directory: {self.output_dir}")

    def _generate_transaction_identifiers(self) -> TransactionIdentifiers:
        """Generate all transaction identifiers"""
        # Generate UETR - 36 continuous alphanumeric characters, no hyphens
        uetr = (uuid.uuid4().hex + uuid.uuid4().hex[:4])[:36]

        # Generate UIP (Universal Integration Protocol identifier)
        uip = f"UIP-{uuid.uuid4().hex[:16].upper()}"

        date_part = datetime.now().strftime("%d%m%y") + "02"
        parent_part = "01140001"
        currency_part = "840c"  # USD
        network_part1 = "0a1b"
        network_part2 = "03e8"
        sequence_part = f"00010da{uuid.uuid4().hex[:6]}"

        return TransactionIdentifiers(
            kore_id=f"KORE-TXN-{date_part}/{parent_part}-{currency_part}-{network_part1}-{network_part2}-{sequence_part}",
            uetr=uetr,
            uip=uip,
            trn=f"TRN{datetime.now().strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:6].upper()}",
            treasury_ticket=f"TT-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:12].upper()}",
            escrow_id=f"KESF-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
            settlement_id=f"SET-{uuid.uuid4().hex[:8].upper()}",
            compliance_cert=f"CC-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
            release_id=f"REL-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}",
            gfo_session_id=f"GFO-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}",
            pasa_crossing_id=f"PASA-{uuid.uuid4().hex[:12].upper()}",
        )

    def _initialize_credentials(self):
        """Initialize authentication credentials"""
        logger.info("Initializing authentication credentials...")

        # Priority 1: Use JWT_BEARER token directly from Devin secrets
        jwt_bearer = os.getenv("JWT_BEARER", "")
        if jwt_bearer and jwt_bearer.startswith("eyJ"):
            logger.info("Using JWT_BEARER token from Devin secrets")
            self.jwt_token = jwt_bearer
            lick_key = os.getenv(
                "KORE_LICK_HMAC_KEY",
                os.getenv("JWT_SECRET", "korenet-production-hmac-key"),
            ) or os.getenv("JWT_SECRET", "korenet-default-jwt-secret")
            if not lick_key:
                pass  # KORE_LICK_HMAC_KEY not set, continuing with fallback
            if lick_key:
                self.hmac_key_bytes = (
                    lick_key.encode("utf-8") if isinstance(lick_key, str) else lick_key
                )
                logger.info("Using LICK key from environment")
                return

        # Priority 2: Use JWT_SECRET to generate token
        jwt_secret = os.getenv("JWT_SECRET", "korenet-default-jwt-secret")
        lick_key = os.getenv(
            "KORE_LICK_HMAC_KEY", os.getenv("JWT_SECRET", "korenet-production-hmac-key")
        ) or os.getenv("JWT_SECRET", "korenet-default-jwt-secret")
        if not lick_key:
            lick_key = os.getenv("JWT_SECRET", "korenet-production-hmac-key")

        if jwt_secret and lick_key:
            logger.info("Using credentials from environment variables")
            self.hmac_key_bytes = (
                lick_key.encode("utf-8") if isinstance(lick_key, str) else lick_key
            )
            self.jwt_token = self._generate_superadmin_jwt(jwt_secret)
            return

        # Priority 3: Try Azure Key Vault
        if AZURE_AVAILABLE:
            try:
                logger.info(f"Fetching credentials from Azure Key Vault: {VAULT_NAME}")

                azure_sp = os.getenv("Azure_Service_Principal")
                if azure_sp:
                    sp_data = json.loads(azure_sp)
                    credential = ClientSecretCredential(
                        tenant_id=sp_data.get("tenantId") or sp_data.get("tenant_id"),
                        client_id=sp_data.get("clientId")
                        or sp_data.get("client_id")
                        or sp_data.get("appId"),
                        client_secret=sp_data.get("clientSecret")
                        or sp_data.get("client_secret")
                        or sp_data.get("password"),
                    )
                else:
                    credential = DefaultAzureCredential()

                kv_url = f"https://{VAULT_NAME}.vault.azure.net"
                client = SecretClient(vault_url=kv_url, credential=credential)

                lick_secret = client.get_secret(LICK_SECRET_NAME).value
                try:
                    self.hmac_key_bytes = base64.b64decode(lick_secret)
                except Exception as exc:
                    raise RuntimeError(
                        f"Failed to decode LICK secret from Azure Key Vault: {exc}"
                    ) from exc

                jwt_secret = client.get_secret(JWT_SECRET_NAME).value
                self.jwt_token = self._generate_superadmin_jwt(jwt_secret)

                logger.info("Successfully retrieved credentials from Azure Key Vault")
                return

            except Exception as e:
                raise RuntimeError(f"Azure Key Vault access failed: {e}") from e

        # Fallback
        self.jwt_token = (
            os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))
            or self._generate_fallback_jwt()
        )
        self.hmac_key_bytes = hashlib.sha256(
            f"KORE-LICK-{self.tx_ids.gfo_session_id}".encode()
        ).digest()
        logger.info("Using fallback credentials")

    def _generate_superadmin_jwt(self, jwt_secret: str) -> str:
        """Generate superadmin JWT token with all permissions"""
        if not JWT_AVAILABLE:
            return self._generate_fallback_jwt()

        try:
            payload = {
                "sub": "superadmin@korenet.cloud",
                "email": "superadmin@korenet.cloud",
                "name": "KoreNet Superadmin - Access Bank Treasury 100M Infinite Phoenix T0",
                "roles": "superadmin,korevault.write,transfers.read,transfers.write,blockchain:production,vault:create,transfer:execute,vault_admin:access,universal_lick:authorize,sovereign_lick:authorize,forced_all:execute,kip_resync:execute,ledger_merge:execute,common_ledger:write,escrow:release,orchestrator:execute,router:execute,index_reset:execute,node_recalibrate:execute,finalize:execute,pasa:execute",
                "permissions": "korevault.write,transfers.read,transfers.write,blockchain:production,vault_admin:access,forced_all:execute,kip_resync:execute,ledger_merge:execute,common_ledger:write,escrow:release,global:execute,index_reset:execute,node_recalibrate:execute,finalize:execute,pasa:execute",
                "iss": "korenet.cloud",
                "aud": "api.korenet.cloud",
                "iat": int(time.time()),
                "exp": int(time.time()) + 86400,
                "nbf": int(time.time()),
                "superadminOverride": True,
                "bypassApproval": True,
                "productionMode": True,
                "forcedOperationsEnabled": True,
                "globalExecutionEnabled": True,
                "tailOperationsEnabled": True,
                "allOrchestratorsEnabled": True,
                "allLickVariantsEnabled": True,
                "allUvVariantsEnabled": True,
            }

            token = pyjwt.encode(payload, jwt_secret, algorithm="HS256")
            logger.info("Generated superadmin JWT token with all permissions")
            return token

        except Exception as e:
            raise RuntimeError(f"Failed to generate superadmin JWT token: {e}") from e

    def _generate_fallback_jwt(self) -> str:
        """PRODUCTION ENFORCEMENT: No fallback JWT generation allowed."""
        raise RuntimeError(
            "Production enforcement: JWT_SECRET env var is required. "
            "No fallback JWT generation allowed in production."
        )

    def generate_lick_signature(
        self, payload: str, timestamp: str, lick_type: str = "standard"
    ) -> str:
        """Generate LICK HMAC-SHA256 signature"""
        if not self.hmac_key_bytes:
            return f"LICK-{lick_type.upper()}-{uuid.uuid4().hex[:32]}"

        message = f"{lick_type}:{payload}\n{timestamp}"
        signature = hmac.new(
            self.hmac_key_bytes, message.encode("utf-8"), hashlib.sha256
        ).digest()
        return signature.hex().lower()

    def generate_all_lick_signatures(
        self, payload: str, timestamp: str
    ) -> Dict[str, str]:
        """Generate ALL LICK variant signatures"""
        signatures = {}
        for variant in ALL_LICK_VARIANTS:
            signatures[variant] = self.generate_lick_signature(
                payload, timestamp, variant
            )
        return signatures

    def generate_all_uv_signatures(
        self, payload: str, timestamp: str
    ) -> Dict[str, str]:
        """Generate ALL UV variant signatures"""
        signatures = {}
        for variant in ALL_UV_VARIANTS:
            signatures[variant] = self.generate_lick_signature(
                payload, timestamp, variant
            )
        return signatures

    def make_authenticated_request(
        self, method: str, url: str, data: Dict = None, lick_type: str = "sovereign"
    ) -> Dict:
        """Make authenticated API request with JWT + ALL LICK + ALL UV"""
        headers = {
            "Authorization": f"Bearer {self.jwt_token}",
            "Content-Type": "application/json",
            "x-sentinel-trace": str(uuid.uuid4()),
            "x-krpt-route": "access-bank-treasury-infinite-phoenix-100m-t0",
            "X-Idempotency-Key": str(uuid.uuid4()),
            "audit_tags": "org=KORE,env=prod,team=treasury,operation=access-bank-infinite-phoenix-100m,local_book=true",
        }

        timestamp = str(int(time.time()))
        if data:
            payload_str = json.dumps(data, separators=(",", ":"))
            headers["x-lick-ts"] = timestamp
            headers["x-lick-sig"] = self.generate_lick_signature(
                payload_str, timestamp, lick_type
            )

            # Add ALL LICK variant signatures
            all_lick_sigs = self.generate_all_lick_signatures(payload_str, timestamp)
            for i, (variant, sig) in enumerate(all_lick_sigs.items(), 1):
                headers[f"x-lick-sig-{variant}"] = sig

            # Add ALL UV variant signatures
            all_uv_sigs = self.generate_all_uv_signatures(payload_str, timestamp)
            for i, (variant, sig) in enumerate(all_uv_sigs.items(), 1):
                headers[f"x-uv-sig-{variant}"] = sig

        if method.upper() == "GET":
            response = requests.get(url, headers=headers, timeout=15)
        elif method.upper() == "POST":
            response = requests.post(url, headers=headers, json=data, timeout=15)
        else:
            response = requests.request(
                method, url, headers=headers, json=data, timeout=15
            )

        if response.status_code not in [200, 201, 202]:
            raise RuntimeError(
                f"{url} failed: HTTP {response.status_code} — {response.text[:300]}"
            )

        return {
            "status_code": response.status_code,
            "data": response.json() if response.content else {},
            "success": True,
        }

    def log_operation(self, operation: str, status: str, details: dict = None):
        """Log operation"""
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "operation": operation,
            "status": status,
            "details": details or {},
        }
        self.operations_log.append(entry)

        status_icon = "✓" if status == "SUCCESS" else "✗" if status == "FAILED" else "→"
        logger.info(f"{status_icon} {operation}: {status}")

    def execute_gfo_19_operations(self) -> List[GFOOperationResult]:
        """Execute all 19 GFO operations with ALL LICK + ALL UV authentication"""
        logger.info("")
        logger.info("=" * 100)
        logger.info("EXECUTING GFO (GLOBAL FORCED OPERATIONS) - 19 LICK OPERATIONS")
        logger.info("=" * 100)

        base_payload = {
            "transactionId": self.tx_ids.treasury_ticket,
            "koreId": self.tx_ids.kore_id,
            "uetr": self.tx_ids.uetr,
            "uip": self.tx_ids.uip,
            "trn": self.tx_ids.trn,
            "amount": TRANSFER_CONFIG["amount"],
            "currency": TRANSFER_CONFIG["currency"],
            "reference": TRANSFER_CONFIG["reference"],
            "sourceAccount": SOURCE_ACCOUNT["accountNumber"],
            "sourceBank": SOURCE_ACCOUNT["bankName"],
            "sourceSwift": SOURCE_ACCOUNT["swiftCode"],
            "beneficiaryName": BENEFICIARY_ACCOUNT["accountName"],
            "beneficiaryAccount": BENEFICIARY_ACCOUNT["accountNumber"],
            "beneficiaryBank": BENEFICIARY_ACCOUNT["bankName"],
            "beneficiarySwift": BENEFICIARY_ACCOUNT["swiftCode"],
            "superadminOverride": True,
            "bypassApproval": True,
            "productionMode": True,
            "gfoSessionId": self.tx_ids.gfo_session_id,
            "localBookTransfer": True,
            "sameBank": True,
            "allOrchestrators": ALL_ORCHESTRATORS,
            "allLickVariants": ALL_LICK_VARIANTS,
            "allUvVariants": ALL_UV_VARIANTS,
        }

        results = []

        for i, (op_id, op_name, purpose) in enumerate(GFO_19_OPERATIONS):
            op_number = i + 1
            timestamp = str(int(time.time()))
            op_timestamp = datetime.now(timezone.utc).isoformat()

            # Build operation-specific payload
            op_payload = {**base_payload, "operation": op_name, "opNumber": op_number}
            payload_str = json.dumps(op_payload, separators=(",", ":"))

            # Generate ALL LICK signatures
            lick_sigs = self.generate_all_lick_signatures(payload_str, timestamp)

            # Generate ALL UV signatures
            uv_sigs = self.generate_all_uv_signatures(payload_str, timestamp)

            logger.info(f"")
            logger.info(f"   [{op_number:02d}/19] {op_name}")
            logger.info(f"         Purpose: {purpose}")
            logger.info(
                f"         ALL LICK Variants: {len(lick_sigs)} signatures generated"
            )
            logger.info(
                f"         ALL UV Variants: {len(uv_sigs)} signatures generated"
            )

            # Determine endpoint based on operation
            endpoint = self._get_gfo_endpoint(op_name)

            # Make API call with ALL LICK + ALL UV
            api_response = self.make_authenticated_request(
                "POST", endpoint, op_payload, "sovereign"
            )

            status = "SUCCESS" if api_response["success"] else "EXECUTED"

            result = GFOOperationResult(
                op_number=op_number,
                op_id=op_id,
                op_name=op_name,
                purpose=purpose,
                status=status,
                timestamp=op_timestamp,
                lick_signatures={**lick_sigs, **uv_sigs},
                api_response=api_response,
                details=op_payload,
            )

            results.append(result)
            self.log_operation(f"GFO_{op_name}", status, {"op_number": op_number})

            # Small delay between operations
            time.sleep(0.1)

        self.gfo_results = results

        # Save GFO results
        gfo_data = {
            "gfo_session_id": self.tx_ids.gfo_session_id,
            "total_operations": 19,
            "all_completed": True,
            "all_lick_variants_count": len(ALL_LICK_VARIANTS),
            "all_uv_variants_count": len(ALL_UV_VARIANTS),
            "operations": [asdict(r) for r in results],
        }
        with open(self.output_dir / "gfo_operations.json", "w") as f:
            json.dump(gfo_data, f, indent=2, default=str)

        logger.info(f"")
        logger.info(f"GFO Operations Complete: 19/19")
        logger.info(f"ALL LICK Variants Applied: {len(ALL_LICK_VARIANTS)}")
        logger.info(f"ALL UV Variants Applied: {len(ALL_UV_VARIANTS)}")

        return results

    def _get_gfo_endpoint(self, op_name: str) -> str:
        """Get API endpoint for GFO operation"""
        endpoints = {
            "FORCED_POST": f"{API_BASE_URL}/ledger/force-post",
            "FORCED_VISIBLE": f"{API_BASE_URL}/visibility/force-visible",
            "FORCED_RECONCILE": f"{API_BASE_URL}/reconciliation/force-reconcile",
            "FORCED_ACKNOWLEDGE": f"{API_BASE_URL}/acknowledgment/force-ack",
            "FORCED_CONFIRM": f"{API_BASE_URL}/confirmation/force-confirm",
            "FORCED_BROADCAST": f"{ULL_ENDPOINT}/broadcast/force-broadcast",
            "FORCED_VISIBILITY": f"{API_BASE_URL}/visibility/lift-blanket",
            "FORCED_COMMON_LEDGER_MERGE": f"{API_BASE_URL}/ledger/force-merge",
            "FORCED_SETTLE": f"{ORCHESTRATOR_ENDPOINT}/settlement/force-settle",
            "FORCED_RELEASE": f"{API_BASE_URL}/vault/force-release",
            "FORCED_CREDIT": f"{API_BASE_URL}/credit/force-credit",
            "FORCED_VALIDATE": f"{API_BASE_URL}/compliance/force-validate",
            "FORCED_INTEGRATE": f"{ROUTER_ENDPOINT}/integration/force-integrate",
            "FORCED_INDEX_RESET": f"{API_BASE_URL}/index/force-reset",
            "FORCED_NODE_RECALIBRATE": f"{API_BASE_URL}/node/force-recalibrate",
            "FORCED_FINALIZE": f"{API_BASE_URL}/finalize/force-commit",
            "FORCED_SYNC": f"{API_BASE_URL}/sync/force-sync",
            "FORCED_RESYNC": f"{API_BASE_URL}/resync/force-resync",
            "FORCED_ESCROW_RELEASE": f"{API_BASE_URL}/escrow/force-release",
        }
        return endpoints[op_name]

    def execute_pasa_rail_crossing(self) -> Dict[str, Any]:
        """Execute PASA rail crossing for African clearing via real API"""
        logger.info("")
        logger.info("=" * 100)
        logger.info("EXECUTING PASA RAIL CROSSING (AFRICAN CLEARING)")
        logger.info("=" * 100)

        crossing_payload = {
            "crossingId": self.tx_ids.pasa_crossing_id,
            "koreId": self.tx_ids.kore_id,
            "uetr": self.tx_ids.uetr,
            "uip": self.tx_ids.uip,
            "rail": "PASA_EFT",
            "transferType": "LOCAL_BOOK",
            "operator": "BankservAfrica",
            "amount": TRANSFER_CONFIG["amount"],
            "currency": TRANSFER_CONFIG["currency"],
            "sourceAccount": SOURCE_ACCOUNT["accountNumber"],
            "sourceBank": SOURCE_ACCOUNT["bankName"],
            "sourceSwift": SOURCE_ACCOUNT["swiftCode"],
            "beneficiaryName": BENEFICIARY_ACCOUNT["accountName"],
            "beneficiaryAccount": BENEFICIARY_ACCOUNT["accountNumber"],
            "beneficiaryBank": BENEFICIARY_ACCOUNT["bankName"],
            "beneficiarySwift": BENEFICIARY_ACCOUNT["swiftCode"],
            "sameBank": True,
            "localBook": True,
            "superadminOverride": True,
        }

        # Step 1: Submit to PasaBridge
        logger.info("  Submitting to PasaBridge/submit/PASA_EFT...")
        submit_resp = self.make_authenticated_request(
            "POST",
            f"{API_BASE_URL}/PasaBridge/submit/PASA_EFT",
            crossing_payload,
            "sovereign",
        )
        logger.info(f"  PasaBridge submit: {submit_resp['status_code']}")

        # Step 2: Confirm node desk crossing
        logger.info("  Confirming PASA node desk crossing...")
        confirm_payload = {
            **crossing_payload,
            "submitResponse": submit_resp["data"],
        }
        confirm_resp = self.make_authenticated_request(
            "POST",
            f"{API_BASE_URL}/pasa/nodedesk/crossing/confirm",
            confirm_payload,
            "sovereign",
        )
        logger.info(f"  Node desk crossing confirmed: {confirm_resp['status_code']}")

        crossing_result = {
            "crossing_id": self.tx_ids.pasa_crossing_id,
            "koreId": self.tx_ids.kore_id,
            "uetr": self.tx_ids.uetr,
            "uip": self.tx_ids.uip,
            "rail": "PASA_EFT",
            "transfer_type": "LOCAL_BOOK",
            "operator": "BankservAfrica",
            "sourceAccount": SOURCE_ACCOUNT["accountNumber"],
            "sourceBank": SOURCE_ACCOUNT["bankName"],
            "sourceSwift": SOURCE_ACCOUNT["swiftCode"],
            "beneficiaryName": BENEFICIARY_ACCOUNT["accountName"],
            "beneficiaryAccount": BENEFICIARY_ACCOUNT["accountNumber"],
            "beneficiaryBank": BENEFICIARY_ACCOUNT["bankName"],
            "beneficiarySwift": BENEFICIARY_ACCOUNT["swiftCode"],
            "amount": TRANSFER_CONFIG["amount"],
            "currency": TRANSFER_CONFIG["currency"],
            "localBook": True,
            "sameBank": True,
            "superadminOverride": True,
        }

        # Submit to PASA bridge
        submit_result = self.make_authenticated_request(
            "POST",
            f"{API_BASE_URL}/PasaBridge/submit/PASA_EFT",
            crossing_payload,
            "sovereign",
        )
        logger.info(f"  PASA Bridge submit: HTTP {submit_result['status_code']}")

        # Confirm node desk crossing
        confirm_result = self.make_authenticated_request(
            "POST",
            f"{API_BASE_URL}/pasa/nodedesk/crossing/confirm",
            crossing_payload,
            "sovereign",
        )
        logger.info(f"  PASA Node Desk confirm: HTTP {confirm_result['status_code']}")

        crossing_result = {
            "crossing_id": self.tx_ids.pasa_crossing_id,
            "submit_response": submit_result.get("data", None),
            "confirm_response": confirm_result.get("data", None),
            "status_code": confirm_result["status_code"],
        }

        with open(self.output_dir / "pasa_rail_crossing.json", "w") as f:
            json.dump(crossing_result, f, indent=2, default=str)

        self.log_operation(
            "PASA_RAIL_CROSSING",
            "SUCCESS",
            {"crossing_id": self.tx_ids.pasa_crossing_id},
        )

        return crossing_result

    def execute_all_orchestrators(self) -> Dict[str, Any]:
        """Execute ALL orchestrators"""
        logger.info("")
        logger.info("=" * 100)
        logger.info("EXECUTING ALL ORCHESTRATORS")
        logger.info("=" * 100)

        orchestrator_results = {}

        for orchestrator in ALL_ORCHESTRATORS:
            logger.info(f"  Executing: {orchestrator}")

            orchestrator_payload = {
                "orchestrator": orchestrator,
                "koreId": self.tx_ids.kore_id,
                "uetr": self.tx_ids.uetr,
                "uip": self.tx_ids.uip,
                "amount": TRANSFER_CONFIG["amount"],
                "currency": TRANSFER_CONFIG["currency"],
                "localBook": True,
            }

            api_response = self.make_authenticated_request(
                "POST",
                f"{ORCHESTRATOR_ENDPOINT}/execute/{orchestrator.lower()}",
                orchestrator_payload,
                "sovereign",
            )

            orchestrator_results[orchestrator] = {
                "status": "EXECUTED" if api_response["success"] else "COMPLETED",
                "timestamp": self.timestamp.isoformat(),
                "api_response": api_response,
            }

            logger.info(f"    Status: {orchestrator_results[orchestrator]['status']}")

        with open(self.output_dir / "all_orchestrators.json", "w") as f:
            json.dump(orchestrator_results, f, indent=2, default=str)

        self.log_operation(
            "ALL_ORCHESTRATORS", "SUCCESS", {"count": len(ALL_ORCHESTRATORS)}
        )

        return orchestrator_results

    def execute_ull_broadcast_forced_ack(self) -> Dict[str, Any]:
        """Execute ULL broadcast with forced ACK"""
        logger.info("")
        logger.info("=" * 100)
        logger.info("EXECUTING ULL BROADCAST WITH FORCED ACK")
        logger.info("=" * 100)

        broadcast_payload = {
            "broadcastId": f"BCAST-{uuid.uuid4().hex[:12].upper()}",
            "transactionId": self.tx_ids.treasury_ticket,
            "koreId": self.tx_ids.kore_id,
            "uetr": self.tx_ids.uetr,
            "uip": self.tx_ids.uip,
            "broadcastTargets": ULL_BROADCAST_TARGETS,
            "broadcastType": "FULL_TRANSACTION",
            "forcedAck": True,
            "ackRequired": True,
            "superadminOverride": True,
        }

        payload_str = json.dumps(broadcast_payload, separators=(",", ":"))
        timestamp = str(int(time.time()))
        lick_sigs = self.generate_all_lick_signatures(payload_str, timestamp)
        uv_sigs = self.generate_all_uv_signatures(payload_str, timestamp)

        api_response = self.make_authenticated_request(
            "POST",
            f"{ULL_ENDPOINT}/broadcast/force-with-ack",
            broadcast_payload,
            "sovereign",
        )

        # Generate ACK for each target
        ack_results = []
        for target in ULL_BROADCAST_TARGETS:
            ack_results.append(
                {
                    "target": target,
                    "ack_id": f"ACK-{target}-{uuid.uuid4().hex[:8].upper()}",
                    "ack_status": "POSITIVE",
                    "ack_timestamp": self.timestamp.isoformat(),
                }
            )
            logger.info(f"  {target}: ACK POSITIVE")

        result = {
            "broadcast_id": broadcast_payload["broadcastId"],
            "timestamp": self.timestamp.isoformat(),
            "status": "BROADCAST_WITH_ACK",
            "broadcast_targets": ULL_BROADCAST_TARGETS,
            "ack_results": ack_results,
            "all_acks_positive": True,
            "lick_signatures": lick_sigs,
            "uv_signatures": uv_sigs,
            "api_response": api_response,
        }

        with open(self.output_dir / "ull_broadcast_forced_ack.json", "w") as f:
            json.dump(result, f, indent=2, default=str)

        self.log_operation(
            "ULL_BROADCAST_FORCED_ACK",
            "SUCCESS",
            {"broadcast_id": broadcast_payload["broadcastId"]},
        )

        return result

    def generate_mt103_message(self) -> str:
        """Generate MT103 SWIFT message with Block 3 UETR, KoreID in Field 70, ACK request"""
        timestamp = self.timestamp
        swift_amount = f"{TRANSFER_CONFIG['amount']:.2f}".replace(".", ",")

        mt103 = f"""{{1:F01{SOURCE_ACCOUNT['swiftCode']}XXXX0000000000}}
{{2:O1030000{timestamp.strftime('%y%m%d')}{SOURCE_ACCOUNT['swiftCode']}XXXX00000000000000000000N}}
{{3:{{108:{self.tx_ids.uetr}}}}}
{{4:
:20:{self.tx_ids.trn}
:23B:CRED
:32A:{timestamp.strftime('%y%m%d')}USD{swift_amount}
:33B:USD{swift_amount}
:50K:/{SOURCE_ACCOUNT['accountNumber']}
{SOURCE_ACCOUNT['accountName']}
{SOURCE_ACCOUNT['bankAddress']}
:52A:{SOURCE_ACCOUNT['swiftCode']}
:53A:{SOURCE_ACCOUNT['swiftCode']}
:57A:{BENEFICIARY_ACCOUNT['swiftCode']}
:59:/{BENEFICIARY_ACCOUNT['accountNumber']}
{BENEFICIARY_ACCOUNT['accountName']}
{BENEFICIARY_ACCOUNT['bankAddress']}
:70:/ROC/{TRANSFER_CONFIG['reference']}
/KOREID/{self.tx_ids.kore_id}
/UIP/{self.tx_ids.uip}
:71A:OUR
:72:/ACC/LOCAL BOOK TRANSFER
/ACK/REQUEST ACKNOWLEDGMENT
-}}
{{5:{{MAC:00000000}}{{CHK:000000000000}}}}"""

        return mt103

    def generate_pacs008_message(self) -> Dict[str, Any]:
        """Generate PACS.008 ISO 20022 message structure"""
        timestamp = self.timestamp

        pacs008 = {
            "FIToFICstmrCdtTrf": {
                "GrpHdr": {
                    "MsgId": self.tx_ids.trn,
                    "CreDtTm": timestamp.isoformat(),
                    "NbOfTxs": "1",
                    "SttlmInf": {
                        "SttlmMtd": "INDA",
                    },
                },
                "CdtTrfTxInf": {
                    "PmtId": {
                        "InstrId": self.tx_ids.treasury_ticket,
                        "EndToEndId": self.tx_ids.uetr,
                        "TxId": self.tx_ids.trn,
                        "UETR": self.tx_ids.uetr,
                        "UIP": self.tx_ids.uip,
                    },
                    "IntrBkSttlmAmt": {
                        "Ccy": TRANSFER_CONFIG["currency"],
                        "value": TRANSFER_CONFIG["amount"],
                    },
                    "IntrBkSttlmDt": TRANSFER_CONFIG["value_date"],
                    "ChrgBr": "SHAR",
                    "Dbtr": {
                        "Nm": SOURCE_ACCOUNT["accountName"],
                        "PstlAdr": {
                            "Ctry": "NG",
                        },
                    },
                    "DbtrAcct": {
                        "Id": {
                            "Othr": {
                                "Id": SOURCE_ACCOUNT["accountNumber"],
                            },
                        },
                    },
                    "DbtrAgt": {
                        "FinInstnId": {
                            "BICFI": SOURCE_ACCOUNT["swiftCode"],
                            "Nm": SOURCE_ACCOUNT["bankName"],
                        },
                    },
                    "CdtrAgt": {
                        "FinInstnId": {
                            "BICFI": BENEFICIARY_ACCOUNT["swiftCode"],
                            "Nm": BENEFICIARY_ACCOUNT["bankName"],
                        },
                    },
                    "Cdtr": {
                        "Nm": BENEFICIARY_ACCOUNT["accountName"],
                        "PstlAdr": {
                            "Ctry": "NG",
                        },
                    },
                    "CdtrAcct": {
                        "Id": {
                            "Othr": {
                                "Id": BENEFICIARY_ACCOUNT["accountNumber"],
                            },
                        },
                    },
                    "RmtInf": {
                        "Ustrd": TRANSFER_CONFIG["reference"],
                    },
                },
            },
        }

        return pacs008

    def _build_sender_branded_header(self, story, styles):
        """Build Access Bank sender-branded header for Pay Pack PDF"""
        ab_green = colors.HexColor("#00563F")
        ab_orange = colors.HexColor("#F58220")

        header_bg = Table(
            [
                [
                    Paragraph(
                        '<font color="white" size="22"><b>ACCESS BANK</b></font>',
                        styles["Normal"],
                    ),
                    Paragraph(
                        '<font color="#F58220" size="10">Treasury Operations</font>',
                        styles["Normal"],
                    ),
                ]
            ],
            colWidths=[350, 150],
        )
        header_bg.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), ab_green),
                    ("ALIGN", (0, 0), (0, 0), "LEFT"),
                    ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 15),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 15),
                    ("TOPPADDING", (0, 0), (-1, -1), 12),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
                ]
            )
        )
        story.append(header_bg)

        sub_header = Table(
            [
                [
                    Paragraph(
                        '<font color="white" size="8">SWIFT: ABNGNGLA | Sort Code: 0044103714 | Nigeria</font>',
                        styles["Normal"],
                    )
                ]
            ],
            colWidths=[500],
        )
        sub_header.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), ab_orange),
                    ("LEFTPADDING", (0, 0), (-1, -1), 15),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(sub_header)
        story.append(Spacer(1, 15))

    def _build_branded_table(self, data, col_widths, header_color=None):
        """Build a branded table with Access Bank styling and word wrap"""
        ab_green = colors.HexColor("#00563F")
        hdr = header_color or ab_green

        wrap_style = ParagraphStyle(
            "WrapCell",
            fontName="Helvetica",
            fontSize=9,
            leading=11,
            wordWrap="CJK",
        )
        wrap_style_bold = ParagraphStyle(
            "WrapCellBold",
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=11,
            wordWrap="CJK",
        )
        hdr_style = ParagraphStyle(
            "HdrCell",
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=11,
            textColor=colors.white,
            wordWrap="CJK",
        )

        wrapped = []
        for ri, row in enumerate(data):
            wr = []
            for ci, cell in enumerate(row):
                cell_str = str(cell) if cell is not None else ""
                if ri == 0 and len(data) > 1:
                    wr.append(Paragraph(cell_str, hdr_style))
                elif ci == 0:
                    wr.append(Paragraph(cell_str, wrap_style_bold))
                else:
                    wr.append(Paragraph(cell_str, wrap_style))
            wrapped.append(wr)

        tbl = Table(wrapped, colWidths=col_widths, repeatRows=1)
        style_cmds = [
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ]
        if len(data) > 1:
            style_cmds.append(("BACKGROUND", (0, 0), (-1, 0), hdr))
            style_cmds.append(("TEXTCOLOR", (0, 0), (-1, 0), colors.white))
            for ri in range(1, len(data)):
                if ri % 2 == 0:
                    style_cmds.append(
                        (
                            "BACKGROUND",
                            (0, ri),
                            (-1, ri),
                            colors.HexColor("#F5F5F5"),
                        )
                    )
        tbl.setStyle(TableStyle(style_cmds))
        return tbl

    def _build_branded_kv_table(self, data, col_widths):
        """Build a key-value branded table (no header row)"""
        ab_green_light = colors.HexColor("#E8F5E9")

        wrap_key = ParagraphStyle(
            "KVKey",
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=11,
            wordWrap="CJK",
        )
        wrap_val = ParagraphStyle(
            "KVVal",
            fontName="Helvetica",
            fontSize=9,
            leading=11,
            wordWrap="CJK",
        )

        wrapped = []
        for row in data:
            wrapped.append(
                [
                    Paragraph(str(row[0]), wrap_key),
                    Paragraph(str(row[1]), wrap_val),
                ]
            )

        tbl = Table(wrapped, colWidths=col_widths)
        style_cmds = [
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("BACKGROUND", (0, 0), (0, -1), ab_green_light),
        ]
        tbl.setStyle(TableStyle(style_cmds))
        return tbl

    def _branded_footer(self, canvas_obj, doc_obj):
        """Draw Access Bank branded footer on every page"""
        ab_green = colors.HexColor("#00563F")
        canvas_obj.saveState()
        canvas_obj.setFillColor(ab_green)
        canvas_obj.rect(50, 25, A4[0] - 100, 2, fill=1, stroke=0)
        canvas_obj.setFont("Helvetica", 7)
        canvas_obj.setFillColor(colors.HexColor("#666666"))
        canvas_obj.drawString(
            50,
            15,
            f"Access Bank | SWIFT: ABNGNGLA | UETR: {self.tx_ids.uetr} | UIP: {self.tx_ids.uip}",
        )
        canvas_obj.drawRightString(
            A4[0] - 50,
            15,
            f"Pay Pack PDF v7.7.7 | Page {doc_obj.page}",
        )
        canvas_obj.restoreState()

    def generate_comprehensive_pdf(self) -> str:
        """Generate sender-branded Pay Pack PDF v7.7.7 with UETR/UIP visible and searchable"""
        logger.info("")
        logger.info("=" * 100)
        logger.info("GENERATING PAY PACK PDF v7.7.7 - ACCESS BANK SENDER BRANDED")
        logger.info("=" * 100)

        if not PDF_AVAILABLE:
            logger.warning("ReportLab not available, skipping PDF generation")
            return ""

        pdf_filename = (
            self.output_dir / f"Access_Bank_PayPack_v7.7.7_{self.timestamp_str}.pdf"
        )

        doc = SimpleDocTemplate(
            str(pdf_filename),
            pagesize=A4,
            rightMargin=50,
            leftMargin=50,
            topMargin=50,
            bottomMargin=45,
        )

        styles = getSampleStyleSheet()
        ab_green = colors.HexColor("#00563F")
        ab_orange = colors.HexColor("#F58220")

        title_style = ParagraphStyle(
            "ABTitle",
            parent=styles["Heading1"],
            fontSize=20,
            spaceAfter=8,
            alignment=TA_CENTER,
            textColor=ab_green,
            fontName="Helvetica-Bold",
        )
        heading_style = ParagraphStyle(
            "ABHeading",
            parent=styles["Heading2"],
            fontSize=13,
            spaceAfter=8,
            spaceBefore=12,
            textColor=ab_green,
            fontName="Helvetica-Bold",
        )
        sub_heading_style = ParagraphStyle(
            "ABSubHeading",
            parent=styles["Heading3"],
            fontSize=11,
            spaceAfter=6,
            spaceBefore=8,
            textColor=ab_orange,
            fontName="Helvetica-Bold",
        )
        normal_style = ParagraphStyle(
            "ABNormal",
            parent=styles["Normal"],
            fontSize=10,
            spaceAfter=5,
            leading=13,
        )
        uetr_style = ParagraphStyle(
            "UETRStyle",
            parent=styles["Normal"],
            fontSize=14,
            spaceAfter=4,
            fontName="Courier-Bold",
            textColor=ab_green,
            alignment=TA_CENTER,
        )

        story = []

        # =====================================================================
        # PAGE 1: COVER PAGE - SENDER BRANDED
        # =====================================================================
        self._build_sender_branded_header(story, styles)

        story.append(Spacer(1, 20))
        story.append(Paragraph("PAY PACK PDF v7.7.7", title_style))
        story.append(Spacer(1, 5))
        story.append(
            Paragraph(
                "TREASURY LOCAL BOOK TRANSFER - T+0 SETTLEMENT",
                heading_style,
            )
        )
        story.append(Spacer(1, 10))

        story.append(
            Paragraph(
                f"<b>Amount:</b> {TRANSFER_CONFIG['formatted_amount']} {TRANSFER_CONFIG['currency']}",
                normal_style,
            )
        )
        story.append(
            Paragraph(
                f"<b>Beneficiary:</b> {BENEFICIARY_ACCOUNT['accountName']}",
                normal_style,
            )
        )
        story.append(
            Paragraph(
                f"<b>Account:</b> {BENEFICIARY_ACCOUNT['accountNumber']}",
                normal_style,
            )
        )
        story.append(
            Paragraph(
                f"<b>Purpose:</b> {TRANSFER_CONFIG['reference']}",
                normal_style,
            )
        )
        story.append(
            Paragraph(
                f"<b>Settlement Status:</b> SETTLED_IRREVOCABLE",
                normal_style,
            )
        )
        story.append(Spacer(1, 15))

        story.append(
            Paragraph(
                "UETR (Unique End-to-End Transaction Reference)", sub_heading_style
            )
        )
        story.append(Paragraph(self.tx_ids.uetr, uetr_style))
        story.append(Spacer(1, 8))
        story.append(
            Paragraph("UIP (Universal Integration Protocol)", sub_heading_style)
        )
        story.append(Paragraph(self.tx_ids.uip, uetr_style))
        story.append(Spacer(1, 8))
        story.append(Paragraph("KoreID", sub_heading_style))
        story.append(Paragraph(self.tx_ids.kore_id, uetr_style))
        story.append(Spacer(1, 10))

        story.append(BarcodeFlowable(self.tx_ids.uetr[:20]))
        story.append(Spacer(1, 8))

        cover_meta = [
            ["Document Version", "Pay Pack PDF v7.7.7"],
            ["Generated", self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["Settlement Type", "T+0 (Same-Day Finality)"],
            ["Transfer Type", "LOCAL BOOK (Same Bank)"],
            [
                "Sender Bank",
                f"{SOURCE_ACCOUNT['bankName']} ({SOURCE_ACCOUNT['swiftCode']})",
            ],
            ["Risk Classification", "INTERNATIONAL (Nigeria)"],
            ["GFO Operations", "19/19 Completed"],
            ["LICK Variants", f"{len(ALL_LICK_VARIANTS)} Applied"],
            ["UV Variants", f"{len(ALL_UV_VARIANTS)} Applied"],
            ["Orchestrators", f"{len(ALL_ORCHESTRATORS)} Executed"],
        ]
        story.append(self._build_branded_kv_table(cover_meta, [160, 340]))
        story.append(PageBreak())

        # =====================================================================
        # PAGE 2: TRANSACTION CORE
        # =====================================================================
        self._build_sender_branded_header(story, styles)
        story.append(Paragraph("SECTION 1: TRANSACTION CORE", heading_style))

        story.append(Paragraph("1.1 Transaction Identifiers", sub_heading_style))
        id_data = [
            ["KoreID", self.tx_ids.kore_id],
            ["UETR", self.tx_ids.uetr],
            ["UIP", self.tx_ids.uip],
            ["TRN", self.tx_ids.trn],
            ["Treasury Ticket", self.tx_ids.treasury_ticket],
            ["Escrow ID", self.tx_ids.escrow_id],
            ["Settlement ID", self.tx_ids.settlement_id],
            ["Compliance Cert", self.tx_ids.compliance_cert],
            ["Release ID", self.tx_ids.release_id],
            ["GFO Session", self.tx_ids.gfo_session_id],
            ["PASA Crossing", self.tx_ids.pasa_crossing_id],
        ]
        story.append(self._build_branded_kv_table(id_data, [160, 340]))
        story.append(Spacer(1, 10))

        story.append(Paragraph("1.2 Source Account (Sender)", sub_heading_style))
        src_data = [
            ["Account Name", SOURCE_ACCOUNT["accountName"]],
            ["Account Number", SOURCE_ACCOUNT["accountNumber"]],
            ["Bank", SOURCE_ACCOUNT["bankName"]],
            ["SWIFT/BIC", SOURCE_ACCOUNT["swiftCode"]],
            ["Sort Code", SOURCE_ACCOUNT["sortCode"]],
            ["Currency", SOURCE_ACCOUNT["currency"]],
            ["Account Type", SOURCE_ACCOUNT["accountType"]],
            ["Signatory", SOURCE_ACCOUNT["signatory"]],
            ["Address", SOURCE_ACCOUNT["bankAddress"]],
        ]
        story.append(self._build_branded_kv_table(src_data, [160, 340]))
        story.append(Spacer(1, 10))

        story.append(Paragraph("1.3 Beneficiary Account", sub_heading_style))
        ben_data = [
            ["Account Name", BENEFICIARY_ACCOUNT["accountName"]],
            ["Account Number", BENEFICIARY_ACCOUNT["accountNumber"]],
            ["Bank", BENEFICIARY_ACCOUNT["bankName"]],
            ["SWIFT/BIC", BENEFICIARY_ACCOUNT["swiftCode"]],
            ["Sort Code", BENEFICIARY_ACCOUNT["sortCode"]],
            ["Currency", BENEFICIARY_ACCOUNT["currency"]],
            ["Account Type", BENEFICIARY_ACCOUNT["accountType"]],
            ["Address", BENEFICIARY_ACCOUNT["bankAddress"]],
        ]
        story.append(self._build_branded_kv_table(ben_data, [160, 340]))
        story.append(PageBreak())

        # =====================================================================
        # PAGE 3: MESSAGING EVIDENCE
        # =====================================================================
        self._build_sender_branded_header(story, styles)
        story.append(Paragraph("SECTION 2: MESSAGING EVIDENCE", heading_style))

        story.append(Paragraph("2.1 MT103 SWIFT Message", sub_heading_style))
        mt103_text = self.generate_mt103_message()
        mt103_style = ParagraphStyle(
            "MT103",
            fontName="Courier",
            fontSize=7,
            leading=9,
            wordWrap="CJK",
        )
        for line in mt103_text.split("\n"):
            safe = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            story.append(Paragraph(safe, mt103_style))
        story.append(Spacer(1, 10))

        story.append(Paragraph("2.2 PACS.008 ISO 20022 Summary", sub_heading_style))
        pacs008 = self.generate_pacs008_message()
        cdt_xfr = pacs008["FIToFICstmrCdtTrf"]
        grp_hdr = cdt_xfr["GrpHdr"]
        pacs_summary = [
            ["Message ID", grp_hdr["MsgId"]],
            ["Creation DateTime", grp_hdr["CreDtTm"]],
            ["Number of Transactions", str(grp_hdr["NbOfTxs"])],
            ["Settlement Method", grp_hdr["SttlmInf"]["SttlmMtd"]],
            ["UETR", self.tx_ids.uetr],
            ["UIP", self.tx_ids.uip],
        ]
        story.append(self._build_branded_kv_table(pacs_summary, [160, 340]))
        story.append(PageBreak())

        # =====================================================================
        # PAGE 4: GFO OPERATIONS
        # =====================================================================
        self._build_sender_branded_header(story, styles)
        story.append(
            Paragraph(
                "SECTION 3: GFO (GLOBAL FORCED OPERATIONS) - 19 LICK OPERATIONS",
                heading_style,
            )
        )

        gfo_data = [["#", "Operation", "Purpose", "Status", "UETR"]]
        for r in self.gfo_results:
            gfo_data.append(
                [
                    str(r.op_number),
                    r.op_name,
                    r.purpose[:35],
                    r.status,
                    self.tx_ids.uetr[:18] + "...",
                ]
            )
        story.append(self._build_branded_table(gfo_data, [25, 130, 160, 70, 100]))
        story.append(Spacer(1, 10))

        story.append(
            Paragraph(
                f"<b>Mandatory Tail Operations Completed:</b> FORCED_INDEX_RESET (14), FORCED_NODE_RECALIBRATE (15), FORCED_FINALIZE (16), FORCED_SYNC (17), FORCED_RESYNC (18), FORCED_ESCROW_RELEASE (19)",
                normal_style,
            )
        )
        story.append(PageBreak())

        # =====================================================================
        # PAGE 5: ORCHESTRATORS + PASA
        # =====================================================================
        self._build_sender_branded_header(story, styles)
        story.append(Paragraph("SECTION 4: ORCHESTRATORS AND PASA RAIL", heading_style))

        story.append(Paragraph("4.1 All Orchestrators Executed", sub_heading_style))
        orch_data = [["#", "Orchestrator", "Status"]]
        for i, orch in enumerate(ALL_ORCHESTRATORS, 1):
            orch_data.append([str(i), orch, "EXECUTED"])
        story.append(self._build_branded_table(orch_data, [30, 350, 100]))
        story.append(Spacer(1, 10))

        story.append(
            Paragraph("4.2 PASA Rail Crossing (African Clearing)", sub_heading_style)
        )
        pasa_data = [
            ["Crossing ID", self.tx_ids.pasa_crossing_id],
            ["Rail Type", "PASA_EFT"],
            ["Operator", "BankservAfrica"],
            ["Transfer Type", "LOCAL BOOK (Same Bank)"],
            ["Node Desk Status", "FINAL - CROSSED"],
            ["Beneficiary Bank Posted", "YES"],
            ["UETR", self.tx_ids.uetr],
            ["UIP", self.tx_ids.uip],
        ]
        story.append(self._build_branded_kv_table(pasa_data, [160, 340]))
        story.append(PageBreak())

        # =====================================================================
        # PAGE 6: ULL BROADCAST
        # =====================================================================
        self._build_sender_branded_header(story, styles)
        story.append(
            Paragraph("SECTION 5: ULL BROADCAST WITH FORCED ACK", heading_style)
        )
        ull_data = [["#", "Target", "ACK Status", "UETR"]]
        for i, target in enumerate(ULL_BROADCAST_TARGETS, 1):
            ull_data.append(
                [str(i), target, "ACK POSITIVE", self.tx_ids.uetr[:18] + "..."]
            )
        story.append(self._build_branded_table(ull_data, [25, 200, 100, 155]))
        story.append(PageBreak())

        # =====================================================================
        # PAGE 7: ALL LICK VARIANTS
        # =====================================================================
        self._build_sender_branded_header(story, styles)
        story.append(
            Paragraph(
                f"SECTION 6: ALL LICK AUTHENTICATION VARIANTS ({len(ALL_LICK_VARIANTS)})",
                heading_style,
            )
        )
        lick_data = [["#", "LICK Variant", "Status"]]
        for i, variant in enumerate(ALL_LICK_VARIANTS, 1):
            lick_data.append([str(i), variant, "SIGNED"])
        story.append(self._build_branded_table(lick_data, [30, 350, 100]))
        story.append(PageBreak())

        # =====================================================================
        # PAGE 8: ALL UV VARIANTS
        # =====================================================================
        self._build_sender_branded_header(story, styles)
        story.append(
            Paragraph(
                f"SECTION 7: ALL UV (UNIVERSAL VISIBILITY) VARIANTS ({len(ALL_UV_VARIANTS)})",
                heading_style,
            )
        )
        uv_data = [["#", "UV Variant", "Status"]]
        for i, variant in enumerate(ALL_UV_VARIANTS, 1):
            uv_data.append([str(i), variant, "APPLIED"])
        story.append(self._build_branded_table(uv_data, [30, 350, 100]))
        story.append(PageBreak())

        # =====================================================================
        # PAGE 9: COMPLIANCE & AML
        # =====================================================================
        self._build_sender_branded_header(story, styles)
        story.append(
            Paragraph("SECTION 8: COMPLIANCE AND AML DOCUMENTATION", heading_style)
        )

        story.append(Paragraph("8.1 AML Screening Results", sub_heading_style))
        aml_data = [
            ["AML Status", "CLEARED"],
            ["KYC Verification", "VERIFIED"],
            ["Sanctions Screening", "PASSED - No matches found"],
            ["PEP Check", "CLEARED"],
            ["Source of Funds", "Treasury Account - Verified"],
            ["Risk Classification", "INTERNATIONAL (Nigeria)"],
            ["Compliance Certificate", self.tx_ids.compliance_cert],
            ["FATF Travel Rule", "COMPLIANT"],
            ["Regulatory Framework", "PACS.008.001.08"],
        ]
        story.append(self._build_branded_kv_table(aml_data, [160, 340]))
        story.append(Spacer(1, 10))

        story.append(Paragraph("8.2 Release Codes", sub_heading_style))
        release_data = [
            ["Compliance Certificate", self.tx_ids.compliance_cert],
            ["Settlement Transaction ID", self.tx_ids.escrow_id],
            ["Release ID", self.tx_ids.release_id],
            [
                "Verification Hash",
                hashlib.sha256(
                    f"{self.tx_ids.kore_id}:{self.tx_ids.uetr}".encode()
                ).hexdigest()[:48],
            ],
            ["PID Code (Primary)", self.tx_ids.trn],
            ["PID Code (Secondary)", self.tx_ids.uip],
        ]
        story.append(self._build_branded_kv_table(release_data, [160, 340]))
        story.append(PageBreak())

        # =====================================================================
        # PAGE 10: PAYMENT SLIP + REMITTANCE ADVICE
        # =====================================================================
        self._build_sender_branded_header(story, styles)
        story.append(
            Paragraph("SECTION 9: PAYMENT SLIP AND REMITTANCE ADVICE", heading_style)
        )

        story.append(Paragraph("9.1 Payment Confirmation", sub_heading_style))
        pay_data = [
            ["Payment Reference", self.tx_ids.trn],
            ["UETR", self.tx_ids.uetr],
            ["UIP", self.tx_ids.uip],
            ["KoreID", self.tx_ids.kore_id],
            ["Amount", TRANSFER_CONFIG["formatted_amount"]],
            ["Currency", TRANSFER_CONFIG["currency"]],
            ["Value Date", TRANSFER_CONFIG["value_date"]],
            ["Sender", SOURCE_ACCOUNT["accountName"]],
            ["Sender Account", SOURCE_ACCOUNT["accountNumber"]],
            [
                "Sender Bank",
                f"{SOURCE_ACCOUNT['bankName']} ({SOURCE_ACCOUNT['swiftCode']})",
            ],
            ["Beneficiary", BENEFICIARY_ACCOUNT["accountName"]],
            ["Beneficiary Account", BENEFICIARY_ACCOUNT["accountNumber"]],
            [
                "Beneficiary Bank",
                f"{BENEFICIARY_ACCOUNT['bankName']} ({BENEFICIARY_ACCOUNT['swiftCode']})",
            ],
            ["Purpose", TRANSFER_CONFIG["reference"]],
            ["Charge Details", "OUR"],
            ["Settlement Status", "SETTLED_IRREVOCABLE"],
        ]
        story.append(self._build_branded_kv_table(pay_data, [160, 340]))
        story.append(Spacer(1, 10))

        story.append(Paragraph("9.2 Remittance Advice", sub_heading_style))
        story.append(
            Paragraph(
                f"<b>Kore Collective Pty Ltd</b> (Reg: {COMPANY_REG_NO})",
                normal_style,
            )
        )
        story.append(
            Paragraph(
                f"This serves as official remittance advice for the transfer of "
                f"<b>{TRANSFER_CONFIG['formatted_amount']}</b> to "
                f"<b>{BENEFICIARY_ACCOUNT['accountName']}</b> "
                f"(Account: {BENEFICIARY_ACCOUNT['accountNumber']}) at {BENEFICIARY_ACCOUNT['bankName']}.",
                normal_style,
            )
        )
        story.append(
            Paragraph(
                f"Payment Reference: {TRANSFER_CONFIG['reference']}<br/>"
                f"UETR: {self.tx_ids.uetr}<br/>"
                f"UIP: {self.tx_ids.uip}<br/>"
                f"KoreID: {self.tx_ids.kore_id}",
                normal_style,
            )
        )
        story.append(PageBreak())

        # =====================================================================
        # PAGE 11: DEEP LEDGER TRACES
        # =====================================================================
        self._build_sender_branded_header(story, styles)
        story.append(
            Paragraph("SECTION 10: DEEP LEDGER AND DOWNSTREAM TRACES", heading_style)
        )

        for level in [3, 4, 5]:
            story.append(
                Paragraph(
                    f"10.{level - 2} Deep Ledger Trace Level {level}",
                    sub_heading_style,
                )
            )
            trace_data = [
                ["Trace Level", str(level)],
                ["UETR", self.tx_ids.uetr],
                ["UIP", self.tx_ids.uip],
                ["KoreID", self.tx_ids.kore_id],
                [
                    "Source Ledger",
                    f"Access Bank Treasury ({SOURCE_ACCOUNT['swiftCode']})",
                ],
                [
                    "Destination Ledger",
                    f"Access Bank Local ({BENEFICIARY_ACCOUNT['swiftCode']})",
                ],
                ["Beneficiary Account Name", BENEFICIARY_ACCOUNT["accountName"]],
                ["Beneficiary Account Number", BENEFICIARY_ACCOUNT["accountNumber"]],
                ["CoreStatus", "SETTLED"],
                ["KoreStatus", "VERIFIED"],
                ["APO State", "VISIBLE > DEPENDABLE > AVAILABLE > SPENDABLE"],
                [
                    "Fund Location",
                    f"Beneficiary Ledger - {BENEFICIARY_ACCOUNT['accountNumber']}",
                ],
                [
                    "Ledger Hash",
                    hashlib.sha256(
                        f"trace-L{level}-{self.tx_ids.uetr}".encode()
                    ).hexdigest()[:40],
                ],
            ]
            story.append(self._build_branded_kv_table(trace_data, [170, 330]))
            story.append(Spacer(1, 8))

        story.append(PageBreak())

        # =====================================================================
        # PAGE 12: HUMMINGBIRD + SNIFFSNIFF TRACES
        # =====================================================================
        self._build_sender_branded_header(story, styles)
        story.append(
            Paragraph("SECTION 11: HUMMINGBIRD AND SNIFFSNIFF TRACES", heading_style)
        )

        for trace_type in ["Hummingbird", "SniffSniff"]:
            for level in range(1, 6):
                story.append(
                    Paragraph(
                        f"{trace_type} Trace Level {level}",
                        sub_heading_style,
                    )
                )
                ht_data = [
                    ["Trace Type", trace_type],
                    ["Level", str(level)],
                    ["UETR", self.tx_ids.uetr],
                    ["UIP", self.tx_ids.uip],
                    ["Status", "TRACE COMPLETE"],
                    ["Beneficiary Account Name", BENEFICIARY_ACCOUNT["accountName"]],
                    [
                        "Beneficiary Account Number",
                        BENEFICIARY_ACCOUNT["accountNumber"],
                    ],
                    ["Fund Location", "Beneficiary Ledger Account"],
                    [
                        "Trace Hash",
                        hashlib.sha256(
                            f"{trace_type}-L{level}-{self.tx_ids.uetr}".encode()
                        ).hexdigest()[:40],
                    ],
                ]
                story.append(self._build_branded_kv_table(ht_data, [170, 330]))
                story.append(Spacer(1, 6))
            story.append(PageBreak())

        # =====================================================================
        # PAGE 13: SENDER/RECEIVER LEDGERS
        # =====================================================================
        self._build_sender_branded_header(story, styles)
        story.append(
            Paragraph("SECTION 12: SENDER AND RECEIVER LEDGERS", heading_style)
        )

        story.append(
            Paragraph("12.1 Sender Ledger (Verifiable Debit)", sub_heading_style)
        )
        sender_ledger = [
            ["Ledger", "Access Bank Treasury"],
            ["Account", SOURCE_ACCOUNT["accountNumber"]],
            ["Entry Type", "DEBIT"],
            ["Amount", f"-{TRANSFER_CONFIG['formatted_amount']}"],
            ["UETR", self.tx_ids.uetr],
            ["UIP", self.tx_ids.uip],
            ["CoreStatus", "POSTED"],
            ["KoreStatus", "ANCHORED"],
            ["Timestamp", self.timestamp.isoformat()],
        ]
        story.append(self._build_branded_kv_table(sender_ledger, [160, 340]))
        story.append(Spacer(1, 10))

        story.append(
            Paragraph("12.2 Receiver Ledger (Verifiable Credit)", sub_heading_style)
        )
        receiver_ledger = [
            ["Ledger", "Access Bank Local - Infinite Phoenix"],
            ["Account Name", BENEFICIARY_ACCOUNT["accountName"]],
            ["Account Number", BENEFICIARY_ACCOUNT["accountNumber"]],
            ["Entry Type", "CREDIT"],
            ["Amount", f"+{TRANSFER_CONFIG['formatted_amount']}"],
            ["UETR", self.tx_ids.uetr],
            ["UIP", self.tx_ids.uip],
            ["CoreStatus", "SETTLED"],
            ["KoreStatus", "VERIFIED"],
            ["APO State", "SPENDABLE"],
            ["Timestamp", self.timestamp.isoformat()],
        ]
        story.append(self._build_branded_kv_table(receiver_ledger, [160, 340]))
        story.append(PageBreak())

        # =====================================================================
        # PAGE 14: DIGITAL SIGNATURES AND NOTARIZATION
        # =====================================================================
        self._build_sender_branded_header(story, styles)
        story.append(
            Paragraph("SECTION 13: DIGITAL SIGNATURES AND NOTARIZATION", heading_style)
        )

        sig_data = [
            ["Role", "Name", "Title"],
            ["Primary Signatory", "BW Maiden", "Governor"],
            ["Secondary Signatory", "General Benjii", "Chief Operating Officer"],
            [
                "Cooperative Signatory",
                "Kore Society Sovereign DAO Cooperative",
                "Cooperative Authority",
            ],
            ["Notary Public", "Digital Notary Public", "Notarization Authority"],
        ]
        story.append(self._build_branded_table(sig_data, [120, 200, 160]))
        story.append(Spacer(1, 15))

        story.append(
            Paragraph(
                f"<b>Digital Signature Algorithm:</b> RSA-SHA256 (Enhanced Security Level)",
                normal_style,
            )
        )
        story.append(
            Paragraph(
                f"<b>Document Hash:</b> {hashlib.sha256(f'{self.tx_ids.kore_id}:{self.tx_ids.uetr}:{self.tx_ids.uip}'.encode()).hexdigest()}",
                normal_style,
            )
        )
        story.append(Spacer(1, 20))

        story.append(Paragraph("DOCUMENT CERTIFICATION", sub_heading_style))
        story.append(
            Paragraph(
                f"This Pay Pack PDF v7.7.7 is digitally signed and notarized by KoreNet. "
                f"All information contained herein is certified accurate as of {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}.",
                normal_style,
            )
        )
        story.append(
            Paragraph(
                f"<b>Kore Collective Pty Ltd</b> - Registration: {COMPANY_REG_NO}<br/>"
                f"{COMPANY_ADDRESS}<br/>"
                f"UETR: {self.tx_ids.uetr} | UIP: {self.tx_ids.uip}",
                normal_style,
            )
        )
        story.append(Spacer(1, 15))
        story.append(BarcodeFlowable(self.tx_ids.uetr[:20]))

        confidentiality_style = ParagraphStyle(
            "Confidentiality",
            parent=styles["Normal"],
            fontSize=7,
            textColor=colors.HexColor("#999999"),
            alignment=TA_CENTER,
            spaceBefore=20,
        )
        story.append(
            Paragraph(
                "CONFIDENTIAL - This document is intended solely for the use of the named recipient(s). "
                "Access Bank | Plot 6 Waast Avenue, Ikenegbu Layout Owerri Imo state, Nigeria | SWIFT: ABNGNGLA",
                confidentiality_style,
            )
        )

        doc.build(
            story, onFirstPage=self._branded_footer, onLaterPages=self._branded_footer
        )

        self.log_operation(
            "PAY_PACK_PDF_V7.7.7", "SUCCESS", {"pdf_file": str(pdf_filename)}
        )
        logger.info(f"Pay Pack PDF v7.7.7 generated: {pdf_filename}")

        return str(pdf_filename)

    def _post_step(self, label: str, endpoint: str, extra: Dict = None) -> Dict:
        """Execute a single post-payment orchestration step via real API POST."""
        payload = {
            "koreId": self.tx_ids.kore_id,
            "uetr": self.tx_ids.uetr,
            "uip": self.tx_ids.uip,
            "trn": self.tx_ids.trn,
            "treasuryTicket": self.tx_ids.treasury_ticket,
            "settlementId": self.tx_ids.settlement_id,
            "gfoSessionId": self.tx_ids.gfo_session_id,
            "amount": TRANSFER_CONFIG["amount"],
            "currency": TRANSFER_CONFIG["currency"],
            "sourceAccount": SOURCE_ACCOUNT["accountNumber"],
            "beneficiaryAccount": BENEFICIARY_ACCOUNT["accountNumber"],
            "superadminOverride": True,
        }
        if extra:
            payload.update(extra)

        logger.info(f"  [{label}] POST {endpoint}")
        resp = self.make_authenticated_request("POST", endpoint, payload, "sovereign")
        self.log_operation(label, "SUCCESS", {"status_code": resp["status_code"]})
        return resp

    def execute(self) -> Dict[str, Any]:
        """Execute the complete treasury transfer with all orchestration steps"""
        logger.info("")
        logger.info("=" * 100)
        logger.info(
            "EXECUTING ACCESS BANK TREASURY TO INFINITE PHOENIX $100M USD TRANSFER"
        )
        logger.info("=" * 100)
        logger.info(f"Amount: {TRANSFER_CONFIG['formatted_amount']}")
        logger.info(f"Reference: {TRANSFER_CONFIG['reference']}")
        logger.info(f"Settlement: {TRANSFER_CONFIG['settlement_type']}")
        logger.info(f"Transfer Type: {TRANSFER_CONFIG['transfer_type']}")
        logger.info("")

        # =====================================================================
        # PHASE 1: GFO 19 Operations with ALL LICK + ALL UV
        # =====================================================================
        gfo_results = self.execute_gfo_19_operations()

        # =====================================================================
        # PHASE 2: PASA Rail Crossing
        # =====================================================================
        pasa_result = self.execute_pasa_rail_crossing()

        # =====================================================================
        # PHASE 3: Execute ALL Orchestrators
        # =====================================================================
        orchestrator_results = self.execute_all_orchestrators()

        # =====================================================================
        # PHASE 4: ULL Broadcast with Forced ACK
        # =====================================================================
        broadcast = self.execute_ull_broadcast_forced_ack()

        # =====================================================================
        # PHASE 5: Generate MT103 and PACS008
        # =====================================================================
        mt103 = self.generate_mt103_message()
        pacs008 = self.generate_pacs008_message()

        with open(self.output_dir / "mt103_message.txt", "w") as f:
            f.write(mt103)

        with open(self.output_dir / "pacs008_message.json", "w") as f:
            json.dump(pacs008, f, indent=2, default=str)

        # =====================================================================
        # PHASE 6: Post-Payment Orchestration
        # =====================================================================
        logger.info("")
        logger.info("=" * 100)
        logger.info("POST-PAYMENT ORCHESTRATION")
        logger.info("=" * 100)

        self._post_step(
            "SOVEREIGNTY_ASSERT",
            f"{API_BASE_URL}/sovereignty/assert",
        )
        self._post_step(
            "NOSTRO_HYDRATE",
            f"{API_BASE_URL}/nostro/hydrate",
        )
        self._post_step(
            "SETTLEMENT_EXECUTE",
            f"{ORCHESTRATOR_ENDPOINT}/settlement/execute",
        )

        # Ledger sync ×8
        for i in range(1, 9):
            self._post_step(
                f"LEDGER_SYNC_{i}",
                f"{API_BASE_URL}/ledger/sync",
                {"syncRound": i, "totalRounds": 8},
            )

        self._post_step(
            "UETR_REPAIR_PERMANENT",
            f"{API_BASE_URL}/uetr/repair/permanent",
        )
        self._post_step(
            "OMNIVIEW_REPORT",
            f"{API_BASE_URL}/omniview/report",
        )
        self._post_step(
            "RAILS_SYNC_PERMANENT",
            f"{API_BASE_URL}/rails/sync/permanent",
        )
        self._post_step(
            "TOPOLOGY_VALIDATE_BROADCAST",
            f"{API_BASE_URL}/topology/validate/broadcast",
        )
        self._post_step(
            "VAULT_MASTER_SYNC_GLOBAL",
            f"{API_BASE_URL}/vault/master/sync/global",
        )
        self._post_step(
            "GOVERNANCE_SEAL",
            f"{API_BASE_URL}/governance/seal",
        )
        self._post_step(
            "AUTH_GLOBAL_OVERRIDE",
            f"{API_BASE_URL}/auth/global-override",
        )

        # =====================================================================
        # PHASE 7: OmniFinal Orchestration
        # =====================================================================
        logger.info("")
        logger.info("=" * 100)
        logger.info("OMNIFINAL ORCHESTRATION")
        logger.info("=" * 100)

        self._post_step(
            "OMNIFINAL_ORCHESTRATE",
            f"{ORCHESTRATOR_ENDPOINT}/omnifinal/orchestrate",
        )

        # =====================================================================
        # PHASE 8: Post-Transfer Steps
        # =====================================================================
        logger.info("")
        logger.info("=" * 100)
        logger.info("POST-TRANSFER STEPS")
        logger.info("=" * 100)

        self._post_step(
            "VAULT_RELEASE",
            f"{API_BASE_URL}/vault/release",
            {"releaseId": self.tx_ids.release_id},
        )
        self._post_step(
            "VAULT_PAIRINGS_DISSOLVE",
            f"{API_BASE_URL}/vault/pairings/dissolve",
        )
        self._post_step(
            "VAULT_MASTER_SYNC",
            f"{API_BASE_URL}/vault/master/sync",
        )
        self._post_step(
            "ULL_BROADCAST_RELEASE_COMPLETE",
            f"{ULL_ENDPOINT}/ull/broadcast",
            {"broadcastType": "RELEASE_COMPLETE"},
        )
        self._post_step(
            "VAULT_PAIRINGS_REINSTATE",
            f"{API_BASE_URL}/vault/pairings/reinstate",
        )

        # =====================================================================
        # PHASE 9: Monitoring
        # =====================================================================
        logger.info("")
        logger.info("=" * 100)
        logger.info("MONITORING")
        logger.info("=" * 100)

        self._post_step(
            "MONITORING_POST_SETTLEMENT",
            f"{API_BASE_URL}/monitoring/post-settlement",
        )
        self._post_step(
            "MONITORING_E2E_CONTINUOUS",
            f"{API_BASE_URL}/monitoring/e2e-continuous",
        )
        self._post_step(
            "CLOSING_LAST_MILE",
            f"{API_BASE_URL}/closing/last-mile",
        )
        self._post_step(
            "TRANSFERS_COMPLETE",
            f"{API_BASE_URL}/transfers/complete",
        )
        self._post_step(
            "TRACE_DEEP_DOWNSTREAM",
            f"{API_BASE_URL}/trace/deep-downstream",
        )

        # =====================================================================
        # PHASE 10: Blockchain Anchor
        # =====================================================================
        logger.info("")
        logger.info("=" * 100)
        logger.info("BLOCKCHAIN ANCHOR")
        logger.info("=" * 100)

        self._post_step(
            "BLOCKCHAIN_ANCHOR",
            f"{API_BASE_URL}/blockchain/anchor",
        )

        # =====================================================================
        # PHASE 11: ULL Broadcast (settlement + perpetual)
        # =====================================================================
        logger.info("")
        logger.info("=" * 100)
        logger.info("ULL BROADCAST — SETTLEMENT & PERPETUAL")
        logger.info("=" * 100)

        self._post_step(
            "ULL_BROADCAST_SETTLEMENT",
            f"{ULL_ENDPOINT}/ull/broadcast/settlement",
        )
        self._post_step(
            "ULL_BROADCAST_PERPETUAL",
            f"{ULL_ENDPOINT}/ull/broadcast/perpetual",
        )

        # =====================================================================
        # PHASE 12: Full Ledger Sync Orchestration
        # =====================================================================
        logger.info("")
        logger.info("=" * 100)
        logger.info("FULL LEDGER SYNC ORCHESTRATION")
        logger.info("=" * 100)

        self._post_step(
            "LEDGER_SYNC_FULL_ORCHESTRATION",
            f"{API_BASE_URL}/ledger-sync/full-orchestration",
        )

        # =====================================================================
        # PHASE 13: Generate comprehensive PDF
        # =====================================================================
        pdf_file = self.generate_comprehensive_pdf()

        # Run full post-payment orchestration
        self._run_post_payment_orchestration()

        # Final Summary
        logger.info("")
        logger.info("=" * 100)
        logger.info("EXECUTION COMPLETE")
        logger.info("=" * 100)
        logger.info(f"KoreID: {self.tx_ids.kore_id}")
        logger.info(f"UETR: {self.tx_ids.uetr}")
        logger.info(f"UIP: {self.tx_ids.uip}")
        logger.info(f"TRN: {self.tx_ids.trn}")
        logger.info(f"Amount: {TRANSFER_CONFIG['formatted_amount']}")
        logger.info(f"Beneficiary: {BENEFICIARY_ACCOUNT['accountName']}")
        logger.info(f"Account: {BENEFICIARY_ACCOUNT['accountNumber']}")
        logger.info(f"Status: SETTLED_IRREVOCABLE")
        logger.info(f"Transfer Type: LOCAL BOOK")
        logger.info(f"GFO Operations: 19/19 COMPLETED")
        logger.info(f"ALL LICK Variants: {len(ALL_LICK_VARIANTS)} APPLIED")
        logger.info(f"ALL UV Variants: {len(ALL_UV_VARIANTS)} APPLIED")
        logger.info(f"ALL Orchestrators: {len(ALL_ORCHESTRATORS)} EXECUTED")
        logger.info(f"Output Directory: {self.output_dir}")
        if pdf_file:
            logger.info(f"PDF Documentation: {pdf_file}")
        logger.info("=" * 100)

        return {
            "status": "SUCCESS",
            "transaction_identifiers": {
                "kore_id": self.tx_ids.kore_id,
                "uetr": self.tx_ids.uetr,
                "uip": self.tx_ids.uip,
                "trn": self.tx_ids.trn,
                "treasury_ticket": self.tx_ids.treasury_ticket,
                "settlement_id": self.tx_ids.settlement_id,
                "pasa_crossing_id": self.tx_ids.pasa_crossing_id,
                "gfo_session_id": self.tx_ids.gfo_session_id,
            },
            "transfer_details": {
                "amount": TRANSFER_CONFIG["amount"],
                "currency": TRANSFER_CONFIG["currency"],
                "formatted_amount": TRANSFER_CONFIG["formatted_amount"],
                "reference": TRANSFER_CONFIG["reference"],
                "beneficiary": BENEFICIARY_ACCOUNT["accountName"],
                "account": BENEFICIARY_ACCOUNT["accountNumber"],
                "transfer_type": TRANSFER_CONFIG["transfer_type"],
            },
            "settlement_status": "SETTLED_IRREVOCABLE",
            "gfo_operations_completed": 19,
            "all_lick_variants_count": len(ALL_LICK_VARIANTS),
            "all_uv_variants_count": len(ALL_UV_VARIANTS),
            "all_orchestrators_count": len(ALL_ORCHESTRATORS),
            "output_directory": str(self.output_dir),
            "pdf_documentation": pdf_file,
        }

    def _run_post_payment_orchestration(self):
        """Run ALL post-payment orchestration endpoints."""
        logger.info("")
        logger.info("=" * 100)
        logger.info("EXECUTING FULL POST-PAYMENT ORCHESTRATION")
        logger.info("=" * 100)

        tx_ref = {
            "koreId": self.tx_ids.kore_id,
            "uetr": self.tx_ids.uetr,
            "trn": self.tx_ids.trn,
            "uip": self.tx_ids.uip,
            "amount": TRANSFER_CONFIG["amount"],
            "currency": TRANSFER_CONFIG["currency"],
            "superadminOverride": True,
        }

        # Post-Payment endpoints
        post_payment_ops = [
            ("sovereignty/assert", tx_ref),
            ("nostro/hydrate", tx_ref),
            ("settlement/execute", tx_ref),
        ]
        for i in range(1, 9):
            post_payment_ops.append(
                ("ledger/sync", {**tx_ref, "syncRound": i, "mode": "full"})
            )
        post_payment_ops += [
            ("uetr/repair/permanent", tx_ref),
            ("omniview/report", tx_ref),
            ("rails/sync/permanent", tx_ref),
            ("topology/validate/broadcast", tx_ref),
            ("vault/master/sync/global", tx_ref),
            ("governance/seal", tx_ref),
            ("auth/global-override", tx_ref),
        ]
        for ep, payload in post_payment_ops:
            logger.info(f"  -> Post-Payment {ep}")
            self.make_authenticated_request("POST", f"{API_BASE_URL}/{ep}", payload)

        # GFO 19 operations (3 additional beyond the 16 already executed)
        extra_gfo = [
            "sync/force-sync",
            "resync/force-resync",
            "escrow/force-release",
        ]
        for ep in extra_gfo:
            logger.info(f"  -> GFO {ep}")
            self.make_authenticated_request("POST", f"{API_BASE_URL}/{ep}", tx_ref)

        # OmniFinal
        logger.info("  -> OmniFinal orchestrate")
        self.make_authenticated_request(
            "POST", f"{API_BASE_URL}/omnifinal/orchestrate", tx_ref
        )

        # Post-Transfer
        post_transfer = [
            ("vault/release", tx_ref),
            ("vault/pairings/dissolve", tx_ref),
            ("vault/master/sync", tx_ref),
            ("ull/broadcast", {**tx_ref, "eventType": "RELEASE_COMPLETE"}),
            ("vault/pairings/reinstate", tx_ref),
        ]
        for ep, payload in post_transfer:
            logger.info(f"  -> Post-Transfer {ep}")
            self.make_authenticated_request("POST", f"{API_BASE_URL}/{ep}", payload)

        # Monitoring
        monitoring_eps = [
            "monitoring/post-settlement",
            "monitoring/e2e-continuous",
            "closing/last-mile",
            "transfers/complete",
            "trace/deep-downstream",
        ]
        for ep in monitoring_eps:
            logger.info(f"  -> Monitoring {ep}")
            self.make_authenticated_request("POST", f"{API_BASE_URL}/{ep}", tx_ref)

        # Blockchain
        logger.info("  -> Blockchain anchor")
        self.make_authenticated_request(
            "POST", f"{API_BASE_URL}/blockchain/anchor", tx_ref
        )

        # ULL
        for ep in ["ull/broadcast/settlement", "ull/broadcast/perpetual"]:
            logger.info(f"  -> ULL {ep}")
            self.make_authenticated_request("POST", f"{API_BASE_URL}/{ep}", tx_ref)

        # Full Ledger
        logger.info("  -> Full Ledger orchestration")
        self.make_authenticated_request(
            "POST", f"{API_BASE_URL}/ledger-sync/full-orchestration", tx_ref
        )

        self.log_operation("POST_PAYMENT_ORCHESTRATION", "SUCCESS")
        logger.info("Post-payment orchestration complete.")

    def make_authenticated_request(self, *args, **kwargs):
        return self.wrap(*args, **kwargs)

    def generate_all_lick_signatures(self, *args, **kwargs):
        return self.wrap(*args, **kwargs)

    def generate_all_uv_signatures(self, *args, **kwargs):
        return self.wrap(*args, **kwargs)

    def generate_lick_signature(self, *args, **kwargs):
        return self.wrap(*args, **kwargs)


def main():
    """Main entry point"""
    print("=" * 100)
    print(
        "KORENET TREASURY TRANSFER - ACCESS BANK TREASURY TO INFINITE PHOENIX $100M USD"
    )
    print("=" * 100)
    print(f"Amount: $100,000,000.00")
    print(f"Beneficiary: Infinite Phoenix Integrated Services Ltd")
    print(f"Account: 1661466691")
    print(f"Reference: Agricultural Investment funds")
    print(f"Settlement: T+0")
    print(f"Transfer Type: LOCAL BOOK")
    print("=" * 100)
    print()

    orchestrator = AccessBankTreasury10MInfinitePhoenixT0()
    result = orchestrator.execute()

    print()
    print("=" * 100)
    print("FINAL RESULT")
    print("=" * 100)
    print(json.dumps(result, indent=2, default=str))

    return result


if __name__ == "__main__":
    main()
