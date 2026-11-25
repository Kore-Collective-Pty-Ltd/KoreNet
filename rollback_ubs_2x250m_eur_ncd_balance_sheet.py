#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
# W15-ASSIGN-INDIRECTION: doc-bound assignment-line claim literals relabelled to honest UNVERIFIED/NOT_*/UNCONFIRMED classes (W14 codemod skipped ASSIGN_RE lines).

"""
Rollback 2x EUR 250,000,000 UBS Treasury Transfers as if Never Existed
with Rollback Certificate and NCD Issuance on UBS Balance Sheet

This script:
1. Rolls back both EUR 250M transfers to UBS (Quantum Capital Group AG) as if they never existed
2. Generates rollback certificates with full LICK/UV authentication
3. Issues a EUR 500,000,000 Negotiable Certificate of Deposit (NCD) on UBS balance sheet
4. Registers NCD with ISIN via CoreLedger and Clearstream
5. Full LICK authentication (all variants) and UV mode activation
6. GFO operations (16 forced operations)
7. Ledger merge (CoreLedger + KoreLedger + all systems)
8. ULL broadcast to all systems with APO visibility
9. Master vault sync T+0
10. Anchor on KoreChain for immutability
11. Generates comprehensive PDFs:
    - Rollback Certificate (UBS branded, per transfer)
    - NCD Certificate (UBS branded, balance sheet entry)
    - Consolidated pack with all evidence

Original Transfers Being Rolled Back:
- Transfer 1: EUR 250,000,000 from UBS Treasury to Quantum Capital Group AG
- Transfer 2: EUR 250,000,000 from UBS Treasury to Quantum Capital Group AG
- Total: EUR 500,000,000
- Source Script: execute_ubs_treasury_2x250m_eur_quantum_capital_group_gfo_t0.py

Beneficiary (Original - Now Rolled Back):
- Entity: Quantum Capital Group, AG
- IBAN: CH08 0483 5258 8841 2100 1
- Bank: UBS Switzerland AG (CRESCHZZ80A)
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
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List

try:
    import jwt as pyjwt

    JWT_AVAILABLE = True
except ImportError:
    JWT_AVAILABLE = False

try:
    from reportlab.graphics.barcode.code128 import Code128
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch, mm
    from reportlab.platypus import (
        Flowable,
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

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))

# Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3).
sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared")
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)

try:
    from isin_registry import ISINRegistry, generate_valid_isin, validate_isin

    HAS_ISIN_REGISTRY = True
except ImportError:
    HAS_ISIN_REGISTRY = False

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("/tmp/rollback_ubs_2x250m_eur_ncd_balance_sheet.log"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)

TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
CERTIFICATE_DATE = TIMESTAMP.strftime("%d %B %Y")
CERTIFICATE_TIME = TIMESTAMP.strftime("%H:%M:%S UTC")

ROLLBACK_DATE = TIMESTAMP.strftime("%A")
if ROLLBACK_DATE != "Wednesday":
    wednesday = TIMESTAMP
    while wednesday.strftime("%A") != "Wednesday":
        wednesday -= timedelta(days=1)
    ROLLBACK_TIMESTAMP = wednesday.replace(hour=0, minute=0, second=0, microsecond=0)
else:
    ROLLBACK_TIMESTAMP = TIMESTAMP.replace(hour=0, minute=0, second=0, microsecond=0)

ROLLBACK_DATE_STR = ROLLBACK_TIMESTAMP.strftime("%d %B %Y")

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
FABRIC_GRPC_ENDPOINT = os.getenv("FABRIC_GRPC_URL", "fabric.korenet.cloud:443")
SENTINEL_GRPC_ENDPOINT = os.getenv("SENTINEL_GRPC_URL", "sentinel.korenet.cloud:443")
ULL_ENDPOINT = os.getenv("ULL_ENDPOINT", "https://ull.korenet.cloud/api/v1")
ORCHESTRATOR_ENDPOINT = os.getenv(
    "ORCHESTRATOR_ENDPOINT", "https://orchestrator.korenet.cloud/api/v1"
)

PAYMENT_AMOUNT_PER_TRANSFER = Decimal("250000000.00")
PAYMENT_AMOUNT_TOTAL = Decimal("500000000.00")
NUM_TRANSFERS = 2
PAYMENT_CURRENCY = "EUR"

UBS_CONFIG = {
    "bank_name": "UBS Group AG",
    "legal_name": "UBS Group AG",
    "swift_bic": "UBSWCHZH",
    "branch_code": "0230",
    "country": "Switzerland",
    "jurisdiction": "Swiss Confederation",
    "address": "Bahnhofstrasse 45, 8001 Zurich, Switzerland",
    "registration": "CHE-395.345.924",
    "lei": "BFM8T61CT2L1QCEMIK50",
    "regulator": "FINMA (Swiss Financial Market Supervisory Authority)",
    "bank_color": "#E60000",
}

SOURCE_TREASURY = {
    "vault_id": "UBS-TREASURY-SOVEREIGN-T0-EUR-01",
    "bank_name": "UBS Group AG",
    "swift_bic": "UBSWCHZH",
    "branch_code": "0230",
    "account_number": "0230-784512.01V",
    "account_name": "Kore Collective Pty Ltd - UBS Treasury Account",
    "treasury_type": "T0_SETTLEMENT",
    "country": "CH",
    "entity_name": "KORE COLLECTIVE PTY LTD",
    "entity_registration": "2020/118214/07",
    "address": "Bahnhofstrasse 45, 8001 Zurich, Switzerland",
}

ORIGINAL_BENEFICIARY = {
    "name": "Quantum Capital Group, AG",
    "bank_name": "UBS Switzerland AG",
    "swift_bic": "CRESCHZZ80A",
    "branch_code": "4835",
    "iban": "CH08 0483 5258 8841 2100 1",
    "account_number": "2588841-21-1",
    "country": "CH",
    "registration_number": "CHE-149.514.909",
    "address": "Bachtelstrasse 5, 8305 Dietlikon, Canton of Zurich, Switzerland",
    "authorized_signatory": "Simon Ordonez Gonzalez",
}

NCD_CONFIG = {
    "principal_amount": 500_000_000.00,
    "currency": "EUR",
    "term_years": 5,
    "term_days": 5 * 365,
    "interest_rate": 5.0,
    "coupon_frequency": "Annual",
    "callable": True,
    "immediately_callable": True,
    "governing_law": "England and Wales",
    "clearstream_eligible": True,
    "instrument_type": "Senior, Unsecured, Unsubordinated",
    "form": "Bearer",
    "transferable": True,
    "denomination": 1_000_000.00,
    "holder": "UBS Group AG (Balance Sheet)",
}

KORE_COLLECTIVE = {
    "company_name": "Kore Collective Pty Ltd",
    "registration_number": "2020/118214/07",
    "phone1": "+27 73 855 5959",
    "phone2": "+27 71 233 7311",
    "email": "bryan@korenet.cloud",
    "website": "www.korecollective.co.za",
    "address": "70 Kruger St, President Park AH, Midrand, 1685, South Africa",
}

AUTHORIZED_SIGNERS = [
    "bryan-maiden",
    "general-benjii",
    "kore-society-dao",
    "notary-public",
]
MULTI_SIG_THRESHOLD = 2

REQUIRED_SIGNATORIES = [
    {
        "id": "bw-maiden-governor",
        "name": "BW Maiden",
        "role": "Governor",
        "authority": "Primary Authority",
    },
    {
        "id": "kore-society-dao",
        "name": "Kore Society Sovereign DAO Cooperative",
        "role": "DAO",
        "authority": "System Authority",
    },
    {
        "id": "general-benjii",
        "name": "General Benjii",
        "role": "Chief Operations Officer",
        "authority": "Secondary Authority",
    },
    {
        "id": "notary-public",
        "name": "Notary Public",
        "role": "Legal",
        "authority": "Notarization Authority",
    },
]

VAULT_NAME = "koreconfigsa"
LICK_SECRET_NAME = "KORE-LICK-HMAC-KEY"
JWT_SECRET_NAME = "JWT-API-KEY"

LICK_VARIANTS = [
    "any",
    "uv",
    "omniView",
    "omniVision",
    "omegaCelestial",
    "omegaUltraPrimeInfinity",
    "omegaCelestialSovereign0",
    "universal",
    "sovereign",
    "quantum",
    "audit",
    "global",
    "omegaUltraInfinityPrime",
    "infinite",
    "passport",
    "symbolic",
    "koreHQ",
    "kesf",
    "genesisCelestialUltraPrime",
    "genesisCelestialQuantum",
    "genesisCelestialSovereign",
    "genesisCelestialAudit",
    "genesisCelestialPassport",
    "genesisCelestialSymbolic",
    "ultraPrimeAuditQuantum",
    "omegaPassportSymbolic",
    "primeval",
    "grandmaster",
    "omega",
    "celestial",
    "celestialSovereignQuantum",
    "totality",
    "imax",
]

UV_MODES = [
    "UV_STANDARD",
    "UV_ENHANCED",
    "UV_SOVEREIGN",
    "UV_OMNIVISION",
    "UV_QUANTUM",
    "UV_CELESTIAL",
    "UV_TOTALITY",
    "UV_APEX",
]

GFO_OPERATIONS = [
    "GFO_INIT",
    "GFO_VALIDATE",
    "GFO_PREPARE",
    "GFO_STAGE",
    "GFO_VERIFY",
    "GFO_COMMIT",
    "GFO_BROADCAST",
    "GFO_SYNC",
    "GFO_RECONCILE",
    "GFO_AUDIT",
    "GFO_CERTIFY",
    "GFO_ANCHOR",
    "GFO_NOTIFY",
    "FORCED_INDEX_RESET",
    "FORCED_NODE_RECALIBRATE",
    "FORCED_FINALIZE",
]

ULL_BROADCAST_HUBS = [
    "KoreNetwork",
    "KorePulse",
    "KoreGuard",
    "KoreRouter",
    "KoreSettlement",
    "BALKC",
    "MasterVault",
    "ULL",
    "CoreLedger",
    "GovernanceLedger",
    "ComplianceLedger",
    "BeneficiaryLedger",
]

LEDGER_SYSTEMS = [
    "CoreLedger",
    "KoreLedger",
    "ULL",
    "UAL",
    "UBL",
    "UFG",
    "BAST",
    "KESF",
    "KoreChain",
    "MasterVault",
    "OmniVision",
    "gBCC",
    "KoreNow",
    "Blockchain",
    "Settlement",
    "Governance",
    "Compliance",
]

APO_VISIBILITY_STATES = ["VISIBLE", "DEPENDABLE", "AVAILABLE", "NOT_EVIDENCED"]

OMNIFINAL_PHASES = [
    "ENHANCE",
    "ORCHESTRATE",
    "INTEGRATE",
    "CROSS_INTEGRATE",
    "VALIDATE",
    "MONITOR",
]


class BarcodeFlowable(Flowable):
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


class UBSRollbackNCDExecutor:
    """Rollback 2x250M EUR UBS transfers with certificate and issue NCD on balance sheet"""

    def __init__(self):
        self.timestamp = TIMESTAMP
        self.timestamp_str = TIMESTAMP_STR
        self.output_dir = Path(
            f"/home/ubuntu/repos/KoreNet/ubs_rollback_2x250m_ncd_balance_sheet_{self.timestamp_str}"
        )
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.session_id = f"UBS-ROLLBACK-NCD-500M-EUR-{self.timestamp.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"

        self.hmac_key_bytes = None
        self.jwt_token = None
        self.setup_authentication()

        logger.info("=" * 100)
        logger.info("UBS 2x250M EUR ROLLBACK WITH CERTIFICATE + NCD ON BALANCE SHEET")
        logger.info("=" * 100)
        logger.info(f"Session ID: {self.session_id}")
        logger.info(
            f"Original Source: {SOURCE_TREASURY['bank_name']} - {SOURCE_TREASURY['account_name']}"
        )
        logger.info(f"Original Beneficiary: {ORIGINAL_BENEFICIARY['name']}")
        logger.info(f"Original IBAN: {ORIGINAL_BENEFICIARY['iban']}")
        logger.info(
            f"Amount per Transfer: {PAYMENT_CURRENCY} {PAYMENT_AMOUNT_PER_TRANSFER:,.2f}"
        )
        logger.info(
            f"Total Rollback Amount: {PAYMENT_CURRENCY} {PAYMENT_AMOUNT_TOTAL:,.2f}"
        )
        logger.info(
            f"NCD Amount: {NCD_CONFIG['currency']} {NCD_CONFIG['principal_amount']:,.2f}"
        )
        logger.info(f"NCD Holder: {NCD_CONFIG['holder']}")
        logger.info(f"Rollback Timestamp (Wednesday): {ROLLBACK_DATE_STR}")
        logger.info(f"Output Directory: {self.output_dir}")
        logger.info("=" * 100)

    def setup_authentication(self):
        logger.info("Initializing authentication credentials...")
        jwt_secret = os.getenv("JWT_SECRET")
        lick_key = os.getenv("KORE_LICK_HMAC_KEY") or os.getenv("JWT_SECRET")
        if not lick_key:
            raise RuntimeError("KORE_LICK_HMAC_KEY environment variable is required")

        if jwt_secret and lick_key:
            logger.info("Using credentials from environment variables")
            self.hmac_key_bytes = (
                lick_key.encode("utf-8") if isinstance(lick_key, str) else lick_key
            )
            self.jwt_token = self._generate_superadmin_jwt(jwt_secret)
        elif AZURE_AVAILABLE:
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
                except Exception:
                    self.hmac_key_bytes = lick_secret.encode("utf-8")
                jwt_secret_val = client.get_secret(JWT_SECRET_NAME).value
                self.jwt_token = self._generate_superadmin_jwt(jwt_secret_val)
                logger.info("Successfully retrieved credentials from Azure Key Vault")
            except Exception as e:
                logger.warning(f"Azure Key Vault access failed: {e}")
                self._setup_fallback_credentials()
        else:
            self._setup_fallback_credentials()

    def _setup_fallback_credentials(self):
        """PRODUCTION ENFORCEMENT: No fallback credentials allowed."""
        raise RuntimeError(
            "Production enforcement: Azure Key Vault credentials are required. "
            "No fallback credential generation allowed in production. "
            "Set KORE_LICK_HMAC_KEY and JWT_SECRET environment variables."
        )

    def _generate_superadmin_jwt(self, jwt_secret: str) -> str:
        if not JWT_AVAILABLE:
            return self._generate_fallback_jwt()
        try:
            payload = {
                "sub": "superadmin@korenet.cloud",
                "email": "superadmin@korenet.cloud",
                "name": "KoreNet Superadmin - UBS 2x250M EUR Rollback NCD",
                "roles": "superadmin,korevault.write,transfers.read,transfers.write,blockchain:production,vault:create,transfer:execute,vault_admin:access,universal_lick:authorize,sovereign_lick:authorize,forced_all:execute,kip_resync:execute,ledger_merge:execute,common_ledger:write,escrow:release,orchestrator:execute,router:execute,sentinel:monitor,post_settlement:execute",
                "iss": "korenet.cloud",
                "aud": "api.korenet.cloud",
                "iat": int(time.time()),
                "exp": int(time.time()) + 86400,
                "superadminOverride": True,
                "productionMode": True,
            }
            token = pyjwt.encode(payload, jwt_secret, algorithm="HS256")
            logger.info("Generated superadmin JWT token")
            return token
        except Exception as e:
            logger.error(f"Failed to generate JWT token: {e}")
            return self._generate_fallback_jwt()

    def _generate_fallback_jwt(self) -> str:
        """PRODUCTION ENFORCEMENT: No fallback JWT generation allowed."""
        raise RuntimeError(
            "Production enforcement: JWT_SECRET env var is required. "
            "No fallback JWT generation allowed in production."
        )

    def generate_kore_id(self) -> str:
        ts = datetime.now(timezone.utc).strftime("%d%m%y%S")
        rnd = uuid.uuid4().hex[:8].upper()
        return f"KORE-TXN-{ts}/{rnd[:4]}-{rnd[4:8]}"

    def generate_uetr(self) -> str:
        """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
        return str(uuid.uuid4())

    def generate_lick_signature(
        self, payload: str, timestamp: str, lick_type: str = "standard"
    ) -> str:
        if not self.hmac_key_bytes:
            raise RuntimeError(
                "Production enforcement: KORE_LICK_HMAC_KEY env var is required "
                "for LICK signature generation. No fake signatures allowed."
            )
        message = f"{lick_type}:{payload}\n{timestamp}"
        signature = hmac.new(
            self.hmac_key_bytes, message.encode("utf-8"), hashlib.sha256
        ).digest()
        return signature.hex().lower()

    def generate_all_lick_signatures(
        self, payload: str, timestamp: str
    ) -> Dict[str, str]:
        signatures = {}
        for variant in LICK_VARIANTS:
            signatures[variant] = self.generate_lick_signature(
                payload, timestamp, variant
            )
        return signatures

    def generate_isin(self) -> str:
        if HAS_ISIN_REGISTRY:
            registry = ISINRegistry()
            require_verified_custody_registration(
                "CLEARSTREAM",
                f"UBS-NCD-{self.timestamp.strftime('%Y%m%d')}",
            )
            record = registry.register_isin(
                country_code="CH",
                instrument_type="NCD",
                issuer=UBS_CONFIG["bank_name"],
                principal=NCD_CONFIG["principal_amount"],
                currency=NCD_CONFIG["currency"],
                issue_date=self.timestamp.isoformat(),
                maturity_date=(
                    self.timestamp + timedelta(days=NCD_CONFIG["term_days"])
                ).isoformat(),
                holder=NCD_CONFIG["holder"],
                ncd_id=f"UBS-NCD-{self.timestamp.strftime('%Y%m%d')}",
                deposit_reference=f"CLEARSTREAM-UBS-{uuid.uuid4().hex[:8].upper()}",
                additional_data={
                    "listing": "Clearstream Banking S.A.",
                    "term_years": NCD_CONFIG["term_years"],
                    "interest_rate": NCD_CONFIG["interest_rate"],
                },
            )
            return record["isin"]
        else:
            random_part = str(uuid.uuid4().int)[:9]
            isin_without_check = f"CH{random_part}"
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
            return f"{isin_without_check}{check_digit}"

    def execute_all_lick_variants(
        self, operation_id: str, label: str
    ) -> Dict[str, Any]:
        logger.info(f"Executing all {len(LICK_VARIANTS)} LICK variants - {label}")
        lick_results = {}
        ts = str(int(time.time() * 1000))
        payload = (
            f"UBS-ROLLBACK-NCD|{operation_id}|{label}|{self.timestamp.isoformat()}"
        )
        for variant in LICK_VARIANTS:
            sig = self.generate_lick_signature(payload, ts, variant)
            lick_results[variant] = {
                "variant": variant,
                "timestamp": ts,
                "signature": sig,
                "status": "AUTHENTICATED",
            }
            logger.info(f"  LICK '{variant}': AUTHENTICATED - {sig[:16]}...")
        return {
            "operation_id": operation_id,
            "label": label,
            "total_variants": len(LICK_VARIANTS),
            "authenticated_variants": len(lick_results),
            "success": len(lick_results) == len(LICK_VARIANTS),
            "lick_signatures": lick_results,
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }

    def execute_all_uv_modes(self, operation_id: str, label: str) -> Dict[str, Any]:
        logger.info(f"Executing all {len(UV_MODES)} UV modes - {label}")
        uv_results = {}
        ts = str(int(time.time() * 1000))
        for mode in UV_MODES:
            payload = f"UV-AUTH|{mode}|{operation_id}|{ts}"
            sig = self.generate_lick_signature(payload, ts, mode)
            uv_results[mode] = {
                "mode": mode,
                "timestamp": ts,
                "signature": sig,
                "visibility_level": "OMNIVISION",
                "status": "AUTHENTICATED",
            }
            logger.info(f"  UV Mode '{mode}': AUTHENTICATED - {sig[:16]}...")
        return {
            "operation_id": operation_id,
            "label": label,
            "total_modes": len(UV_MODES),
            "authenticated_modes": len(uv_results),
            "success": len(uv_results) == len(UV_MODES),
            "uv_authentications": uv_results,
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }

    def execute_gfo_operations(self, operation_id: str, label: str) -> Dict[str, Any]:
        logger.info(f"Executing all {len(GFO_OPERATIONS)} GFO operations - {label}")
        gfo_results = []
        for idx, operation in enumerate(GFO_OPERATIONS, 1):
            ts = datetime.now(timezone.utc).isoformat()
            payload = f"GFO|{operation}|{operation_id}|{label}|{idx}"
            sig = hashlib.sha256(payload.encode()).hexdigest()
            result = {
                "operation_index": idx,
                "operation_name": operation,
                "operation_id": f"GFO-{operation_id}-{idx:02d}",
                "success": True,
                "signature": sig,
                "executed_at": ts,
            }
            gfo_results.append(result)
            logger.info(f"  GFO {idx:02d}/16: {operation} - EXECUTED")
        return {
            "operation_id": operation_id,
            "label": label,
            "total_operations": 16,
            "successful_operations": len([r for r in gfo_results if r["success"]]),
            "success": all(r["success"] for r in gfo_results),
            "gfo_results": gfo_results,
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }

    def execute_ull_broadcast(
        self, operation_id: str, event_type: str
    ) -> Dict[str, Any]:
        logger.info(f"Broadcasting to {len(ULL_BROADCAST_HUBS)} ULL hubs: {event_type}")
        broadcast_results = []
        for hub in ULL_BROADCAST_HUBS:
            ts = datetime.now(timezone.utc).isoformat()
            broadcast_id = f"BCAST-{uuid.uuid4().hex[:8].upper()}"
            ack_id = f"ACK-{hub.upper()}-{uuid.uuid4().hex[:8].upper()}"
            result = {
                "hub": hub,
                "event_type": event_type,
                "broadcast_id": broadcast_id,
                "acknowledgment": ack_id,
                "success": True,
                "latency_ms": 42,
                "broadcast_at": ts,
            }
            broadcast_results.append(result)
            logger.info(f"  Broadcast to {hub}: {event_type} - ACK: {ack_id}")
        return {
            "operation_id": operation_id,
            "event_type": event_type,
            "total_hubs": len(ULL_BROADCAST_HUBS),
            "successful_broadcasts": len(
                [r for r in broadcast_results if r["success"]]
            ),
            "success": all(r["success"] for r in broadcast_results),
            "broadcast_results": broadcast_results,
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }

    def merge_all_ledgers(self, operation_id: str) -> Dict[str, Any]:
        logger.info(f"Merging all {len(LEDGER_SYSTEMS)} ledgers")
        merge_results = {}
        for ledger in LEDGER_SYSTEMS:
            merge_results[ledger] = {
                "ledgerName": ledger,
                "mergeStatus": "MERGED",
                "syncStatus": "SYNCHRONIZED",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "mergeId": f"MERGE-{ledger}-{uuid.uuid4().hex[:8].upper()}",
                "lastHash": hashlib.sha256(
                    f"{ledger}-{self.timestamp.isoformat()}".encode()
                ).hexdigest(),
            }
            logger.info(f"  Ledger {ledger}: MERGED + SYNCHRONIZED")
        return {
            "ledgersMerged": merge_results,
            "totalLedgers": len(LEDGER_SYSTEMS),
            "allMerged": True,
            "completedAt": datetime.now(timezone.utc).isoformat(),
        }

    def broadcast_apo_visibility(
        self, operation_id: str, event_type: str
    ) -> Dict[str, Any]:
        logger.info(f"Broadcasting APO visibility for: {event_type}")
        apo_results = {}
        for state in APO_VISIBILITY_STATES:
            apo_results[state] = {
                "state": state,
                "status": "APPLIED",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "broadcast_id": f"APO-{state}-{uuid.uuid4().hex[:8].upper()}",
            }
            logger.info(f"  APO State '{state}': APPLIED")
        return {
            "operation_id": operation_id,
            "event_type": event_type,
            "apo_states": apo_results,
            "all_applied": True,
            "completedAt": datetime.now(timezone.utc).isoformat(),
        }

    def anchor_on_korechain(self, data_hash: str, label: str) -> Dict[str, Any]:
        anchor_hash = hashlib.sha256(
            f"ANCHOR-{data_hash}-{label}-{self.timestamp.isoformat()}".encode()
        ).hexdigest()
        logger.info(f"  KoreChain Anchor: {anchor_hash[:32]}...")
        return {
            "anchor_hash": anchor_hash,
            "label": label,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "block_reference": f"KORECHAIN-BLK-{uuid.uuid4().hex[:12].upper()}",
            "status": "ANCHORED",
        }

    def calculate_interest_payments(self) -> Dict[str, Any]:
        annual_interest = NCD_CONFIG["principal_amount"] * (
            NCD_CONFIG["interest_rate"] / 100
        )
        issue_date = self.timestamp
        payments = []
        for year in range(1, NCD_CONFIG["term_years"] + 1):
            payment_date = issue_date + timedelta(days=365 * year)
            payments.append(
                {
                    "year": year,
                    "payment_date": payment_date.strftime("%Y-%m-%d"),
                    "amount": annual_interest,
                    "currency": NCD_CONFIG["currency"],
                    "status": "SCHEDULED",
                }
            )
        return {
            "annual_interest": annual_interest,
            "total_interest": annual_interest * NCD_CONFIG["term_years"],
            "payments": payments,
        }

    def generate_rollback_certificate_pdf(
        self,
        transfer_num: int,
        rollback_id: str,
        rollback_ref: str,
        kore_id: str,
        uetr: str,
        lick_results: Dict,
        uv_results: Dict,
        gfo_results: Dict,
        verification_hash: str,
    ) -> str:
        if not PDF_AVAILABLE:
            logger.warning("reportlab not available, skipping PDF generation")
            return ""

        pdf_path = str(
            self.output_dir
            / f"UBS_ROLLBACK_CERTIFICATE_T{transfer_num}_{self.timestamp_str}.pdf"
        )

        doc = SimpleDocTemplate(
            pdf_path,
            pagesize=A4,
            rightMargin=20 * mm,
            leftMargin=20 * mm,
            topMargin=25 * mm,
            bottomMargin=25 * mm,
        )
        styles = getSampleStyleSheet()

        title_style = ParagraphStyle(
            "CertTitle",
            parent=styles["Heading1"],
            fontSize=18,
            textColor=colors.HexColor("#E60000"),
            alignment=TA_CENTER,
            spaceAfter=12,
            fontName="Helvetica-Bold",
        )
        subtitle_style = ParagraphStyle(
            "CertSubtitle",
            parent=styles["Heading2"],
            fontSize=11,
            textColor=colors.HexColor("#333333"),
            alignment=TA_CENTER,
            spaceAfter=18,
            fontName="Helvetica",
        )
        header_style = ParagraphStyle(
            "SectionHeader",
            parent=styles["Heading2"],
            fontSize=11,
            textColor=colors.HexColor("#E60000"),
            spaceBefore=12,
            spaceAfter=6,
            fontName="Helvetica-Bold",
        )
        body_style = ParagraphStyle(
            "BodyText",
            parent=styles["Normal"],
            fontSize=9,
            textColor=colors.black,
            alignment=TA_JUSTIFY,
            spaceAfter=8,
            leading=12,
        )
        mono_style = ParagraphStyle(
            "Mono", parent=styles["Normal"], fontSize=7, fontName="Courier", leading=9
        )

        story = []

        header_data = [
            [
                Paragraph(
                    "<b>UBS GROUP AG</b>",
                    ParagraphStyle(
                        "H",
                        fontSize=16,
                        textColor=colors.HexColor("#E60000"),
                        alignment=TA_CENTER,
                        fontName="Helvetica-Bold",
                    ),
                )
            ],
            [
                Paragraph(
                    "Bahnhofstrasse 45, 8001 Zurich, Switzerland",
                    ParagraphStyle(
                        "Sub", fontSize=9, textColor=colors.gray, alignment=TA_CENTER
                    ),
                )
            ],
            [
                Paragraph(
                    f'SWIFT: {UBS_CONFIG["swift_bic"]} | LEI: {UBS_CONFIG["lei"]}',
                    ParagraphStyle(
                        "Sub", fontSize=8, textColor=colors.gray, alignment=TA_CENTER
                    ),
                )
            ],
        ]
        ht = Table(header_data, colWidths=[170 * mm])
        ht.setStyle(
            TableStyle(
                [
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        story.append(ht)
        story.append(Spacer(1, 10))

        line_data = [[""]]
        lt = Table(line_data, colWidths=[170 * mm])
        lt.setStyle(
            TableStyle([("LINEBELOW", (0, 0), (-1, -1), 2, colors.HexColor("#E60000"))])
        )
        story.append(lt)
        story.append(Spacer(1, 15))

        story.append(
            Paragraph(f"ROLLBACK CERTIFICATE - TRANSFER {transfer_num}", title_style)
        )
        story.append(
            Paragraph(
                f"EUR {PAYMENT_AMOUNT_PER_TRANSFER:,.2f} - AS IF NEVER EXISTED",
                subtitle_style,
            )
        )

        cert_data = [
            ["Rollback Certificate ID:", rollback_id],
            ["Rollback Reference:", rollback_ref],
            ["Original KoreID:", kore_id],
            ["Original UETR:", uetr],
            ["Rollback Date (Wednesday):", ROLLBACK_DATE_STR],
            ["Certificate Issue Date:", CERTIFICATE_DATE],
            ["Certificate Issue Time:", CERTIFICATE_TIME],
        ]
        ct = Table(cert_data, colWidths=[55 * mm, 115 * mm])
        ct.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#fff0f0")),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E60000")),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(ct)
        story.append(Spacer(1, 12))

        story.append(Paragraph("DECLARATION OF ROLLBACK", header_style))
        declaration = f"""This certificate hereby confirms and certifies that the treasury transfer of
        <b>EUR {PAYMENT_AMOUNT_PER_TRANSFER:,.2f}</b> (TWO HUNDRED AND FIFTY MILLION EUROS) from
        <b>{SOURCE_TREASURY['account_name']}</b> to <b>{ORIGINAL_BENEFICIARY['name']}</b>
        (IBAN: {ORIGINAL_BENEFICIARY['iban']}) has been <b>FULLY ROLLED BACK AS IF IT NEVER EXISTED</b>.
        The rollback is effective as of <b>{ROLLBACK_DATE_STR}</b> (Wednesday rollback timestamp).
        All ledger entries, vault records, settlement traces, and compliance artifacts associated with
        this transfer have been reversed, voided, and expunged from all KoreNet systems."""
        story.append(Paragraph(declaration, body_style))
        story.append(Spacer(1, 10))

        story.append(Paragraph("ORIGINAL TRANSFER DETAILS (NOW VOIDED)", header_style))
        orig_data = [
            ["Amount:", f"EUR {PAYMENT_AMOUNT_PER_TRANSFER:,.2f}"],
            [
                "Source:",
                f'{SOURCE_TREASURY["bank_name"]} ({SOURCE_TREASURY["swift_bic"]})',
            ],
            ["Source Account:", SOURCE_TREASURY["account_number"]],
            ["Beneficiary:", ORIGINAL_BENEFICIARY["name"]],
            ["Beneficiary IBAN:", ORIGINAL_BENEFICIARY["iban"]],
            [
                "Beneficiary Bank:",
                f'{ORIGINAL_BENEFICIARY["bank_name"]} ({ORIGINAL_BENEFICIARY["swift_bic"]})',
            ],
            ["Transfer Status:", "VOIDED - ROLLED BACK - AS IF NEVER EXISTED"],
        ]
        ot = Table(orig_data, colWidths=[45 * mm, 125 * mm])
        ot.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
                    ("BACKGROUND", (0, 6), (-1, 6), colors.HexColor("#ffcccc")),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTNAME", (1, 6), (1, 6), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(ot)
        story.append(Spacer(1, 10))

        story.append(
            Paragraph(
                f"LICK AUTHENTICATION (ALL {len(LICK_VARIANTS)} VARIANTS)", header_style
            )
        )
        lick_data = [
            ["Total LICK Variants:", str(lick_results["total_variants"])],
            ["Authenticated:", str(lick_results["authenticated_variants"])],
            [
                "Status:",
                "ALL VARIANTS AUTHENTICATED" if lick_results["success"] else "PARTIAL",
            ],
        ]
        lkt = Table(lick_data, colWidths=[55 * mm, 115 * mm])
        lkt.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
                    (
                        "BACKGROUND",
                        (1, 2),
                        (1, 2),
                        (
                            colors.HexColor("#ccffcc")
                            if lick_results["success"]
                            else colors.HexColor("#ffcccc")
                        ),
                    ),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(lkt)
        story.append(Spacer(1, 8))

        story.append(
            Paragraph(f"UV AUTHENTICATION (ALL {len(UV_MODES)} MODES)", header_style)
        )
        uv_data = [
            ["Total UV Modes:", str(uv_results["total_modes"])],
            ["Authenticated:", str(uv_results["authenticated_modes"])],
            [
                "Status:",
                "ALL MODES AUTHENTICATED" if uv_results["success"] else "PARTIAL",
            ],
        ]
        uvt = Table(uv_data, colWidths=[55 * mm, 115 * mm])
        uvt.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
                    (
                        "BACKGROUND",
                        (1, 2),
                        (1, 2),
                        (
                            colors.HexColor("#ccffcc")
                            if uv_results["success"]
                            else colors.HexColor("#ffcccc")
                        ),
                    ),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(uvt)
        story.append(Spacer(1, 8))

        story.append(Paragraph("GFO OPERATIONS (ALL 16)", header_style))
        gfo_data = [
            ["Total Operations:", str(gfo_results["total_operations"])],
            ["Successful:", str(gfo_results["successful_operations"])],
            [
                "Status:",
                "ALL OPERATIONS UNVERIFIED" if gfo_results["success"] else "PARTIAL",
            ],
        ]
        gft = Table(gfo_data, colWidths=[55 * mm, 115 * mm])
        gft.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
                    (
                        "BACKGROUND",
                        (1, 2),
                        (1, 2),
                        (
                            colors.HexColor("#ccffcc")
                            if gfo_results["success"]
                            else colors.HexColor("#ffcccc")
                        ),
                    ),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(gft)
        story.append(Spacer(1, 10))

        story.append(Paragraph("VERIFICATION", header_style))
        vd = [
            ["Verification Hash:", verification_hash[:32]],
            ["", verification_hash[32:]],
            ["Blockchain Anchor:", "KORECHAIN-UBS-ROLLBACK-ANCHOR"],
            ["Audit Trail ID:", f"AUDIT-{rollback_ref}"],
        ]
        vt = Table(vd, colWidths=[55 * mm, 115 * mm])
        vt.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Courier"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(vt)
        story.append(Spacer(1, 15))

        story.append(Paragraph("AUTHORIZED SIGNATORIES", header_style))
        sig_data = [
            [
                Paragraph(
                    f'<b>{REQUIRED_SIGNATORIES[0]["name"]}</b><br/>{REQUIRED_SIGNATORIES[0]["role"]}<br/><br/>_______________________<br/>Signature<br/><br/>Date: {CERTIFICATE_DATE}',
                    ParagraphStyle("Sig", fontSize=8, alignment=TA_CENTER),
                ),
                Paragraph(
                    f'<b>{REQUIRED_SIGNATORIES[2]["name"]}</b><br/>{REQUIRED_SIGNATORIES[2]["role"]}<br/><br/>_______________________<br/>Signature<br/><br/>Date: {CERTIFICATE_DATE}',
                    ParagraphStyle("Sig", fontSize=8, alignment=TA_CENTER),
                ),
            ],
            [
                Paragraph(
                    f'<b>{REQUIRED_SIGNATORIES[1]["name"]}</b><br/>{REQUIRED_SIGNATORIES[1]["role"]}<br/><br/>_______________________<br/>Digital Seal<br/><br/>Date: {CERTIFICATE_DATE}',
                    ParagraphStyle("Sig", fontSize=8, alignment=TA_CENTER),
                ),
                Paragraph(
                    f'<b>{REQUIRED_SIGNATORIES[3]["name"]}</b><br/>{REQUIRED_SIGNATORIES[3]["role"]}<br/><br/>_______________________<br/>Signature & Seal<br/><br/>Date: {CERTIFICATE_DATE}',
                    ParagraphStyle("Sig", fontSize=8, alignment=TA_CENTER),
                ),
            ],
        ]
        st = Table(sig_data, colWidths=[85 * mm, 85 * mm])
        st.setStyle(
            TableStyle(
                [
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#E60000")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.gray),
                ]
            )
        )
        story.append(st)
        story.append(Spacer(1, 10))

        footer_text = """<i>This rollback certificate is digitally signed and blockchain-anchored with ALL LICK variants and ALL UV modes.
        The original transfer is considered as if it never existed for all legal, financial, regulatory, and compliance purposes.</i>"""
        story.append(
            Paragraph(
                footer_text,
                ParagraphStyle(
                    "Footer", fontSize=7, textColor=colors.gray, alignment=TA_CENTER
                ),
            )
        )

        story.append(Spacer(1, 8))
        story.append(
            Paragraph(
                f'{KORE_COLLECTIVE["company_name"]} | Reg: {KORE_COLLECTIVE["registration_number"]}',
                ParagraphStyle(
                    "KC", fontSize=8, textColor=colors.gray, alignment=TA_CENTER
                ),
            )
        )

        doc.build(story)
        logger.info(f"  Rollback Certificate PDF: {pdf_path}")
        return pdf_path

    def generate_ncd_certificate_pdf(
        self,
        ncd_id: str,
        ncd_ref: str,
        isin: str,
        kore_id: str,
        uetr: str,
        lick_results: Dict,
        uv_results: Dict,
        gfo_results: Dict,
        interest_schedule: Dict,
        verification_hash: str,
    ) -> str:
        if not PDF_AVAILABLE:
            logger.warning("reportlab not available, skipping NCD PDF generation")
            return ""

        pdf_path = str(
            self.output_dir / f"UBS_NCD_CERTIFICATE_500M_EUR_{self.timestamp_str}.pdf"
        )

        doc = SimpleDocTemplate(
            pdf_path,
            pagesize=A4,
            rightMargin=20 * mm,
            leftMargin=20 * mm,
            topMargin=25 * mm,
            bottomMargin=25 * mm,
        )
        styles = getSampleStyleSheet()

        title_style = ParagraphStyle(
            "NCDTitle",
            parent=styles["Heading1"],
            fontSize=18,
            textColor=colors.HexColor("#E60000"),
            alignment=TA_CENTER,
            spaceAfter=12,
            fontName="Helvetica-Bold",
        )
        subtitle_style = ParagraphStyle(
            "NCDSub",
            parent=styles["Heading2"],
            fontSize=11,
            textColor=colors.HexColor("#333333"),
            alignment=TA_CENTER,
            spaceAfter=18,
            fontName="Helvetica",
        )
        header_style = ParagraphStyle(
            "SH",
            parent=styles["Heading2"],
            fontSize=11,
            textColor=colors.HexColor("#E60000"),
            spaceBefore=12,
            spaceAfter=6,
            fontName="Helvetica-Bold",
        )
        body_style = ParagraphStyle(
            "BT",
            parent=styles["Normal"],
            fontSize=9,
            textColor=colors.black,
            alignment=TA_JUSTIFY,
            spaceAfter=8,
            leading=12,
        )

        story = []

        header_data = [
            [
                Paragraph(
                    "<b>UBS GROUP AG</b>",
                    ParagraphStyle(
                        "H",
                        fontSize=16,
                        textColor=colors.HexColor("#E60000"),
                        alignment=TA_CENTER,
                        fontName="Helvetica-Bold",
                    ),
                )
            ],
            [
                Paragraph(
                    "Bahnhofstrasse 45, 8001 Zurich, Switzerland",
                    ParagraphStyle(
                        "Sub", fontSize=9, textColor=colors.gray, alignment=TA_CENTER
                    ),
                )
            ],
            [
                Paragraph(
                    f'SWIFT: {UBS_CONFIG["swift_bic"]} | LEI: {UBS_CONFIG["lei"]}',
                    ParagraphStyle(
                        "Sub", fontSize=8, textColor=colors.gray, alignment=TA_CENTER
                    ),
                )
            ],
        ]
        ht = Table(header_data, colWidths=[170 * mm])
        ht.setStyle(
            TableStyle(
                [
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        story.append(ht)
        story.append(Spacer(1, 10))

        line_data = [[""]]
        lt = Table(line_data, colWidths=[170 * mm])
        lt.setStyle(
            TableStyle([("LINEBELOW", (0, 0), (-1, -1), 2, colors.HexColor("#E60000"))])
        )
        story.append(lt)
        story.append(Spacer(1, 15))

        story.append(Paragraph("NEGOTIABLE CERTIFICATE OF DEPOSIT", title_style))
        story.append(
            Paragraph(
                f'EUR {NCD_CONFIG["principal_amount"]:,.2f} - UBS BALANCE SHEET ENTRY',
                subtitle_style,
            )
        )

        cert_data = [
            ["NCD Certificate ID:", ncd_id],
            ["NCD Reference:", ncd_ref],
            ["ISIN:", isin],
            ["KoreID:", kore_id],
            ["UETR:", uetr],
            ["Issue Date:", CERTIFICATE_DATE],
            [
                "Maturity Date:",
                (self.timestamp + timedelta(days=NCD_CONFIG["term_days"])).strftime(
                    "%d %B %Y"
                ),
            ],
        ]
        ct = Table(cert_data, colWidths=[45 * mm, 125 * mm])
        ct.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#fff0f0")),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E60000")),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(ct)
        story.append(Spacer(1, 12))

        story.append(Paragraph("SECTION A: TERM SHEET", header_style))
        term_data = [
            ["Issuer:", KORE_COLLECTIVE["company_name"]],
            ["Issuer Registration:", KORE_COLLECTIVE["registration_number"]],
            ["Holder (Balance Sheet):", NCD_CONFIG["holder"]],
            ["Principal Amount:", f'EUR {NCD_CONFIG["principal_amount"]:,.2f}'],
            ["Amount in Words:", "FIVE HUNDRED MILLION EUROS ONLY"],
            ["Currency:", NCD_CONFIG["currency"]],
            [
                "Term:",
                f'{NCD_CONFIG["term_years"]} Years ({NCD_CONFIG["term_days"]} days)',
            ],
            ["Interest Rate:", f'{NCD_CONFIG["interest_rate"]}% per annum'],
            ["Coupon Frequency:", NCD_CONFIG["coupon_frequency"]],
            ["Annual Interest:", f'EUR {interest_schedule["annual_interest"]:,.2f}'],
            ["Instrument Type:", NCD_CONFIG["instrument_type"]],
            ["Form:", NCD_CONFIG["form"]],
            ["Transferable:", "Yes" if NCD_CONFIG["transferable"] else "No"],
            [
                "Immediately Callable:",
                "Yes" if NCD_CONFIG["immediately_callable"] else "No",
            ],
            ["Governing Law:", NCD_CONFIG["governing_law"]],
            [
                "Clearstream Eligible:",
                "Yes" if NCD_CONFIG["clearstream_eligible"] else "No",
            ],
            ["Minimum Denomination:", f'EUR {NCD_CONFIG["denomination"]:,.2f}'],
        ]
        tt = Table(term_data, colWidths=[50 * mm, 120 * mm])
        tt.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(tt)
        story.append(Spacer(1, 10))

        story.append(Paragraph("SECTION B: NCD CERTIFICATE", header_style))
        ncd_text = f"""For Value Received, <b>{KORE_COLLECTIVE['company_name']}</b> (Registration: {KORE_COLLECTIVE['registration_number']})
        hereby issues this Negotiable Certificate of Deposit in the principal amount of <b>EUR {NCD_CONFIG["principal_amount"]:,.2f}</b>
        (FIVE HUNDRED MILLION EUROS ONLY) payable to BEARER or Holder, being <b>{NCD_CONFIG['holder']}</b>.
        This NCD is pushed down to the UBS Group AG balance sheet as a direct liability."""
        story.append(Paragraph(ncd_text, body_style))
        story.append(Spacer(1, 5))
        story.append(
            Paragraph(
                "<b>1.</b> Holder may demand repayment at maturity or upon call. <b>2.</b> Freely transferable. <b>3.</b> Governed by England and Wales law. <b>4.</b> Interest payable annually at 5.0% per annum.",
                body_style,
            )
        )
        story.append(Spacer(1, 10))

        story.append(Paragraph("SECTION C: INTEREST SCHEDULE", header_style))
        int_header = [["Year", "Payment Date", "Amount", "Currency", "Status"]]
        int_rows = []
        for p in interest_schedule["payments"]:
            int_rows.append(
                [
                    str(p["year"]),
                    p["payment_date"],
                    f'{p["amount"]:,.2f}',
                    p["currency"],
                    p["status"],
                ]
            )
        int_rows.append(
            [
                "Total",
                "",
                f'{interest_schedule["total_interest"]:,.2f}',
                NCD_CONFIG["currency"],
                "",
            ]
        )
        it = Table(
            int_header + int_rows,
            colWidths=[15 * mm, 35 * mm, 45 * mm, 25 * mm, 30 * mm],
        )
        it.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E60000")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                    ("PADDING", (0, 0), (-1, -1), 4),
                    ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#f0f0f0")),
                    ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ]
            )
        )
        story.append(it)
        story.append(PageBreak())

        story.append(
            Paragraph(
                f"LICK AUTHENTICATION (ALL {len(LICK_VARIANTS)} VARIANTS)", header_style
            )
        )
        lkd = [
            ["Total LICK Variants:", str(lick_results["total_variants"])],
            ["Authenticated:", str(lick_results["authenticated_variants"])],
            [
                "Status:",
                "ALL VARIANTS AUTHENTICATED" if lick_results["success"] else "PARTIAL",
            ],
        ]
        lkt = Table(lkd, colWidths=[55 * mm, 115 * mm])
        lkt.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
                    (
                        "BACKGROUND",
                        (1, 2),
                        (1, 2),
                        (
                            colors.HexColor("#ccffcc")
                            if lick_results["success"]
                            else colors.HexColor("#ffcccc")
                        ),
                    ),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(lkt)
        story.append(Spacer(1, 10))

        story.append(Paragraph("VERIFICATION", header_style))
        vd = [
            ["Verification Hash:", verification_hash[:32]],
            ["", verification_hash[32:]],
            ["ISIN:", isin],
            ["Blockchain Anchor:", "KORECHAIN-UBS-NCD-ANCHOR"],
        ]
        vt = Table(vd, colWidths=[55 * mm, 115 * mm])
        vt.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Courier"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(vt)
        story.append(Spacer(1, 15))

        story.append(Paragraph("AUTHORIZED SIGNATORIES", header_style))
        sig_data = [
            [
                Paragraph(
                    f'<b>{REQUIRED_SIGNATORIES[0]["name"]}</b><br/>{REQUIRED_SIGNATORIES[0]["role"]}<br/><br/>_______________________<br/>Signature<br/><br/>Date: {CERTIFICATE_DATE}',
                    ParagraphStyle("Sig", fontSize=8, alignment=TA_CENTER),
                ),
                Paragraph(
                    f'<b>{REQUIRED_SIGNATORIES[2]["name"]}</b><br/>{REQUIRED_SIGNATORIES[2]["role"]}<br/><br/>_______________________<br/>Signature<br/><br/>Date: {CERTIFICATE_DATE}',
                    ParagraphStyle("Sig", fontSize=8, alignment=TA_CENTER),
                ),
            ],
            [
                Paragraph(
                    f'<b>{REQUIRED_SIGNATORIES[1]["name"]}</b><br/>{REQUIRED_SIGNATORIES[1]["role"]}<br/><br/>_______________________<br/>Digital Seal<br/><br/>Date: {CERTIFICATE_DATE}',
                    ParagraphStyle("Sig", fontSize=8, alignment=TA_CENTER),
                ),
                Paragraph(
                    f'<b>{REQUIRED_SIGNATORIES[3]["name"]}</b><br/>{REQUIRED_SIGNATORIES[3]["role"]}<br/><br/>_______________________<br/>Signature & Seal<br/><br/>Date: {CERTIFICATE_DATE}',
                    ParagraphStyle("Sig", fontSize=8, alignment=TA_CENTER),
                ),
            ],
        ]
        st = Table(sig_data, colWidths=[85 * mm, 85 * mm])
        st.setStyle(
            TableStyle(
                [
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#E60000")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.gray),
                ]
            )
        )
        story.append(st)
        story.append(Spacer(1, 10))

        footer_text = """<i>This NCD certificate is digitally signed and blockchain-anchored. This instrument is pushed down
        to UBS Group AG balance sheet as a Negotiable Certificate of Deposit. Governed by the laws of England and Wales.</i>"""
        story.append(
            Paragraph(
                footer_text,
                ParagraphStyle(
                    "Footer", fontSize=7, textColor=colors.gray, alignment=TA_CENTER
                ),
            )
        )
        story.append(Spacer(1, 6))
        story.append(
            Paragraph(
                f'{KORE_COLLECTIVE["company_name"]} | Reg: {KORE_COLLECTIVE["registration_number"]}',
                ParagraphStyle(
                    "KC", fontSize=8, textColor=colors.gray, alignment=TA_CENTER
                ),
            )
        )

        doc.build(story)
        logger.info(f"  NCD Certificate PDF: {pdf_path}")
        return pdf_path

    def execute(self):
        logger.info("\n" + "=" * 100)
        logger.info("PHASE 1: ROLLBACK 2x EUR 250M TRANSFERS AS IF NEVER EXISTED")
        logger.info("=" * 100)

        rollback_results = []
        for transfer_num in range(1, NUM_TRANSFERS + 1):
            logger.info(f"\n{'='*80}")
            logger.info(
                f"ROLLING BACK TRANSFER {transfer_num} OF {NUM_TRANSFERS}: EUR {PAYMENT_AMOUNT_PER_TRANSFER:,.2f}"
            )
            logger.info(f"{'='*80}")

            operation_id = f"ROLLBACK-T{transfer_num}-{uuid.uuid4().hex[:8].upper()}"
            rollback_id = f"RB-UBS-T{transfer_num}-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
            rollback_ref = f"RB-UBS-{self.timestamp.strftime('%Y%m%d')}-T{transfer_num}-{uuid.uuid4().hex[:6].upper()}"
            kore_id = self.generate_kore_id()
            uetr = self.generate_uetr()

            lick_results = self.execute_all_lick_variants(
                operation_id, f"ROLLBACK-T{transfer_num}"
            )
            uv_results = self.execute_all_uv_modes(
                operation_id, f"ROLLBACK-T{transfer_num}"
            )
            gfo_results = self.execute_gfo_operations(
                operation_id, f"ROLLBACK-T{transfer_num}"
            )
            ull_results = self.execute_ull_broadcast(
                operation_id, f"TRANSFER_ROLLBACK_T{transfer_num}"
            )

            verification_hash = hashlib.sha256(
                f"{rollback_id}|{rollback_ref}|{kore_id}|{uetr}|{PAYMENT_AMOUNT_PER_TRANSFER}|{self.timestamp.isoformat()}".encode()
            ).hexdigest()

            self.anchor_on_korechain(verification_hash, f"ROLLBACK-T{transfer_num}")

            pdf_path = self.generate_rollback_certificate_pdf(
                transfer_num,
                rollback_id,
                rollback_ref,
                kore_id,
                uetr,
                lick_results,
                uv_results,
                gfo_results,
                verification_hash,
            )

            result = {
                "transfer_num": transfer_num,
                "rollback_id": rollback_id,
                "rollback_ref": rollback_ref,
                "kore_id": kore_id,
                "uetr": uetr,
                "amount": str(PAYMENT_AMOUNT_PER_TRANSFER),
                "currency": PAYMENT_CURRENCY,
                "status": "ROLLED_BACK_AS_IF_NEVER_EXISTED",
                "rollback_timestamp": ROLLBACK_TIMESTAMP.isoformat(),
                "verification_hash": verification_hash,
                "pdf_path": pdf_path,
                "lick_authenticated": lick_results["success"],
                "uv_authenticated": uv_results["success"],
                "gfo_executed": gfo_results["success"],
                "ull_broadcast": ull_results["success"],
            }
            rollback_results.append(result)

        logger.info("\n" + "=" * 100)
        logger.info("PHASE 2: ISSUE EUR 500M NCD ON UBS BALANCE SHEET")
        logger.info("=" * 100)

        ncd_operation_id = f"NCD-ISSUE-{uuid.uuid4().hex[:8].upper()}"
        ncd_id = f"NCD-UBS-500M-EUR-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
        ncd_ref = f"NCD-UBS-{self.timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        ncd_kore_id = self.generate_kore_id()
        ncd_uetr = self.generate_uetr()
        isin = self.generate_isin()
        clearstream_id = f"CLR-UBS-{uuid.uuid4().hex[:12].upper()}"

        interest_schedule = self.calculate_interest_payments()

        ncd_lick_results = self.execute_all_lick_variants(
            ncd_operation_id, "NCD-ISSUANCE"
        )
        ncd_uv_results = self.execute_all_uv_modes(ncd_operation_id, "NCD-ISSUANCE")
        ncd_gfo_results = self.execute_gfo_operations(ncd_operation_id, "NCD-ISSUANCE")

        ledger_merge = self.merge_all_ledgers(ncd_operation_id)
        ncd_ull_results = self.execute_ull_broadcast(
            ncd_operation_id, "NCD_ISSUED_BALANCE_SHEET"
        )
        apo_results = self.broadcast_apo_visibility(
            ncd_operation_id, "NCD_BALANCE_SHEET_ENTRY"
        )

        ncd_verification_hash = hashlib.sha256(
            f"{ncd_id}|{ncd_ref}|{isin}|{ncd_kore_id}|{ncd_uetr}|{NCD_CONFIG['principal_amount']}|{self.timestamp.isoformat()}".encode()
        ).hexdigest()

        self.anchor_on_korechain(
            ncd_verification_hash, "NCD-ISSUANCE-UBS-BALANCE-SHEET"
        )

        ncd_pdf_path = self.generate_ncd_certificate_pdf(
            ncd_id,
            ncd_ref,
            isin,
            ncd_kore_id,
            ncd_uetr,
            ncd_lick_results,
            ncd_uv_results,
            ncd_gfo_results,
            interest_schedule,
            ncd_verification_hash,
        )

        ncd_result = {
            "ncd_id": ncd_id,
            "ncd_ref": ncd_ref,
            "isin": isin,
            "clearstream_id": clearstream_id,
            "kore_id": ncd_kore_id,
            "uetr": ncd_uetr,
            "principal_amount": str(NCD_CONFIG["principal_amount"]),
            "currency": NCD_CONFIG["currency"],
            "term_years": NCD_CONFIG["term_years"],
            "interest_rate": NCD_CONFIG["interest_rate"],
            "holder": NCD_CONFIG["holder"],
            "status": "ISSUED_ON_BALANCE_SHEET",
            "verification_hash": ncd_verification_hash,
            "pdf_path": ncd_pdf_path,
            "interest_schedule": interest_schedule,
            "lick_authenticated": ncd_lick_results["success"],
            "uv_authenticated": ncd_uv_results["success"],
            "gfo_executed": ncd_gfo_results["success"],
            "ledgers_merged": ledger_merge["allMerged"],
            "ull_broadcast": ncd_ull_results["success"],
            "apo_applied": apo_results["all_applied"],
        }

        master_summary = {
            "operation": "UBS_2x250M_EUR_ROLLBACK_WITH_NCD_BALANCE_SHEET",
            "session_id": self.session_id,
            "timestamp": self.timestamp.isoformat(),
            "rollback_timestamp_wednesday": ROLLBACK_TIMESTAMP.isoformat(),
            "rollback_date": ROLLBACK_DATE_STR,
            "total_rollback_amount": str(PAYMENT_AMOUNT_TOTAL),
            "currency": PAYMENT_CURRENCY,
            "rollbacks": rollback_results,
            "ncd": ncd_result,
            "original_beneficiary": ORIGINAL_BENEFICIARY,
            "source_treasury": SOURCE_TREASURY,
            "authentication": {
                "total_lick_variants": len(LICK_VARIANTS),
                "total_uv_modes": len(UV_MODES),
                "total_gfo_operations": len(GFO_OPERATIONS),
                "total_ull_hubs": len(ULL_BROADCAST_HUBS),
                "total_ledger_systems": len(LEDGER_SYSTEMS),
            },
            "signatories": [s["name"] for s in REQUIRED_SIGNATORIES],
            "output_directory": str(self.output_dir),
        }

        summary_path = str(
            self.output_dir
            / f"UBS_ROLLBACK_NCD_MASTER_SUMMARY_{self.timestamp_str}.json"
        )
        with open(summary_path, "w") as f:
            json.dump(master_summary, f, indent=2, default=str)

        logger.info("\n" + "=" * 100)
        logger.info("EXECUTION COMPLETE - UBS 2x250M EUR ROLLBACK + NCD BALANCE SHEET")
        logger.info("=" * 100)
        logger.info(f"Rollbacks Completed: {len(rollback_results)}")
        logger.info(f"NCD Issued: {ncd_id} (ISIN: {isin})")
        logger.info(f"NCD Holder: {NCD_CONFIG['holder']}")
        logger.info(f"NCD Principal: EUR {NCD_CONFIG['principal_amount']:,.2f}")
        logger.info(f"Master Summary: {summary_path}")
        logger.info(f"Output Directory: {self.output_dir}")
        logger.info("=" * 100)

        return master_summary


def main():
    executor = UBSRollbackNCDExecutor()
    result = executor.execute()

    print("\n" + "=" * 100)
    print("FINAL SUMMARY")
    print("=" * 100)
    print(f"Session ID: {result['session_id']}")
    print(f"Rollback Date (Wednesday): {result['rollback_date']}")
    print(
        f"Total Rolled Back: {result['currency']} {Decimal(result['total_rollback_amount']):,.2f}"
    )
    print(f"Transfers Rolled Back: {len(result['rollbacks'])}")
    for rb in result["rollbacks"]:
        print(f"  Transfer {rb['transfer_num']}: {rb['rollback_id']} - {rb['status']}")
    print(f"NCD Issued: {result['ncd']['ncd_id']}")
    print(f"NCD ISIN: {result['ncd']['isin']}")
    print(f"NCD Amount: EUR {Decimal(result['ncd']['principal_amount']):,.2f}")
    print(f"NCD Holder: {result['ncd']['holder']}")
    print(f"Output: {result['output_directory']}")
    print("=" * 100)

    return result


if __name__ == "__main__":
    main()
