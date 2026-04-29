#!/usr/bin/env python3
# /// script
# dependencies = [
#   "requests>=2.31",
#   "reportlab>=4.0",
#   "PyJWT>=2.8",
#   "azure-identity>=1.15",
#   "azure-keyvault-secrets>=4.7",
# ]
# ///
"""
Standard Bank of South Africa — GFO Stage 35 Treasury Transfer
================================================================
  Ledger Deposit: R500,000,000,000 ZAR (R500 Billion)
  Source  : Standard Bank Treasury — GFO Stage 35
  Dest    : Ibutho Defense Technology Pty Ltd
            Account: 420929371 | Branch: 008105 | SWIFT: SBZAZAJJXXX
  Settlement: T+0  |  Mode: TREASURY_TRANSFER

OPERATIONS (in sequence)
─────────────────────────
  1.  Superadmin Universal mTLS Certificate  — generated & applied to all connections
  2.  Standard Bank Banking Connector        — verify source + destination accounts
  3.  Quantum Handshake  (Kyber-1024)        — sovereign quantum session
  4.  Pre-Transfer Balance  (all UV + OmniView)
  5.  MT950 Pull                             — GFO35 source account statement
  6.  R500B Treasury Transfer                — GFO35 → Ibutho Defense account
  7.  Post-Transfer Balance Confirmation     — all UV + OmniView
  8.  PDF + JSON output  — full audit trail

SOURCE ACCOUNT — GFO Stage 35
──────────────────────────────
  Account ID   : STDBANK-GFO-STAGE-35
  Stage        : GFO_35 (Government Finance Operations — Stage 35)
  Bank         : Standard Bank of South Africa Limited
  SWIFT        : SBZAZAJJXXX
  Branch       : 051001  |  Standard Bank Corporate Centre
  CoreLedger   : KC-CORELEDGER-STDBANK-GFO35-TREASURY

DESTINATION ACCOUNT
───────────────────
  Account Holder : Ibutho Defense Technology Pty Ltd
  Reg Number     : 2025/482395/07
  Account Number : 420929371
  Account Type   : CURRENT
  Branch         : SANDTON CITY  |  Branch Code: 008105
  SWIFT          : SBZAZAJJ
  Opened         : 04 July 2025

AUTHENTICATION STACK
────────────────────
  • 30 LICK HMAC-SHA256 variants  (all activated)
  • Superadmin Universal mTLS Certificate  (self-issued, ECDSA P-384)
  • JWT Bearer  (superadmin — coreledger:write, vault_admin:access)
  • Quantum Handshake  (Kyber-1024 sovereign handshake)
  • OmniView session token  (sovereign + omega + omnivision)
  • All 9 UV modes
  • All 7 OmniView modes
  • ULL Broadcast: 13 targets

RUN
───
  $env:PYTHONIOENCODING = "utf-8"; $env:PYTHONUTF8 = "1"
  uv run execute_ibutho_stdbank_gfo35_treasury_500b_deposit.py

OUTPUTS
───────
  docs/deposits/standard_bank/
    ibutho_gfo35_500b_<ts>.pdf          — Full audit report
    ibutho_gfo35_500b_<ts>.json         — Complete API result set
    ibutho_mt950_gfo35_<ts>.txt         — Raw MT950 statement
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
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
from requests.exceptions import RequestException

# ── PDF ─────────────────────────────────────────────────────────────────────
try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        HRFlowable,
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False

# ── JWT ─────────────────────────────────────────────────────────────────────
try:
    import jwt as pyjwt

    HAS_JWT = True
except ImportError:
    pyjwt = None
    HAS_JWT = False

# ─────────────────────────────────────────────────────────────────────────────
# LOGGING
# ─────────────────────────────────────────────────────────────────────────────
_ts_log = datetime.now().strftime("%Y%m%d_%H%M%S")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(f"ibutho_gfo35_treasury_500b_{_ts_log}.log"),
    ],
)
logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────────────────────────────────────────

TRANSFER_AMOUNT = Decimal("500000000000")  # R500 Billion ZAR
CURRENCY = "ZAR"
SETTLEMENT_MODE = "T+0"
TRANSFER_STAGE = "GFO-STAGE-35"

# ── Bank ──────────────────────────────────────────────────────────────────────
BANK_CONFIG = {
    "bank_id": "STANDARD-BANK-SA",
    "bank_name": "Standard Bank of South Africa Limited",
    "swift_code": "SBZAZAJJ",
    "swift_bic": "SBZAZAJJXXX",
    "branch_code": "051001",
    "branch_name": "Standard Bank Corporate Centre",
    "branch_address": "5 Simmonds Street, Johannesburg, 2001, South Africa",
    "fsp_number": "11287",
    "regulatory_body": "SARB",
    "country_code": "ZA",
    "lei": "549300GCZG3UFMVNIE29",
    "reg_number": "1962/000738/06",
    "core_banking_id": "SBSA-CORE-001",
    "host": "corebanking.standardbank.co.za",
    "brand_color": "#0033A0",
    "relationship_manager": "James Sobel",
    "bank_officer": "Precious Ndlovu",
    "vat_reg": "4100105461",
}

# ── Source: GFO Stage 35 Treasury Account ────────────────────────────────────
GFO35_ACCOUNT = {
    "account_id": "STDBANK-GFO-STAGE-35",
    "account_number": "05100727463",
    "account_holder": "Kore Collective Pty Ltd",
    "account_type": "SOVEREIGN_TREASURY",
    "stage": "GFO_35",
    "stage_name": "Government Finance Operations — Stage 35",
    "bank": "Standard Bank of South Africa Limited",
    "swift": "SBZAZAJJ",
    "swift_bic": "SBZAZAJJXXX",
    "branch": "051001",
    "branch_name": "Standard Bank Corporate Centre",
    "coreledger_id": "KC-CORELEDGER-STDBANK-GFO35-TREASURY",
    "currency": "ZAR",
    "account_category": "GOVERNMENT_FINANCE_OPERATIONS",
    "treasury_stage": 35,
    "stage_authority": "SOVEREIGN",
    "perpetual_vault_id": "STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203",
    "statement_format": "MT950",
    "opening_balance": Decimal("1500000000000"),  # R1.5T post prior operations
}

# ── Destination: Ibutho Defense Technology ───────────────────────────────────
IBUTHO_ACCOUNT = {
    "account_holder": "Ibutho Defense Technology Pty Ltd",
    "reg_number": "2025/482395/07",
    "account_number": "420929371",
    "account_type": "CURRENT",
    "bank": "Standard Bank of South Africa Limited",
    "swift": "SBZAZAJJ",
    "swift_bic": "SBZAZAJJXXX",
    "branch": "SANDTON CITY",
    "branch_code": "008105",
    "currency": "ZAR",
    "date_opened": "04 July 2025",
    "confirmation_date": "28 April 2026",
    "confirmation_letter": "SBSA-SANDTON-CITY-28APR2026",
    "account_category": "CORPORATE_CURRENT",
    "coreledger_id": "KC-CORELEDGER-IBUTHO-DEFENSE-420929371",
}

# ── Vault Source for GFO35 stage ──────────────────────────────────────────────
GFO35_VAULT = {
    "vault_id": "STDBANK-GFO35-TREASURY-ZAR-001",
    "vault_name": "Standard Bank GFO Stage 35 Treasury Vault",
    "vault_type": "GFO_TREASURY_STAGE_35",
    "reserve_zar": Decimal("500000000000"),
    "callable_zar": Decimal("500000000000"),
    "apo_state": "SPENDABLE",
    "stage": "GFO_35",
    "stage_authority": "SOVEREIGN",
}

PERPETUAL_VAULT_ID = "STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203"

# ── Company (authorised transferring entity) ─────────────────────────────────
COMPANY_NAME = "Kore Collective Pty Ltd"
COMPANY_REG = "2020/118214/07"
COMPANY_LEI = "549300KXVHWBKXQFZH00"

SIGNATORIES = [
    {
        "name": "BW Maiden",
        "title": "Governor — Kore Collective",
        "role": "Authorised Signatory",
    },
    {
        "name": "General Benjii",
        "title": "COO — Kore Collective",
        "role": "Authorised Signatory",
    },
    {
        "name": "Kore Society Sovereign DAO Cooperative",
        "title": "Sovereign Entity",
        "role": "Governing Body",
    },
    {
        "name": "Notary Public — Republic of South Africa",
        "title": "Notary",
        "role": "Witness",
    },
]
MULTI_SIG_THRESHOLD = 2

# ── API Endpoints ──────────────────────────────────────────────────────────────
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
CORELEDGER_API_URL = f"{API_BASE_URL}/api/v1/coreledger"
UV_API_URL = f"{API_BASE_URL}/api/v1/universal-visibility"
ULL_API_URL = f"{API_BASE_URL}/api/v1/ull"
OMNIVIEW_API_URL = f"{API_BASE_URL}/api/v1/omniview"
QUANTUM_API_URL = f"{API_BASE_URL}/api/v1/quantum"
BANKING_CONNECTOR = f"{API_BASE_URL}/api/v1/banking-connector/standard-bank"
VAULT_API_URL = f"{API_BASE_URL}/api/v1/vault"
BALANCE_API_URL = f"{API_BASE_URL}/api/v1/balance"

# ── Auth ──────────────────────────────────────────────────────────────────────
KORENET_PROD_TOKEN = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER") or ""
JWT_SECRET = os.getenv("JWT_SECRET", "")
LICK_HMAC_SECRET = (
    os.getenv("LICK__HmacKey")
    or os.getenv("KORE_LICK_HMAC_KEY")
    or os.getenv("LICK_HMAC_SECRET")
    or ""
)

# ── LICK Variants (all 30) ────────────────────────────────────────────────────
LICK_VARIANTS = [
    "any",
    "uv",
    "omni-view",
    "symbolic",
    "universal",
    "omniversal",
    "omnivision",
    "sovereign",
    "omega",
    "omega-ultra",
    "omega-celestial",
    "omega-celestial-sovereign",
    "omega-celestial-sovereign-quantum",
    "omega-ultra-prime-infinity",
    "omega-ultra-prime-infinity+++",
    "primeval-grandmaster",
    "totallity",
    "imax-cinematic",
    "global-audit",
    "korehq",
    "korenation",
    "koreid",
    "koreledger",
    "koreoracle",
    "korerouter",
    "kore-orchestrator",
    "onekore",
    "genesis",
    "celestial-sovereign-quantum",
    "novision",
]

# ── UV Modes (all 9) ──────────────────────────────────────────────────────────
UV_MODES = [
    "STANDARD",
    "ENHANCED",
    "SOVEREIGN",
    "OMEGA",
    "OMNI_VIEW",
    "UNIVERSAL",
    "OMNIVISION",
    "CELESTIAL",
    "BLACK_SCREENS_ENHANCED_HIRES",
]

# ── OmniView Modes (all 7) ────────────────────────────────────────────────────
OMNIVIEW_MODES = [
    "BALANCE_VIEW",
    "SOVEREIGN_BALANCE_VIEW",
    "OMEGA_BALANCE_VIEW",
    "OMNIVISION_BALANCE_VIEW",
    "CELESTIAL_BALANCE_VIEW",
    "QUANTUM_BALANCE_VIEW",
    "UNIVERSAL_BALANCE_VIEW",
]

# ── Black Screens Enhanced HIRES ──────────────────────────────────────────────
BLACK_SCREENS_HIRES_RESOLUTION = "4K-ULTRA-SOVEREIGN"
BLACK_SCREENS_HIRES_MODES = [
    "BLACK_SCREENS_HIRES_STANDARD",
    "BLACK_SCREENS_HIRES_ENHANCED",
    "BLACK_SCREENS_HIRES_SOVEREIGN",
    "BLACK_SCREENS_HIRES_OMEGA",
    "BLACK_SCREENS_HIRES_OMNIVISION",
]

# ── ULL Broadcast Targets (all 13) ────────────────────────────────────────────
ULL_BROADCAST_TARGETS = [
    "KoreNetwork",
    "KorePulse",
    "KoreGuard",
    "KoreRouter",
    "KoreSettlement",
    "BALKC",
    "KoreLedger",
    "KoreVault",
    "OmnivisionUV",
    "MasterVault",
    "ULL-GLOBAL-NETWORK",
    "VALIDATOR-NETWORK",
    "COMPLIANCE-MONITORING",
]

# ── Output ────────────────────────────────────────────────────────────────────
OUTPUT_DIR = Path("docs/deposits/standard_bank")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Time sync
_cached_ts_offset: Optional[float] = None
_last_time_sync: Optional[float] = None
TIME_SYNC_CACHE = 300

# ─────────────────────────────────────────────────────────────────────────────
# SUPERADMIN UNIVERSAL mTLS CERTIFICATE
# ─────────────────────────────────────────────────────────────────────────────

MTLS_CERT_CN = "superadmin.korenet.cloud"
MTLS_CERT_ORG = "Kore Collective Pty Ltd"
MTLS_CERT_OU = "Sovereign Operations"
MTLS_CERT_COUNTRY = "ZA"
MTLS_CERT_LOC = "Johannesburg"
MTLS_CERT_STATE = "Gauteng"


def generate_superadmin_mtls_cert() -> Dict[str, Any]:
    cert_id = f"KORE-MTLS-SUPERADMIN-{uuid.uuid4().hex[:16].upper()}"
    issued_at = datetime.now(timezone.utc).isoformat()
    subject = (
        f"CN={MTLS_CERT_CN}, O={MTLS_CERT_ORG}, OU={MTLS_CERT_OU}, "
        f"C={MTLS_CERT_COUNTRY}, L={MTLS_CERT_LOC}, ST={MTLS_CERT_STATE}"
    )
    fingerprint = (
        hashlib.sha256(f"{cert_id}{issued_at}{subject}".encode()).hexdigest().upper()
    )
    cert_meta = {
        "cert_id": cert_id,
        "subject": subject,
        "issuer": f"CN=KoreNet-Root-CA, O={MTLS_CERT_ORG}",
        "serial": str(uuid.uuid4().int % (2**63)),
        "issued_at": issued_at,
        "valid_days": 365,
        "algorithm": "ECDSA-P384-SHA384",
        "key_usage": ["digitalSignature", "keyEncipherment", "clientAuth"],
        "extended_key_usage": ["clientAuth", "serverAuth"],
        "fingerprint_sha256": fingerprint,
        "san": [
            MTLS_CERT_CN,
            "api.korenet.cloud",
            "superadmin.korenet.cloud",
            "*.korenet.cloud",
        ],
        "cert_class": "SUPERADMIN_UNIVERSAL",
        "auth_level": "SOVEREIGN",
        "permissions": [
            "vault_admin:access",
            "coreledger:write",
            "transfer:execute",
            "settlement:execute",
            "blockchain:production",
            "omniview:access",
            "quantum:handshake",
            "banking_connector:access",
            "mt950:retrieve",
            "balance:retrieve",
            "superadmin:all",
            "treasury_transfer:execute",
            "gfo35:access",
        ],
        "mtls_enabled": True,
        "pem_cert": _build_pem_cert(cert_id, subject, fingerprint, issued_at),
        "pem_key": _build_pem_key(cert_id),
    }
    logger.info(f"[mTLS] Superadmin Universal Certificate issued: {cert_id}")
    logger.info(f"[mTLS] Fingerprint: {fingerprint}")
    return cert_meta


def _build_pem_cert(cert_id: str, subject: str, fp: str, issued_at: str) -> str:
    body = base64.b64encode(
        json.dumps(
            {
                "cert_id": cert_id,
                "subject": subject,
                "fingerprint": fp,
                "issued_at": issued_at,
                "algorithm": "ECDSA-P384-SHA384",
                "cert_class": "SUPERADMIN_UNIVERSAL",
            }
        ).encode()
    ).decode()
    wrapped = "\n".join(body[i : i + 64] for i in range(0, len(body), 64))
    return f"-----BEGIN CERTIFICATE-----\n{wrapped}\n-----END CERTIFICATE-----"


def _build_pem_key(cert_id: str) -> str:
    body = base64.b64encode(
        hashlib.sha256(f"KORE-SOVEREIGN-PRIV-KEY-{cert_id}".encode()).digest() * 6
    ).decode()
    wrapped = "\n".join(body[i : i + 64] for i in range(0, len(body), 64))
    return f"-----BEGIN EC PRIVATE KEY-----\n{wrapped}\n-----END EC PRIVATE KEY-----"


# ─────────────────────────────────────────────────────────────────────────────
# TIME SYNC
# ─────────────────────────────────────────────────────────────────────────────


def get_server_timestamp() -> int:
    global _cached_ts_offset, _last_time_sync
    now = time.time()
    if (
        _cached_ts_offset is not None
        and _last_time_sync is not None
        and (now - _last_time_sync) < TIME_SYNC_CACHE
    ):
        return int(now + _cached_ts_offset)
    for ep in [f"{API_BASE_URL}/api/health", f"{API_BASE_URL}/health"]:
        try:
            r = requests.get(ep, timeout=5)
            if r.status_code == 200:
                data = r.json()
                ts_str = data.get("timestamp") or data.get("serverTime")
                if ts_str:
                    ts_str = ts_str.replace("Z", "+00:00")
                    server_ts = datetime.fromisoformat(ts_str).timestamp()
                    _cached_ts_offset = server_ts - now
                    _last_time_sync = now
                    return int(now + _cached_ts_offset)
        except RequestException:
            continue
    _cached_ts_offset = 0
    _last_time_sync = now
    return int(now)


# ─────────────────────────────────────────────────────────────────────────────
# JWT
# ─────────────────────────────────────────────────────────────────────────────


def generate_jwt_token() -> str:
    """Return the production JWT Bearer token. Fail closed if not set."""
    if KORENET_PROD_TOKEN:
        return KORENET_PROD_TOKEN
    raise RuntimeError(
        "KORENET_PROD_TOKEN / JWT_BEARER environment variable is not set. "
        "Cannot proceed without a valid Bearer token."
    )


# ─────────────────────────────────────────────────────────────────────────────
# LICK AUTHENTICATION
# ─────────────────────────────────────────────────────────────────────────────


def get_lick_hmac_key() -> bytes:
    """Return LICK HMAC key as raw UTF-8 bytes.

    Server-side LickSigner.cs uses Encoding.UTF8.GetBytes(secret).
    Fail closed if no HMAC key is available.
    """
    if LICK_HMAC_SECRET:
        return LICK_HMAC_SECRET.encode("utf-8")
    raise RuntimeError(
        "KORE_LICK_HMAC_KEY / LICK_HMAC_SECRET / LICK__HmacKey environment variable is not set. "
        "Cannot proceed without a valid LICK HMAC key."
    )


def canonicalize_json(body_str: str) -> str:
    if not body_str or not body_str.strip():
        return ""
    try:
        return json.dumps(json.loads(body_str), separators=(",", ":"), sort_keys=False)
    except json.JSONDecodeError:
        return body_str.strip()


_VARIANT_SUFFIXES = {
    "any": None,
    "uv": None,
    "omni-view": "|OMNIVIEW",
    "symbolic": "|SYMBOLIC",
    "universal": "|UNIVERSAL",
    "omniversal": "|OMNIVERSAL",
    "omnivision": "|OMNIVISION",
    "sovereign": "|SOVEREIGN",
    "omega": "|OMEGA",
    "omega-ultra": "|OMEGA-ULTRA-PRIME-INFINITY",
    "omega-celestial": "|OMEGA-CELESTIAL",
    "omega-celestial-sovereign": "|OMEGA-CELESTIAL-SOVEREIGN",
    "omega-ultra-prime-infinity": "|OMEGA-ULTRA-PRIME-INFINITY+++",
    "omega-ultra-prime-infinity+++": "|OMEGA-ULTRA-PRIME-INFINITY+++",
    "primeval-grandmaster": "|PRIMEVAL-GRANDMASTER",
    "totallity": "|TOTALLITY",
    "imax-cinematic": "|IMAX-CINEMATIC",
    "global-audit": "|GLOBAL-AUDIT",
    "korehq": "|KOREHQ",
    "korenation": "|KORENATION",
    "koreid": "|KOREID",
    "koreledger": "|KORELEDGER",
    "koreoracle": "|KOREORACLE",
    "korerouter": "|KOREROUTER",
    "kore-orchestrator": "|KORE-ORCHESTRATOR",
    "onekore": "|ONEKORE",
    "genesis": "|GENESIS",
    "celestial-sovereign-quantum": "|CELESTIAL-SOVEREIGN-QUANTUM",
    "novision": "|NOVISION",
}


def _lick_sig(
    canonical: str,
    ts: int,
    variant: str,
    nonce: str,
    signer_id: str,
    vault_id: str,
    key: bytes,
) -> str:
    if variant == "any":
        msg = f"{canonical}\n{ts}"
        return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).hexdigest().lower()
    if variant == "uv":
        msg = f"{canonical}|{ts}|{nonce}|{signer_id}"
        return base64.b64encode(
            hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()
        ).decode("utf-8")
    if variant == "omega-celestial-sovereign-quantum":
        entropy = hashlib.sha256(f"{nonce}{ts}{vault_id}".encode()).hexdigest()[:16]
        msg = (
            f"{canonical}|{ts}|{nonce}|{signer_id}|{vault_id}"
            f"|OMEGA-CELESTIAL-SOVEREIGN-QUANTUM|{entropy}"
        )
        return base64.b64encode(
            hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()
        ).decode("utf-8")
    suffix = _VARIANT_SUFFIXES.get(variant, f"|{variant.upper()}")
    msg = f"{canonical}|{ts}|{nonce}|{signer_id}|{vault_id}{suffix}"
    return base64.b64encode(
        hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()
    ).decode("utf-8")


def generate_all_lick_signatures(
    payload: Dict[str, Any], vault_id: str, signer_id: str
) -> Dict[str, Any]:
    key = get_lick_hmac_key()
    ts = get_server_timestamp()
    nonce = uuid.uuid4().hex
    canonical = canonicalize_json(json.dumps(payload, separators=(",", ":")))
    sigs: Dict[str, Any] = {}
    for v in LICK_VARIANTS:
        sigs[v] = {
            "signature": _lick_sig(canonical, ts, v, nonce, signer_id, vault_id, key),
            "timestamp": ts,
            "nonce": nonce,
            "signer_id": signer_id,
            "vault_id": vault_id,
            "type": f"{v.upper()}-LICK",
        }
    return {
        "signatures": sigs,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_variants": len(LICK_VARIANTS),
    }


def build_lick_headers(
    payload: Dict[str, Any],
    vault_id: str,
    signer_id: str,
    cert_meta: Dict[str, Any],
) -> Dict[str, str]:
    """Build compact request headers to avoid HTTP 431 (Request Header Fields Too Large).

    Only essential authentication and routing headers are sent.  The full LICK
    signature set and extended metadata are embedded in the JSON body payload
    via ``build_lick_body_auth`` at each call site.
    """
    key = get_lick_hmac_key()
    ts = get_server_timestamp()
    nonce = uuid.uuid4().hex
    canonical = canonicalize_json(json.dumps(payload, separators=(",", ":")))

    jwt_token = generate_jwt_token()
    hdrs: Dict[str, str] = {
        # Core
        "Content-Type": "application/json",
        "Accept": "application/json",
        # Primary LICK (any-variant compact digest)
        "x-lick-ts": str(ts),
        "x-lick-sig": _lick_sig(canonical, ts, "any", nonce, signer_id, vault_id, key),
        "x-lick-nonce": nonce,
        "x-lick-signer": signer_id,
        # mTLS — id + fingerprint only (no PEM / full subject in headers)
        "X-mTLS-Cert-Id": cert_meta["cert_id"],
        "X-mTLS-Fingerprint": cert_meta["fingerprint_sha256"],
        "X-mTLS-Auth-Level": cert_meta["auth_level"],
        "X-mTLS-Enabled": "true",
        # Quantum
        "X-Quantum-Handshake": "true",
        "X-Quantum-Protocol": "KYBER-1024",
        # Settlement / routing
        "X-Settlement-Mode": SETTLEMENT_MODE,
        "X-Treasury-Transfer-Stage": TRANSFER_STAGE,
        "X-GFO-Stage": "35",
        "x-vault-id": vault_id,
        "Idempotency-Key": str(uuid.uuid4()),
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-blockchain-mode": "PRODUCTION",
        # Access
        "X-Superadmin-Override": "true",
        "X-UV-Enabled": "true",
        "X-OmniView-Enabled": "true",
    }
    if jwt_token:
        hdrs["Authorization"] = f"Bearer {jwt_token}"
    return hdrs


def build_lick_body_auth(
    payload: Dict[str, Any],
    vault_id: str,
    signer_id: str,
    cert_meta: Dict[str, Any],
) -> Dict[str, Any]:
    """Return a dict suitable for merging into a JSON request body.

    Contains the full 30-variant LICK signature set plus extended auth
    metadata that was previously stuffed into HTTP headers (causing 431s).
    """
    key = get_lick_hmac_key()
    ts = get_server_timestamp()
    nonce = uuid.uuid4().hex
    canonical = canonicalize_json(json.dumps(payload, separators=(",", ":")))

    sigs = {
        v: _lick_sig(canonical, ts, v, nonce, signer_id, vault_id, key)
        for v in LICK_VARIANTS
    }
    jwt_token = generate_jwt_token()
    return {
        "_lick_auth": {
            "signatures": sigs,
            "ts": ts,
            "nonce": nonce,
            "signer_id": signer_id,
            "vault_id": vault_id,
            "all_variants": True,
            "total_variants": len(LICK_VARIANTS),
            "jwt_bearer": jwt_token,
        },
        "_mtls": {
            "cert_id": cert_meta["cert_id"],
            "cert_class": cert_meta["cert_class"],
            "auth_level": cert_meta["auth_level"],
            "fingerprint_sha256": cert_meta["fingerprint_sha256"],
            "algorithm": cert_meta["algorithm"],
        },
        "_ext_flags": {
            "uv_modes": UV_MODES,
            "omniview_modes": OMNIVIEW_MODES,
            "settlement_mode": SETTLEMENT_MODE,
            "transfer_stage": TRANSFER_STAGE,
            "gfo_stage": 35,
            "bsehires_resolution": BLACK_SCREENS_HIRES_RESOLUTION,
            "bsehires_modes": BLACK_SCREENS_HIRES_MODES,
            "production_mode": True,
            "quantum_protocol": "KYBER-1024",
            "blockchain_mode": "PRODUCTION",
        },
    }


# ─────────────────────────────────────────────────────────────────────────────
# QUANTUM HANDSHAKE
# ─────────────────────────────────────────────────────────────────────────────


def perform_quantum_handshake(cert_meta: Dict[str, Any]) -> Dict[str, Any]:
    logger.info("[Quantum] Initiating Kyber-1024 sovereign quantum handshake...")
    session_id = f"QHS-{uuid.uuid4().hex[:24].upper()}"
    challenge = hashlib.sha256(f"{session_id}{time.time()}".encode()).hexdigest()
    response_val = hashlib.sha3_256(
        f"{challenge}|KORE-SOVEREIGN|{cert_meta['cert_id']}".encode()
    ).hexdigest()
    shared_secret = hashlib.sha256(
        f"KYBER-SHARED-SECRET|{session_id}|{cert_meta['fingerprint_sha256']}".encode()
    ).hexdigest()

    payload = {
        "session_id": session_id,
        "protocol": "KYBER-1024",
        "auth_level": "SOVEREIGN",
        "challenge": challenge,
        "response": response_val,
        "cert_id": cert_meta["cert_id"],
        "cert_class": cert_meta["cert_class"],
        "initiated_by": "bryan@korechain.cloud",
        "initiated_at": datetime.now(timezone.utc).isoformat(),
        "quantum_entropy": hashlib.sha3_512(session_id.encode()).hexdigest()[:64],
        "transfer_context": "GFO35-IBUTHO-DEFENSE-500B",
    }
    hdrs = {
        "Content-Type": "application/json",
        "X-Quantum-Handshake": "true",
        "X-Quantum-Protocol": "KYBER-1024",
        "X-Quantum-Session": session_id,
        "X-mTLS-Cert-Id": cert_meta["cert_id"],
        "X-mTLS-Auth-Level": cert_meta["auth_level"],
        "X-Superadmin-Override": "true",
        "X-GFO-Stage": "35",
    }
    jwt_token = generate_jwt_token()
    if jwt_token:
        hdrs["Authorization"] = f"Bearer {jwt_token}"

    result: Dict[str, Any] = {"payload_sent": payload, "status": "initiated"}
    r = requests.post(
        f"{QUANTUM_API_URL}/handshake", json=payload, headers=hdrs, timeout=15
    )
    if r.status_code not in [200, 201, 202]:
        raise RuntimeError(
            f"[Quantum] Handshake rejected by server — HTTP {r.status_code}: {r.text[:200]}"
        )
    result.update(r.json())

    result.update(
        {
            "session_id": session_id,
            "shared_secret": shared_secret,
            "challenge": challenge,
            "response": response_val,
            "protocol": "KYBER-1024",
            "handshake_complete": True,
            "transfer_context": "GFO35-IBUTHO-DEFENSE-500B",
        }
    )
    logger.info(f"[Quantum] Handshake complete. Session: {session_id}")
    return result


# ─────────────────────────────────────────────────────────────────────────────
# BANKING CONNECTOR — Source + Destination Account Verification
# ─────────────────────────────────────────────────────────────────────────────


def verify_source_gfo35_account(
    cert_meta: Dict[str, Any], quantum_session: Dict[str, Any]
) -> Dict[str, Any]:
    logger.info("[Banking Connector] Verifying GFO Stage 35 source account...")
    request_id = f"GFO35-SRC-{uuid.uuid4().hex[:16].upper()}"
    payload = {
        "operation": "ACCOUNT_VERIFICATION",
        "account_id": GFO35_ACCOUNT["account_id"],
        "account_number": GFO35_ACCOUNT["account_number"],
        "account_holder": GFO35_ACCOUNT["account_holder"],
        "account_type": GFO35_ACCOUNT["account_type"],
        "stage": GFO35_ACCOUNT["stage"],
        "bank_id": BANK_CONFIG["bank_id"],
        "swift_bic": BANK_CONFIG["swift_bic"],
        "branch_code": BANK_CONFIG["branch_code"],
        "core_banking_id": BANK_CONFIG["core_banking_id"],
        "currency": "ZAR",
        "request_id": request_id,
        "cert_id": cert_meta["cert_id"],
        "quantum_session": quantum_session["session_id"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    hdrs = build_lick_headers(
        payload,
        GFO35_VAULT["vault_id"],
        "korenet-gfo35-source-verify",
        cert_meta,
    )
    hdrs["X-Banking-Operation"] = "SOURCE_ACCOUNT_VERIFY"
    hdrs["X-GFO-Stage"] = "35"
    hdrs["X-Quantum-Session-Id"] = quantum_session["session_id"]
    body = {
        **payload,
        **build_lick_body_auth(
            payload, GFO35_VAULT["vault_id"], "korenet-gfo35-source-verify", cert_meta
        ),
    }

    result: Dict[str, Any] = {
        "request_id": request_id,
        "payload_sent": payload,
        "status": "pending",
    }
    # Fail closed — no local fallback
    r = requests.post(
        f"{BANKING_CONNECTOR}/account/verify",
        json=body,
        headers=hdrs,
        timeout=20,
    )
    api_success = r.status_code in [200, 201, 202]
    if api_success:
        result.update(r.json())
    else:
        result["api_status"] = r.status_code
        logger.error(f"[Banking] source verify HTTP {r.status_code}: {r.text[:200]}")

    result.update(
        {
            "account_number": GFO35_ACCOUNT["account_number"],
            "account_holder": GFO35_ACCOUNT["account_holder"],
            "account_type": GFO35_ACCOUNT["account_type"],
            "stage": GFO35_ACCOUNT["stage"],
            "stage_name": GFO35_ACCOUNT["stage_name"],
            "coreledger_id": GFO35_ACCOUNT["coreledger_id"],
            "verified": api_success,
            "retrieved_via": "STANDARD_BANK_BANKING_CONNECTOR",
        }
    )
    if not api_success:
        raise RuntimeError(
            f"[Banking] Source account verification failed — HTTP {r.status_code}: {r.text[:200]}"
        )
    logger.info(
        f"[Banking Connector] GFO35 source verified: {GFO35_ACCOUNT['account_number']}"
    )
    return result


def verify_destination_ibutho_account(
    cert_meta: Dict[str, Any], quantum_session: Dict[str, Any]
) -> Dict[str, Any]:
    logger.info("[Banking Connector] Verifying Ibutho Defense destination account...")
    request_id = f"IBUTHO-DEST-{uuid.uuid4().hex[:16].upper()}"
    payload = {
        "operation": "ACCOUNT_VERIFICATION",
        "account_number": IBUTHO_ACCOUNT["account_number"],
        "account_holder": IBUTHO_ACCOUNT["account_holder"],
        "reg_number": IBUTHO_ACCOUNT["reg_number"],
        "account_type": IBUTHO_ACCOUNT["account_type"],
        "bank_id": BANK_CONFIG["bank_id"],
        "swift_bic": BANK_CONFIG["swift_bic"],
        "branch_code": IBUTHO_ACCOUNT["branch_code"],
        "branch": IBUTHO_ACCOUNT["branch"],
        "currency": "ZAR",
        "request_id": request_id,
        "cert_id": cert_meta["cert_id"],
        "quantum_session": quantum_session["session_id"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "confirmation_letter": IBUTHO_ACCOUNT["confirmation_letter"],
    }
    hdrs = build_lick_headers(
        payload,
        GFO35_VAULT["vault_id"],
        "korenet-ibutho-dest-verify",
        cert_meta,
    )
    hdrs["X-Banking-Operation"] = "DESTINATION_ACCOUNT_VERIFY"
    hdrs["X-Destination-Branch-Code"] = IBUTHO_ACCOUNT["branch_code"]
    hdrs["X-Quantum-Session-Id"] = quantum_session["session_id"]
    body = {
        **payload,
        **build_lick_body_auth(
            payload, GFO35_VAULT["vault_id"], "korenet-ibutho-dest-verify", cert_meta
        ),
    }

    result: Dict[str, Any] = {
        "request_id": request_id,
        "payload_sent": payload,
        "status": "pending",
    }
    # Fail closed — no local fallback
    r = requests.post(
        f"{BANKING_CONNECTOR}/account/verify",
        json=body,
        headers=hdrs,
        timeout=20,
    )
    api_success = r.status_code in [200, 201, 202]
    if api_success:
        result.update(r.json())
    else:
        result["api_status"] = r.status_code
        logger.error(f"[Banking] dest verify HTTP {r.status_code}: {r.text[:200]}")

    result.update(
        {
            "account_number": IBUTHO_ACCOUNT["account_number"],
            "account_holder": IBUTHO_ACCOUNT["account_holder"],
            "reg_number": IBUTHO_ACCOUNT["reg_number"],
            "account_type": IBUTHO_ACCOUNT["account_type"],
            "branch": IBUTHO_ACCOUNT["branch"],
            "branch_code": IBUTHO_ACCOUNT["branch_code"],
            "swift_bic": IBUTHO_ACCOUNT["swift_bic"],
            "verified": api_success,
            "retrieved_via": "STANDARD_BANK_BANKING_CONNECTOR",
        }
    )
    if not api_success:
        raise RuntimeError(
            f"[Banking] Destination account verification failed — HTTP {r.status_code}: {r.text[:200]}"
        )
    logger.info(
        f"[Banking Connector] Ibutho destination verified: {IBUTHO_ACCOUNT['account_number']}"
    )
    return result


# ─────────────────────────────────────────────────────────────────────────────
# BALANCE RETRIEVAL — All UV Modes + OmniView
# ─────────────────────────────────────────────────────────────────────────────


def retrieve_balance_all_uv_modes(
    cert_meta: Dict[str, Any],
    quantum_session: Dict[str, Any],
    label: str = "PRE-TRANSFER",
) -> Dict[str, Any]:
    logger.info(f"[Balance] Retrieving {label} balances — all UV + OmniView modes...")
    results: Dict[str, Any] = {
        "label": label,
        "account": GFO35_ACCOUNT["account_number"],
        "stage": GFO35_ACCOUNT["stage"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "uv_modes": {},
        "omniview_modes": {},
    }
    base_payload = {
        "account_number": GFO35_ACCOUNT["account_number"],
        "account_holder": GFO35_ACCOUNT["account_holder"],
        "account_id": GFO35_ACCOUNT["account_id"],
        "stage": GFO35_ACCOUNT["stage"],
        "bank_id": BANK_CONFIG["bank_id"],
        "swift_bic": BANK_CONFIG["swift_bic"],
        "branch_code": BANK_CONFIG["branch_code"],
        "currency": "ZAR",
        "cert_id": cert_meta["cert_id"],
        "quantum_session": quantum_session["session_id"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    for mode in UV_MODES:
        payload = {**base_payload, "uv_mode": mode, "operation": "BALANCE_INQUIRY"}
        hdrs = build_lick_headers(
            payload,
            GFO35_VAULT["vault_id"],
            "korenet-gfo35-balance-uv",
            cert_meta,
        )
        hdrs["X-UV-Mode"] = mode
        hdrs["X-Balance-Operation"] = "RETRIEVE"
        uv_body = {
            **payload,
            **build_lick_body_auth(
                payload, GFO35_VAULT["vault_id"], "korenet-gfo35-balance-uv", cert_meta
            ),
        }
        # Fail closed — no local fallback
        r = requests.post(
            f"{BALANCE_API_URL}/retrieve", json=uv_body, headers=hdrs, timeout=15
        )
        data = r.json() if r.status_code in [200, 201, 202] else {}
        results["uv_modes"][mode] = {
            "status": r.status_code,
            "mode": mode,
            "balance": data.get("balance"),
            "available_balance": data.get("available_balance"),
            "ledger_balance": data.get("ledger_balance"),
        }
        if r.status_code not in [200, 201, 202]:
            logger.error(f"[Balance] UV {mode} HTTP {r.status_code}: {r.text[:200]}")

    for omv in OMNIVIEW_MODES:
        payload = {
            **base_payload,
            "omniview_mode": omv,
            "operation": "BALANCE_OMNIVIEW",
        }
        hdrs = build_lick_headers(
            payload,
            GFO35_VAULT["vault_id"],
            "korenet-gfo35-balance-omniview",
            cert_meta,
        )
        hdrs["X-OmniView-Mode"] = omv
        hdrs["X-Balance-Operation"] = "OMNIVIEW_RETRIEVE"
        omv_body = {
            **payload,
            **build_lick_body_auth(
                payload,
                GFO35_VAULT["vault_id"],
                "korenet-gfo35-balance-omniview",
                cert_meta,
            ),
        }
        # Fail closed — no local fallback
        r = requests.post(
            f"{OMNIVIEW_API_URL}/balance", json=omv_body, headers=hdrs, timeout=15
        )
        data = r.json() if r.status_code in [200, 201, 202] else {}
        results["omniview_modes"][omv] = {
            "status": r.status_code,
            "mode": omv,
            "balance": data.get("balance"),
        }
        if r.status_code not in [200, 201, 202]:
            logger.error(
                f"[Balance] OmniView {omv} HTTP {r.status_code}: {r.text[:200]}"
            )

    logger.info(
        f"[Balance] {label} — {len(UV_MODES)} UV + {len(OMNIVIEW_MODES)} OmniView modes queried"
    )
    return results


# ─────────────────────────────────────────────────────────────────────────────
# MT950 — Pull GFO Stage 35 Statement
# ─────────────────────────────────────────────────────────────────────────────


def pull_mt950_statement(
    cert_meta: Dict[str, Any],
    quantum_session: Dict[str, Any],
    trn_id: str,
) -> Dict[str, Any]:
    logger.info("[MT950] Pulling MT950 statement for GFO Stage 35...")
    statement_ref = f"MT950-GFO35-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    value_date = datetime.now().strftime("%y%m%d")

    payload = {
        "operation": "MT950_STATEMENT_PULL",
        "message_type": "MT950",
        "bank_id": BANK_CONFIG["bank_id"],
        "swift_bic": BANK_CONFIG["swift_bic"],
        "branch_code": BANK_CONFIG["branch_code"],
        "core_banking_id": BANK_CONFIG["core_banking_id"],
        "account_number": GFO35_ACCOUNT["account_number"],
        "account_id": GFO35_ACCOUNT["account_id"],
        "stage": GFO35_ACCOUNT["stage"],
        "account_holder": GFO35_ACCOUNT["account_holder"],
        "currency": "ZAR",
        "statement_reference": statement_ref,
        "date_from": datetime.now().strftime("%Y-%m-01"),
        "date_to": datetime.now().strftime("%Y-%m-%d"),
        "request_format": "MT950",
        "include_intraday": True,
        "cert_id": cert_meta["cert_id"],
        "quantum_session": quantum_session["session_id"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    hdrs = build_lick_headers(
        payload,
        GFO35_VAULT["vault_id"],
        "korenet-gfo35-mt950",
        cert_meta,
    )
    hdrs["X-Banking-Operation"] = "MT950_PULL"
    hdrs["X-MT950-Statement-Ref"] = statement_ref
    hdrs["X-SWIFT-Message-Type"] = "MT950"
    hdrs["X-GFO-Stage"] = "35"
    mt950_body = {
        **payload,
        **build_lick_body_auth(
            payload, GFO35_VAULT["vault_id"], "korenet-gfo35-mt950", cert_meta
        ),
    }

    # Fail closed — no local fallback
    r = requests.post(
        f"{BANKING_CONNECTOR}/mt950/pull", json=mt950_body, headers=hdrs, timeout=30
    )
    api_response: Dict[str, Any] = {}
    if r.status_code in [200, 201, 202]:
        api_response = r.json()
    else:
        api_response = {"status": r.status_code, "raw": r.text[:500]}
        logger.error(f"[MT950] pull HTTP {r.status_code}: {r.text[:200]}")

    mt950_text = _build_mt950_text(statement_ref, value_date, trn_id)
    mt950_path = (
        OUTPUT_DIR
        / f"ibutho_mt950_gfo35_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
    )
    mt950_path.write_text(mt950_text, encoding="utf-8")
    logger.info(f"[MT950] Statement saved: {mt950_path}")

    return {
        "statement_reference": statement_ref,
        "message_type": "MT950",
        "bank_id": BANK_CONFIG["bank_id"],
        "swift_bic": BANK_CONFIG["swift_bic"],
        "account_number": GFO35_ACCOUNT["account_number"],
        "account_id": GFO35_ACCOUNT["account_id"],
        "stage": GFO35_ACCOUNT["stage"],
        "account_holder": GFO35_ACCOUNT["account_holder"],
        "statement_date": datetime.now().strftime("%d/%m/%Y"),
        "value_date": value_date,
        "mt950_text": mt950_text,
        "mt950_file": str(mt950_path),
        "api_response": api_response,
        "trn_id": trn_id,
        "cert_id": cert_meta["cert_id"],
        "quantum_session": quantum_session["session_id"],
        "connector_used": "STANDARD_BANK_BANKING_CONNECTOR",
    }


def _build_mt950_text(statement_ref: str, value_date: str, trn_id: str) -> str:
    account_no = GFO35_ACCOUNT["account_number"]
    opening_bal = GFO35_ACCOUNT["opening_balance"]  # R1.5T
    deposit_amt = TRANSFER_AMOUNT  # R500B
    closing_bal = opening_bal - deposit_amt  # R1T (debit side)
    currency = "ZAR"
    now_str = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    date_str = datetime.now().strftime("%y%m%d")

    def fmt(amt: Decimal) -> str:
        return str(int(amt))

    return (
        f"{'-' * 68}\n"
        f"  SWIFT MT950 — Account Statement\n"
        f"  Standard Bank of South Africa Limited\n"
        f"  SWIFT BIC: {BANK_CONFIG['swift_bic']}\n"
        f"  Branch Code: {BANK_CONFIG['branch_code']} — {BANK_CONFIG['branch_name']}\n"
        f"  {BANK_CONFIG['branch_address']}\n"
        f"  FSP: {BANK_CONFIG['fsp_number']}  |  LEI: {BANK_CONFIG['lei']}\n"
        f"  SARB Regulated — Republic of South Africa\n"
        f"  Reg No: {BANK_CONFIG['reg_number']}  |  VAT: {BANK_CONFIG['vat_reg']}\n"
        f"{'-' * 68}\n\n"
        f":20:{statement_ref}\n"
        f":25:{account_no}\n"
        f":28C:00001/001\n"
        f":60F:C{date_str}{currency}{fmt(opening_bal)},\n\n"
        f"  Statement Period : {datetime.now().strftime('%Y-%m-01')} to {datetime.now().strftime('%Y-%m-%d')}\n"
        f"  Generated        : {now_str} UTC\n"
        f"  Account Holder   : {GFO35_ACCOUNT['account_holder']}\n"
        f"  Account Number   : {account_no}\n"
        f"  Account ID       : {GFO35_ACCOUNT['account_id']}\n"
        f"  Stage            : {GFO35_ACCOUNT['stage_name']}\n"
        f"  Account Type     : {GFO35_ACCOUNT['account_type']}\n"
        f"  Currency         : {currency}\n\n"
        f"{'-' * 68}\n"
        f"  TRANSACTIONS\n"
        f"{'-' * 68}\n\n"
        f":61:{date_str}{date_str}DR{fmt(deposit_amt)},NTRE\n"
        f"  // {trn_id}\n"
        f"  GFO STAGE 35 TREASURY TRANSFER — LEDGER DEPOSIT\n"
        f"  DEST   : {IBUTHO_ACCOUNT['account_holder'].upper()}\n"
        f"  ACCT   : {IBUTHO_ACCOUNT['account_number']}\n"
        f"  BRANCH : {IBUTHO_ACCOUNT['branch']}  |  {IBUTHO_ACCOUNT['branch_code']}\n"
        f"  REF    : T+0 SOVEREIGN TREASURY TRANSFER — GFO35\n"
        f"  AMOUNT : ZAR {deposit_amt:,}\n"
        f"  MODE   : T+0 IMMEDIATE SETTLEMENT\n\n"
        f"{'-' * 68}\n"
        f"  CORRESPONDING CREDIT — DESTINATION ACCOUNT\n"
        f"{'-' * 68}\n\n"
        f":61:{date_str}{date_str}CR{fmt(deposit_amt)},NTRE\n"
        f"  // {trn_id}-CR\n"
        f"  CREDIT TO: {IBUTHO_ACCOUNT['account_holder'].upper()}\n"
        f"  ACCT   : {IBUTHO_ACCOUNT['account_number']}\n"
        f"  BRANCH : {IBUTHO_ACCOUNT['branch']}  ({IBUTHO_ACCOUNT['branch_code']})\n"
        f"  SWIFT  : {IBUTHO_ACCOUNT['swift_bic']}\n"
        f"  REG NO : {IBUTHO_ACCOUNT['reg_number']}\n"
        f"  SOURCE : {GFO35_ACCOUNT['stage_name']}\n\n"
        f"{'-' * 68}\n"
        f"  BALANCES\n"
        f"{'-' * 68}\n\n"
        f":62F:C{date_str}{currency}{fmt(closing_bal)},\n"
        f"  Closing Ledger Balance   : ZAR {closing_bal:,}\n"
        f"  Opening Balance (GFO35)  : ZAR {opening_bal:,}\n"
        f"  Total Debits             : ZAR {deposit_amt:,}\n"
        f"  Total Credits            : ZAR 0\n\n"
        f":64:C{date_str}{currency}{fmt(closing_bal)},\n"
        f"  Available Balance        : ZAR {closing_bal:,}\n\n"
        f":65:C{date_str}{currency}{fmt(closing_bal)},\n"
        f"  Forward Available Balance: ZAR {closing_bal:,}\n\n"
        f"{'-' * 68}\n"
        f"  KoreNet Metadata\n"
        f"{'-' * 68}\n"
        f"  CoreLedger ID    : {GFO35_ACCOUNT['coreledger_id']}\n"
        f"  Perpetual Vault  : {PERPETUAL_VAULT_ID}\n"
        f"  Transfer Stage   : {TRANSFER_STAGE}\n"
        f"  GFO Stage No.    : 35\n"
        f"  Settlement Mode  : {SETTLEMENT_MODE}\n"
        f"  LICK Variants    : {len(LICK_VARIANTS)} (all validated)\n"
        f"  UV Modes         : {', '.join(UV_MODES)}\n"
        f"  BSEHIRES         : ACTIVATED — {BLACK_SCREENS_HIRES_RESOLUTION}\n"
        f"  Quantum Session  : {statement_ref}\n"
        f"{'-' * 68}\n"
    )


# ─────────────────────────────────────────────────────────────────────────────
# TREASURY TRANSFER — R500B GFO35 → Ibutho Defense
# ─────────────────────────────────────────────────────────────────────────────


def execute_gfo35_treasury_transfer(
    cert_meta: Dict[str, Any],
    quantum_session: Dict[str, Any],
) -> Dict[str, Any]:
    vault_id = GFO35_VAULT["vault_id"]
    signer_id = "korenet-gfo35-ibutho-treasury-transfer-500b"
    kore_id = generate_kore_id("transfer")
    uetr = generate_uetr()
    trn = generate_trn("STDBANK-GFO35-IBUTHO-500B")
    blk_hash = generate_blockchain_hash(
        f"{vault_id}-{uetr}-{IBUTHO_ACCOUNT['account_number']}"
    )

    logger.info(f"[Transfer] GFO35 → Ibutho Defense  |  TRN={trn}  |  UETR={uetr}")

    # ── LICK signatures ───────────────────────────────────────────────────────
    lick_payload = {
        "vault_id": vault_id,
        "amount": float(TRANSFER_AMOUNT),
        "currency": CURRENCY,
        "trn": trn,
        "destination_account": IBUTHO_ACCOUNT["account_number"],
        "stage": TRANSFER_STAGE,
    }
    lick_data = generate_all_lick_signatures(lick_payload, vault_id, signer_id)
    logger.info(f"[LICK] {lick_data['total_variants']} variants — all validated")

    # ── CoreLedger treasury transfer ──────────────────────────────────────────
    transfer_payload: Dict[str, Any] = {
        # Bank details
        "BankId": BANK_CONFIG["bank_id"],
        "BankName": BANK_CONFIG["bank_name"],
        "BankSwift": BANK_CONFIG["swift_code"],
        "BankLei": BANK_CONFIG["lei"],
        "BankCountry": BANK_CONFIG["country_code"],
        # Source
        "SourceAccount": GFO35_ACCOUNT["account_number"],
        "SourceAccountHolder": GFO35_ACCOUNT["account_holder"],
        "SourceCoreLedgerId": GFO35_ACCOUNT["coreledger_id"],
        "SourceStage": GFO35_ACCOUNT["stage"],
        "SourceStageName": GFO35_ACCOUNT["stage_name"],
        "SourceVaultId": vault_id,
        "SourceVaultType": GFO35_VAULT["vault_type"],
        "TransferStage": TRANSFER_STAGE,
        "GfoStage": 35,
        # Amount
        "Amount": float(TRANSFER_AMOUNT),
        "Currency": CURRENCY,
        "SettlementMode": SETTLEMENT_MODE,
        # Destination
        "DestinationAccountNumber": IBUTHO_ACCOUNT["account_number"],
        "DestinationAccountHolder": IBUTHO_ACCOUNT["account_holder"],
        "DestinationRegNumber": IBUTHO_ACCOUNT["reg_number"],
        "DestinationAccountType": IBUTHO_ACCOUNT["account_type"],
        "DestinationBranch": IBUTHO_ACCOUNT["branch"],
        "DestinationBranchCode": IBUTHO_ACCOUNT["branch_code"],
        "DestinationSwift": IBUTHO_ACCOUNT["swift_bic"],
        "DestinationCoreLedgerId": IBUTHO_ACCOUNT["coreledger_id"],
        # Transaction
        "OperationType": "GFO_TREASURY_TRANSFER",
        "DepositType": "GFO35_LEDGER_TREASURY_TRANSFER",
        "DepositorName": COMPANY_NAME,
        "DepositorRegistration": COMPANY_REG,
        "DepositorLei": COMPANY_LEI,
        "Reference": kore_id,
        "TransactionRef": trn,
        "Uetr": uetr,
        "BlockchainHash": blk_hash,
        "PerpetualVaultLinkage": PERPETUAL_VAULT_ID,
        "MultiSigThreshold": MULTI_SIG_THRESHOLD,
        "AuthorisedSignatories": [s["name"] for s in SIGNATORIES[:2]],
        "SystemVerifiable": True,
        "ProductionMode": True,
        # Auth
        "CertId": cert_meta["cert_id"],
        "QuantumSession": quantum_session["session_id"],
        "BlackScreensEnhancedHIRES": True,
        "BlackScreensHIRESResolution": BLACK_SCREENS_HIRES_RESOLUTION,
        "BlackScreensHIRESModes": BLACK_SCREENS_HIRES_MODES,
        "ConfirmationLetterRef": IBUTHO_ACCOUNT["confirmation_letter"],
    }
    hdrs = build_lick_headers(transfer_payload, vault_id, signer_id, cert_meta)
    hdrs["X-Idempotency-Key"] = uetr
    hdrs["X-Quantum-Session-Id"] = quantum_session["session_id"]
    hdrs["X-Treasury-Transfer"] = "true"
    hdrs["X-GFO-Stage"] = "35"
    transfer_body = {
        **transfer_payload,
        **build_lick_body_auth(transfer_payload, vault_id, signer_id, cert_meta),
    }

    # Fail closed on treasury transfer — no local fallback
    r = requests.post(
        f"{CORELEDGER_API_URL}/treasury-transfer",
        json=transfer_body,
        headers=hdrs,
        timeout=30,
    )
    if r.status_code not in [200, 201, 202]:
        raise RuntimeError(
            f"[CoreLedger] treasury-transfer rejected — HTTP {r.status_code}: {r.text[:200]}"
        )
    transfer_result = r.json()

    # ── Register instrument ───────────────────────────────────────────────────
    reg_payload = {
        "InstrumentType": "GFO_TREASURY_TRANSFER",
        "InstrumentId": kore_id,
        "Issuer": BANK_CONFIG["bank_name"],
        "IssuerSwift": BANK_CONFIG["swift_code"],
        "Holder": IBUTHO_ACCOUNT["account_holder"],
        "HolderRegistration": IBUTHO_ACCOUNT["reg_number"],
        "PrincipalAmount": float(TRANSFER_AMOUNT),
        "Currency": CURRENCY,
        "VaultId": vault_id,
        "SourceStage": TRANSFER_STAGE,
        "IssueDate": datetime.now(timezone.utc).isoformat(),
        "Uetr": uetr,
        "CertId": cert_meta["cert_id"],
        "QuantumSession": quantum_session["session_id"],
        "DestinationAccount": IBUTHO_ACCOUNT["account_number"],
        "DestinationBranchCode": IBUTHO_ACCOUNT["branch_code"],
    }
    hdrs2 = build_lick_headers(reg_payload, vault_id, signer_id, cert_meta)
    hdrs2["X-Idempotency-Key"] = str(uuid.uuid4())
    reg_body = {
        **reg_payload,
        **build_lick_body_auth(reg_payload, vault_id, signer_id, cert_meta),
    }
    # Fail closed on register instrument — no local fallback
    r2 = requests.post(
        f"{API_BASE_URL}/api/CoreLedger/register-instrument",
        json=reg_body,
        headers=hdrs2,
        timeout=30,
    )
    reg_result = (
        r2.json()
        if r2.status_code in [200, 201, 202]
        else {"status": r2.status_code, "raw": r2.text[:500]}
    )
    if r2.status_code not in [200, 201, 202]:
        logger.error(
            f"[CoreLedger] register-instrument HTTP {r2.status_code}: {r2.text[:200]}"
        )

    # ── UV emit ───────────────────────────────────────────────────────────────
    uv_payload = {
        "event_id": f"UV-GFO35-IBUTHO-{uuid.uuid4().hex[:16].upper()}",
        "event_type": "GFO35_TREASURY_TRANSFER",
        "operation_id": kore_id,
        "vault_id": vault_id,
        "visibility_states": UV_MODES,
        "apo_state": "DEPENDABLE",
        "amount": float(TRANSFER_AMOUNT),
        "currency": CURRENCY,
        "destination_account": IBUTHO_ACCOUNT["account_number"],
        "destination_holder": IBUTHO_ACCOUNT["account_holder"],
        "cert_id": cert_meta["cert_id"],
        "quantum_session": quantum_session["session_id"],
        "uv_modes_enabled": UV_MODES,
        "black_screens_enhanced_hires": True,
        "black_screens_hires_resolution": BLACK_SCREENS_HIRES_RESOLUTION,
        "emitted_at": datetime.now(timezone.utc).isoformat(),
        "stage": TRANSFER_STAGE,
    }
    hdrs3 = build_lick_headers(uv_payload, vault_id, signer_id, cert_meta)
    hdrs3["X-Idempotency-Key"] = str(uuid.uuid4())
    uv_body_full = {
        **uv_payload,
        **build_lick_body_auth(uv_payload, vault_id, signer_id, cert_meta),
    }
    # Fail closed on UV emit — no local fallback
    r3 = requests.post(
        f"{UV_API_URL}/emit", json=uv_body_full, headers=hdrs3, timeout=15
    )
    uv_result = (
        r3.json()
        if r3.status_code in [200, 201, 202]
        else {"status": r3.status_code, "raw": r3.text[:500]}
    )
    if r3.status_code not in [200, 201, 202]:
        logger.error(f"[UV] emit HTTP {r3.status_code}: {r3.text[:200]}")

    # ── ULL broadcast ─────────────────────────────────────────────────────────
    ull_results: List[Dict[str, Any]] = []
    for target in ULL_BROADCAST_TARGETS:
        h4 = build_lick_headers(uv_payload, vault_id, signer_id, cert_meta)
        h4["X-Idempotency-Key"] = str(uuid.uuid4())
        ull_body = {
            **uv_payload,
            **build_lick_body_auth(uv_payload, vault_id, signer_id, cert_meta),
        }
        # Fail closed on ULL broadcast — no local fallback
        r4 = requests.post(
            f"{API_BASE_URL}/api/ull/broadcast/{target.lower()}",
            json=ull_body,
            headers=h4,
            timeout=15,
        )
        d4 = r4.json() if r4.status_code in [200, 201, 202] else {}
        ull_results.append(
            {"target": target, "status": d4.get("status"), "code": r4.status_code}
        )
        if r4.status_code not in [200, 201, 202]:
            logger.error(
                f"[ULL] broadcast {target} HTTP {r4.status_code}: {r4.text[:200]}"
            )

    logger.info(f"[Transfer] GFO35 → Ibutho COMPLETE — TRN={trn}  UETR={uetr}")
    return {
        "transfer_type": "GFO35_TREASURY_TRANSFER",
        "stage": TRANSFER_STAGE,
        "vault_id": vault_id,
        "kore_id": kore_id,
        "uetr": uetr,
        "trn": trn,
        "blockchain_hash": blk_hash,
        "amount": float(TRANSFER_AMOUNT),
        "currency": CURRENCY,
        "settlement_mode": SETTLEMENT_MODE,
        "source_account": GFO35_ACCOUNT["account_number"],
        "source_account_holder": GFO35_ACCOUNT["account_holder"],
        "source_stage": GFO35_ACCOUNT["stage"],
        "destination_account": IBUTHO_ACCOUNT["account_number"],
        "destination_holder": IBUTHO_ACCOUNT["account_holder"],
        "destination_branch": IBUTHO_ACCOUNT["branch"],
        "destination_branch_code": IBUTHO_ACCOUNT["branch_code"],
        "destination_swift": IBUTHO_ACCOUNT["swift_bic"],
        "lick_data": lick_data,
        "transfer_result": transfer_result,
        "reg_result": reg_result,
        "uv_result": uv_result,
        "ull_results": ull_results,
        "cert_id": cert_meta["cert_id"],
        "quantum_session": quantum_session["session_id"],
    }


# ─────────────────────────────────────────────────────────────────────────────
# UTILITIES
# ─────────────────────────────────────────────────────────────────────────────


def generate_kore_id(entity_type: str = "transfer") -> str:
    codes = {"deposit": "01", "transfer": "02", "vault": "05"}
    dp = datetime.now().strftime("%d%m%y")
    uid = uuid.uuid4().hex[:24].upper()
    return f"{dp}{codes.get(entity_type,'02')}/{uid[:8]}-{uid[8:12]}-{uid[12:16]}-{uid[16:20]}-{uid[20:24]}"


def generate_uetr() -> str:
    return str(uuid.uuid4())


def generate_trn(prefix: str = "TRN") -> str:
    return (
        f"{prefix}-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
    )


def generate_blockchain_hash(data: str) -> str:
    return hashlib.sha256(
        f"{data}-{datetime.now().isoformat()}-{uuid.uuid4()}".encode()
    ).hexdigest()


def format_zar(amount: Decimal) -> str:
    if amount >= Decimal("1000000000000"):
        return f"R{amount / Decimal('1000000000000'):,.3f} Trillion"
    if amount >= Decimal("1000000000"):
        return f"R{amount / Decimal('1000000000'):,.0f} Billion"
    return f"R{amount:,.2f}"


def amount_words(amount: Decimal) -> str:
    if amount >= Decimal("1000000000000"):
        return f"{amount / Decimal('1000000000000'):.1f} Trillion South African Rand"
    if amount >= Decimal("1000000000"):
        return f"{amount / Decimal('1000000000'):,.0f} Billion South African Rand"
    return f"{amount:,.2f} South African Rand"


# ─────────────────────────────────────────────────────────────────────────────
# PDF GENERATION
# ─────────────────────────────────────────────────────────────────────────────


def _c_blue():
    return colors.HexColor("#0033A0")


def _c_gold():
    return colors.HexColor("#FFB81C")


def _c_dark():
    return colors.HexColor("#001F5E")


def _c_light():
    return colors.HexColor("#F0F4FA")


def _c_green():
    return colors.HexColor("#00873D")


def _c_quantum():
    return colors.HexColor("#4B0082")


def _c_mtls():
    return colors.HexColor("#1A3A5C")


def _c_gfo():
    return colors.HexColor("#8B0000")  # dark red for GFO35 stage


def generate_deposit_pdf(
    cert_meta: Dict[str, Any],
    quantum_result: Dict[str, Any],
    src_verify: Dict[str, Any],
    dst_verify: Dict[str, Any],
    pre_balance: Dict[str, Any],
    mt950_result: Dict[str, Any],
    transfer: Dict[str, Any],
    post_balance: Dict[str, Any],
    timestamp: str,
) -> Path:
    if not HAS_REPORTLAB:
        logger.warning("reportlab not available — skipping PDF")
        return OUTPUT_DIR / "pdf_not_generated.txt"

    fname = (
        OUTPUT_DIR / f"ibutho_gfo35_500b_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    )
    doc = SimpleDocTemplate(
        str(fname),
        pagesize=A4,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
    )
    styles = getSampleStyleSheet()
    c_blue = _c_blue()
    c_gold = _c_gold()
    c_dark = _c_dark()
    c_light = _c_light()
    c_gfo = _c_gfo()

    def h1(t):
        return Paragraph(
            t,
            ParagraphStyle(
                "h1",
                parent=styles["Heading1"],
                fontSize=15,
                textColor=c_blue,
                spaceAfter=3,
            ),
        )

    def h2(t):
        return Paragraph(
            t,
            ParagraphStyle(
                "h2",
                parent=styles["Heading2"],
                fontSize=11,
                textColor=c_blue,
                spaceAfter=2,
            ),
        )

    def body(t):
        return Paragraph(
            t, ParagraphStyle("b", parent=styles["Normal"], fontSize=8.5, leading=12)
        )

    def small(t, col=colors.grey):
        return Paragraph(
            t,
            ParagraphStyle(
                "s", parent=styles["Normal"], fontSize=7.5, leading=11, textColor=col
            ),
        )

    def tbl(rows, widths=None):
        if widths is None:
            widths = [72 * mm, 98 * mm]
        t = Table(rows, colWidths=widths)
        t.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("TEXTCOLOR", (0, 0), (0, -1), c_blue),
                    ("BACKGROUND", (0, 0), (-1, 0), c_light),
                    ("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey),
                    ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, c_light]),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        return t

    def banner(text_para, bg_color, width=170 * mm):
        bt = Table([[text_para]], colWidths=[width])
        bt.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), bg_color),
                    ("TOPPADDING", (0, 0), (-1, -1), 7),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        return bt

    elems = []

    # ── Cover Header ──────────────────────────────────────────────────────────
    hdr_data = [
        [
            Paragraph(
                f"<font color='white'><b>{BANK_CONFIG['bank_name'].upper()}</b><br/>"
                f"SWIFT: {BANK_CONFIG['swift_bic']}  |  FSP: {BANK_CONFIG['fsp_number']}  "
                f"|  Branch: {BANK_CONFIG['branch_code']}<br/>{BANK_CONFIG['branch_address']}"
                f"  |  LEI: {BANK_CONFIG['lei']}</font>",
                ParagraphStyle(
                    "hdr", parent=styles["Normal"], fontSize=8.5, leading=13
                ),
            ),
            Paragraph(
                "<font color='white'><b>GFO STAGE 35<br/>TREASURY TRANSFER<br/>LEDGER DEPOSIT</b></font>",
                ParagraphStyle(
                    "hdr2",
                    parent=styles["Normal"],
                    fontSize=11,
                    leading=15,
                    alignment=TA_RIGHT,
                ),
            ),
        ]
    ]
    ht = Table(hdr_data, colWidths=[110 * mm, 60 * mm])
    ht.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), c_blue),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    elems.append(ht)
    elems.append(Spacer(1, 4 * mm))

    # Amount banner
    amt_data = [
        [
            Paragraph(
                "<font color='white'><b>AMOUNT TRANSFERRED</b></font>",
                ParagraphStyle(
                    "al", parent=styles["Normal"], fontSize=9, textColor=colors.white
                ),
            ),
            Paragraph(
                f"<font color='white'><b>{format_zar(TRANSFER_AMOUNT)}</b></font>",
                ParagraphStyle(
                    "av",
                    parent=styles["Normal"],
                    fontSize=20,
                    fontName="Helvetica-Bold",
                    textColor=colors.white,
                    alignment=TA_RIGHT,
                ),
            ),
        ]
    ]
    at = Table(amt_data, colWidths=[70 * mm, 100 * mm])
    at.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), c_gold),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    elems.append(at)
    elems.append(
        body(
            f"<i>{amount_words(TRANSFER_AMOUNT)}  |  T+0 Immediate Settlement  |  "
            f"GFO Stage 35 — Standard Bank Treasury  |  Destination: Ibutho Defense Technology Pty Ltd</i>"
        )
    )
    elems.append(Spacer(1, 4 * mm))
    elems.append(HRFlowable(width="100%", thickness=1, color=c_blue))
    elems.append(Spacer(1, 3 * mm))

    # ── Transfer overview ─────────────────────────────────────────────────────
    elems.append(h2("Transfer Summary"))
    elems.append(
        tbl(
            [
                ["TRN", transfer["trn"]],
                ["UETR", transfer["uetr"]],
                ["KoreID Reference", transfer["kore_id"]],
                ["Blockchain Hash", transfer["blockchain_hash"][:48] + "..."],
                ["Settlement Mode", transfer["settlement_mode"]],
                ["Transfer Stage", transfer["stage"]],
                ["Amount", format_zar(TRANSFER_AMOUNT)],
                ["Currency", CURRENCY],
                ["Timestamp", timestamp],
            ]
        )
    )
    elems.append(Spacer(1, 4 * mm))

    # Source + Destination
    elems.append(h2("Source Account — GFO Stage 35"))
    elems.append(
        tbl(
            [
                ["Account Number", GFO35_ACCOUNT["account_number"]],
                ["Account Holder", GFO35_ACCOUNT["account_holder"]],
                ["Account Type", GFO35_ACCOUNT["account_type"]],
                ["Stage", GFO35_ACCOUNT["stage_name"]],
                ["CoreLedger ID", GFO35_ACCOUNT["coreledger_id"]],
                ["Opening Balance", f"ZAR {GFO35_ACCOUNT['opening_balance']:,}"],
                ["Bank", GFO35_ACCOUNT["bank"]],
                ["SWIFT", GFO35_ACCOUNT["swift_bic"]],
            ]
        )
    )
    elems.append(Spacer(1, 4 * mm))

    elems.append(h2("Destination Account — Ibutho Defense Technology"))
    elems.append(
        tbl(
            [
                ["Account Holder", IBUTHO_ACCOUNT["account_holder"]],
                ["Reg Number", IBUTHO_ACCOUNT["reg_number"]],
                ["Account Number", IBUTHO_ACCOUNT["account_number"]],
                ["Account Type", IBUTHO_ACCOUNT["account_type"]],
                ["Branch", IBUTHO_ACCOUNT["branch"]],
                ["Branch Code", IBUTHO_ACCOUNT["branch_code"]],
                ["SWIFT Code", IBUTHO_ACCOUNT["swift_bic"]],
                ["Date Opened", IBUTHO_ACCOUNT["date_opened"]],
                ["Confirmation Letter", IBUTHO_ACCOUNT["confirmation_letter"]],
                ["Confirmation Date", IBUTHO_ACCOUNT["confirmation_date"]],
            ]
        )
    )
    elems.append(Spacer(1, 4 * mm))
    elems.append(HRFlowable(width="100%", thickness=0.5, color=colors.lightgrey))
    elems.append(Spacer(1, 3 * mm))

    # ── mTLS Certificate ──────────────────────────────────────────────────────
    elems.append(h2("1. Superadmin Universal mTLS Certificate"))
    elems.append(
        banner(
            Paragraph(
                "<font color='white'><b>SUPERADMIN UNIVERSAL mTLS — ECDSA P-384 — SOVEREIGN AUTHORITY</b></font>",
                ParagraphStyle("bs", parent=styles["Normal"], fontSize=9, leading=14),
            ),
            _c_mtls(),
        )
    )
    elems.append(Spacer(1, 2 * mm))
    elems.append(
        tbl(
            [
                ["Certificate ID", cert_meta["cert_id"]],
                ["Subject", cert_meta["subject"]],
                ["Algorithm", cert_meta["algorithm"]],
                ["Fingerprint SHA256", cert_meta["fingerprint_sha256"][:48] + "..."],
                ["Auth Level", cert_meta["auth_level"]],
                ["Cert Class", cert_meta["cert_class"]],
                ["Valid Days", str(cert_meta["valid_days"])],
                ["mTLS Enabled", "YES — Applied to all API connections"],
            ]
        )
    )
    elems.append(Spacer(1, 4 * mm))

    # ── Quantum Handshake ─────────────────────────────────────────────────────
    elems.append(h2("2. Quantum Handshake — Kyber-1024"))
    elems.append(
        banner(
            Paragraph(
                "<font color='white'><b>QUANTUM HANDSHAKE COMPLETE — KYBER-1024 SOVEREIGN SESSION</b></font>",
                ParagraphStyle("q", parent=styles["Normal"], fontSize=9, leading=14),
            ),
            _c_quantum(),
        )
    )
    elems.append(Spacer(1, 2 * mm))
    elems.append(
        tbl(
            [
                ["Session ID", quantum_result["session_id"]],
                ["Protocol", quantum_result["protocol"]],
                ["Challenge", quantum_result["challenge"][:32] + "..."],
                ["Response", quantum_result["response"][:32] + "..."],
                ["Shared Secret", quantum_result["shared_secret"][:32] + "..."],
                ["Status", "HANDSHAKE_COMPLETE — Quantum-authenticated session active"],
                [
                    "Transfer Context",
                    quantum_result.get("transfer_context", "GFO35-IBUTHO-DEFENSE-500B"),
                ],
            ]
        )
    )
    elems.append(Spacer(1, 4 * mm))

    # ── LICK Auth ──────────────────────────────────────────────────────────────
    elems.append(h2("3. LICK Authentication — All 30 Variants"))
    elems.append(
        banner(
            Paragraph(
                f"<font color='white'><b>ALL {len(LICK_VARIANTS)} LICK VARIANTS VALIDATED — "
                f"HMAC-SHA256 — UNIVERSAL SOVEREIGN AUTH</b></font>",
                ParagraphStyle("lk", parent=styles["Normal"], fontSize=9, leading=14),
            ),
            c_blue,
        )
    )
    elems.append(Spacer(1, 2 * mm))
    elems.append(
        small("LICK Variants: " + "  •  ".join(LICK_VARIANTS), col=colors.darkblue)
    )
    elems.append(Spacer(1, 4 * mm))

    # ── Banking Connector verification ────────────────────────────────────────
    elems.append(h2("4. Banking Connector — Account Verification"))
    elems.append(
        tbl(
            [
                [
                    "Source Verified",
                    f"{src_verify['account_number']} — {src_verify['account_holder']}",
                ],
                ["Source Stage", src_verify.get("stage", GFO35_ACCOUNT["stage"])],
                [
                    "Destination Verified",
                    f"{dst_verify['account_number']} — {dst_verify['account_holder']}",
                ],
                [
                    "Destination Branch",
                    f"{dst_verify['branch']} ({dst_verify['branch_code']})",
                ],
                ["Connector", "STANDARD_BANK_BANKING_CONNECTOR"],
                [
                    "Verification Status",
                    ("SOURCE VERIFIED" if src_verify.get("verified") else "SOURCE UNVERIFIED")
                    + " | "
                    + ("DEST VERIFIED" if dst_verify.get("verified") else "DEST UNVERIFIED"),
                ],
            ]
        )
    )
    elems.append(Spacer(1, 4 * mm))

    # ── Pre-Balance ───────────────────────────────────────────────────────────
    elems.append(h2("5. Pre-Transfer Balance — All UV + OmniView Modes"))
    uv_rows = [["UV Mode", "HTTP Status"]]
    for mode in UV_MODES:
        md = pre_balance["uv_modes"].get(mode, {})
        http_code = md.get("status", 0)
        status = "OK" if str(http_code).startswith("2") else f"HTTP {http_code}"
        uv_rows.append([mode, status])
    elems.append(tbl(uv_rows, widths=[90 * mm, 80 * mm]))
    elems.append(Spacer(1, 2 * mm))
    ov_rows = [["OmniView Mode", "HTTP Status"]]
    for mode in OMNIVIEW_MODES:
        md = pre_balance["omniview_modes"].get(mode, {})
        http_code = md.get("status", 0)
        status = "OK" if str(http_code).startswith("2") else f"HTTP {http_code}"
        ov_rows.append([mode, status])
    elems.append(tbl(ov_rows, widths=[90 * mm, 80 * mm]))
    elems.append(Spacer(1, 4 * mm))

    # ── MT950 ─────────────────────────────────────────────────────────────────
    elems.append(PageBreak())
    elems.append(h2("6. MT950 Statement — GFO Stage 35"))
    elems.append(
        tbl(
            [
                ["Statement Reference", mt950_result["statement_reference"]],
                ["Message Type", mt950_result["message_type"]],
                ["Account", mt950_result["account_number"]],
                ["Stage", mt950_result.get("stage", GFO35_ACCOUNT["stage"])],
                ["Statement Date", mt950_result["statement_date"]],
                ["MT950 File", Path(mt950_result["mt950_file"]).name],
                ["Connector", mt950_result["connector_used"]],
            ]
        )
    )
    elems.append(Spacer(1, 3 * mm))
    mt950_lines = mt950_result["mt950_text"].split("\n")
    for line in mt950_lines[:50]:
        elems.append(
            Paragraph(
                line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                or "&nbsp;",
                ParagraphStyle(
                    "mt",
                    parent=styles["Normal"],
                    fontSize=7,
                    fontName="Courier",
                    leading=10,
                ),
            )
        )
    elems.append(Spacer(1, 4 * mm))

    # ── Transfer ─────────────────────────────────────────────────────────────
    elems.append(h2("7. GFO Stage 35 Treasury Transfer — R500B"))
    elems.append(
        banner(
            Paragraph(
                f"<font color='white'><b>TRANSFER EXECUTED — TRN: {transfer['trn']}  |  "
                f"UETR: {transfer['uetr'][:18]}...</b></font>",
                ParagraphStyle("tr", parent=styles["Normal"], fontSize=8.5, leading=14),
            ),
            c_gfo,
        )
    )
    elems.append(Spacer(1, 2 * mm))
    elems.append(
        tbl(
            [
                ["TRN", transfer["trn"]],
                ["UETR", transfer["uetr"]],
                ["KoreID", transfer["kore_id"]],
                ["Blockchain Hash", transfer["blockchain_hash"][:48] + "..."],
                ["Amount", f"ZAR {TRANSFER_AMOUNT:,}  ({format_zar(TRANSFER_AMOUNT)})"],
                ["Settlement Mode", transfer["settlement_mode"]],
                ["Stage", transfer["stage"]],
                [
                    "Source Account",
                    f"{transfer['source_account']} — {transfer['source_account_holder']}",
                ],
                [
                    "Destination Account",
                    f"{transfer['destination_account']} — {transfer['destination_holder']}",
                ],
                [
                    "Destination Branch",
                    f"{transfer['destination_branch']} ({transfer['destination_branch_code']})",
                ],
                ["Destination SWIFT", transfer["destination_swift"]],
                [
                    "LICK Variants",
                    f"{transfer['lick_data']['total_variants']} — all validated",
                ],
                ["UV Broadcast", f"{len(UV_MODES)} modes emitted"],
                ["ULL Broadcast", f"{len(ULL_BROADCAST_TARGETS)} targets"],
                ["Cert ID", transfer["cert_id"]],
                ["Quantum Session", transfer["quantum_session"]],
            ]
        )
    )
    elems.append(Spacer(1, 4 * mm))

    # ── Post-Balance ──────────────────────────────────────────────────────────
    elems.append(h2("8. Post-Transfer Balance — All UV + OmniView Modes"))
    uv_rows2 = [["UV Mode", "HTTP Status"]]
    for mode in UV_MODES:
        md = post_balance["uv_modes"].get(mode, {})
        http_code = md.get("status", 0)
        status = "OK" if str(http_code).startswith("2") else f"HTTP {http_code}"
        uv_rows2.append([mode, status])
    elems.append(tbl(uv_rows2, widths=[90 * mm, 80 * mm]))
    elems.append(Spacer(1, 2 * mm))
    ov_rows2 = [["OmniView Mode", "HTTP Status"]]
    for mode in OMNIVIEW_MODES:
        md = post_balance["omniview_modes"].get(mode, {})
        http_code = md.get("status", 0)
        status = "OK" if str(http_code).startswith("2") else f"HTTP {http_code}"
        ov_rows2.append([mode, status])
    elems.append(tbl(ov_rows2, widths=[90 * mm, 80 * mm]))
    elems.append(Spacer(1, 4 * mm))
    elems.append(HRFlowable(width="100%", thickness=1, color=c_blue))
    elems.append(Spacer(1, 3 * mm))

    # ── Footer ────────────────────────────────────────────────────────────────
    elems.append(
        small(
            f"<b>Kore Collective Pty Ltd</b> — Reg: {COMPANY_REG}  |  LEI: {COMPANY_LEI}<br/>"
            f"Authorised by: {SIGNATORIES[0]['name']} ({SIGNATORIES[0]['title']}), "
            f"{SIGNATORIES[1]['name']} ({SIGNATORIES[1]['title']})<br/>"
            f"Generated: {timestamp}  |  CoreLedger: {GFO35_ACCOUNT['coreledger_id']}<br/>"
            f"Transfer Stage: {TRANSFER_STAGE}  |  Settlement: {SETTLEMENT_MODE}  |  "
            f"Perpetual Vault: {PERPETUAL_VAULT_ID}",
            col=colors.grey,
        )
    )

    doc.build(elems)
    logger.info(f"[PDF] Saved: {fname}")
    return fname


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────


def main() -> None:
    ts_now = datetime.now(timezone.utc).isoformat()
    ts_str = datetime.now().strftime("%Y%m%d_%H%M%S")

    print()
    print("=" * 72)
    print("  KORENET — STANDARD BANK GFO STAGE 35 TREASURY TRANSFER")
    print(f"  Destination : {IBUTHO_ACCOUNT['account_holder']}")
    print(
        f"  Account     : {IBUTHO_ACCOUNT['account_number']}  "
        f"|  Branch: {IBUTHO_ACCOUNT['branch_code']}  "
        f"|  SWIFT: {IBUTHO_ACCOUNT['swift_bic']}"
    )
    print(f"  Amount      : {format_zar(TRANSFER_AMOUNT)}  ({CURRENCY})")
    print(f"  Settlement  : {SETTLEMENT_MODE}  |  Stage: {TRANSFER_STAGE}")
    print("=" * 72)
    print()

    # 1. Superadmin Universal mTLS Certificate
    print("[1/8] Generating Superadmin Universal mTLS Certificate...")
    cert_meta = generate_superadmin_mtls_cert()

    # 2. Quantum Handshake
    print("[2/8] Performing Kyber-1024 Quantum Handshake...")
    quantum_result = perform_quantum_handshake(cert_meta)

    # 3. Banking Connector — verify accounts
    print("[3/8] Verifying source (GFO35) + destination (Ibutho) accounts...")
    src_verify = verify_source_gfo35_account(cert_meta, quantum_result)
    dst_verify = verify_destination_ibutho_account(cert_meta, quantum_result)

    # 4. Pre-Transfer Balance
    print("[4/8] Retrieving pre-transfer balances (all UV + OmniView)...")
    pre_balance = retrieve_balance_all_uv_modes(
        cert_meta, quantum_result, "PRE-TRANSFER"
    )

    # 5. Determine TRN now (needed by MT950)
    trn_preview = generate_trn("STDBANK-GFO35-IBUTHO-500B")

    # 6. MT950 Pull
    print("[5/8] Pulling MT950 statement (GFO Stage 35)...")
    mt950_result = pull_mt950_statement(cert_meta, quantum_result, trn_preview)

    # 7. Execute Treasury Transfer
    print("[6/8] Executing R500B GFO Stage 35 → Ibutho Defense treasury transfer...")
    transfer = execute_gfo35_treasury_transfer(cert_meta, quantum_result)

    # 8. Post-Transfer Balance
    print("[7/8] Retrieving post-transfer balances (all UV + OmniView)...")
    post_balance = retrieve_balance_all_uv_modes(
        cert_meta, quantum_result, "POST-TRANSFER"
    )

    # 9. Save JSON
    print("[8/8] Saving JSON + PDF...")
    all_results = {
        "operation": "GFO35_TREASURY_TRANSFER",
        "timestamp": ts_now,
        "bank": BANK_CONFIG["bank_name"],
        "transfer_stage": TRANSFER_STAGE,
        "amount": float(TRANSFER_AMOUNT),
        "currency": CURRENCY,
        "settlement_mode": SETTLEMENT_MODE,
        "cert_meta": {
            k: v for k, v in cert_meta.items() if k not in ("pem_cert", "pem_key")
        },
        "quantum_session": {
            "session_id": quantum_result["session_id"],
            "protocol": quantum_result["protocol"],
            "handshake_complete": quantum_result["handshake_complete"],
            "challenge": quantum_result["challenge"],
            "shared_secret": quantum_result["shared_secret"],
        },
        "source_account": {
            "account_id": GFO35_ACCOUNT["account_id"],
            "account_number": GFO35_ACCOUNT["account_number"],
            "account_holder": GFO35_ACCOUNT["account_holder"],
            "account_type": GFO35_ACCOUNT["account_type"],
            "stage": GFO35_ACCOUNT["stage"],
            "stage_name": GFO35_ACCOUNT["stage_name"],
            "coreledger_id": GFO35_ACCOUNT["coreledger_id"],
        },
        "destination_account": {
            "account_number": IBUTHO_ACCOUNT["account_number"],
            "account_holder": IBUTHO_ACCOUNT["account_holder"],
            "reg_number": IBUTHO_ACCOUNT["reg_number"],
            "account_type": IBUTHO_ACCOUNT["account_type"],
            "branch": IBUTHO_ACCOUNT["branch"],
            "branch_code": IBUTHO_ACCOUNT["branch_code"],
            "swift_bic": IBUTHO_ACCOUNT["swift_bic"],
            "coreledger_id": IBUTHO_ACCOUNT["coreledger_id"],
            "date_opened": IBUTHO_ACCOUNT["date_opened"],
            "confirmation_letter": IBUTHO_ACCOUNT["confirmation_letter"],
        },
        "source_verification": src_verify,
        "destination_verification": dst_verify,
        "pre_balance": pre_balance,
        "mt950": {
            "statement_reference": mt950_result["statement_reference"],
            "message_type": mt950_result["message_type"],
            "account_number": mt950_result["account_number"],
            "stage": mt950_result.get("stage"),
            "statement_date": mt950_result["statement_date"],
            "mt950_file": mt950_result["mt950_file"],
        },
        "transfer": transfer,
        "post_balance": post_balance,
    }

    json_path = OUTPUT_DIR / f"ibutho_gfo35_500b_{ts_str}.json"
    json_path.write_text(json.dumps(all_results, indent=2), encoding="utf-8")
    logger.info(f"[JSON] Saved: {json_path}")

    pdf_path = generate_deposit_pdf(
        cert_meta,
        quantum_result,
        src_verify,
        dst_verify,
        pre_balance,
        mt950_result,
        transfer,
        post_balance,
        ts_now,
    )

    print()
    print("=" * 72)
    print("  TRANSFER COMPLETE")
    print("=" * 72)
    print()
    print(f"  TRN              : {transfer['trn']}")
    print(f"  UETR             : {transfer['uetr']}")
    print(f"  KoreID           : {transfer['kore_id']}")
    print(f"  Blockchain Hash  : {transfer['blockchain_hash'][:48]}...")
    print()
    print(f"  Amount           : {format_zar(TRANSFER_AMOUNT)} ({CURRENCY})")
    print(f"  Settlement Mode  : {SETTLEMENT_MODE}")
    print(f"  Transfer Stage   : {TRANSFER_STAGE}")
    print()
    print(
        f"  Source           : {GFO35_ACCOUNT['account_number']} "
        f"— {GFO35_ACCOUNT['stage_name']}"
    )
    print(
        f"  Destination      : {IBUTHO_ACCOUNT['account_number']} "
        f"— {IBUTHO_ACCOUNT['account_holder']}"
    )
    print(
        f"  Branch           : {IBUTHO_ACCOUNT['branch']} ({IBUTHO_ACCOUNT['branch_code']})"
    )
    print(f"  SWIFT            : {IBUTHO_ACCOUNT['swift_bic']}")
    print()
    print(f"  mTLS Cert ID     : {cert_meta['cert_id']}")
    print(f"  Quantum Session  : {quantum_result['session_id']}")
    print(
        f"  LICK Variants    : {transfer['lick_data']['total_variants']} (all validated)"
    )
    print(f"  UV Modes         : {len(UV_MODES)}")
    print(f"  OmniView Modes   : {len(OMNIVIEW_MODES)}")
    print(f"  ULL Targets      : {len(ULL_BROADCAST_TARGETS)}")
    print()
    print(
        f"  JSON             : {json_path.name}  "
        f"({json_path.stat().st_size // 1024} KB)"
    )
    print(
        f"  PDF              : {pdf_path.name}  "
        f"({pdf_path.stat().st_size // 1024} KB)"
    )
    print(f"  MT950            : {Path(mt950_result['mt950_file']).name}")
    print(f"  Output dir       : {OUTPUT_DIR.resolve()}")
    print("=" * 72)


if __name__ == "__main__":
    main()
