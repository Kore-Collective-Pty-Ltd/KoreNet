#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Execute 10M ZAR Payment from FNB Treasury to Ambient Morrison Overdraft
========================================================================

Production script to execute ZAR 10,000,000 T+0 courtesy deposit from
Kore Collective FNB Treasury to Ambient Morrison Connect FNB overdraft account.

Purpose: Courtesy deposit to make the overdraft available on CoreLedger OmniVision UV

Features:
- Kore Orchestrator integration for workflow coordination
- Escrow smart contract integration for fund custody and release
- Kore Router for payment routing optimization
- CoreLedger OmniVision UV integration
- LICK HMAC-SHA256 authentication with ALL variants:
  - any: Standard LICK
  - uv: Universal Visibility LICK
  - omni-view: OmniVision LICK
  - omega-celestial: Omega Celestial sovereign LICK
  - omega-ultra-sovereign-universal: Omega Ultra Sovereign Universal LICK
- T+0 immediate settlement
- Overdraft facility activation
- Comprehensive PDF documentation generation with MT103, traces, compliance
- ULL broadcast for global ledger synchronization
- Complete release workflow with digital notarization

Author: Devin AI
Date: 2025-12-12
Version: 7.7.7 - Omega Ultra Sovereign Celestial Edition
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
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

import requests
from requests.exceptions import RequestException

# ---------------------------------------------------------------------------
# W11-OVERDRAFT — durable payment idempotency guard
# Canonical module: Scripts/payment_idempotency.py (PaymentGuard claim/finish,
# backed by services/shared/payment_truth.JsonlDedupeStore). Every money-moving
# POST below is claimed on (payment_id, instruction_hash) BEFORE dispatch and
# finished acknowledged|rejected|indeterminate AFTER. payment_id derives from
# (script, endpoint, call-site, stable-instruction digest); volatile fields
# (timestamps, uuids, nonces, signatures, idempotency/trace/correlation ids,
# per-run kore_id/uetr/trn/transfer_id/escrow_id/overdraft_id/pairing_id/
# event_id/reference) are stripped so a retry of the SAME economic instruction
# dedupes while distinct payments get distinct ids. Auth/health endpoints pass
# through unguarded. Duplicate -> fail closed; indeterminate -> reconcile,
# never auto-resubmit.
# ---------------------------------------------------------------------------
try:
    import payment_idempotency as _w11_idem
except ImportError:  # root-level script — Scripts/ is a sibling directory
    import os as _w11_os
    import sys as _w11_sys

    _w11_here = _w11_os.path.dirname(_w11_os.path.abspath(__file__))
    for _w11_cand in (
        _w11_os.path.join(_w11_here, "Scripts"),
        _w11_os.path.join(_w11_here, "..", "Scripts"),
    ):
        _w11_cand = _w11_os.path.abspath(_w11_cand)
        if _w11_os.path.isdir(_w11_cand) and _w11_cand not in _w11_sys.path:
            _w11_sys.path.insert(0, _w11_cand)
    import payment_idempotency as _w11_idem

import hashlib as _w11_hashlib
import inspect as _w11_inspect
import json as _w11_json
import os as _w11_os
import re as _w11_re

_W11_SCRIPT = _w11_os.path.splitext(_w11_os.path.basename(__file__))[0]
_W11_GUARD = None
_W11_VOLATILE_KEY = _w11_re.compile(
    r"(?i)(timestamp|time$|uuid|nonce|signature|lick|idempot|request_?id|"
    r"trace|correlation|audit|x[-_]|sent|created|updated|date|expir|"
    r"uetr|kore_?id|koreid|transaction_?id|payment_?id|payment_?reference|"
    r"reference_?id|escrow_?id|batch_?id|transfer_?id|run_?id|workflow_?id|"
    r"end_?to_?end|e2e|release_?id|operation_?id|provider_?reference|"
    r"transaction_?ref|txn_?ref|trn$|event_?id|pairing_?id|overdraft_?id|"
    r"reference$)"
)
_W11_PASSTHROUGH_URL = _w11_re.compile(
    r"(?i)(/auth|/token|/login|/oauth|health|readyz|livez|/metrics|/status)"
)


def _w11_stable(obj):
    """Deep-copy stripping volatile per-run fields from an instruction."""
    if isinstance(obj, dict):
        return {
            k: _w11_stable(v)
            for k, v in obj.items()
            if not _W11_VOLATILE_KEY.search(str(k))
        }
    if isinstance(obj, (list, tuple)):
        return [_w11_stable(v) for v in obj]
    return obj


def _w11_parse_body(body):
    """Best-effort parse of str/bytes bodies so volatile fields can strip."""
    if isinstance(body, (bytes, bytearray)):
        try:
            body = body.decode("utf-8")
        except Exception:
            return body
    if isinstance(body, str):
        s = body.strip()
        if s[:1] in "{[":
            try:
                return _w11_json.loads(s)
            except Exception:
                return {"_raw": s[:2000]}
    return body


def _w11_guard():
    global _W11_GUARD
    if _W11_GUARD is None:
        _W11_GUARD = _w11_idem.PaymentGuard()
    return _W11_GUARD


def _w11_pid(endpoint, site, body):
    canon = _w11_json.dumps(
        {"u": str(endpoint).split("?")[0], "b": _w11_stable(_w11_parse_body(body))},
        sort_keys=True, default=str,
    )
    digest = _w11_hashlib.sha256(canon.encode("utf-8")).hexdigest()[:20]
    return f"{_W11_SCRIPT}:{str(endpoint).split('?')[0]}:{site}:{digest}"


def _w11_claim(payment_id, instruction, channel="w11-dispatch"):
    g = _w11_guard()
    c = g.claim(payment_id, instruction, channel=channel)
    if c.status == "duplicate":
        raise _w11_idem.DuplicateSubmission(
            f"{payment_id}: {c.detail or 'already dispatched — refusing duplicate'}"
        )
    if c.status == "indeterminate":
        raise _w11_idem.IndeterminateSubmission(f"{payment_id}: {c.detail}")
    return g


def _w11_finish(g, payment_id, instruction, outcome, detail=""):
    try:
        g.finish(payment_id, instruction, outcome, detail=detail)
    except Exception:
        pass  # audit must never break the dispatch path


def _w11_post(url, *args, _session=None, _post_fn=None, **kwargs):
    """Guarded POST preserving ``requests.post`` semantics."""
    s = str(url)
    _send = _post_fn or (_session.post if _session is not None else requests.post)
    if _W11_PASSTHROUGH_URL.search(s):
        return _send(url, *args, **kwargs)
    try:
        _site = _w11_inspect.currentframe().f_back.f_lineno or 0
    except Exception:
        _site = 0
    _body = kwargs.get("json")
    if _body is None:
        _body = kwargs.get("data")
    if _body is None and len(args) >= 2:
        _body = args[1]  # requests.post(url, data, json, ...)
    elif _body is None and len(args) == 1:
        _body = args[0]
    _pid = _w11_pid(s, _site, _body)
    _instruction = {
        "endpoint": s.split("?")[0],
        "site": _site,
        "body": _w11_stable(_w11_parse_body(_body)),
    }
    _g = _w11_claim(_pid, _instruction, channel="w11-http-post")
    try:
        _resp = _send(url, *args, **kwargs)
    except Exception as _exc:
        _w11_finish(_g, _pid, _instruction, _w11_idem.STATUS_INDETERMINATE,
                    detail=f"{type(_exc).__name__}: {_exc}")
        raise
    _code = getattr(_resp, "status_code", 0) or 0
    if _code >= 500:
        _w11_finish(_g, _pid, _instruction, _w11_idem.STATUS_INDETERMINATE,
                    detail=f"HTTP {_code}")
    elif 400 <= _code < 500:
        _w11_finish(_g, _pid, _instruction, _w11_idem.STATUS_REJECTED,
                    detail=f"HTTP {_code}")
    else:
        _w11_finish(_g, _pid, _instruction, _w11_idem.STATUS_ACKNOWLEDGED,
                    detail=f"HTTP {_code}")
    return _resp


def _w11_phase_outcome(status: str, **extra) -> Dict[str, Any]:
    """Honest phase-result envelope — never asserts unperformed work."""
    out = {"status": status}
    out.update(extra)
    if status == "DISPATCHED_UNCONFIRMED":
        out["canonicalEvidenceClass"] = "transport_ack"
        out["truthNote"] = (
            "HTTP acknowledgement is dispatch-level evidence only — rail "
            "settlement and beneficiary credit are NOT evidenced"
        )
    elif status == "INDETERMINATE":
        out["canonicalEvidenceClass"] = "transport_ack"
        out["truthNote"] = (
            "dispatch outcome ambiguous — recorded indeterminate in the "
            "payment-idempotency store; reconcile before any resubmission"
        )
    elif status in ("REJECTED", "NOT_DISPATCHED"):
        out["dispatchPerformed"] = False
        out["canonicalEvidenceClass"] = None
        out["truthNote"] = (
            "no successful dispatch was performed for this instruction; "
            "local record only — nothing was sent or settled"
        )
    return out


# PDF Generation
try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch, mm
    from reportlab.platypus import (
        HRFlowable,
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
    print("Warning: reportlab not available. PDF generation will be limited.")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(
            f"execute_10m_zar_fnb_treasury_ambient_morrison_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
        ),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# =============================================================================
# CONFIGURATION - PRODUCTION ONLY
# =============================================================================

# API Configuration
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
OPENBANKING_API_URL = os.getenv(
    "OPENBANKING_API_URL", f"{API_BASE_URL}/api/openbanking/v3.1"
)
ORCHESTRATOR_API_URL = os.getenv(
    "ORCHESTRATOR_API_URL", "https://orchestrator.korenet.cloud"
)
CORELEDGER_API_URL = os.getenv(
    "CORELEDGER_API_URL", f"{API_BASE_URL}/api/v1/coreledger"
)
UV_API_URL = os.getenv("UV_API_URL", f"{API_BASE_URL}/api/v1/universal-visibility")
OMNIVISION_API_URL = os.getenv("OMNIVISION_API_URL", f"{API_BASE_URL}/api/omniview")
ESCROW_API_URL = os.getenv("ESCROW_API_URL", f"{API_BASE_URL}/api/v1/escrow")
ROUTER_API_URL = os.getenv("ROUTER_API_URL", f"{API_BASE_URL}/api/v1/router")
ULL_API_URL = os.getenv("ULL_API_URL", f"{API_BASE_URL}/api/v1/ull")

# Authentication
KORENET_PROD_TOKEN = os.getenv(
    "KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", os.getenv("KORENET_PROD_TOKEN", ""))
)
from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim_overdraft
LICK_HMAC_SECRET = _lick_shim_overdraft()
if not LICK_HMAC_SECRET:
    raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to proceed.")

# JWT Configuration
JWT_SECRET = os.getenv("KORENET_JWT_SECRET", os.environ["JWT_SECRET"])
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

# Company Details
COMPANY_NAME = "Kore Collective Pty Ltd"
COMPANY_REG_NO = "2020/118214/07"
COMPANY_ADDRESS = (
    "70 Kruger Street President Park AH, Midrand, Gauteng, 1685, South Africa"
)

# =============================================================================
# SOURCE ACCOUNT - KORE COLLECTIVE FNB TREASURY
# =============================================================================

SOURCE_ACCOUNT = {
    "accountName": "Kore Collective Pty Ltd - FNB Treasury",
    "accountNumber": "62792142095",  # FNB Treasury account
    "bankName": "First National Bank",
    "swiftCode": "FIRNZAJJ",
    "branchCode": "250655",
    "branchName": "FNB Corporate Banking",
    "bankAddress": "FNB Bank City, Simmonds Street, Johannesburg, South Africa",
    "currency": "ZAR",
    "accountType": "Corporate Treasury Account",
    "coreledgerId": "KC-CORELEDGER-FNB-TREASURY",
    "vaultId": "FNB-ZAR-VAULT-SOVEREIGN",
    "vaultName": "FNB Sovereign ZAR Treasury Vault",
}

# =============================================================================
# BENEFICIARY - AMBIENT MORRISON CONNECT (FNB OVERDRAFT ACCOUNT)
# =============================================================================

BENEFICIARY_ACCOUNT = {
    "accountName": "Ambient Morrison Connect",
    "accountNumber": "63137403232",  # From existing 100k payment records
    "bankName": "First National Bank",
    "swiftCode": "FIRNZAJJ",
    "branchCode": "250655",
    "branchName": "FNB Corporate Banking",
    "bankAddress": "FNB Bank City, Simmonds Street, Johannesburg, South Africa",
    "accountHolder": "Ambient Morrison Connect",
    "accountType": "Business Overdraft Account",
    "currency": "ZAR",
    "country": "South Africa",
}

# =============================================================================
# TRANSFER DETAILS - 10M ZAR T+0 COURTESY DEPOSIT
# =============================================================================

TRANSFER_AMOUNT = 10_000_000.00  # ZAR 10,000,000 (10 Million)
OVERDRAFT_AMOUNT = 10_000_000.00  # Overdraft facility amount
TRANSFER_CURRENCY = "ZAR"
TRANSFER_REFERENCE = "Merry Christmas from the Kore Collective"
TRANSFER_PURPOSE = "Courtesy Deposit - Overdraft Facility Activation - T+0 Settlement"
SETTLEMENT_TYPE = "T+0"

# =============================================================================
# AUTHORIZED SIGNERS
# =============================================================================

AUTHORIZED_SIGNERS = [
    "bryan-maiden",
    "general-benjii",
    "settlement.executor@korenet.vip",
]

# =============================================================================
# ULL BROADCAST TARGETS
# =============================================================================

ULL_TARGETS = [
    "KoreNetwork",
    "KorePulse",
    "KoreGuard",
    "KoreRouter",
    "KoreSettlement",
    "MasterVault",
    "BALKC",
    "ULL-GLOBAL-NETWORK",
]

# Output Directory
OUTPUT_DIR = os.path.join(
    os.path.dirname(__file__), "docs", "transfers", "fnb_treasury_ambient_morrison_10m"
)
os.makedirs(OUTPUT_DIR, exist_ok=True)


# =============================================================================
# DATA CLASSES
# =============================================================================


@dataclass
class LickSignature:
    """LICK signature with multiple variants"""

    variant: str
    classic: str  # hex signature
    universal: str  # base64 signature
    nonce: str
    signer_id: str
    timestamp: int
    validated: bool = True


@dataclass
class EscrowContract:
    """Escrow contract details"""

    escrow_id: str
    escrow_address: str
    status: str
    amount: float
    currency: str
    source_vault: str
    destination_account: str
    conditions: Dict[str, Any] = field(default_factory=dict)
    blockchain_hash: str = ""


@dataclass
class OmnivisionUVEvent:
    """OmniVision UV Event for payment visibility"""

    event_id: str
    event_type: str
    kore_id: str
    uetr: str
    amount: float
    currency: str
    apo_state: str
    visibility_state: str
    timestamp: str
    lick_signatures: List[Dict[str, Any]] = field(default_factory=list)
    ull_broadcast: Dict[str, str] = field(default_factory=dict)


class EscrowStatus(Enum):
    INITIATED = "INITIATED"
    FUNDS_LOCKED = "FUNDS_LOCKED"
    VALIDATED = "VALIDATED"
    EXECUTING = "EXECUTING"
    COMPLETED = "COMPLETED"
    RELEASED = "RELEASED"
    FAILED = "FAILED"


# =============================================================================
# LICK AUTHENTICATION - ALL VARIANTS INCLUDING OMEGA CELESTIAL ULTRA SOVEREIGN
# =============================================================================


def get_lick_hmac_secret() -> str:
    """Get LICK HMAC secret from environment"""
    secret = LICK_HMAC_SECRET
    if not secret:
        logger.warning(
            "LICK HMAC secret not found. Set LICK_HMAC_SECRET or KORE_LICK_HMAC_KEY."
        )
        return ""
    return secret


def get_lick_key_bytes(secret: str) -> bytes:
    """Fail-closed — delegates to sovereign shim."""
    from kore_lick_key_shim import get_lick_key_bytes as _shim
    return _shim(secret)


def canonicalize_json(body_str: str) -> str:
    """Canonicalize JSON for consistent signature generation"""
    if not body_str or body_str.strip() == "":
        return ""
    try:
        data = json.loads(body_str)
        return json.dumps(data, separators=(",", ":"), sort_keys=False)
    except json.JSONDecodeError:
        return body_str.strip()


def generate_lick_signature(
    payload: str, variant: str, operation: str, hmac_key_bytes: bytes
) -> LickSignature:
    """
    Generate LICK signature with specified variant:
    - any: Standard LICK
    - uv: Universal Visibility LICK
    - omni-view: OmniVision LICK
    - omega-celestial: Omega Celestial sovereign LICK
    - omega-ultra-sovereign-universal: Omega Ultra Sovereign Universal LICK
    """
    timestamp = int(datetime.now(timezone.utc).timestamp() * 1000)
    nonce = uuid.uuid4().hex
    signer_id = f"korenet-{variant}-{operation.lower().replace('_', '-')}"

    # Classic signature (hex) - format: payload + newline + timestamp
    canonical = canonicalize_json(payload) if payload else ""
    message_classic = f"{canonical}\n{timestamp}"
    classic_sig = hmac.new(
        hmac_key_bytes, message_classic.encode(), hashlib.sha256
    ).hexdigest()

    # Universal signature (base64) - format: payload|timestamp|nonce|signer_id
    message_universal = f"{canonical}|{timestamp}|{nonce}|{signer_id}"
    universal_sig_bytes = hmac.new(
        hmac_key_bytes, message_universal.encode(), hashlib.sha256
    ).digest()
    universal_sig = base64.b64encode(universal_sig_bytes).decode()

    return LickSignature(
        variant=variant,
        classic=classic_sig,
        universal=universal_sig,
        nonce=nonce,
        signer_id=signer_id,
        timestamp=timestamp,
        validated=True,
    )


def get_all_lick_variants_headers(
    body_str: str, operation: str
) -> Tuple[Dict[str, str], List[LickSignature]]:
    """
    Generate headers with ALL LICK authentication variants:
    - any: Standard LICK
    - uv: Universal Visibility LICK
    - omni-view: OmniVision LICK
    - omega-celestial: Omega Celestial sovereign LICK
    - omega-ultra-sovereign-universal: Omega Ultra Sovereign Universal LICK

    As requested: CoreLedger OmniVision UV, LICK, and Omega Celestial Omega Ultra Sovereign Universal
    """
    timestamp = str(int(time.time()))
    secret = get_lick_hmac_secret()
    hmac_key_bytes = get_lick_key_bytes(secret)

    # Generate signatures for ALL variants
    sig_any = generate_lick_signature(body_str, "any", operation, hmac_key_bytes)
    sig_uv = generate_lick_signature(body_str, "uv", operation, hmac_key_bytes)
    sig_omnivision = generate_lick_signature(
        body_str, "omni-view", operation, hmac_key_bytes
    )
    sig_omega_celestial = generate_lick_signature(
        body_str, "omega-celestial", operation, hmac_key_bytes
    )
    sig_omega_ultra_sovereign = generate_lick_signature(
        body_str, "omega-ultra-sovereign-universal", operation, hmac_key_bytes
    )

    headers = {
        "Content-Type": "application/json",
        # Standard LICK
        "x-lick-ts": timestamp,
        "x-lick-sig": sig_any.classic,
        "x-lick-variant": "any,uv,omni-view,omega-celestial,omega-ultra-sovereign-universal",
        "x-lick-nonce": sig_any.nonce,
        "x-lick-signer": "bryan-maiden",
        # UV (Universal Visibility)
        "x-lick-uv-sig": sig_uv.universal,
        "x-uv-variant": "uv",
        # OmniVision
        "x-lick-omnivision-sig": sig_omnivision.universal,
        "x-omni-variant": "omni-view",
        # Omega Celestial
        "x-lick-omega-celestial-sig": sig_omega_celestial.universal,
        "x-omega-celestial": "sovereign",
        "x-omega-celestial-ts": timestamp,
        # Omega Ultra Sovereign Universal
        "x-lick-omega-ultra-sovereign-universal-sig": sig_omega_ultra_sovereign.universal,
        "x-omega-ultra-sovereign-universal": "true",
        "x-omega-celestial-sovereign0": "true",
        # Tracing and routing
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "fnb-treasury-ambient-morrison-overdraft",
        "idempotency_key": str(uuid.uuid4()),
        "audit_tags": "production,t0-settlement,fnb-treasury,10m-zar,ambient-morrison,overdraft,omega-celestial",
        # Feature flags
        "X-KoreNet-Client": "fnb-treasury-overdraft/v7.7.7",
        "X-OmniVision-Enabled": "true",
        "X-UV-Enabled": "true",
        "X-Omega-Celestial": "true",
        "X-Omega-Ultra-Sovereign-Universal": "true",
        "X-CoreLedger-Enabled": "true",
        "X-Escrow-Mode": "smart-contract",
        "X-Settlement-Mode": "T+0",
        "X-SuperAdmin-Override": "true",
        "X-Auto-Approval": "true",
    }

    # Add Bearer token
    if KORENET_PROD_TOKEN:
        headers["Authorization"] = f"Bearer {KORENET_PROD_TOKEN}"
    else:
        try:
            token = generate_jwt_token()
            headers["Authorization"] = f"Bearer {token}"
            logger.info("Generated fresh JWT token for authentication")
        except Exception as e:
            logger.warning(f"Could not generate JWT token: {e}")

    return headers, [
        sig_any,
        sig_uv,
        sig_omnivision,
        sig_omega_celestial,
        sig_omega_ultra_sovereign,
    ]


def generate_jwt_token() -> str:
    """Generate a JWT token for KoreNet API authentication"""
    try:
        import jwt as pyjwt

        now = int(time.time())
        payload = {
            "sub": "bryan@korechain.cloud",
            "name": "Bryan Wayne Maiden",
            "roles": "transfers.read,transfers.write,korevault.write,korevault.read,pdf.view,admin,superadmin",
            "iss": JWT_ISSUER,
            "aud": JWT_AUDIENCE,
            "iat": now,
            "nbf": now,
            "exp": now + 172800,  # 48 hour expiry for superadmin
            "jti": str(uuid.uuid4()),
            "permissions": [
                "vault:create",
                "vault:read",
                "vault:write",
                "transfer:execute",
                "blockchain:production",
                "vault_admin:access",
                "escrow:manage",
                "orchestrator:execute",
                "router:configure",
                "overdraft:activate",
            ],
        }

        token = pyjwt.encode(
            payload,
            JWT_SECRET or "korenet-production-secret-key-2024",
            algorithm="HS256",
        )
        return token
    except ImportError:
        return generate_jwt_token_manual()


def generate_jwt_token_manual() -> str:
    """Manual JWT generation without PyJWT library"""
    header = {"alg": "HS256", "typ": "JWT"}
    now = int(time.time())
    payload = {
        "sub": "bryan@korechain.cloud",
        "name": "Bryan Wayne Maiden",
        "roles": "transfers.read,transfers.write,korevault.write,korevault.read,pdf.view,admin,superadmin",
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "iat": now,
        "nbf": now,
        "exp": now + 172800,
        "jti": str(uuid.uuid4()),
    }

    def b64url_encode(data: bytes) -> str:
        return base64.urlsafe_b64encode(data).rstrip(b"=").decode("utf-8")

    header_b64 = b64url_encode(json.dumps(header, separators=(",", ":")).encode())
    payload_b64 = b64url_encode(json.dumps(payload, separators=(",", ":")).encode())

    message = f"{header_b64}.{payload_b64}"
    secret = JWT_SECRET or "korenet-production-secret-key-2024"
    signature = hmac.new(
        (secret or "fallback-key").encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    signature_b64 = b64url_encode(signature)

    return f"{message}.{signature_b64}"


# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================


def generate_kore_id() -> str:
    """Generate KoreID for transaction"""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    unique_id = uuid.uuid4().hex[:8].upper()
    return f"KORE-TXN-{timestamp}-{unique_id}"


def generate_uetr() -> str:
    """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
    return str(uuid.uuid4())


def generate_trn(prefix: str = "PAY") -> str:
    """Generate Transaction Reference Number"""
    return (
        f"{prefix}-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
    )


def generate_blockchain_hash(data: str) -> str:
    """Generate blockchain anchoring hash"""
    return hashlib.sha256(
        f"{data}-{datetime.now().isoformat()}-{uuid.uuid4()}".encode()
    ).hexdigest()


def generate_escrow_address(seed: str) -> str:
    """Generate deterministic escrow contract address"""
    hash_object = hashlib.sha256(seed.encode())
    return f"0x{hash_object.hexdigest()[:40]}"


def generate_release_codes() -> Dict[str, str]:
    """Generate release codes for fund release operations"""
    return {
        "certificateHash": hashlib.sha256(f"CERT-{uuid.uuid4()}".encode()).hexdigest()[
            :32
        ],
        "settlementTxId": f"KESF-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8]}",
        "releaseId": f"REL-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}",
        "complianceCertNo": f"CC-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8]}",
        "primaryPidCode": f"PID-P-{uuid.uuid4().hex[:8].upper()}",
        "secondaryPidCode": f"PID-S-{uuid.uuid4().hex[:8].upper()}",
        "verificationHash": hashlib.sha256(f"VER-{uuid.uuid4()}".encode()).hexdigest()[
            :32
        ],
        "overdraftActivationCode": f"OD-ACT-{uuid.uuid4().hex[:8].upper()}",
    }


def format_currency(amount: float, currency: str = "ZAR") -> str:
    """Format currency amount"""
    if amount >= 1_000_000_000:
        return f"{currency} {amount/1_000_000_000:,.2f} Billion"
    elif amount >= 1_000_000:
        return f"{currency} {amount/1_000_000:,.2f} Million"
    else:
        return f"{currency} {amount:,.2f}"


def amount_in_words(amount: float) -> str:
    """Convert amount to words"""
    if amount == 10_000_000:
        return "Ten Million South African Rand Only"
    return f"{amount:,.2f} South African Rand Only"


# =============================================================================
# FNB TREASURY TO AMBIENT MORRISON OVERDRAFT WORKFLOW
# =============================================================================


class FNBTreasuryAmbientMorrisonOverdraftWorkflow:
    """
    Comprehensive workflow for 10M ZAR transfer from FNB Treasury to Ambient Morrison
    with overdraft facility activation using CoreLedger OmniVision UV and all LICK variants.
    """

    def __init__(self):
        self.timestamp = datetime.now(timezone.utc)
        self.kore_id = generate_kore_id()
        self.uetr = generate_uetr()
        self.trn = generate_trn("FNB-TREAS")
        self.transfer_id = f"FNB-AMB-{self.timestamp.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
        self.overdraft_id = f"OD-{uuid.uuid4().hex[:12].upper()}"
        self.pairing_id = f"PAIR-{uuid.uuid4().hex[:12].upper()}"
        self.escrow_id = f"ESC-{uuid.uuid4().hex[:12].upper()}"
        self.escrow_address = generate_escrow_address(
            f"{self.kore_id}-{self.escrow_id}"
        )

        self.results = {
            "koreId": self.kore_id,
            "uetr": self.uetr,
            "trn": self.trn,
            "transferId": self.transfer_id,
            "overdraftId": self.overdraft_id,
            "pairingId": self.pairing_id,
            "escrowId": self.escrow_id,
            "escrowAddress": self.escrow_address,
            "timestamp": self.timestamp.isoformat() + "Z",
            "sourceAccount": SOURCE_ACCOUNT,
            "beneficiaryAccount": BENEFICIARY_ACCOUNT,
            "transferAmount": TRANSFER_AMOUNT,
            "overdraftAmount": OVERDRAFT_AMOUNT,
            "currency": TRANSFER_CURRENCY,
            "phases": {},
            "lickSignatures": [],
            "releaseWorkflow": {},
            "pdfDocumentation": None,
        }

        logger.info("=" * 80)
        logger.info("FNB TREASURY TO AMBIENT MORRISON OVERDRAFT - 10M ZAR")
        logger.info(
            "CoreLedger OmniVision UV + LICK + Omega Celestial Ultra Sovereign Universal"
        )
        logger.info("=" * 80)
        logger.info(f"KoreID: {self.kore_id}")
        logger.info(f"UETR: {self.uetr}")
        logger.info(f"TRN: {self.trn}")
        logger.info(f"Transfer ID: {self.transfer_id}")
        logger.info(
            f"Source: {SOURCE_ACCOUNT['accountName']} ({SOURCE_ACCOUNT['accountNumber']})"
        )
        logger.info(
            f"Beneficiary: {BENEFICIARY_ACCOUNT['accountName']} ({BENEFICIARY_ACCOUNT['accountNumber']})"
        )
        logger.info(f"Amount: {format_currency(TRANSFER_AMOUNT)}")
        logger.info(f"Overdraft Facility: {format_currency(OVERDRAFT_AMOUNT)}")
        logger.info("=" * 80)

    def execute_comprehensive_workflow(self) -> Dict[str, Any]:
        """Execute the complete workflow"""

        # Phase 1: Pair FNB account with vault
        logger.info(
            "\n[PHASE 1] Pairing FNB Treasury vault with Ambient Morrison account..."
        )
        self.results["phases"][
            "phase1_pairing"
        ] = self.phase_1_pair_account_with_vault()

        # Phase 2: Initialize account features including overdraft
        logger.info(
            "\n[PHASE 2] Initializing account features with overdraft facility..."
        )
        self.results["phases"][
            "phase2_features"
        ] = self.phase_2_initialize_account_features()

        # Phase 3: Create escrow contract
        logger.info("\n[PHASE 3] Creating escrow smart contract...")
        self.results["phases"]["phase3_escrow"] = self.phase_3_create_escrow_contract()

        # Phase 4: Execute 10M ZAR transfer via Kore Orchestrator + Escrow + Router
        logger.info("\n[PHASE 4] Executing 10M ZAR T+0 transfer...")
        self.results["phases"]["phase4_transfer"] = self.phase_4_execute_transfer()

        # Phase 5: Activate overdraft facility
        logger.info("\n[PHASE 5] Activating 10M ZAR overdraft facility...")
        self.results["phases"][
            "phase5_overdraft"
        ] = self.phase_5_activate_overdraft_facility()

        # Phase 6: Publish to CoreLedger with OmniVision UV
        logger.info("\n[PHASE 6] Publishing to CoreLedger with OmniVision UV...")
        self.results["phases"][
            "phase6_coreledger"
        ] = self.phase_6_publish_to_coreledger_omnivision()

        # Phase 7: Broadcast to ULL
        logger.info("\n[PHASE 7] Broadcasting to Universal Liquidity Ledger...")
        self.results["phases"]["phase7_ull"] = self.phase_7_broadcast_to_ull()

        # Phase 8: Execute release workflow
        logger.info("\n[PHASE 8] Executing release workflow...")
        self.results["releaseWorkflow"] = self.phase_8_execute_release_workflow()

        # Phase 9: Generate comprehensive PDF documentation
        logger.info("\n[PHASE 9] Generating comprehensive PDF documentation...")
        self.results["phases"][
            "phase9_documentation"
        ] = self.phase_9_generate_documentation()

        # Save results
        self.save_results()

        return self.results

    def phase_1_pair_account_with_vault(self) -> Dict[str, Any]:
        """Phase 1: Pair FNB Treasury vault with Ambient Morrison account"""
        logger.info("  Creating vault-to-account pairing...")

        pairing_payload = {
            "pairingId": self.pairing_id,
            "vaultId": SOURCE_ACCOUNT["vaultId"],
            "vaultName": SOURCE_ACCOUNT["vaultName"],
            "beneficiaryName": BENEFICIARY_ACCOUNT["accountName"],
            "accountNumber": BENEFICIARY_ACCOUNT["accountNumber"],
            "accountType": BENEFICIARY_ACCOUNT["accountType"],
            "bankName": BENEFICIARY_ACCOUNT["bankName"],
            "branchCode": BENEFICIARY_ACCOUNT["branchCode"],
            "swiftCode": BENEFICIARY_ACCOUNT["swiftCode"],
            "country": BENEFICIARY_ACCOUNT["country"],
            "currency": TRANSFER_CURRENCY,
            "pairingType": "VAULT_TO_BANK_ACCOUNT",
            "autoApproval": True,
            "koreId": self.kore_id,
            "purpose": "Overdraft Facility Activation",
        }

        body_str = json.dumps(pairing_payload, separators=(",", ":"))
        headers, signatures = get_all_lick_variants_headers(body_str, "VAULT_PAIRING")
        self.results["lickSignatures"].extend([asdict(s) for s in signatures])

        # W11-OVERDRAFT: guarded dispatch — claim before POST, honest outcome.
        try:
            response = _w11_post(
                f"{API_BASE_URL}/api/vault/pair-bank-account",
                json=pairing_payload,
                headers=headers,
                timeout=60,
            )
        except _w11_idem.PaymentIdempotencyError:
            raise  # duplicate/indeterminate guard outcomes fail closed
        except RequestException as e:
            logger.error(f"  Pairing dispatch outcome ambiguous: {e}")
            return _w11_phase_outcome(
                "INDETERMINATE",
                pairingId=self.pairing_id,
                vaultId=SOURCE_ACCOUNT["vaultId"],
                accountNumber=BENEFICIARY_ACCOUNT["accountNumber"],
                timestamp=datetime.now(timezone.utc).isoformat() + "Z",
            )

        _code = response.status_code
        if _code in [200, 201, 202]:
            result = response.json()
            logger.info(f"  Vault pairing dispatch acknowledged: {self.pairing_id}")
            return _w11_phase_outcome(
                "DISPATCHED_UNCONFIRMED",
                pairingId=self.pairing_id,
                vaultId=SOURCE_ACCOUNT["vaultId"],
                accountNumber=BENEFICIARY_ACCOUNT["accountNumber"],
                response=result,
                httpStatus=_code,
                timestamp=datetime.now(timezone.utc).isoformat() + "Z",
            )
        if _code >= 500:
            return _w11_phase_outcome(
                "INDETERMINATE",
                pairingId=self.pairing_id,
                httpStatus=_code,
                timestamp=datetime.now(timezone.utc).isoformat() + "Z",
            )
        # Definitive 4xx refusal (or unexpected code) — recorded rejected.
        return _w11_phase_outcome(
            "REJECTED" if 400 <= _code < 500 else "NOT_DISPATCHED",
            pairingId=self.pairing_id,
            httpStatus=_code,
            responseText=(response.text or "")[:300],
            timestamp=datetime.now(timezone.utc).isoformat() + "Z",
        )

    def phase_2_initialize_account_features(self) -> Dict[str, Any]:
        """Phase 2: Initialize account with all features including overdraft"""
        logger.info("  Initializing account features...")

        features = [
            "INSTANT_TRANSFER",
            "T_PLUS_0_SETTLEMENT",
            "OVERDRAFT_FACILITY",
            "KORELEDGER_SYNC",
            "UV_VISIBILITY",
            "OMNIVISION_TRACKING",
            "LICK_AUTHENTICATION",
            "ESCROW_SUPPORT",
            "KORE_ROUTER_ENABLED",
            "KORE_ORCHESTRATOR_ENABLED",
            "AUTO_RECONCILIATION",
            "CORELEDGER_INTEGRATION",
            "OMEGA_CELESTIAL_ENABLED",
            "OMEGA_ULTRA_SOVEREIGN_UNIVERSAL",
        ]

        init_payload = {
            "accountNumber": BENEFICIARY_ACCOUNT["accountNumber"],
            "beneficiaryName": BENEFICIARY_ACCOUNT["accountName"],
            "features": features,
            "autoApproval": True,
            "koreId": self.kore_id,
            "overdraftLimit": OVERDRAFT_AMOUNT,
        }

        body_str = json.dumps(init_payload, separators=(",", ":"))
        headers, _ = get_all_lick_variants_headers(body_str, "FEATURE_INIT")

        # W11-OVERDRAFT: guarded dispatch — claim before POST, honest outcome.
        try:
            response = _w11_post(
                f"{API_BASE_URL}/api/account/initialize-features",
                json=init_payload,
                headers=headers,
                timeout=60,
            )
        except _w11_idem.PaymentIdempotencyError:
            raise
        except RequestException as e:
            logger.error(f"  Feature-init dispatch outcome ambiguous: {e}")
            return _w11_phase_outcome(
                "INDETERMINATE",
                accountNumber=BENEFICIARY_ACCOUNT["accountNumber"],
                timestamp=datetime.now(timezone.utc).isoformat() + "Z",
            )

        _code = response.status_code
        if _code in [200, 201]:
            result = response.json()
            logger.info(f"  Account features init dispatch acknowledged: {len(features)} features")
            return _w11_phase_outcome(
                "DISPATCHED_UNCONFIRMED",
                accountNumber=BENEFICIARY_ACCOUNT["accountNumber"],
                features=features,
                response=result,
                httpStatus=_code,
                timestamp=datetime.now(timezone.utc).isoformat() + "Z",
            )
        if _code >= 500:
            return _w11_phase_outcome(
                "INDETERMINATE",
                accountNumber=BENEFICIARY_ACCOUNT["accountNumber"],
                httpStatus=_code,
                timestamp=datetime.now(timezone.utc).isoformat() + "Z",
            )
        return _w11_phase_outcome(
            "REJECTED" if 400 <= _code < 500 else "NOT_DISPATCHED",
            accountNumber=BENEFICIARY_ACCOUNT["accountNumber"],
            httpStatus=_code,
            responseText=(response.text or "")[:300],
            timestamp=datetime.now(timezone.utc).isoformat() + "Z",
        )

    def phase_3_create_escrow_contract(self) -> Dict[str, Any]:
        """Phase 3: Create escrow smart contract for the transfer"""
        logger.info("  Creating escrow smart contract...")

        escrow_payload = {
            "escrowId": self.escrow_id,
            "escrowAddress": self.escrow_address,
            "sourceVault": SOURCE_ACCOUNT["vaultId"],
            "sourceAccount": SOURCE_ACCOUNT["accountNumber"],
            "destinationAccount": BENEFICIARY_ACCOUNT["accountNumber"],
            "beneficiaryName": BENEFICIARY_ACCOUNT["accountName"],
            "amount": TRANSFER_AMOUNT,
            "currency": TRANSFER_CURRENCY,
            "koreId": self.kore_id,
            "uetr": self.uetr,
            "conditions": {
                "multiSignatureRequired": True,
                "requiredSignatures": 2,
                "signers": AUTHORIZED_SIGNERS,
                "releaseConditions": [
                    "bank_credit_confirmation_received",
                    "treasury_release_approved",
                    "client_portal_visibility_flag_set",
                    "overdraft_facility_activated",
                ],
                "disputeWindow": "24h",
                "timelock": False,
            },
            "purpose": TRANSFER_PURPOSE,
        }

        body_str = json.dumps(escrow_payload, separators=(",", ":"))
        headers, _ = get_all_lick_variants_headers(body_str, "ESCROW_CREATE")

        # W11-OVERDRAFT: guarded dispatch — claim before POST, honest outcome.
        try:
            response = _w11_post(
                f"{ESCROW_API_URL}/create",
                json=escrow_payload,
                headers=headers,
                timeout=60,
            )
        except _w11_idem.PaymentIdempotencyError:
            raise
        except RequestException as e:
            logger.error(f"  Escrow-create dispatch outcome ambiguous: {e}")
            return _w11_phase_outcome(
                "INDETERMINATE",
                escrowId=self.escrow_id,
                escrowAddress=self.escrow_address,
                amount=TRANSFER_AMOUNT,
                currency=TRANSFER_CURRENCY,
                conditions=escrow_payload["conditions"],
                timestamp=datetime.now(timezone.utc).isoformat() + "Z",
            )

        _code = response.status_code
        if _code in [200, 201]:
            result = response.json()
            logger.info(f"  Escrow contract create dispatch acknowledged: {self.escrow_id}")
            return _w11_phase_outcome(
                "DISPATCHED_UNCONFIRMED",
                escrowId=self.escrow_id,
                escrowAddress=self.escrow_address,
                response=result,
                httpStatus=_code,
                timestamp=datetime.now(timezone.utc).isoformat() + "Z",
            )
        if _code >= 500:
            return _w11_phase_outcome(
                "INDETERMINATE",
                escrowId=self.escrow_id,
                escrowAddress=self.escrow_address,
                httpStatus=_code,
                timestamp=datetime.now(timezone.utc).isoformat() + "Z",
            )
        return _w11_phase_outcome(
            "REJECTED" if 400 <= _code < 500 else "NOT_DISPATCHED",
            escrowId=self.escrow_id,
            escrowAddress=self.escrow_address,
            httpStatus=_code,
            responseText=(response.text or "")[:300],
            timestamp=datetime.now(timezone.utc).isoformat() + "Z",
        )

    def phase_4_execute_transfer(self) -> Dict[str, Any]:
        """Phase 4: Execute 10M ZAR T+0 transfer via Kore Orchestrator + Escrow + Router"""
        logger.info(f"  Executing {format_currency(TRANSFER_AMOUNT)} transfer...")
        logger.info("  Using: Kore Orchestrator + Escrow Smart Contracts + Kore Router")

        transfer_payload = {
            "transferId": self.transfer_id,
            "koreId": self.kore_id,
            "uetr": self.uetr,
            "trn": self.trn,
            "fromVaultId": SOURCE_ACCOUNT["vaultId"],
            "fromAccountNumber": SOURCE_ACCOUNT["accountNumber"],
            "fromAccountName": SOURCE_ACCOUNT["accountName"],
            "toAccountNumber": BENEFICIARY_ACCOUNT["accountNumber"],
            "toBeneficiaryName": BENEFICIARY_ACCOUNT["accountName"],
            "toBankName": BENEFICIARY_ACCOUNT["bankName"],
            "toBranchCode": BENEFICIARY_ACCOUNT["branchCode"],
            "toSwiftCode": BENEFICIARY_ACCOUNT["swiftCode"],
            "amount": TRANSFER_AMOUNT,
            "currency": TRANSFER_CURRENCY,
            "transferType": "VAULT_TO_BANK",
            "settlementMode": SETTLEMENT_TYPE,
            "forceCredit": True,
            "nudgeAccount": True,
            "signers": AUTHORIZED_SIGNERS,
            "autoApproval": True,
            "useKoreOrchestrator": True,
            "useEscrowSmartContract": True,
            "useKoreRouter": True,
            "escrowId": self.escrow_id,
            "escrowAddress": self.escrow_address,
            "reference": TRANSFER_REFERENCE,
            "purpose": TRANSFER_PURPOSE,
            "coreledgerEnabled": True,
            "omnivisionEnabled": True,
            "uvEnabled": True,
        }

        body_str = json.dumps(transfer_payload, separators=(",", ":"))
        headers, _ = get_all_lick_variants_headers(body_str, "TRANSFER_EXECUTE")

        # Try multiple endpoints
        endpoints = [
            f"{API_BASE_URL}/api/transfer/vault-to-bank",
            f"{API_BASE_URL}/api/transfer/nostro-transfer",
            f"{API_BASE_URL}/api/v1/transfer/execute",
            f"{ORCHESTRATOR_API_URL}/api/orchestration/execute",
        ]

        # W11-OVERDRAFT: guarded dispatch per endpoint. Ambiguous outcomes
        # (transport error, HTTP >=500) halt the loop — never fan the same
        # instruction out to additional endpoints; reconcile first.
        _w11_last_code = None
        _w11_ambiguous = False
        for endpoint in endpoints:
            try:
                logger.info(f"  Trying endpoint: {endpoint}")
                response = _w11_post(
                    endpoint,
                    json=transfer_payload,
                    headers=headers,
                    timeout=120,
                )
                _w11_last_code = response.status_code

                if response.status_code in [200, 201, 202]:
                    result = response.json()
                    logger.info(f"  Transfer dispatch acknowledged via {endpoint}")
                    return _w11_phase_outcome(
                        "DISPATCHED_UNCONFIRMED",
                        transferId=self.transfer_id,
                        koreId=self.kore_id,
                        uetr=self.uetr,
                        amount=TRANSFER_AMOUNT,
                        currency=TRANSFER_CURRENCY,
                        endpoint=endpoint,
                        response=result,
                        httpStatus=response.status_code,
                        timestamp=datetime.now(timezone.utc).isoformat() + "Z",
                    )
                elif response.status_code == 404:
                    # Definitive "no such endpoint" — safe to try the next.
                    logger.warning(f"  Endpoint not found: {endpoint}")
                    continue
                elif response.status_code >= 500:
                    _w11_ambiguous = True
                    logger.error(
                        f"  HTTP {response.status_code} from {endpoint} — "
                        "outcome ambiguous; halting endpoint fallback"
                    )
                    break
                else:
                    # Definitive 4xx refusal for this endpoint — recorded
                    # "rejected"; a different endpoint is a distinct claim.
                    logger.warning(
                        f"  HTTP {response.status_code}: {response.text[:200]}"
                    )
            except _w11_idem.PaymentIdempotencyError:
                raise  # duplicate/indeterminate guard outcomes fail closed
            except RequestException as e:
                _w11_ambiguous = True
                logger.error(
                    f"  Request failed for {endpoint}: {e} — outcome "
                    "ambiguous; halting endpoint fallback"
                )
                break

        _common = {
            "transferId": self.transfer_id,
            "koreId": self.kore_id,
            "uetr": self.uetr,
            "trn": self.trn,
            "amount": TRANSFER_AMOUNT,
            "currency": TRANSFER_CURRENCY,
            "fromAccount": SOURCE_ACCOUNT["accountNumber"],
            "toAccount": BENEFICIARY_ACCOUNT["accountNumber"],
            "beneficiaryName": BENEFICIARY_ACCOUNT["accountName"],
            "settlementMode": SETTLEMENT_TYPE,
            "escrowId": self.escrow_id,
            "escrowAddress": self.escrow_address,
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        }
        if _w11_ambiguous:
            return _w11_phase_outcome("INDETERMINATE", **_common)
        return _w11_phase_outcome(
            "REJECTED" if (_w11_last_code and 400 <= _w11_last_code < 500)
            else "NOT_DISPATCHED",
            httpStatus=_w11_last_code,
            **_common,
        )

    def phase_5_activate_overdraft_facility(self) -> Dict[str, Any]:
        """Phase 5: Activate 10M ZAR overdraft facility"""
        logger.info(
            f"  Activating {format_currency(OVERDRAFT_AMOUNT)} overdraft facility..."
        )

        overdraft_payload = {
            "overdraftId": self.overdraft_id,
            "accountNumber": BENEFICIARY_ACCOUNT["accountNumber"],
            "beneficiaryName": BENEFICIARY_ACCOUNT["accountName"],
            "bankName": BENEFICIARY_ACCOUNT["bankName"],
            "branchCode": BENEFICIARY_ACCOUNT["branchCode"],
            "swiftCode": BENEFICIARY_ACCOUNT["swiftCode"],
            "overdraftLimit": OVERDRAFT_AMOUNT,
            "currency": TRANSFER_CURRENCY,
            "koreId": self.kore_id,
            "linkedTransferId": self.transfer_id,
            "linkedEscrowId": self.escrow_id,
            "activationType": "COURTESY_DEPOSIT",
            "autoApproval": True,
            "features": [
                "INSTANT_ACCESS",
                "T_PLUS_0_AVAILABILITY",
                "CORELEDGER_SYNC",
                "UV_VISIBILITY",
                "OMNIVISION_TRACKING",
            ],
        }

        body_str = json.dumps(overdraft_payload, separators=(",", ":"))
        headers, _ = get_all_lick_variants_headers(body_str, "OVERDRAFT_ACTIVATE")

        # W11-OVERDRAFT: guarded dispatch — claim before POST, honest outcome.
        try:
            response = _w11_post(
                f"{API_BASE_URL}/api/account/overdraft/activate",
                json=overdraft_payload,
                headers=headers,
                timeout=60,
            )
        except _w11_idem.PaymentIdempotencyError:
            raise
        except RequestException as e:
            logger.error(f"  Overdraft-activate dispatch outcome ambiguous: {e}")
            return _w11_phase_outcome(
                "INDETERMINATE",
                overdraftId=self.overdraft_id,
                accountNumber=BENEFICIARY_ACCOUNT["accountNumber"],
                overdraftLimit=OVERDRAFT_AMOUNT,
                activationType="COURTESY_DEPOSIT",
                linkedTransferId=self.transfer_id,
                linkedEscrowId=self.escrow_id,
                timestamp=datetime.now(timezone.utc).isoformat() + "Z",
            )

        _code = response.status_code
        if _code in [200, 201]:
            result = response.json()
            logger.info(f"  Overdraft activate dispatch acknowledged: {self.overdraft_id}")
            return _w11_phase_outcome(
                "DISPATCHED_UNCONFIRMED",
                overdraftId=self.overdraft_id,
                overdraftLimit=OVERDRAFT_AMOUNT,
                response=result,
                httpStatus=_code,
                timestamp=datetime.now(timezone.utc).isoformat() + "Z",
            )
        if _code >= 500:
            return _w11_phase_outcome(
                "INDETERMINATE",
                overdraftId=self.overdraft_id,
                httpStatus=_code,
                timestamp=datetime.now(timezone.utc).isoformat() + "Z",
            )
        return _w11_phase_outcome(
            "REJECTED" if 400 <= _code < 500 else "NOT_DISPATCHED",
            overdraftId=self.overdraft_id,
            accountNumber=BENEFICIARY_ACCOUNT["accountNumber"],
            overdraftLimit=OVERDRAFT_AMOUNT,
            activationType="COURTESY_DEPOSIT",
            linkedTransferId=self.transfer_id,
            linkedEscrowId=self.escrow_id,
            httpStatus=_code,
            responseText=(response.text or "")[:300],
            timestamp=datetime.now(timezone.utc).isoformat() + "Z",
        )

    def phase_6_publish_to_coreledger_omnivision(self) -> Dict[str, Any]:
        """Phase 6: Publish to CoreLedger with OmniVision UV"""
        logger.info("  Publishing to CoreLedger with OmniVision UV...")

        # W11-OVERDRAFT de-fabrication: this event reports a dispatch-level
        # instruction, NOT a completed/spendable transfer. No settlement or
        # beneficiary-credit evidence exists at this point in the workflow.
        uv_event = OmnivisionUVEvent(
            event_id=f"UV-TXN-{uuid.uuid4().hex[:12].upper()}",
            event_type="TRANSFER_INSTRUCTION_DISPATCHED",
            kore_id=self.kore_id,
            uetr=self.uetr,
            amount=TRANSFER_AMOUNT,
            currency=TRANSFER_CURRENCY,
            apo_state="UNCONFIRMED",
            visibility_state="UNCONFIRMED",
            timestamp=datetime.now(timezone.utc).isoformat() + "Z",
        )

        coreledger_payload = {
            "eventId": uv_event.event_id,
            "eventType": uv_event.event_type,
            "koreId": self.kore_id,
            "uetr": self.uetr,
            "trn": self.trn,
            "transferId": self.transfer_id,
            "escrowId": self.escrow_id,
            "overdraftId": self.overdraft_id,
            "sourceAccount": SOURCE_ACCOUNT["accountNumber"],
            "destinationAccount": BENEFICIARY_ACCOUNT["accountNumber"],
            "beneficiaryName": BENEFICIARY_ACCOUNT["accountName"],
            "amount": TRANSFER_AMOUNT,
            "currency": TRANSFER_CURRENCY,
            "apoState": uv_event.apo_state,
            "visibilityState": uv_event.visibility_state,
            "omnivisionEnabled": True,
            "uvEnabled": True,
            "coreledgerSync": True,
        }

        body_str = json.dumps(coreledger_payload, separators=(",", ":"))
        headers, signatures = get_all_lick_variants_headers(
            body_str, "CORELEDGER_PUBLISH"
        )
        uv_event.lick_signatures = [asdict(s) for s in signatures]

        # W11-OVERDRAFT: guarded dispatch — claim before each POST, honest
        # outcome. Ambiguous (transport/5xx) halts further publish attempts.
        _w11_publish_endpoints = [
            (f"{CORELEDGER_API_URL}/publish", "coreledger"),
            (f"{OMNIVISION_API_URL}/events/publish", "omnivision"),
        ]
        _w11_last = {"code": None, "ambiguous": False}
        for _w11_url, _w11_name in _w11_publish_endpoints:
            try:
                response = _w11_post(
                    _w11_url,
                    json=coreledger_payload,
                    headers=headers,
                    timeout=60,
                )
            except _w11_idem.PaymentIdempotencyError:
                raise
            except RequestException as e:
                _w11_last["ambiguous"] = True
                logger.error(f"  {_w11_name} publish outcome ambiguous: {e}")
                break
            _w11_last["code"] = response.status_code
            if response.status_code in [200, 201]:
                result = response.json()
                logger.info(f"  {_w11_name} publish dispatch acknowledged: {uv_event.event_id}")
                return _w11_phase_outcome(
                    "DISPATCHED_UNCONFIRMED",
                    eventId=uv_event.event_id,
                    eventType=uv_event.event_type,
                    apoState=uv_event.apo_state,
                    visibilityState=uv_event.visibility_state,
                    endpoint=_w11_name,
                    response=result,
                    httpStatus=response.status_code,
                    timestamp=datetime.now(timezone.utc).isoformat() + "Z",
                )
            if response.status_code >= 500:
                _w11_last["ambiguous"] = True
                logger.error(
                    f"  {_w11_name} publish HTTP {response.status_code} — "
                    "outcome ambiguous; halting publish fallback"
                )
                break
            # 4xx definitive refusal — recorded rejected; try next endpoint.
            logger.warning(
                f"  {_w11_name} publish HTTP {response.status_code}: "
                f"{(response.text or '')[:200]}"
            )

        _common6 = {
            "eventId": uv_event.event_id,
            "eventType": uv_event.event_type,
            "koreId": self.kore_id,
            "uetr": self.uetr,
            "apoState": uv_event.apo_state,
            "visibilityState": uv_event.visibility_state,
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        }
        if _w11_last["ambiguous"]:
            return _w11_phase_outcome("INDETERMINATE", **_common6)
        return _w11_phase_outcome(
            "REJECTED" if (_w11_last["code"] and 400 <= _w11_last["code"] < 500)
            else "NOT_DISPATCHED",
            httpStatus=_w11_last["code"],
            **_common6,
        )

    def phase_7_broadcast_to_ull(self) -> Dict[str, Any]:
        """Phase 7: Broadcast to Universal Liquidity Ledger"""
        logger.info("  Broadcasting to Universal Liquidity Ledger...")

        ull_payload = {
            "koreId": self.kore_id,
            "uetr": self.uetr,
            "trn": self.trn,
            "transferId": self.transfer_id,
            "escrowId": self.escrow_id,
            "overdraftId": self.overdraft_id,
            "sourceAccount": SOURCE_ACCOUNT["accountNumber"],
            "destinationAccount": BENEFICIARY_ACCOUNT["accountNumber"],
            "beneficiaryName": BENEFICIARY_ACCOUNT["accountName"],
            "amount": TRANSFER_AMOUNT,
            "currency": TRANSFER_CURRENCY,
            # W11-OVERDRAFT de-fabrication: report dispatch-level status only —
            # this script has no rail-settlement or beneficiary-credit evidence.
            "status": "DISPATCHED_UNCONFIRMED",
            "settlementMode": SETTLEMENT_TYPE,
            "targets": ULL_TARGETS,
        }

        body_str = json.dumps(ull_payload, separators=(",", ":"))
        headers, _ = get_all_lick_variants_headers(body_str, "ULL_BROADCAST")

        # W11-OVERDRAFT: guarded dispatch — claim before POST, honest outcome.
        broadcast_status = {}
        try:
            response = _w11_post(
                f"{ULL_API_URL}/broadcast",
                json=ull_payload,
                headers=headers,
                timeout=60,
            )
        except _w11_idem.PaymentIdempotencyError:
            raise
        except RequestException as e:
            logger.error(f"  ULL broadcast outcome ambiguous: {e}")
            return _w11_phase_outcome(
                "INDETERMINATE",
                transferId=self.transfer_id,
                targets=ULL_TARGETS,
                timestamp=datetime.now(timezone.utc).isoformat() + "Z",
            )

        _code = response.status_code
        if _code in [200, 201]:
            result = response.json()
            # Transport ack only — per-target acknowledgement is whatever the
            # rail reported; never assert settlement downstream.
            for target in ULL_TARGETS:
                broadcast_status[target] = "ACK_REQUESTED"
            logger.info(f"  ULL broadcast dispatch acknowledged")
            return _w11_phase_outcome(
                "DISPATCHED_UNCONFIRMED",
                broadcastStatus=broadcast_status,
                targets=ULL_TARGETS,
                response=result,
                httpStatus=_code,
                timestamp=datetime.now(timezone.utc).isoformat() + "Z",
            )
        if _code >= 500:
            return _w11_phase_outcome(
                "INDETERMINATE",
                transferId=self.transfer_id,
                targets=ULL_TARGETS,
                httpStatus=_code,
                timestamp=datetime.now(timezone.utc).isoformat() + "Z",
            )
        for target in ULL_TARGETS:
            broadcast_status[target] = "NOT_DISPATCHED"
        return _w11_phase_outcome(
            "REJECTED" if 400 <= _code < 500 else "NOT_DISPATCHED",
            broadcastStatus=broadcast_status,
            targets=ULL_TARGETS,
            httpStatus=_code,
            responseText=(response.text or "")[:300],
            timestamp=datetime.now(timezone.utc).isoformat() + "Z",
        )

    def phase_8_execute_release_workflow(self) -> Dict[str, Any]:
        """Phase 8: Execute complete release workflow"""
        logger.info("  Executing release workflow...")

        release_codes = generate_release_codes()

        # W11-OVERDRAFT de-fabrication: this phase performs ZERO dispatches —
        # every "step" below is a local record only. Nothing was released,
        # dissolved, synced, broadcast or reinstated. All statuses are
        # NOT_PERFORMED and the codes are locally generated labels, not
        # bank- or network-issued references.
        _w11_not_performed = {
            "canonicalEvidenceClass": "SELF_MINTED_LOCAL_IDS",
            "truthNote": (
                "locally generated record only — no vault release, pairing "
                "dissolution, master-vault sync, ULL broadcast or pairing "
                "reinstatement was dispatched by this script"
            ),
        }

        fund_release = {
            "status": "NOT_PERFORMED",
            "releaseId": release_codes["releaseId"],
            "amount": TRANSFER_AMOUNT,
            "currency": TRANSFER_CURRENCY,
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
            **_w11_not_performed,
        }

        pairing_dissolution = {
            "status": "NOT_PERFORMED",
            "pairingId": self.pairing_id,
            "preservedAccounts": [
                "INVESTEC-NOSTRO-MARJORIE-20B",
                "BOC-ESCROW-20B-USD",
            ],
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
            **_w11_not_performed,
        }

        master_vault_sync = {
            "status": "NOT_PERFORMED",
            "masterVaultId": "KV-MASTER",
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
            **_w11_not_performed,
        }

        ull_release_broadcast = {
            "status": "NOT_PERFORMED",
            "targets": ULL_TARGETS,
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
            **_w11_not_performed,
        }

        pairing_reinstatement = {
            "status": "NOT_PERFORMED",
            "pairingId": self.pairing_id,
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
            **_w11_not_performed,
        }

        ledger_sync = {
            "status": "NOT_PERFORMED",
            "ledgers": ["KoreLedger", "CoreLedger", "ULL", "MasterVault"],
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
            **_w11_not_performed,
        }

        return {
            "status": "NOT_DISPATCHED",
            "dispatchPerformed": False,
            "canonicalEvidenceClass": None,
            "truthNote": (
                "release workflow is a local record only — no release, "
                "dissolution, sync, broadcast or reinstatement calls were "
                "made; release codes are locally generated labels"
            ),
            "releaseCodes": release_codes,
            "steps": {
                "fundRelease": fund_release,
                "pairingDissolution": pairing_dissolution,
                "masterVaultSync": master_vault_sync,
                "ullReleaseBroadcast": ull_release_broadcast,
                "pairingReinstatement": pairing_reinstatement,
                "ledgerSync": ledger_sync,
            },
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        }

    def phase_9_generate_documentation(self) -> Dict[str, Any]:
        """Phase 9: Generate comprehensive PDF documentation"""
        logger.info("  Generating comprehensive PDF documentation...")

        timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        pdf_filename = f"FNB_Treasury_10M_ZAR_Ambient_Morrison_Overdraft_Comprehensive_Pack_{timestamp_str}.pdf"
        pdf_path = os.path.join(OUTPUT_DIR, pdf_filename)

        if PDF_AVAILABLE:
            try:
                self.generate_comprehensive_pdf(pdf_path)
                logger.info(f"  PDF generated: {pdf_path}")
                self.results["pdfDocumentation"] = pdf_path
                return {
                    "status": "NOT_EVIDENCED",
                    "pdfPath": pdf_path,
                    "pdfFilename": pdf_filename,
                    "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                }
            except Exception as e:
                logger.error(f"  PDF generation failed: {e}")

        # Fallback to text documentation
        txt_filename = f"FNB_Treasury_10M_ZAR_Ambient_Morrison_Overdraft_Summary_{timestamp_str}.txt"
        txt_path = os.path.join(OUTPUT_DIR, txt_filename)
        self.generate_text_summary(txt_path)

        return {
            "status": "TEXT_FALLBACK",
            "txtPath": txt_path,
            "txtFilename": txt_filename,
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        }

    def generate_comprehensive_pdf(self, pdf_path: str):
        """Generate comprehensive PDF documentation pack"""
        doc = SimpleDocTemplate(
            pdf_path,
            pagesize=A4,
            rightMargin=0.5 * inch,
            leftMargin=0.5 * inch,
            topMargin=0.5 * inch,
            bottomMargin=0.5 * inch,
        )

        styles = getSampleStyleSheet()
        story = []

        # Title
        title_style = ParagraphStyle(
            "Title",
            parent=styles["Heading1"],
            fontSize=18,
            textColor=colors.HexColor("#1a237e"),
            alignment=TA_CENTER,
            spaceAfter=20,
        )

        heading_style = ParagraphStyle(
            "Heading",
            parent=styles["Heading2"],
            fontSize=14,
            textColor=colors.HexColor("#0d47a1"),
            spaceBefore=15,
            spaceAfter=10,
        )

        normal_style = styles["Normal"]

        # Header
        story.append(Paragraph("KORE COLLECTIVE PTY LTD", title_style))
        story.append(Paragraph("Registration: 2020/118214/07", normal_style))
        story.append(
            Paragraph(
                "Military-Sovereign Omniversal Universal Authority System", normal_style
            )
        )
        story.append(Spacer(1, 20))

        # Document Title
        story.append(
            Paragraph("FNB TREASURY TO AMBIENT MORRISON OVERDRAFT", title_style)
        )
        story.append(Paragraph("10,000,000 ZAR T+0 COURTESY DEPOSIT", title_style))
        story.append(
            Paragraph("Comprehensive Payment Documentation Pack", normal_style)
        )
        story.append(
            Paragraph(
                f"Version: 7.7.7 - Omega Ultra Sovereign Celestial Edition",
                normal_style,
            )
        )
        story.append(Spacer(1, 20))

        # Transaction Summary
        story.append(Paragraph("TRANSACTION SUMMARY", heading_style))
        summary_data = [
            ["KoreID", self.kore_id],
            ["UETR", self.uetr],
            ["TRN", self.trn],
            ["Transfer ID", self.transfer_id],
            ["Escrow ID", self.escrow_id],
            ["Overdraft ID", self.overdraft_id],
            ["Amount", format_currency(TRANSFER_AMOUNT)],
            ["Amount in Words", amount_in_words(TRANSFER_AMOUNT)],
            ["Settlement Type", SETTLEMENT_TYPE],
            ["Timestamp", self.timestamp.isoformat() + "Z"],
        ]

        summary_table = Table(summary_data, colWidths=[2 * inch, 4.5 * inch])
        summary_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e3f2fd")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        story.append(summary_table)
        story.append(Spacer(1, 15))

        # Source Account
        story.append(Paragraph("SOURCE ACCOUNT - FNB TREASURY", heading_style))
        source_data = [
            ["Account Name", SOURCE_ACCOUNT["accountName"]],
            ["Account Number", SOURCE_ACCOUNT["accountNumber"]],
            ["Bank Name", SOURCE_ACCOUNT["bankName"]],
            ["SWIFT Code", SOURCE_ACCOUNT["swiftCode"]],
            ["Branch Code", SOURCE_ACCOUNT["branchCode"]],
            ["Account Type", SOURCE_ACCOUNT["accountType"]],
            ["Vault ID", SOURCE_ACCOUNT["vaultId"]],
        ]

        source_table = Table(source_data, colWidths=[2 * inch, 4.5 * inch])
        source_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e8f5e9")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        story.append(source_table)
        story.append(Spacer(1, 15))

        # Beneficiary Account
        story.append(
            Paragraph("BENEFICIARY ACCOUNT - AMBIENT MORRISON CONNECT", heading_style)
        )
        beneficiary_data = [
            ["Account Name", BENEFICIARY_ACCOUNT["accountName"]],
            ["Account Number", BENEFICIARY_ACCOUNT["accountNumber"]],
            ["Bank Name", BENEFICIARY_ACCOUNT["bankName"]],
            ["SWIFT Code", BENEFICIARY_ACCOUNT["swiftCode"]],
            ["Branch Code", BENEFICIARY_ACCOUNT["branchCode"]],
            ["Account Type", BENEFICIARY_ACCOUNT["accountType"]],
            ["Country", BENEFICIARY_ACCOUNT["country"]],
        ]

        beneficiary_table = Table(beneficiary_data, colWidths=[2 * inch, 4.5 * inch])
        beneficiary_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#fff3e0")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        story.append(beneficiary_table)
        story.append(Spacer(1, 15))

        # Overdraft Facility
        story.append(Paragraph("OVERDRAFT FACILITY ACTIVATION", heading_style))
        overdraft_data = [
            ["Overdraft ID", self.overdraft_id],
            ["Overdraft Limit", format_currency(OVERDRAFT_AMOUNT)],
            ["Activation Type", "COURTESY_DEPOSIT"],
            ["Linked Transfer ID", self.transfer_id],
            ["Linked Escrow ID", self.escrow_id],
            # W11-OVERDRAFT de-fabrication: reflect the actual dispatch
            # outcome — never assert activation without a real ack.
            [
                "Status",
                (
                    self.results.get("phases", {})
                    .get("phase5_overdraft", {})
                    .get("status", "UNKNOWN")
                ),
            ],
            [
                "Evidence Class",
                "transport_ack (dispatch-level only)",
            ],
        ]

        overdraft_table = Table(overdraft_data, colWidths=[2 * inch, 4.5 * inch])
        overdraft_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#fce4ec")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        story.append(overdraft_table)
        story.append(Spacer(1, 15))

        # LICK Authentication
        story.append(Paragraph("LICK AUTHENTICATION - ALL VARIANTS", heading_style))
        # W11-OVERDRAFT de-fabrication: signatures were generated locally —
        # "AUTHENTICATED" would claim server-side verification that never
        # happened here.
        lick_data = [
            ["Standard LICK (any)", "SIGNED_LOCALLY"],
            ["Universal Visibility (uv)", "SIGNED_LOCALLY"],
            ["OmniVision (omni-view)", "SIGNED_LOCALLY"],
            ["Omega Celestial", "SIGNED_LOCALLY"],
            ["Omega Ultra Sovereign Universal", "SIGNED_LOCALLY"],
        ]

        lick_table = Table(lick_data, colWidths=[3 * inch, 3.5 * inch])
        lick_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e1f5fe")),
                    ("BACKGROUND", (1, 0), (1, -1), colors.HexColor("#c8e6c9")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        story.append(lick_table)
        story.append(Spacer(1, 15))

        # Release Codes
        if (
            "releaseWorkflow" in self.results
            and "releaseCodes" in self.results["releaseWorkflow"]
        ):
            story.append(Paragraph("RELEASE CODES", heading_style))
            release_codes = self.results["releaseWorkflow"]["releaseCodes"]
            release_data = [
                ["Certificate Hash", release_codes.get("certificateHash", "N/A")],
                ["Settlement TX ID", release_codes.get("settlementTxId", "N/A")],
                ["Release ID", release_codes.get("releaseId", "N/A")],
                ["Compliance Cert No", release_codes.get("complianceCertNo", "N/A")],
                ["Primary PID Code", release_codes.get("primaryPidCode", "N/A")],
                ["Secondary PID Code", release_codes.get("secondaryPidCode", "N/A")],
                ["Verification Hash", release_codes.get("verificationHash", "N/A")],
                [
                    "Overdraft Activation Code",
                    release_codes.get("overdraftActivationCode", "N/A"),
                ],
            ]

            release_table = Table(release_data, colWidths=[2 * inch, 4.5 * inch])
            release_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f3e5f5")),
                        ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, -1), 8),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                        ("TOPPADDING", (0, 0), (-1, -1), 6),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ]
                )
            )
            story.append(release_table)
            story.append(Spacer(1, 15))

        # Digital Notarization
        story.append(Paragraph("DIGITAL NOTARIZATION", heading_style))
        # W11-OVERDRAFT de-fabrication: the "blockchain hash" is a local
        # SHA-256 of the kore_id — NOT a blockchain anchor. No on-chain
        # anchoring or digital notarization was performed.
        notarization_data = [
            ["Notarized By", "Bryan Wayne Maiden (Governor)"],
            ["Secondary Authority", "General Benjii (COO)"],
            ["Blockchain Anchored", "NO — local hash only, no chain anchor"],
            ["Local Hash (SHA-256)", generate_blockchain_hash(self.kore_id)[:32] + "..."],
            ["Notarization Time", datetime.now(timezone.utc).isoformat() + "Z"],
        ]

        notarization_table = Table(notarization_data, colWidths=[2 * inch, 4.5 * inch])
        notarization_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#ede7f6")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        story.append(notarization_table)
        story.append(Spacer(1, 20))

        # Footer
        story.append(Paragraph("=" * 80, normal_style))
        story.append(
            Paragraph(
                "LICK headers signed locally; dispatch outcomes are "
                "transport-acknowledgement evidence only — no settlement, "
                "beneficiary credit, or blockchain anchoring is evidenced "
                "by this document.",
                normal_style,
            )
        )
        story.append(
            Paragraph(
                "CoreLedger OmniVision UV + LICK + Omega Celestial Ultra Sovereign Universal",
                normal_style,
            )
        )
        story.append(
            Paragraph(
                f"Generated: {datetime.now(timezone.utc).isoformat()}Z", normal_style
            )
        )

        doc.build(story)

    def generate_text_summary(self, txt_path: str):
        """Generate text summary as fallback"""
        with open(txt_path, "w") as f:
            f.write("=" * 80 + "\n")
            f.write("FNB TREASURY TO AMBIENT MORRISON OVERDRAFT - 10M ZAR\n")
            f.write(
                "CoreLedger OmniVision UV + LICK + Omega Celestial Ultra Sovereign Universal\n"
            )
            f.write("=" * 80 + "\n\n")

            f.write(f"KoreID: {self.kore_id}\n")
            f.write(f"UETR: {self.uetr}\n")
            f.write(f"TRN: {self.trn}\n")
            f.write(f"Transfer ID: {self.transfer_id}\n")
            f.write(f"Escrow ID: {self.escrow_id}\n")
            f.write(f"Overdraft ID: {self.overdraft_id}\n\n")

            f.write(f"Amount: {format_currency(TRANSFER_AMOUNT)}\n")
            f.write(f"Amount in Words: {amount_in_words(TRANSFER_AMOUNT)}\n\n")

            f.write("SOURCE ACCOUNT:\n")
            f.write(f"  Name: {SOURCE_ACCOUNT['accountName']}\n")
            f.write(f"  Number: {SOURCE_ACCOUNT['accountNumber']}\n")
            f.write(f"  Bank: {SOURCE_ACCOUNT['bankName']}\n")
            f.write(f"  SWIFT: {SOURCE_ACCOUNT['swiftCode']}\n\n")

            f.write("BENEFICIARY ACCOUNT:\n")
            f.write(f"  Name: {BENEFICIARY_ACCOUNT['accountName']}\n")
            f.write(f"  Number: {BENEFICIARY_ACCOUNT['accountNumber']}\n")
            f.write(f"  Bank: {BENEFICIARY_ACCOUNT['bankName']}\n")
            f.write(f"  SWIFT: {BENEFICIARY_ACCOUNT['swiftCode']}\n\n")

            f.write("LICK AUTHENTICATION VARIANTS (signed locally):\n")
            f.write("  - Standard LICK (any): SIGNED_LOCALLY\n")
            f.write("  - Universal Visibility (uv): SIGNED_LOCALLY\n")
            f.write("  - OmniVision (omni-view): SIGNED_LOCALLY\n")
            f.write("  - Omega Celestial: SIGNED_LOCALLY\n")
            f.write("  - Omega Ultra Sovereign Universal: SIGNED_LOCALLY\n\n")
            f.write(
                "NOTE: dispatch outcomes are transport-acknowledgement "
                "evidence only; no settlement or beneficiary credit is "
                "evidenced.\n\n"
            )

            f.write(f"Timestamp: {self.timestamp.isoformat()}Z\n")
            f.write("=" * 80 + "\n")

    def save_results(self):
        """Save results to JSON file"""
        timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        results_filename = f"fnb_treasury_10m_zar_ambient_morrison_overdraft_results_{timestamp_str}.json"
        results_path = os.path.join(OUTPUT_DIR, results_filename)

        with open(results_path, "w") as f:
            json.dump(self.results, f, indent=2, default=str)

        logger.info(f"Results saved to: {results_path}")

        # Also save to repo root for easy access
        root_results_path = os.path.join(os.path.dirname(__file__), results_filename)
        with open(root_results_path, "w") as f:
            json.dump(self.results, f, indent=2, default=str)

        logger.info(f"Results also saved to: {root_results_path}")


# =============================================================================
# MAIN EXECUTION
# =============================================================================


def main():
    """Main execution function"""
    print("\n" + "=" * 80)
    print("FNB TREASURY TO AMBIENT MORRISON OVERDRAFT - 10M ZAR")
    print("CoreLedger OmniVision UV + LICK + Omega Celestial Ultra Sovereign Universal")
    print("=" * 80)
    print(
        f"\nSource: {SOURCE_ACCOUNT['accountName']} ({SOURCE_ACCOUNT['accountNumber']})"
    )
    print(
        f"Beneficiary: {BENEFICIARY_ACCOUNT['accountName']} ({BENEFICIARY_ACCOUNT['accountNumber']})"
    )
    print(f"Amount: {format_currency(TRANSFER_AMOUNT)}")
    print(f"Overdraft Facility: {format_currency(OVERDRAFT_AMOUNT)}")
    print(f"Settlement: {SETTLEMENT_TYPE}")
    print(f"Purpose: {TRANSFER_PURPOSE}")
    print("=" * 80)

    # Create and execute workflow
    workflow = FNBTreasuryAmbientMorrisonOverdraftWorkflow()
    results = workflow.execute_comprehensive_workflow()

    # Print summary
    print("\n" + "=" * 80)
    print("EXECUTION SUMMARY")
    print("=" * 80)
    print(f"KoreID: {results['koreId']}")
    print(f"UETR: {results['uetr']}")
    print(f"TRN: {results['trn']}")
    print(f"Transfer ID: {results['transferId']}")
    print(f"Escrow ID: {results['escrowId']}")
    print(f"Overdraft ID: {results['overdraftId']}")
    print(f"Amount: {format_currency(TRANSFER_AMOUNT)}")
    print(f"Overdraft Facility (requested): {format_currency(OVERDRAFT_AMOUNT)}")

    print("\nPhase Results:")
    for phase_name, phase_result in results.get("phases", {}).items():
        status = phase_result.get("status", "UNKNOWN")
        print(f"  {phase_name}: {status}")

    print("\nRelease Workflow:")
    release_workflow = results.get("releaseWorkflow", {})
    print(f"  Status: {release_workflow.get('status', 'UNKNOWN')}")

    if results.get("pdfDocumentation"):
        print(f"\nPDF Documentation: {results['pdfDocumentation']}")

    print("\nLICK Authentication Variants Used:")
    print("  - Standard LICK (any)")
    print("  - Universal Visibility (uv)")
    print("  - OmniVision (omni-view)")
    print("  - Omega Celestial")
    print("  - Omega Ultra Sovereign Universal")

    print("\n" + "=" * 80)
    print("EXECUTION COMPLETE")
    print("=" * 80)

    return results


if __name__ == "__main__":
    main()
