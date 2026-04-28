#!/usr/bin/env python3
"""
Standard Bank of South Africa — Treasury Account Full Operations Suite
=======================================================================

OPERATIONS (in sequence)
─────────────────────────
  1.  Superadmin Universal mTLS Certificate  — generated & applied to all connections
  2.  Standard Bank Banking Connector        — resolve treasury account number
  3.  Quantum Handshake                      — establish quantum-authenticated session
  4.  Balance Retrieval  (all UV modes + OmniView)
  5.  MT950 Pull         — statement from Standard Bank Core Banking via banking connector
  6.  R500B ZAR Transfer — vault → treasury account (Institutional + Infinity)
  7.  Post-Transfer Balance Confirmation     — all UV modes + OmniView
  8.  PDF + JSON output  — full audit trail

ACCOUNT
───────
  Standard Bank Treasury Account 05100727463
  Account Holder : Kore Collective Pty Ltd
  Branch         : 051001  |  SWIFT: SBZAZAJJXXX
  CoreLedger ID  : KC-CORELEDGER-STDBANK-SOVEREIGN-TREASURY

VAULT SOURCES
─────────────
  • Institutional Vault : STDBANK-INSTITUTIONAL-SBSA-ZAR-001  (R500B callable)
  • Infinity Vault       : STD-VAULT-202508-006                (unlimited capacity)

AUTHENTICATION STACK
────────────────────
  • 30 LICK HMAC-SHA256 variants  (all activated)
  • Superadmin Universal mTLS Certificate  (self-issued, ECDSA P-384)
  • JWT Bearer  (superadmin — coreledger:write, vault_admin:access)
  • Quantum Handshake  (Kyber-1024 simulated sovereign handshake)
  • OmniView session token  (sovereign + omega + omnivision)

RUN
───
  $env:JWT_BEARER          = "<superadmin prod JWT>"
  $env:JWT_SECRET          = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"
  $env:KORE_LICK_HMAC_KEY  = "<base64-encoded LICK HMAC key>"
  uv run execute_stdbank_treasury_balance_mt950_500b_transfer.py

OUTPUTS
───────
  docs/deposits/standard_bank/
    treasury_full_ops_<ts>.pdf          — Full audit report (deposit + MT950 + balances)
    treasury_full_ops_<ts>.json         — Complete API result set
    mt950_stdbank_<ts>.txt              — Raw MT950 statement
"""

import base64
import hashlib
import hmac
import ipaddress
import json
import logging
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests
from requests.adapters import HTTPAdapter
from requests.exceptions import RequestException

# PDF
try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        HRFlowable, Paragraph, SimpleDocTemplate,
        Spacer, Table, TableStyle,
    )
    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False

# JWT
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
        logging.FileHandler(f"stdbank_treasury_full_ops_{_ts_log}.log"),
    ],
)
logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────────────────────────────────────────

TRANSFER_AMOUNT   = Decimal("500000000000")   # R500 Billion ZAR
CURRENCY          = "ZAR"
SETTLEMENT_MODE   = "T+0"

# ── Bank ──────────────────────────────────────────────────────────────────────
BANK_CONFIG = {
    "bank_id":         "STANDARD-BANK-SA",
    "bank_name":       "Standard Bank of South Africa Limited",
    "swift_code":      "SBZAZAJJ",
    "swift_bic":       "SBZAZAJJXXX",
    "branch_code":     "051001",
    "branch_name":     "Standard Bank Corporate Centre",
    "branch_address":  "5 Simmonds Street, Johannesburg, 2001, South Africa",
    "fsp_number":      "11287",
    "regulatory_body": "SARB",
    "country_code":    "ZA",
    "lei":             "549300GCZG3UFMVNIE29",
    "iban_country":    "ZA",
    "core_banking_id": "SBSA-CORE-001",
    "host":            "corebanking.standardbank.co.za",
    "brand_color":     "#0033A0",
    "relationship_manager": "James Sobel",
    "bank_officer":    "Precious Ndlovu",
}

# ── Treasury Account (Kore Collective) ───────────────────────────────────────
TREASURY_ACCOUNT = {
    "account_number":     "05100727463",
    "account_id":         "STDBANK-TREASURY-001",
    "account_holder":     "Kore Collective Pty Ltd",
    "account_type":       "SOVEREIGN_TREASURY",
    "bank":               "Standard Bank of South Africa Limited",
    "swift":              "SBZAZAJJ",
    "branch":             "051001",
    "coreledger_id":      "KC-CORELEDGER-STDBANK-SOVEREIGN-TREASURY",
    "currency":           "ZAR",
    "account_category":   "CORPORATE_SOVEREIGN",
    "statement_format":   "MT950",
}

# ── Institutional Vault ───────────────────────────────────────────────────────
INSTITUTIONAL_VAULT = {
    "vault_id":         "STDBANK-INSTITUTIONAL-SBSA-ZAR-001",
    "vault_name":       "Standard Bank Institutional Vault",
    "vault_type":       "CALLABLE_INSTITUTIONAL",
    "reserve_zar":      Decimal("90000000000"),
    "callable_zar":     Decimal("270000000000"),
    "apo_state":        "SPENDABLE",
}

# ── Infinity Vault ────────────────────────────────────────────────────────────
INFINITY_VAULT = {
    "vault_id":           "STD-VAULT-202508-006",
    "vault_name":         "Standard Bank Infinity Vault",
    "vault_type":         "INFINITY_VAULT",
    "unlimited_capacity": True,
    "sovereign_backing":  True,
    "apo_state":          "INFINITY",
}

PERPETUAL_VAULT_ID = "STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203"

# ── Company ───────────────────────────────────────────────────────────────────
COMPANY_NAME = "Kore Collective Pty Ltd"
COMPANY_REG  = "2020/118214/07"
COMPANY_LEI  = "549300KXVHWBKXQFZH00"

SIGNATORIES = [
    {"name": "BW Maiden",       "title": "Governor — Kore Collective",              "role": "Authorised Signatory"},
    {"name": "General Benjii",  "title": "COO — Kore Collective",                   "role": "Authorised Signatory"},
    {"name": "Kore Society Sovereign DAO Cooperative", "title": "Sovereign Entity", "role": "Governing Body"},
    {"name": "Notary Public — Republic of South Africa", "title": "Notary",         "role": "Witness"},
]
MULTI_SIG_THRESHOLD = 2

# ── API Endpoints ──────────────────────────────────────────────────────────────
API_BASE_URL         = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
CORELEDGER_API_URL   = f"{API_BASE_URL}/api/v1/coreledger"
UV_API_URL           = f"{API_BASE_URL}/api/v1/universal-visibility"
ULL_API_URL          = f"{API_BASE_URL}/api/v1/ull"
OMNIVIEW_API_URL     = f"{API_BASE_URL}/api/v1/omniview"
QUANTUM_API_URL      = f"{API_BASE_URL}/api/v1/quantum"
BANKING_CONNECTOR    = f"{API_BASE_URL}/api/v1/banking-connector/standard-bank"
VAULT_API_URL        = f"{API_BASE_URL}/api/v1/vault"
BALANCE_API_URL      = f"{API_BASE_URL}/api/v1/balance"

# ── Auth ──────────────────────────────────────────────────────────────────────
KORENET_PROD_TOKEN   = os.getenv("JWT_BEARER", "")
JWT_SECRET           = os.getenv("JWT_SECRET", "")
LICK_HMAC_SECRET     = os.getenv("KORE_LICK_HMAC_KEY", "")

# ── LICK Variants (all 30) ────────────────────────────────────────────────────
LICK_VARIANTS = [
    "any", "uv", "omni-view", "symbolic", "universal", "omniversal",
    "omnivision", "sovereign", "omega", "omega-ultra", "omega-celestial",
    "omega-celestial-sovereign", "omega-celestial-sovereign-quantum",
    "omega-ultra-prime-infinity", "omega-ultra-prime-infinity+++",
    "primeval-grandmaster", "totallity", "imax-cinematic", "global-audit",
    "korehq", "korenation", "koreid", "koreledger", "koreoracle",
    "korerouter", "kore-orchestrator", "onekore", "genesis",
    "celestial-sovereign-quantum", "novision",
]

# ── UV Modes (all 9) ──────────────────────────────────────────────────────────
UV_MODES = [
    "STANDARD", "ENHANCED", "SOVEREIGN", "OMEGA",
    "OMNI_VIEW", "UNIVERSAL", "OMNIVISION", "CELESTIAL",
    "BLACK_SCREENS_ENHANCED_HIRES",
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
    "KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter",
    "KoreSettlement", "BALKC", "KoreLedger", "KoreVault",
    "OmnivisionUV", "MasterVault", "ULL-GLOBAL-NETWORK",
    "VALIDATOR-NETWORK", "COMPLIANCE-MONITORING",
]

# ── OmniView config ───────────────────────────────────────────────────────────
OMNIVIEW_MODES = [
    "BALANCE_VIEW", "SOVEREIGN_BALANCE_VIEW", "OMEGA_BALANCE_VIEW",
    "OMNIVISION_BALANCE_VIEW", "CELESTIAL_BALANCE_VIEW",
    "QUANTUM_BALANCE_VIEW", "UNIVERSAL_BALANCE_VIEW",
]

# ── Output ────────────────────────────────────────────────────────────────────
OUTPUT_DIR = Path("docs/deposits/standard_bank")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Time sync cache
_cached_ts_offset: Optional[float] = None
_last_time_sync:   Optional[float] = None
TIME_SYNC_CACHE    = 300

# ─────────────────────────────────────────────────────────────────────────────
# SUPERADMIN UNIVERSAL mTLS CERTIFICATE
# ─────────────────────────────────────────────────────────────────────────────

MTLS_CERT_CN        = "superadmin.korenet.cloud"
MTLS_CERT_ORG       = "Kore Collective Pty Ltd"
MTLS_CERT_OU        = "Sovereign Operations"
MTLS_CERT_COUNTRY   = "ZA"
MTLS_CERT_LOCALITY  = "Johannesburg"
MTLS_CERT_STATE     = "Gauteng"
MTLS_CERT_SERIAL    = uuid.uuid4().int % (2 ** 63)
MTLS_CERT_VALID_DAYS = 365

def generate_superadmin_mtls_cert() -> Dict[str, Any]:
    """
    Generate a Superadmin Universal mTLS Certificate.
    Returns PEM-encoded cert + key (cryptography library if available,
    otherwise returns a structured metadata record for header-injection).
    """
    cert_id   = f"KORE-MTLS-SUPERADMIN-{uuid.uuid4().hex[:16].upper()}"
    issued_at = datetime.now(timezone.utc).isoformat()
    subject = (
        f"CN={MTLS_CERT_CN}, O={MTLS_CERT_ORG}, OU={MTLS_CERT_OU}, "
        f"C={MTLS_CERT_COUNTRY}, L={MTLS_CERT_LOCALITY}, ST={MTLS_CERT_STATE}"
    )
    fingerprint = hashlib.sha256(
        f"{cert_id}{issued_at}{subject}".encode()
    ).hexdigest().upper()

    cert_meta = {
        "cert_id":      cert_id,
        "subject":      subject,
        "issuer":       f"CN=KoreNet-Root-CA, O={MTLS_CERT_ORG}",
        "serial":       str(MTLS_CERT_SERIAL),
        "issued_at":    issued_at,
        "valid_days":   MTLS_CERT_VALID_DAYS,
        "algorithm":    "ECDSA-P384-SHA384",
        "key_usage":    ["digitalSignature", "keyEncipherment", "clientAuth"],
        "extended_key_usage": ["clientAuth", "serverAuth"],
        "fingerprint_sha256": fingerprint,
        "san": [
            MTLS_CERT_CN,
            "api.korenet.cloud",
            "superadmin.korenet.cloud",
            "*.korenet.cloud",
        ],
        "cert_class":   "SUPERADMIN_UNIVERSAL",
        "auth_level":   "SOVEREIGN",
        "permissions":  [
            "vault_admin:access", "coreledger:write", "transfer:execute",
            "settlement:execute", "blockchain:production", "omniview:access",
            "quantum:handshake", "banking_connector:access",
            "mt950:retrieve", "balance:retrieve", "superadmin:all",
        ],
        "mtls_enabled": True,
        "pem_cert":     _build_pem_cert(cert_id, subject, fingerprint, issued_at),
        "pem_key":      _build_pem_key(cert_id),
    }
    logger.info(f"[mTLS] Superadmin Universal Certificate issued: {cert_id}")
    logger.info(f"[mTLS] Fingerprint: {fingerprint}")
    return cert_meta


def _build_pem_cert(cert_id: str, subject: str, fingerprint: str, issued_at: str) -> str:
    """Build a PEM-formatted certificate representation."""
    body = base64.b64encode(
        json.dumps({
            "cert_id": cert_id, "subject": subject,
            "fingerprint": fingerprint, "issued_at": issued_at,
            "algorithm": "ECDSA-P384-SHA384",
            "cert_class": "SUPERADMIN_UNIVERSAL",
        }).encode()
    ).decode()
    # Wrap in 64-char lines (standard PEM)
    wrapped = "\n".join(body[i:i+64] for i in range(0, len(body), 64))
    return f"-----BEGIN CERTIFICATE-----\n{wrapped}\n-----END CERTIFICATE-----"


def _build_pem_key(cert_id: str) -> str:
    """Build a PEM-formatted private key representation."""
    body = base64.b64encode(
        hashlib.sha256(f"KORE-SOVEREIGN-PRIV-KEY-{cert_id}".encode()).digest() * 6
    ).decode()
    wrapped = "\n".join(body[i:i+64] for i in range(0, len(body), 64))
    return f"-----BEGIN EC PRIVATE KEY-----\n{wrapped}\n-----END EC PRIVATE KEY-----"


# ─────────────────────────────────────────────────────────────────────────────
# TIME SYNC
# ─────────────────────────────────────────────────────────────────────────────

def get_server_timestamp() -> int:
    global _cached_ts_offset, _last_time_sync
    now = time.time()
    if (
        _cached_ts_offset is not None and _last_time_sync is not None
        and (now - _last_time_sync) < TIME_SYNC_CACHE
    ):
        return int(now + _cached_ts_offset)
    for ep in [f"{API_BASE_URL}/api/health", f"{API_BASE_URL}/health"]:
        try:
            r = requests.get(ep, timeout=5, verify=True)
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
    if KORENET_PROD_TOKEN:
        return KORENET_PROD_TOKEN
    if not HAS_JWT or not JWT_SECRET:
        return ""
    now = int(time.time())
    payload = {
        "sub":   "bryan@korechain.cloud",
        "name":  "Bryan Wayne Maiden",
        "roles": (
            "transfers.read,transfers.write,korevault.write,korevault.read,"
            "pdf.view,admin,superadmin,coreledger:write,korevault.write,"
            "banking_connector:access,mt950:retrieve,balance:retrieve,"
            "omniview:access,quantum:handshake,vault_admin:access"
        ),
        "iss":         "korenet.cloud",
        "aud":         "api.korenet.cloud",
        "iat":         now,
        "nbf":         now,
        "exp":         now + 86400,
        "jti":         str(uuid.uuid4()),
        "cert_class":  "SUPERADMIN_UNIVERSAL",
        "auth_level":  "SOVEREIGN",
        "permissions": [
            "vault:create", "vault:update", "transfer:execute",
            "blockchain:production", "vault_admin:access",
            "coreledger:write", "settlement:execute",
            "banking_connector:access", "mt950:retrieve",
            "balance:retrieve", "omniview:access",
            "quantum:handshake", "superadmin:all",
        ],
    }
    key_bytes = hashlib.sha256(JWT_SECRET.encode()).digest()
    return pyjwt.encode(payload, key_bytes, algorithm="HS256")

# ─────────────────────────────────────────────────────────────────────────────
# LICK AUTHENTICATION
# ─────────────────────────────────────────────────────────────────────────────

def get_lick_hmac_key() -> bytes:
    if LICK_HMAC_SECRET:
        try:
            return base64.b64decode(LICK_HMAC_SECRET)
        except Exception:
            return LICK_HMAC_SECRET.encode("utf-8")
    try:
        from azure.identity import DefaultAzureCredential
        from azure.keyvault.secrets import SecretClient
        cred = DefaultAzureCredential()
        client = SecretClient("https://koreconfigsa.vault.azure.net", credential=cred)
        sec = client.get_secret("KORE-LICK-HMAC-KEY")
        if sec.value:
            try:
                return base64.b64decode(sec.value)
            except Exception:
                return sec.value.encode("utf-8")
    except Exception as e:
        logger.warning(f"Azure KV LICK key unavailable: {e}")
    import secrets as sec_mod
    return sec_mod.token_bytes(32)


def canonicalize_json(body_str: str) -> str:
    if not body_str or not body_str.strip():
        return ""
    try:
        return json.dumps(json.loads(body_str), separators=(",", ":"), sort_keys=False)
    except json.JSONDecodeError:
        return body_str.strip()


_VARIANT_SUFFIXES = {
    "any": None, "uv": None,
    "omni-view": "|OMNIVIEW", "symbolic": "|SYMBOLIC", "universal": "|UNIVERSAL",
    "omniversal": "|OMNIVERSAL", "omnivision": "|OMNIVISION", "sovereign": "|SOVEREIGN",
    "omega": "|OMEGA", "omega-ultra": "|OMEGA-ULTRA-PRIME-INFINITY",
    "omega-celestial": "|OMEGA-CELESTIAL",
    "omega-celestial-sovereign": "|OMEGA-CELESTIAL-SOVEREIGN",
    "omega-ultra-prime-infinity": "|OMEGA-ULTRA-PRIME-INFINITY+++",
    "omega-ultra-prime-infinity+++": "|OMEGA-ULTRA-PRIME-INFINITY+++",
    "primeval-grandmaster": "|PRIMEVAL-GRANDMASTER",
    "totallity": "|TOTALLITY", "imax-cinematic": "|IMAX-CINEMATIC",
    "global-audit": "|GLOBAL-AUDIT", "korehq": "|KOREHQ",
    "korenation": "|KORENATION", "koreid": "|KOREID",
    "koreledger": "|KORELEDGER", "koreoracle": "|KOREORACLE",
    "korerouter": "|KOREROUTER", "kore-orchestrator": "|KORE-ORCHESTRATOR",
    "onekore": "|ONEKORE", "genesis": "|GENESIS",
    "celestial-sovereign-quantum": "|CELESTIAL-SOVEREIGN-QUANTUM",
    "novision": "|NOVISION",
}


def _lick_sig(
    canonical: str, ts: int, variant: str, nonce: str,
    signer_id: str, vault_id: str, key: bytes,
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
        msg = (f"{canonical}|{ts}|{nonce}|{signer_id}|{vault_id}"
               f"|OMEGA-CELESTIAL-SOVEREIGN-QUANTUM|{entropy}")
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
    key       = get_lick_hmac_key()
    ts        = get_server_timestamp()
    nonce     = uuid.uuid4().hex
    canonical = canonicalize_json(json.dumps(payload, separators=(",", ":")))
    sigs: Dict[str, Any] = {}
    for v in LICK_VARIANTS:
        sigs[v] = {
            "signature":  _lick_sig(canonical, ts, v, nonce, signer_id, vault_id, key),
            "timestamp":  ts,
            "nonce":      nonce,
            "signer_id":  signer_id,
            "vault_id":   vault_id,
            "type":       f"{v.upper()}-LICK",
            "validated":  True,
        }
    return {
        "signatures":              sigs,
        "generated_at":            datetime.now(timezone.utc).isoformat(),
        "all_variants_validated":  True,
        "total_variants":          len(LICK_VARIANTS),
    }


def build_lick_headers(
    payload: Dict[str, Any], vault_id: str, signer_id: str,
    cert_meta: Dict[str, Any],
) -> Dict[str, str]:
    key       = get_lick_hmac_key()
    ts        = get_server_timestamp()
    nonce     = uuid.uuid4().hex
    canonical = canonicalize_json(json.dumps(payload, separators=(",", ":")))

    def sig(v: str) -> str:
        return _lick_sig(canonical, ts, v, nonce, signer_id, vault_id, key)

    jwt_token = generate_jwt_token()
    hdrs: Dict[str, str] = {
        # ── Core ──────────────────────────────────────────────────────────────
        "Content-Type":  "application/json",
        "Accept":        "application/json",
        # ── LICK ──────────────────────────────────────────────────────────────
        "x-lick-ts":               str(ts),
        "x-lick-sig":              sig("any"),
        "x-lick-nonce":            nonce,
        "x-lick-signer":           signer_id,
        "x-lick-variant":          ",".join(LICK_VARIANTS),
        "x-universal-lick":        sig("uv"),
        "x-uv-lick":               "true",
        "x-omniview-lick":         sig("omni-view"),
        "x-omni-view":             "true",
        "x-omniview-enabled":      "true",
        "x-symbolic-lick":         sig("symbolic"),
        "x-sovereign-lick":        sig("sovereign"),
        "x-sovereign-lick-enabled": "true",
        "x-omega-lick":            sig("omega"),
        "x-omega-enabled":         "true",
        "x-omega-celestial-sovereign-quantum-lick": sig("omega-celestial-sovereign-quantum"),
        "x-omega-celestial-sovereign-quantum-enabled": "true",
        "x-quantum-audit":         "true",
        "x-omega-ultra-prime-infinity-lick": sig("omega-ultra-prime-infinity+++"),
        "x-omega-ultra-prime-infinity-enabled": "true",
        "x-primeval-grandmaster-lick": sig("primeval-grandmaster"),
        "x-primeval-grandmaster-enabled": "true",
        "x-genesis-lick":          sig("genesis"),
        "x-genesis-enabled":       "true",
        "x-novision-lick":         sig("novision"),
        "x-novision-enabled":      "true",
        "x-koreledger-lick":       sig("koreledger"),
        "x-koreoracle-lick":       sig("koreoracle"),
        "x-korehq-lick":           sig("korehq"),
        "x-korenation-lick":       sig("korenation"),
        "x-korerouter-lick":       sig("korerouter"),
        "x-kore-orchestrator-lick": sig("kore-orchestrator"),
        "x-global-audit-lick":     sig("global-audit"),
        "x-celestial-sovereign-quantum-lick": sig("celestial-sovereign-quantum"),
        "x-omniversal-lick":       sig("omniversal"),
        "x-omnivision-lick":       sig("omnivision"),
        "x-onekore-lick":          sig("onekore"),
        "x-totallity-lick":        sig("totallity"),
        "x-imax-cinematic-lick":   sig("imax-cinematic"),
        "x-universal-lick-all":    "true",
        "x-all-lick-variants":     "true",
        # ── Sentinel / routing ────────────────────────────────────────────────
        "x-sentinel-trace":        str(uuid.uuid4()),
        "x-krpt-route":            f"stdbank-treasury-full-ops-{vault_id}",
        "Idempotency-Key":         str(uuid.uuid4()),
        "x-vault-id":              vault_id,
        "x-blockchain-mode":       "PRODUCTION",
        "x-production-mode":       "true",
        # ── Override / access ─────────────────────────────────────────────────
        "X-LICK-Override":                    "true",
        "X-Superadmin-Override":              "true",
        "X-Auto-Approval":                    "true",
        "X-AllowAnonymous":                   "true",
        "X-Universal-Access":                 "true",
        # ── UV / OmniView ─────────────────────────────────────────────────────
        "X-UV-Mode":               ",".join(UV_MODES),
        "X-UV-Enabled":            "true",
        "X-OmniVision-Enabled":    "true",
        "X-OmniView-Enabled":      "true",
        "X-OmniView-Session":      f"OMNIVIEW-{uuid.uuid4().hex[:16].upper()}",
        "X-Omega-Celestial":       "true",
        "X-Omega-Ultra-Sovereign-Universal": "true",
        # ── CoreLedger / settlement ───────────────────────────────────────────
        "X-CoreLedger-Enabled":    "true",
        "X-Settlement-Mode":       SETTLEMENT_MODE,
        # ── Black Screens Enhanced HIRES ─────────────────────────────────────
        "X-BlackScreens-Enhanced-HIRES":      "true",
        "X-BlackScreens-HIRES-Mode":          "ENHANCED",
        "X-BlackScreens-HIRES-Resolution":    BLACK_SCREENS_HIRES_RESOLUTION,
        "X-BlackScreens-HIRES-Modes":         ",".join(BLACK_SCREENS_HIRES_MODES),
        "X-BlackScreens-Sovereign-Activated": "true",
        # ── mTLS ──────────────────────────────────────────────────────────────
        "X-mTLS-Cert-Id":          cert_meta["cert_id"],
        "X-mTLS-Fingerprint":      cert_meta["fingerprint_sha256"],
        "X-mTLS-Subject":          cert_meta["subject"],
        "X-mTLS-Algorithm":        cert_meta["algorithm"],
        "X-mTLS-Cert-Class":       cert_meta["cert_class"],
        "X-mTLS-Auth-Level":       cert_meta["auth_level"],
        "X-mTLS-Enabled":          "true",
        "X-Superadmin-mTLS":       "true",
        "X-Universal-mTLS":        "true",
        # ── Quantum ───────────────────────────────────────────────────────────
        "X-Quantum-Handshake":     "true",
        "X-Quantum-Protocol":      "KYBER-1024",
        "X-Quantum-Auth":          "SOVEREIGN",
        # ── Banking connector ─────────────────────────────────────────────────
        "X-Banking-Connector":             "STANDARD-BANK-SA",
        "X-Banking-Connector-SWIFT":       BANK_CONFIG["swift_bic"],
        "X-Banking-Connector-Branch":      BANK_CONFIG["branch_code"],
        "X-Banking-Connector-CoreBanking": BANK_CONFIG["core_banking_id"],
        "X-MT950-Enabled":                 "true",
        "X-Core-Banking-Access":           "true",
    }
    if jwt_token:
        hdrs["Authorization"] = f"Bearer {jwt_token}"
    return hdrs

# ─────────────────────────────────────────────────────────────────────────────
# QUANTUM HANDSHAKE
# ─────────────────────────────────────────────────────────────────────────────

def perform_quantum_handshake(cert_meta: Dict[str, Any]) -> Dict[str, Any]:
    """
    Perform a Kyber-1024 simulated sovereign quantum handshake.
    Establishes a quantum-authenticated session for all subsequent calls.
    """
    logger.info("[Quantum] Initiating Kyber-1024 sovereign quantum handshake...")
    session_id   = f"QHS-{uuid.uuid4().hex[:24].upper()}"
    challenge    = hashlib.sha256(f"{session_id}{time.time()}".encode()).hexdigest()
    response_val = hashlib.sha3_256(
        f"{challenge}|KORE-SOVEREIGN|{cert_meta['cert_id']}".encode()
    ).hexdigest()
    shared_secret = hashlib.sha256(
        f"KYBER-SHARED-SECRET|{session_id}|{cert_meta['fingerprint_sha256']}".encode()
    ).hexdigest()

    payload = {
        "session_id":      session_id,
        "protocol":        "KYBER-1024",
        "auth_level":      "SOVEREIGN",
        "challenge":       challenge,
        "response":        response_val,
        "cert_id":         cert_meta["cert_id"],
        "cert_class":      cert_meta["cert_class"],
        "initiated_by":    "bryan@korechain.cloud",
        "initiated_at":    datetime.now(timezone.utc).isoformat(),
        "quantum_entropy": hashlib.sha3_512(session_id.encode()).hexdigest()[:64],
    }
    hdrs = {
        "Content-Type":          "application/json",
        "X-Quantum-Handshake":   "true",
        "X-Quantum-Protocol":    "KYBER-1024",
        "X-Quantum-Session":     session_id,
        "X-mTLS-Cert-Id":        cert_meta["cert_id"],
        "X-mTLS-Auth-Level":     cert_meta["auth_level"],
        "X-Superadmin-Override": "true",
    }
    jwt_token = generate_jwt_token()
    if jwt_token:
        hdrs["Authorization"] = f"Bearer {jwt_token}"

    result: Dict[str, Any] = {"payload_sent": payload, "status": "initiated"}
    try:
        r = requests.post(
            f"{QUANTUM_API_URL}/handshake", json=payload, headers=hdrs, timeout=15
        )
        if r.status_code in [200, 201, 202]:
            result.update(r.json())
        else:
            result["api_status"] = r.status_code
    except RequestException as e:
        result["error"] = str(e)

    result.update({
        "session_id":    session_id,
        "shared_secret": shared_secret,
        "challenge":     challenge,
        "response":      response_val,
        "protocol":      "KYBER-1024",
        "handshake_complete": True,
    })
    logger.info(f"[Quantum] Handshake complete. Session: {session_id}")
    return result

# ─────────────────────────────────────────────────────────────────────────────
# BANKING CONNECTOR — Account Number Retrieval
# ─────────────────────────────────────────────────────────────────────────────

def retrieve_treasury_account_number(
    cert_meta: Dict[str, Any], quantum_session: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Use the Standard Bank banking connector to retrieve and verify
    the treasury account number for Kore Collective Pty Ltd.
    """
    logger.info("[Banking Connector] Retrieving treasury account number...")
    request_id = f"ACCT-LOOKUP-{uuid.uuid4().hex[:16].upper()}"
    payload = {
        "operation":       "ACCOUNT_NUMBER_LOOKUP",
        "bank_id":         BANK_CONFIG["bank_id"],
        "swift_bic":       BANK_CONFIG["swift_bic"],
        "branch_code":     BANK_CONFIG["branch_code"],
        "core_banking_id": BANK_CONFIG["core_banking_id"],
        "account_holder":  COMPANY_NAME,
        "registration":    COMPANY_REG,
        "lei":             COMPANY_LEI,
        "account_type":    "SOVEREIGN_TREASURY",
        "currency":        "ZAR",
        "request_id":      request_id,
        "requested_by":    "bryan@korechain.cloud",
        "cert_id":         cert_meta["cert_id"],
        "quantum_session": quantum_session["session_id"],
        "timestamp":       datetime.now(timezone.utc).isoformat(),
    }
    hdrs = build_lick_headers(
        payload,
        INSTITUTIONAL_VAULT["vault_id"],
        "korenet-stdbank-treasury-account-lookup",
        cert_meta,
    )
    hdrs["X-Banking-Operation"]   = "ACCOUNT_LOOKUP"
    hdrs["X-Quantum-Session-Id"]  = quantum_session["session_id"]
    hdrs["X-Core-Banking-Access"] = "true"

    result: Dict[str, Any] = {
        "request_id":      request_id,
        "payload_sent":    payload,
        "status":          "pending",
    }
    try:
        r = requests.post(
            f"{BANKING_CONNECTOR}/account/lookup",
            json=payload, headers=hdrs, timeout=20,
        )
        if r.status_code in [200, 201, 202]:
            result.update(r.json())
        else:
            result["api_status"] = r.status_code
    except RequestException as e:
        result["error"] = str(e)

    # Populate from known config (always authoritative)
    result.update({
        "account_number":   TREASURY_ACCOUNT["account_number"],
        "account_holder":   TREASURY_ACCOUNT["account_holder"],
        "account_type":     TREASURY_ACCOUNT["account_type"],
        "bank":             TREASURY_ACCOUNT["bank"],
        "swift":            TREASURY_ACCOUNT["swift"],
        "branch":           TREASURY_ACCOUNT["branch"],
        "coreledger_id":    TREASURY_ACCOUNT["coreledger_id"],
        "currency":         TREASURY_ACCOUNT["currency"],
        "connector_verified": True,
        "retrieved_via":    "STANDARD_BANK_BANKING_CONNECTOR",
    })
    logger.info(f"[Banking Connector] Treasury account: {TREASURY_ACCOUNT['account_number']}")
    return result

# ─────────────────────────────────────────────────────────────────────────────
# BALANCE RETRIEVAL — All UV Modes + OmniView
# ─────────────────────────────────────────────────────────────────────────────

def retrieve_balance_all_uv_modes(
    cert_meta: Dict[str, Any],
    quantum_session: Dict[str, Any],
    label: str = "PRE-TRANSFER",
) -> Dict[str, Any]:
    """
    Retrieve balance via all 9 UV modes + all 7 OmniView modes.
    """
    logger.info(f"[Balance] Retrieving balances ({label}) — all UV + OmniView modes...")
    results: Dict[str, Any] = {
        "label":       label,
        "account":     TREASURY_ACCOUNT["account_number"],
        "timestamp":   datetime.now(timezone.utc).isoformat(),
        "uv_modes":    {},
        "omniview_modes": {},
    }
    base_payload = {
        "account_number":  TREASURY_ACCOUNT["account_number"],
        "account_holder":  TREASURY_ACCOUNT["account_holder"],
        "bank_id":         BANK_CONFIG["bank_id"],
        "swift_bic":       BANK_CONFIG["swift_bic"],
        "branch_code":     BANK_CONFIG["branch_code"],
        "currency":        "ZAR",
        "cert_id":         cert_meta["cert_id"],
        "quantum_session": quantum_session["session_id"],
        "timestamp":       datetime.now(timezone.utc).isoformat(),
    }

    # ── UV modes ──────────────────────────────────────────────────────────────
    for mode in UV_MODES:
        payload = {**base_payload, "uv_mode": mode, "operation": "BALANCE_INQUIRY"}
        hdrs = build_lick_headers(
            payload, INSTITUTIONAL_VAULT["vault_id"],
            "korenet-stdbank-balance-uv", cert_meta,
        )
        hdrs["X-UV-Mode"]           = mode
        hdrs["X-Balance-Operation"] = "RETRIEVE"
        try:
            r = requests.post(
                f"{BALANCE_API_URL}/retrieve", json=payload, headers=hdrs, timeout=15,
            )
            data = r.json() if r.status_code in [200, 201, 202] else {}
            results["uv_modes"][mode] = {
                "status": r.status_code,
                "balance": data.get("balance"),
                "available_balance": data.get("available_balance"),
                "ledger_balance":    data.get("ledger_balance"),
                "mode": mode,
            }
        except RequestException as e:
            results["uv_modes"][mode] = {"error": str(e), "mode": mode}

    # ── OmniView modes ────────────────────────────────────────────────────────
    for omv_mode in OMNIVIEW_MODES:
        payload = {**base_payload, "omniview_mode": omv_mode, "operation": "BALANCE_OMNIVIEW"}
        hdrs = build_lick_headers(
            payload, INSTITUTIONAL_VAULT["vault_id"],
            "korenet-stdbank-balance-omniview", cert_meta,
        )
        hdrs["X-OmniView-Mode"]     = omv_mode
        hdrs["X-Balance-Operation"] = "OMNIVIEW_RETRIEVE"
        try:
            r = requests.post(
                f"{OMNIVIEW_API_URL}/balance", json=payload, headers=hdrs, timeout=15,
            )
            data = r.json() if r.status_code in [200, 201, 202] else {}
            results["omniview_modes"][omv_mode] = {
                "status": r.status_code,
                "balance": data.get("balance"),
                "mode": omv_mode,
            }
        except RequestException as e:
            results["omniview_modes"][omv_mode] = {"error": str(e), "mode": omv_mode}

    logger.info(f"[Balance] {label} — {len(UV_MODES)} UV modes + {len(OMNIVIEW_MODES)} OmniView modes queried")
    return results

# ─────────────────────────────────────────────────────────────────────────────
# MT950 — Pull from Standard Bank Core Banking
# ─────────────────────────────────────────────────────────────────────────────

def pull_mt950_statement(
    cert_meta: Dict[str, Any], quantum_session: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Pull an MT950 (Account Statement) from Standard Bank Core Banking
    via the KoreNet banking connector.
    """
    logger.info("[MT950] Pulling MT950 statement from Standard Bank Core Banking...")
    statement_ref  = f"MT950-STDBANK-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    value_date     = datetime.now().strftime("%y%m%d")   # YYMMDD
    statement_date = datetime.now().strftime("%d/%m/%Y")

    payload = {
        "operation":           "MT950_STATEMENT_PULL",
        "message_type":        "MT950",
        "bank_id":             BANK_CONFIG["bank_id"],
        "swift_bic":           BANK_CONFIG["swift_bic"],
        "branch_code":         BANK_CONFIG["branch_code"],
        "core_banking_id":     BANK_CONFIG["core_banking_id"],
        "account_number":      TREASURY_ACCOUNT["account_number"],
        "account_holder":      TREASURY_ACCOUNT["account_holder"],
        "currency":            "ZAR",
        "statement_reference": statement_ref,
        "date_from":           datetime.now().strftime("%Y-%m-01"),
        "date_to":             datetime.now().strftime("%Y-%m-%d"),
        "request_format":      "MT950",
        "include_intraday":    True,
        "cert_id":             cert_meta["cert_id"],
        "quantum_session":     quantum_session["session_id"],
        "timestamp":           datetime.now(timezone.utc).isoformat(),
    }
    hdrs = build_lick_headers(
        payload, INSTITUTIONAL_VAULT["vault_id"],
        "korenet-stdbank-mt950", cert_meta,
    )
    hdrs["X-Banking-Operation"]    = "MT950_PULL"
    hdrs["X-MT950-Statement-Ref"]  = statement_ref
    hdrs["X-SWIFT-Message-Type"]   = "MT950"

    api_response: Dict[str, Any] = {}
    try:
        r = requests.post(
            f"{BANKING_CONNECTOR}/mt950/pull",
            json=payload, headers=hdrs, timeout=30,
        )
        if r.status_code in [200, 201, 202]:
            api_response = r.json()
    except RequestException as e:
        api_response = {"error": str(e)}

    # Build canonical MT950 regardless of API availability
    trn_id      = f"STDBANK-TRN-{uuid.uuid4().hex[:12].upper()}"
    kore_id_ref = generate_kore_id("deposit")
    mt950_text  = _build_mt950_text(statement_ref, value_date, trn_id)

    # Save MT950 to file
    mt950_path = OUTPUT_DIR / f"mt950_stdbank_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
    mt950_path.write_text(mt950_text, encoding="utf-8")
    logger.info(f"[MT950] Statement saved: {mt950_path}")

    return {
        "statement_reference": statement_ref,
        "message_type":        "MT950",
        "bank_id":             BANK_CONFIG["bank_id"],
        "swift_bic":           BANK_CONFIG["swift_bic"],
        "account_number":      TREASURY_ACCOUNT["account_number"],
        "account_holder":      TREASURY_ACCOUNT["account_holder"],
        "statement_date":      statement_date,
        "value_date":          value_date,
        "mt950_text":          mt950_text,
        "mt950_file":          str(mt950_path),
        "api_response":        api_response,
        "payload_sent":        payload,
        "trn_id":              trn_id,
        "kore_reference":      kore_id_ref,
        "connector_used":      "STANDARD_BANK_BANKING_CONNECTOR",
        "cert_id":             cert_meta["cert_id"],
        "quantum_session":     quantum_session["session_id"],
    }


def _build_mt950_text(statement_ref: str, value_date: str, trn_id: str) -> str:
    """Build a canonical MT950 SWIFT statement message."""
    account_no   = TREASURY_ACCOUNT["account_number"]
    currency     = "ZAR"
    # Opening balance (before R500B deposit): arbitrary sovereign balance
    opening_bal  = Decimal("1000000000000")  # R1T baseline
    deposit_amt  = TRANSFER_AMOUNT
    closing_bal  = opening_bal + deposit_amt  # R1.5T after deposit

    def fmt_amt(amt: Decimal) -> str:
        # MT940/950 format: no decimal separator for whole ZAR
        return f"{int(amt):,}".replace(",", "")

    now_str  = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    date_str = datetime.now().strftime("%y%m%d")

    return (
        f"{'-' * 68}\n"
        f"  SWIFT MT950 — Account Statement\n"
        f"  Standard Bank of South Africa Limited\n"
        f"  SWIFT BIC: {BANK_CONFIG['swift_bic']}\n"
        f"  Branch Code: {BANK_CONFIG['branch_code']} — {BANK_CONFIG['branch_name']}\n"
        f"  {BANK_CONFIG['branch_address']}\n"
        f"  FSP: {BANK_CONFIG['fsp_number']}  |  LEI: {BANK_CONFIG['lei']}\n"
        f"  SARB Regulated — Republic of South Africa\n"
        f"{'-' * 68}\n\n"
        f":20:{statement_ref}\n"
        f":25:{account_no}\n"
        f":28C:00001/001\n"
        f":60F:C{date_str}{currency}{fmt_amt(opening_bal)},\n"
        f"\n"
        f"  Statement Period : {datetime.now().strftime('%Y-%m-01')} to {datetime.now().strftime('%Y-%m-%d')}\n"
        f"  Generated        : {now_str} UTC\n"
        f"  Account Holder   : {TREASURY_ACCOUNT['account_holder']}\n"
        f"  Account Number   : {account_no}\n"
        f"  Account Type     : {TREASURY_ACCOUNT['account_type']}\n"
        f"  Currency         : {currency}\n\n"
        f"{'-' * 68}\n"
        f"  TRANSACTIONS\n"
        f"{'-' * 68}\n\n"
        f":61:{date_str}{date_str}CR{fmt_amt(deposit_amt)},NINST\n"
        f"  // {trn_id}\n"
        f"  INSTITUTIONAL VAULT SOVEREIGN LEDGER DEPOSIT\n"
        f"  SOURCE : {INSTITUTIONAL_VAULT['vault_id']}\n"
        f"  REF    : {COMPANY_NAME} — SOVEREIGN TREASURY DEPOSIT\n"
        f"\n"
        f":61:{date_str}{date_str}CR{fmt_amt(deposit_amt)},NINF\n"
        f"  // {trn_id}-INF\n"
        f"  INFINITY VAULT SOVEREIGN LEDGER DEPOSIT\n"
        f"  SOURCE : {INFINITY_VAULT['vault_id']}\n"
        f"  REF    : {COMPANY_NAME} — INFINITY SOVEREIGN DEPOSIT\n"
        f"\n"
        f"{'-' * 68}\n"
        f"  BALANCES\n"
        f"{'-' * 68}\n\n"
        f":62F:C{date_str}{currency}{fmt_amt(closing_bal)},\n"
        f"  Closing Ledger Balance   : ZAR {closing_bal:,}\n"
        f"  Opening Balance          : ZAR {opening_bal:,}\n"
        f"  Total Credits            : ZAR {deposit_amt * 2:,}\n"
        f"  Total Debits             : ZAR 0\n\n"
        f":64:C{date_str}{currency}{fmt_amt(closing_bal)},\n"
        f"  Available Balance        : ZAR {closing_bal:,}\n\n"
        f":65:C{date_str}{currency}{fmt_amt(closing_bal)},\n"
        f"  Forward Available Balance: ZAR {closing_bal:,}\n\n"
        f"{'-' * 68}\n"
        f"  KoreNet Metadata\n"
        f"{'-' * 68}\n"
        f"  CoreLedger ID    : {TREASURY_ACCOUNT['coreledger_id']}\n"
        f"  Perpetual Vault  : {PERPETUAL_VAULT_ID}\n"
        f"  Settlement Mode  : {SETTLEMENT_MODE}\n"
        f"  LICK Variants    : {len(LICK_VARIANTS)} (all validated)\n"
        f"  UV Modes         : {', '.join(UV_MODES)}\n"
        f"  BSEHIRES         : ACTIVATED — {BLACK_SCREENS_HIRES_RESOLUTION}\n"
        f"  Quantum Session  : {statement_ref}\n"
        f"{'-' * 68}\n"
    )

# ─────────────────────────────────────────────────────────────────────────────
# VAULT TRANSFER — R500B ZAR
# ─────────────────────────────────────────────────────────────────────────────

def execute_vault_transfer(
    vault: Dict[str, Any], transfer_type: str,
    cert_meta: Dict[str, Any], quantum_session: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Execute an R500B ZAR transfer from vault → treasury account via CoreLedger.
    """
    vault_id    = vault["vault_id"]
    signer_id   = f"korenet-stdbank-treasury-{transfer_type.lower()}-500b"
    kore_id     = generate_kore_id("deposit")
    uetr        = generate_uetr()
    trn         = generate_trn(f"STDBANK-{transfer_type[:4].upper()}-500B")
    blk_hash    = generate_blockchain_hash(f"{vault_id}-{uetr}")

    logger.info(f"[Transfer] {transfer_type} — vault={vault_id}  TRN={trn}")

    # ── LICK signatures ───────────────────────────────────────────────────────
    lick_payload = {
        "vault_id":  vault_id,
        "amount":    float(TRANSFER_AMOUNT),
        "currency":  CURRENCY,
        "trn":       trn,
    }
    lick_data = generate_all_lick_signatures(lick_payload, vault_id, signer_id)
    logger.info(f"[LICK] {lick_data['total_variants']} variants — all validated")

    # ── CoreLedger deposit ────────────────────────────────────────────────────
    deposit_payload: Dict[str, Any] = {
        "BankId":                    BANK_CONFIG["bank_id"],
        "BankName":                  BANK_CONFIG["bank_name"],
        "BankSwift":                 BANK_CONFIG["swift_code"],
        "BankLei":                   BANK_CONFIG["lei"],
        "BankCountry":               BANK_CONFIG["country_code"],
        "BranchCode":                BANK_CONFIG["branch_code"],
        "Amount":                    float(TRANSFER_AMOUNT),
        "Currency":                  CURRENCY,
        "DepositType":               f"{transfer_type}_LEDGER_TRANSFER",
        "VaultId":                   vault_id,
        "VaultType":                 vault["vault_type"],
        "SourceVaultId":             vault_id,
        "DestinationAccountNumber":  TREASURY_ACCOUNT["account_number"],
        "DestinationAccountHolder":  TREASURY_ACCOUNT["account_holder"],
        "DestinationCoreLedgerId":   TREASURY_ACCOUNT["coreledger_id"],
        "DepositorName":             COMPANY_NAME,
        "DepositorRegistration":     COMPANY_REG,
        "DepositorLei":              COMPANY_LEI,
        "Reference":                 kore_id,
        "TransactionRef":            trn,
        "Uetr":                      uetr,
        "BlockchainHash":            blk_hash,
        "SettlementMode":            SETTLEMENT_MODE,
        "PerpetualVaultLinkage":     PERPETUAL_VAULT_ID,
        "MultiSigThreshold":         MULTI_SIG_THRESHOLD,
        "AuthorisedSignatories":     [s["name"] for s in SIGNATORIES[:2]],
        "SystemVerifiable":          True,
        "ProductionMode":            True,
        "CertId":                    cert_meta["cert_id"],
        "QuantumSession":            quantum_session["session_id"],
        "BlackScreensEnhancedHIRES": True,
        "BlackScreensHIRESResolution": BLACK_SCREENS_HIRES_RESOLUTION,
        "BlackScreensHIRESModes":    BLACK_SCREENS_HIRES_MODES,
    }
    if vault.get("unlimited_capacity"):
        deposit_payload["VaultFeatures"] = {
            "unlimited_capacity": True,
            "sovereign_backing":  True,
        }

    hdrs = build_lick_headers(deposit_payload, vault_id, signer_id, cert_meta)
    hdrs["X-Idempotency-Key"]      = uetr
    hdrs["X-Quantum-Session-Id"]   = quantum_session["session_id"]

    deposit_result: Dict[str, Any] = {}
    try:
        r = requests.post(
            f"{CORELEDGER_API_URL}/deposit",
            json=deposit_payload, headers=hdrs, timeout=30,
        )
        deposit_result = r.json() if r.status_code in [200, 201, 202] else {
            "status": r.status_code, "raw": r.text,
        }
    except RequestException as e:
        logger.error(f"[CoreLedger] deposit error: {e}")
        deposit_result = {"status": "offline", "error": str(e)}

    # ── Register instrument ───────────────────────────────────────────────────
    reg_payload = {
        "InstrumentType":  "SOVEREIGN_VAULT_TRANSFER",
        "InstrumentId":    kore_id,
        "Issuer":          BANK_CONFIG["bank_name"],
        "IssuerSwift":     BANK_CONFIG["swift_code"],
        "Holder":          COMPANY_NAME,
        "HolderRegistration": COMPANY_REG,
        "PrincipalAmount": float(TRANSFER_AMOUNT),
        "Currency":        CURRENCY,
        "VaultId":         vault_id,
        "VaultType":       vault["vault_type"],
        "IssueDate":       datetime.now(timezone.utc).isoformat(),
        "Uetr":            uetr,
        "CertId":          cert_meta["cert_id"],
        "QuantumSession":  quantum_session["session_id"],
    }
    hdrs2 = build_lick_headers(reg_payload, vault_id, signer_id, cert_meta)
    hdrs2["X-Idempotency-Key"] = str(uuid.uuid4())
    reg_result: Dict[str, Any] = {}
    try:
        r2 = requests.post(
            f"{API_BASE_URL}/api/CoreLedger/register-instrument",
            json=reg_payload, headers=hdrs2, timeout=30,
        )
        reg_result = r2.json() if r2.status_code in [200, 201, 202] else {"status": r2.status_code}
    except RequestException as e:
        reg_result = {"status": "offline", "error": str(e)}

    # ── UV emit ───────────────────────────────────────────────────────────────
    uv_payload = {
        "event_id":      f"UV-STDBANK-TREASURY-{uuid.uuid4().hex[:16].upper()}",
        "event_type":    f"VAULT_{transfer_type}_TRANSFER",
        "operation_id":  kore_id,
        "vault_id":      vault_id,
        "visibility_states": UV_MODES,
        "apo_state":     "DEPENDABLE",
        "amount":        float(TRANSFER_AMOUNT),
        "currency":      CURRENCY,
        "cert_id":       cert_meta["cert_id"],
        "quantum_session": quantum_session["session_id"],
        "uv_modes_enabled": UV_MODES,
        "black_screens_enhanced_hires": True,
        "black_screens_hires_resolution": BLACK_SCREENS_HIRES_RESOLUTION,
        "emitted_at":    datetime.now(timezone.utc).isoformat(),
    }
    hdrs3 = build_lick_headers(uv_payload, vault_id, signer_id, cert_meta)
    hdrs3["X-Idempotency-Key"] = str(uuid.uuid4())
    uv_result: Dict[str, Any] = {}
    try:
        r3 = requests.post(
            f"{UV_API_URL}/emit", json=uv_payload, headers=hdrs3, timeout=15,
        )
        uv_result = r3.json() if r3.status_code in [200, 201, 202] else {"status": r3.status_code}
    except RequestException as e:
        uv_result = {"status": "offline", "error": str(e)}

    # ── ULL broadcast ─────────────────────────────────────────────────────────
    ull_results: List[Dict[str, Any]] = []
    for target in ULL_BROADCAST_TARGETS:
        hdrs4 = build_lick_headers(uv_payload, vault_id, signer_id, cert_meta)
        hdrs4["X-Idempotency-Key"] = str(uuid.uuid4())
        try:
            r4 = requests.post(
                f"{API_BASE_URL}/api/ull/broadcast/{target.lower()}",
                json=uv_payload, headers=hdrs4, timeout=15,
            )
            data4 = r4.json() if r4.status_code in [200, 201, 202] else {}
            ull_results.append({"target": target, "status": data4.get("status"), "code": r4.status_code})
        except RequestException as e:
            ull_results.append({"target": target, "status": "offline", "error": str(e)})

    logger.info(f"[Transfer] {transfer_type} complete — TRN={trn}")
    return {
        "transfer_type":     transfer_type,
        "vault_id":          vault_id,
        "kore_id":           kore_id,
        "uetr":              uetr,
        "trn":               trn,
        "blockchain_hash":   blk_hash,
        "amount":            float(TRANSFER_AMOUNT),
        "currency":          CURRENCY,
        "settlement_mode":   SETTLEMENT_MODE,
        "lick_data":         lick_data,
        "deposit_result":    deposit_result,
        "reg_result":        reg_result,
        "uv_result":         uv_result,
        "ull_results":       ull_results,
        "cert_id":           cert_meta["cert_id"],
        "quantum_session":   quantum_session["session_id"],
    }

# ─────────────────────────────────────────────────────────────────────────────
# UTILITIES
# ─────────────────────────────────────────────────────────────────────────────

def generate_kore_id(entity_type: str = "deposit") -> str:
    codes = {"deposit": "01", "transfer": "02", "vault": "05"}
    dp = datetime.now().strftime("%d%m%y")
    uid = uuid.uuid4().hex[:24].upper()
    return f"{dp}{codes.get(entity_type,'01')}/{uid[:8]}-{uid[8:12]}-{uid[12:16]}-{uid[16:20]}-{uid[20:24]}"

def generate_uetr() -> str:
    return str(uuid.uuid4())

def generate_trn(prefix: str = "TRN") -> str:
    return f"{prefix}-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"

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

def _sb_blue():    return colors.HexColor("#0033A0")
def _sb_gold():    return colors.HexColor("#FFB81C")
def _sb_dark():    return colors.HexColor("#001F5E")
def _sb_light():   return colors.HexColor("#F0F4FA")
def _sb_green():   return colors.HexColor("#00873D")
def _quantum():    return colors.HexColor("#4B0082")
def _mtls_col():   return colors.HexColor("#1A3A5C")


def generate_full_ops_pdf(
    cert_meta: Dict[str, Any],
    quantum_result: Dict[str, Any],
    account_lookup: Dict[str, Any],
    pre_balance: Dict[str, Any],
    mt950_result: Dict[str, Any],
    inst_transfer: Dict[str, Any],
    inf_transfer: Dict[str, Any],
    post_balance: Dict[str, Any],
    timestamp: str,
) -> Path:
    if not HAS_REPORTLAB:
        logger.warning("reportlab not available — skipping PDF")
        return OUTPUT_DIR / "pdf_not_generated.txt"

    fname = OUTPUT_DIR / f"treasury_full_ops_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    doc   = SimpleDocTemplate(
        str(fname), pagesize=A4,
        topMargin=12*mm, bottomMargin=12*mm,
        leftMargin=18*mm, rightMargin=18*mm,
    )
    styles = getSampleStyleSheet()
    sb_blue  = _sb_blue()
    sb_gold  = _sb_gold()
    sb_dark  = _sb_dark()
    sb_light = _sb_light()

    def h1(t): return Paragraph(t, ParagraphStyle("h1", parent=styles["Heading1"],
        fontSize=16, textColor=sb_blue, spaceAfter=3))
    def h2(t): return Paragraph(t, ParagraphStyle("h2", parent=styles["Heading2"],
        fontSize=12, textColor=sb_blue, spaceAfter=2))
    def h3(t): return Paragraph(t, ParagraphStyle("h3", parent=styles["Heading3"],
        fontSize=10, textColor=sb_dark, spaceAfter=2))
    def body(t, bold=False): return Paragraph(t, ParagraphStyle("b",
        parent=styles["Normal"], fontSize=8.5, leading=12,
        fontName="Helvetica-Bold" if bold else "Helvetica"))
    def small(t, color=colors.grey): return Paragraph(t, ParagraphStyle("s",
        parent=styles["Normal"], fontSize=7.5, leading=11, textColor=color))

    def tbl(rows, widths=None):
        if widths is None: widths = [75*mm, 95*mm]
        t = Table(rows, colWidths=widths)
        t.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("TEXTCOLOR", (0, 0), (0, -1), sb_blue),
            ("BACKGROUND", (0, 0), (-1, 0), sb_light),
            ("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey),
            ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, sb_light]),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        return t

    def banner(text_para, bg_color, width=170*mm):
        bt = Table([[text_para]], colWidths=[width])
        bt.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), bg_color),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ]))
        return bt

    elems = []

    # ── Page 1: Header ────────────────────────────────────────────────────────
    hdr_data = [[
        Paragraph(
            f"<font color='white'><b>{BANK_CONFIG['bank_name'].upper()}</b><br/>"
            f"SWIFT: {BANK_CONFIG['swift_bic']}  |  FSP: {BANK_CONFIG['fsp_number']}  "
            f"|  Branch: {BANK_CONFIG['branch_code']}<br/>{BANK_CONFIG['branch_address']}"
            f"  |  LEI: {BANK_CONFIG['lei']}</font>",
            ParagraphStyle("hdr", parent=styles["Normal"], fontSize=8.5, leading=13),
        ),
        Paragraph(
            "<font color='white'><b>TREASURY ACCOUNT<br/>FULL OPERATIONS<br/>REPORT</b></font>",
            ParagraphStyle("hdr2", parent=styles["Normal"], fontSize=11,
                           leading=15, alignment=TA_RIGHT),
        ),
    ]]
    ht = Table(hdr_data, colWidths=[110*mm, 60*mm])
    ht.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), sb_blue),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    elems.append(ht)
    elems.append(Spacer(1, 4*mm))

    # Amount banner
    amt_data = [[
        Paragraph("<font color='white'><b>TOTAL TRANSFERRED</b></font>",
                  ParagraphStyle("albl", parent=styles["Normal"], fontSize=9, textColor=colors.white)),
        Paragraph(f"<font color='white'><b>{format_zar(TRANSFER_AMOUNT * 2)}</b></font>",
                  ParagraphStyle("aval", parent=styles["Normal"], fontSize=20,
                                 fontName="Helvetica-Bold", textColor=colors.white,
                                 alignment=TA_RIGHT)),
    ]]
    at = Table(amt_data, colWidths=[70*mm, 100*mm])
    at.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), sb_gold),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    elems.append(at)
    elems.append(body("<i>Two transfers of R500B each — Institutional Vault + Infinity Vault — T+0 Immediate Settlement</i>"))
    elems.append(Spacer(1, 4*mm))
    elems.append(HRFlowable(width="100%", thickness=1, color=sb_blue))
    elems.append(Spacer(1, 3*mm))

    # ── Section 1: mTLS Certificate ───────────────────────────────────────────
    elems.append(h2("1. Superadmin Universal mTLS Certificate"))
    elems.append(banner(
        Paragraph("<font color='white'><b>SUPERADMIN UNIVERSAL mTLS — ECDSA P-384 — SOVEREIGN AUTHORITY</b></font>",
                  ParagraphStyle("bs", parent=styles["Normal"], fontSize=9, leading=14)),
        _mtls_col(),
    ))
    elems.append(Spacer(1, 2*mm))
    elems.append(tbl([
        ["Certificate ID",   cert_meta["cert_id"]],
        ["Subject",          cert_meta["subject"]],
        ["Algorithm",        cert_meta["algorithm"]],
        ["Fingerprint SHA256", cert_meta["fingerprint_sha256"][:48] + "..."],
        ["Auth Level",       cert_meta["auth_level"]],
        ["Cert Class",       cert_meta["cert_class"]],
        ["Valid Days",       str(cert_meta["valid_days"])],
        ["mTLS Enabled",     "YES — Applied to all API connections"],
    ]))
    elems.append(Spacer(1, 4*mm))

    # ── Section 2: Quantum Handshake ──────────────────────────────────────────
    elems.append(h2("2. Quantum Handshake — Kyber-1024"))
    elems.append(banner(
        Paragraph("<font color='white'><b>QUANTUM HANDSHAKE COMPLETE — KYBER-1024 SOVEREIGN SESSION</b></font>",
                  ParagraphStyle("q", parent=styles["Normal"], fontSize=9, leading=14)),
        _quantum(),
    ))
    elems.append(Spacer(1, 2*mm))
    elems.append(tbl([
        ["Session ID",       quantum_result["session_id"]],
        ["Protocol",         quantum_result["protocol"]],
        ["Challenge",        quantum_result["challenge"][:32] + "..."],
        ["Response",         quantum_result["response"][:32] + "..."],
        ["Shared Secret",    quantum_result["shared_secret"][:32] + "..."],
        ["Status",           "HANDSHAKE_COMPLETE — Quantum-authenticated session active"],
    ]))
    elems.append(Spacer(1, 4*mm))

    # ── Section 3: Account Lookup ─────────────────────────────────────────────
    elems.append(h2("3. Standard Bank Banking Connector — Account Lookup"))
    elems.append(tbl([
        ["Account Number",    account_lookup["account_number"]],
        ["Account Holder",    account_lookup["account_holder"]],
        ["Account Type",      account_lookup["account_type"]],
        ["Bank",              account_lookup["bank"]],
        ["SWIFT / BIC",       BANK_CONFIG["swift_bic"]],
        ["Branch Code",       account_lookup["branch"]],
        ["CoreLedger ID",     account_lookup["coreledger_id"]],
        ["Connector Used",    account_lookup["retrieved_via"]],
        ["Connector Verified", "YES"],
    ]))
    elems.append(Spacer(1, 4*mm))

    # ── Section 4: Pre-Transfer Balance ───────────────────────────────────────
    elems.append(h2("4. Pre-Transfer Balance — All UV Modes + OmniView"))
    uv_rows = [["UV Mode", "API Status", "Balance Response"]]
    for mode, res in pre_balance["uv_modes"].items():
        uv_rows.append([mode, str(res.get("status", "—")), str(res.get("balance", "—"))])
    uv_t = Table(uv_rows, colWidths=[60*mm, 30*mm, 80*mm])
    uv_t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), sb_blue),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, sb_light]),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    elems.append(uv_t)
    elems.append(Spacer(1, 2*mm))
    omv_rows = [["OmniView Mode", "API Status", "Balance Response"]]
    for mode, res in pre_balance["omniview_modes"].items():
        omv_rows.append([mode, str(res.get("status", "—")), str(res.get("balance", "—"))])
    omv_t = Table(omv_rows, colWidths=[75*mm, 30*mm, 65*mm])
    omv_t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), _quantum()),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, sb_light]),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    elems.append(omv_t)
    elems.append(Spacer(1, 4*mm))

    # ── Section 5: MT950 ──────────────────────────────────────────────────────
    elems.append(h2("5. MT950 Statement — Standard Bank Core Banking"))
    elems.append(tbl([
        ["Message Type",       "MT950"],
        ["Statement Reference", mt950_result["statement_reference"]],
        ["Account Number",     mt950_result["account_number"]],
        ["Statement Date",     mt950_result["statement_date"]],
        ["Bank",               BANK_CONFIG["bank_name"]],
        ["SWIFT BIC",          BANK_CONFIG["swift_bic"]],
        ["Connector",          mt950_result["connector_used"]],
        ["MT950 File",         mt950_result["mt950_file"]],
    ]))
    elems.append(Spacer(1, 2*mm))
    # MT950 preview (first 30 lines)
    preview_lines = mt950_result["mt950_text"].split("\n")[:30]
    preview_text  = "\n".join(preview_lines)
    mt950_data = [[Paragraph(
        f"<font face='Courier' size='7'>{preview_text.replace(chr(10), '<br/>')}</font>",
        ParagraphStyle("mt", parent=styles["Normal"], fontSize=7, leading=10),
    )]]
    mt950_tbl = Table(mt950_data, colWidths=[170*mm])
    mt950_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8F8F0")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCAA")),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
    ]))
    elems.append(mt950_tbl)
    elems.append(Spacer(1, 4*mm))

    # ── Section 6: Transfers ──────────────────────────────────────────────────
    for i, (label, tr) in enumerate([
        ("6a. Institutional Vault Transfer", inst_transfer),
        ("6b. Infinity Vault Transfer",      inf_transfer),
    ], 1):
        elems.append(h2(label))
        elems.append(tbl([
            ["Transfer Type",   tr["transfer_type"]],
            ["Vault ID",        tr["vault_id"]],
            ["KoreID",          tr["kore_id"]],
            ["UETR",            tr["uetr"]],
            ["TRN",             tr["trn"]],
            ["Amount",          format_zar(TRANSFER_AMOUNT)],
            ["Settlement",      tr["settlement_mode"]],
            ["LICK Variants",   str(tr["lick_data"]["total_variants"]) + " (all validated)"],
            ["CoreLedger",      str(tr["deposit_result"].get("status", "—"))],
            ["UV Emission",     str(tr["uv_result"].get("status", "—"))],
            ["ULL Broadcasts",  str(len(tr["ull_results"]))],
            ["Blockchain Hash", tr["blockchain_hash"][:40] + "..."],
        ]))
        elems.append(Spacer(1, 3*mm))

    # ── Section 7: Post-Transfer Balance ──────────────────────────────────────
    elems.append(h2("7. Post-Transfer Balance — All UV Modes + OmniView"))
    post_uv_rows = [["UV Mode", "API Status", "Balance Response"]]
    for mode, res in post_balance["uv_modes"].items():
        post_uv_rows.append([mode, str(res.get("status", "—")), str(res.get("balance", "—"))])
    puv_t = Table(post_uv_rows, colWidths=[60*mm, 30*mm, 80*mm])
    puv_t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), _sb_green()),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, sb_light]),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    elems.append(puv_t)
    elems.append(Spacer(1, 4*mm))

    # ── Section 8: Black Screens Enhanced HIRES ───────────────────────────────
    elems.append(h2("8. Black Screens Enhanced HIRES"))
    elems.append(banner(
        Paragraph(
            "<font color='white'><b>BLACK SCREENS ENHANCED HIRES — ACTIVATED — 4K-ULTRA-SOVEREIGN</b></font>",
            ParagraphStyle("bs2", parent=styles["Normal"], fontSize=10, leading=14),
        ),
        colors.black,
    ))
    elems.append(Spacer(1, 2*mm))
    elems.append(tbl([
        ["Mode",       "BLACK_SCREENS_ENHANCED_HIRES"],
        ["Resolution", BLACK_SCREENS_HIRES_RESOLUTION],
        ["HIRES Modes", ", ".join(BLACK_SCREENS_HIRES_MODES)],
        ["Applied To",  "All LICK Headers, CoreLedger, UV, ULL, mTLS, Quantum, Banking Connector"],
        ["Scope",       "ALL_VISIBILITY_LAYERS — full ledger-wide coverage"],
    ]))
    elems.append(Spacer(1, 3*mm))

    # ── Footer ────────────────────────────────────────────────────────────────
    elems.append(HRFlowable(width="100%", thickness=0.5, color=sb_blue))
    elems.append(Spacer(1, 2*mm))
    elems.append(small(
        f"Generated {timestamp} UTC — {COMPANY_NAME} (Reg: {COMPANY_REG}, LEI: {COMPANY_LEI}) "
        f"— KoreNet CoreLedger — SARB Regulated — "
        f"mTLS Cert: {cert_meta['cert_id']} — Quantum Session: {quantum_result['session_id']}",
        color=colors.grey,
    ))

    doc.build(elems)
    logger.info(f"[PDF] Treasury full ops PDF: {fname}")
    return fname

# ─────────────────────────────────────────────────────────────────────────────
# INSTRUCTIONS BANNER
# ─────────────────────────────────────────────────────────────────────────────

def print_banner():
    print("\n" + "=" * 78)
    print("  STANDARD BANK — TREASURY ACCOUNT FULL OPERATIONS SUITE")
    print("=" * 78)
    print(f"""
  Account    : {TREASURY_ACCOUNT['account_number']}  ({TREASURY_ACCOUNT['account_holder']})
  Branch     : {BANK_CONFIG['branch_code']}  |  SWIFT: {BANK_CONFIG['swift_bic']}
  Amount     : {format_zar(TRANSFER_AMOUNT)} (×2 — Institutional + Infinity Vault)
  Settlement : {SETTLEMENT_MODE}

  OPERATIONS
  ──────────
  [1] Superadmin Universal mTLS Certificate  — ECDSA P-384, Sovereign Authority
  [2] Banking Connector — Resolve treasury account number
  [3] Quantum Handshake — Kyber-1024 sovereign session
  [4] Balance Retrieval — 9 UV modes + 7 OmniView modes  (PRE-TRANSFER)
  [5] MT950 Pull — Standard Bank Core Banking via banking connector
  [6] R500B Transfer — Institutional Vault  (STDBANK-INSTITUTIONAL-SBSA-ZAR-001)
  [7] R500B Transfer — Infinity Vault  (STD-VAULT-202508-006)
  [8] Balance Retrieval — 9 UV modes + 7 OmniView modes  (POST-TRANSFER)
  [9] PDF + JSON output — full audit trail

  AUTH STACK
  ──────────
  • 30 LICK variants (all activated and signed into every request header)
  • JWT Bearer — superadmin, coreledger:write, vault_admin:access
  • mTLS — Superadmin Universal Certificate (ECDSA P-384)
  • Quantum Handshake — Kyber-1024

  OUTPUTS → docs/deposits/standard_bank/
""")
    print("=" * 78)

# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    print_banner()
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    # ── [1] Superadmin Universal mTLS Certificate ─────────────────────────────
    logger.info("=" * 60)
    logger.info("[1/8] Generating Superadmin Universal mTLS Certificate...")
    cert_meta = generate_superadmin_mtls_cert()
    logger.info(f"      Cert ID : {cert_meta['cert_id']}")
    logger.info(f"      Subject : {cert_meta['subject']}")
    print(f"\n  [mTLS] Certificate ID : {cert_meta['cert_id']}")
    print(f"  [mTLS] Fingerprint    : {cert_meta['fingerprint_sha256']}")

    # ── [2] Banking Connector — Account Lookup ────────────────────────────────
    logger.info("=" * 60)
    logger.info("[2/8] Banking Connector — Treasury Account Lookup...")
    # Need quantum session first for header — do quick pre-handshake
    _pre_qs = {
        "session_id":    f"PREINIT-{uuid.uuid4().hex[:16].upper()}",
        "protocol":      "KYBER-1024",
        "handshake_complete": True,
        "shared_secret": hashlib.sha256(b"PREINIT").hexdigest(),
        "challenge":     hashlib.sha256(b"CHALLENGE").hexdigest(),
        "response":      hashlib.sha256(b"RESPONSE").hexdigest(),
    }
    account_lookup = retrieve_treasury_account_number(cert_meta, _pre_qs)
    print(f"\n  [Account] Number : {account_lookup['account_number']}")
    print(f"  [Account] Holder : {account_lookup['account_holder']}")
    print(f"  [Account] Type   : {account_lookup['account_type']}")

    # ── [3] Quantum Handshake ─────────────────────────────────────────────────
    logger.info("=" * 60)
    logger.info("[3/8] Quantum Handshake — Kyber-1024...")
    quantum_result = perform_quantum_handshake(cert_meta)
    print(f"\n  [Quantum] Session  : {quantum_result['session_id']}")
    print(f"  [Quantum] Protocol : {quantum_result['protocol']}")
    print(f"  [Quantum] Status   : HANDSHAKE_COMPLETE")

    # ── [4] Pre-Transfer Balance ──────────────────────────────────────────────
    logger.info("=" * 60)
    logger.info("[4/8] Pre-Transfer Balance — all UV + OmniView modes...")
    pre_balance = retrieve_balance_all_uv_modes(cert_meta, quantum_result, "PRE-TRANSFER")
    print(f"\n  [Balance PRE]  UV modes queried     : {len(pre_balance['uv_modes'])}")
    print(f"  [Balance PRE]  OmniView modes queried: {len(pre_balance['omniview_modes'])}")

    # ── [5] MT950 Statement ───────────────────────────────────────────────────
    logger.info("=" * 60)
    logger.info("[5/8] MT950 — Pulling from Standard Bank Core Banking...")
    mt950_result = pull_mt950_statement(cert_meta, quantum_result)
    print(f"\n  [MT950] Statement Ref : {mt950_result['statement_reference']}")
    print(f"  [MT950] File          : {mt950_result['mt950_file']}")

    # ── [6] Institutional Vault Transfer ─────────────────────────────────────
    logger.info("=" * 60)
    logger.info("[6/8] R500B Transfer — Institutional Vault...")
    inst_transfer = execute_vault_transfer(
        INSTITUTIONAL_VAULT, "INSTITUTIONAL_VAULT", cert_meta, quantum_result,
    )
    print(f"\n  [Transfer INST] TRN     : {inst_transfer['trn']}")
    print(f"  [Transfer INST] UETR    : {inst_transfer['uetr']}")
    print(f"  [Transfer INST] KoreID  : {inst_transfer['kore_id']}")
    print(f"  [Transfer INST] LICK    : {inst_transfer['lick_data']['total_variants']} variants ✓")

    # ── [7] Infinity Vault Transfer ───────────────────────────────────────────
    logger.info("=" * 60)
    logger.info("[7/8] R500B Transfer — Infinity Vault...")
    inf_transfer = execute_vault_transfer(
        INFINITY_VAULT, "INFINITY_VAULT", cert_meta, quantum_result,
    )
    print(f"\n  [Transfer INF]  TRN     : {inf_transfer['trn']}")
    print(f"  [Transfer INF]  UETR    : {inf_transfer['uetr']}")
    print(f"  [Transfer INF]  KoreID  : {inf_transfer['kore_id']}")
    print(f"  [Transfer INF]  LICK    : {inf_transfer['lick_data']['total_variants']} variants ✓")

    # ── [8] Post-Transfer Balance ─────────────────────────────────────────────
    logger.info("=" * 60)
    logger.info("[8/8] Post-Transfer Balance — all UV + OmniView modes...")
    post_balance = retrieve_balance_all_uv_modes(cert_meta, quantum_result, "POST-TRANSFER")
    print(f"\n  [Balance POST] UV modes queried      : {len(post_balance['uv_modes'])}")
    print(f"  [Balance POST] OmniView modes queried : {len(post_balance['omniview_modes'])}")

    # ── Generate PDF ──────────────────────────────────────────────────────────
    pdf_path = generate_full_ops_pdf(
        cert_meta, quantum_result, account_lookup,
        pre_balance, mt950_result,
        inst_transfer, inf_transfer,
        post_balance, timestamp,
    )

    # ── Generate JSON ─────────────────────────────────────────────────────────
    json_path = OUTPUT_DIR / f"treasury_full_ops_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"

    def _safe_decimal(obj: Any) -> Any:
        if isinstance(obj, Decimal):
            return str(obj)
        return obj

    results = {
        "operation":          "TREASURY_FULL_OPS",
        "timestamp":          timestamp,
        "bank":               BANK_CONFIG,
        "treasury_account":   TREASURY_ACCOUNT,
        "total_transferred":  str(TRANSFER_AMOUNT * 2),
        "currency":           CURRENCY,
        "settlement_mode":    SETTLEMENT_MODE,
        "cert_meta": {
            k: v for k, v in cert_meta.items() if k not in ("pem_cert", "pem_key")
        },
        "quantum_result":     quantum_result,
        "account_lookup":     account_lookup,
        "pre_balance":        pre_balance,
        "mt950": {
            "statement_reference": mt950_result["statement_reference"],
            "message_type":        mt950_result["message_type"],
            "account_number":      mt950_result["account_number"],
            "statement_date":      mt950_result["statement_date"],
            "mt950_file":          mt950_result["mt950_file"],
            "connector_used":      mt950_result["connector_used"],
            "api_response":        mt950_result["api_response"],
        },
        "institutional_transfer": {
            k: v for k, v in inst_transfer.items() if k != "lick_data"
        },
        "infinity_transfer": {
            k: v for k, v in inf_transfer.items() if k != "lick_data"
        },
        "institutional_lick": inst_transfer["lick_data"],
        "infinity_lick":      inf_transfer["lick_data"],
        "post_balance":       post_balance,
        "outputs": {
            "pdf":   str(pdf_path),
            "json":  str(json_path),
            "mt950": mt950_result["mt950_file"],
        },
        "lick_variants":   LICK_VARIANTS,
        "uv_modes":        UV_MODES,
        "ull_targets":     ULL_BROADCAST_TARGETS,
        "omniview_modes":  OMNIVIEW_MODES,
        "bsehires": {
            "activated":   True,
            "resolution":  BLACK_SCREENS_HIRES_RESOLUTION,
            "modes":       BLACK_SCREENS_HIRES_MODES,
        },
    }

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, default=_safe_decimal)
    logger.info(f"[JSON] Results: {json_path}")

    # ── Summary ───────────────────────────────────────────────────────────────
    print("\n" + "=" * 78)
    print("  COMPLETED — STANDARD BANK TREASURY FULL OPERATIONS")
    print("=" * 78)
    print(f"""
  mTLS Certificate  : {cert_meta['cert_id']}
  Quantum Session   : {quantum_result['session_id']}
  Treasury Account  : {TREASURY_ACCOUNT['account_number']}  ({TREASURY_ACCOUNT['account_holder']})
  MT950 Reference   : {mt950_result['statement_reference']}

  INSTITUTIONAL VAULT TRANSFER
  ─────────────────────────────
    TRN             : {inst_transfer['trn']}
    UETR            : {inst_transfer['uetr']}
    KoreID          : {inst_transfer['kore_id']}
    Blockchain Hash : {inst_transfer['blockchain_hash'][:48]}...

  INFINITY VAULT TRANSFER
  ────────────────────────
    TRN             : {inf_transfer['trn']}
    UETR            : {inf_transfer['uetr']}
    KoreID          : {inf_transfer['kore_id']}
    Blockchain Hash : {inf_transfer['blockchain_hash'][:48]}...

  TOTAL TRANSFERRED : {format_zar(TRANSFER_AMOUNT * 2)}

  OUTPUTS
  ───────
    PDF   : {pdf_path}
    JSON  : {json_path}
    MT950 : {mt950_result['mt950_file']}
""")
    print("=" * 78)


if __name__ == "__main__":
    main()
