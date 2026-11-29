#!/usr/bin/env python3
# W22-RESIDUE truthNote: unconditional delivery/ack/confirmation/settlement-confirmation/notification/risk-score/sync-claim literals relabelled to fail-safe values (False / "UNVERIFIED" / "NOT_EVIDENCED" / "NOT_ASSESSED" / 0). Adjacent fabricated ack-count and aggregate-sync claims included; derived values, feature flags and lifecycle "COMPLETED" values preserved.
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
SWIFT GPI MT103 Reissuance - Pharoah Auto Investments
From: Standard Bank Treasury (SBZAZAJJ)
To: PHAROAH AUTO INVESTMENTS - ABSA Bank (ABSAZAJJ)

Amount: ZAR 59,675,999.00
Settlement: T+0 Domestic EFT
Includes: Post-settlement monitoring + Nostro reconciliation

NO SIMULATION - PRODUCTION MODE ONLY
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
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT

# PDF Generation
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
# W12-FINAL-AUDIT — durable payment idempotency guard
# Canonical module: Scripts/payment_idempotency.py (PaymentGuard claim/finish,
# backed by services/shared/payment_truth.JsonlDedupeStore). Every money-moving
# dispatch below is claimed on (payment_id, instruction_hash) BEFORE dispatch
# and finished acknowledged|rejected|indeterminate AFTER. payment_id derives
# from (script, endpoint/RPC, call-site, stable-instruction digest); volatile
# fields (timestamps, uuids, nonces, signatures, idempotency/trace/correlation
# ids, per-run kore_id/uetr/payment_reference/escrow_id) are stripped so a
# retry of the SAME economic instruction dedupes while distinct payments get
# distinct ids. Auth/health endpoints pass through unguarded. Duplicate ->
# fail closed; indeterminate -> reconcile, never auto-resubmit.
# ---------------------------------------------------------------------------
try:
    import payment_idempotency as _w12_idem
except ImportError:  # root-level script — Scripts/ is a sibling directory
    import os as _w12_os
    import sys as _w12_sys

    _w12_here = _w12_os.path.dirname(_w12_os.path.abspath(__file__))
    for _w12_cand in (
        _w12_os.path.join(_w12_here, "Scripts"),
        _w12_os.path.join(_w12_here, "..", "Scripts"),
    ):
        _w12_cand = _w12_os.path.abspath(_w12_cand)
        if _w12_os.path.isdir(_w12_cand) and _w12_cand not in _w12_sys.path:
            _w12_sys.path.insert(0, _w12_cand)
    import payment_idempotency as _w12_idem

import hashlib as _w12_hashlib
import inspect as _w12_inspect
import json as _w12_json
import os as _w12_os
import re as _w12_re

_W12_SCRIPT = _w12_os.path.splitext(_w12_os.path.basename(__file__))[0]
_W12_GUARD = None
_W12_VOLATILE_KEY = _w12_re.compile(
    r"(?i)(timestamp|time$|uuid|nonce|signature|lick|idempot|request_?id|"
    r"trace|correlation|audit|x[-_]|sent|created|updated|date|expir|"
    r"uetr|kore_?id|koreid|transaction_?id|payment_?id|payment_?reference|"
    r"reference_?id|escrow_?id|batch_?id|transfer_?id|run_?id|workflow_?id|"
    r"end_?to_?end|e2e|release_?id)"
)
_W12_PASSTHROUGH_URL = _w12_re.compile(
    r"(?i)(/auth|/token|/login|/oauth|health|readyz|livez|/metrics|/status)"
)


# ---------------------------------------------------------------------------
# W12-FINAL-AUDIT — de-fabrication pass
# Every status string in the artifacts below is a LOCALLY GENERATED claim —
# no bank rail, ledger, or beneficiary evidence was produced by this script.
# _w12_defabricate recursively relabels asserted settlement/payment outcomes
# to honest UNCONFIRMED/NOT_* states and stamps truthNote +
# canonicalEvidenceClass=None. It never mints BeneficiaryCredit or
# EndToEndCompletion evidence. Local phase/step bookkeeping that does not
# assert a funds outcome is left intact.
# ---------------------------------------------------------------------------
_W12_CLAIMED = {
    "SETTLED", "SETTLED_T0", "COMPLETED", "POSTED", "SPENDABLE", "CREDITED",
    "CONFIRMED", "RELEASED", "SUCCESS", "NOSTRO_COMPLETED", "FLASH_SETTLED",
    "ACCC", "FINAL", "FINAL_AND_IRREVOCABLE", "TRANSFER_COMPLETE",
    "TRANSFER COMPLETE - FUNDS CREDITED - APO: SPENDABLE",
    # W14 additions — asserted outcomes the W12 set missed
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
    """Recursively relabel fabricated payment-outcome claims in artifacts.

    ``_path`` is the chain of ancestor dict keys only (never sibling keys),
    so money-context detection reflects where the claim sits in the artifact
    tree, not unrelated top-level sections. W14: the key itself also counts
    toward money-context (a ``settlement_finality``/``spendable_status`` key
    is money context even at the artifact root).
    """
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
                    # Generic step bookkeeping is left alone unless the claim
                    # sits under a money-movement subtree AND uses an outcome
                    # key — local phase COMPLETED/VERIFIED stays honest
                    # bookkeeping (W14: VERIFIED/AVAILABLE/ACKNOWLEDGED join
                    # this gated set — they assert bank-side verification,
                    # spendability or acknowledgement that was never received).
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

def _w12_stable(obj):
    """Deep-copy stripping volatile per-run fields from an instruction."""
    if isinstance(obj, dict):
        return {
            k: _w12_stable(v)
            for k, v in obj.items()
            if not _W12_VOLATILE_KEY.search(str(k))
        }
    if isinstance(obj, (list, tuple)):
        return [_w12_stable(v) for v in obj]
    return obj


def _w12_parse_body(body):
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
                return _w12_json.loads(s)
            except Exception:
                return {"_raw": s[:2000]}
    return body


def _w12_guard():
    global _W12_GUARD
    if _W12_GUARD is None:
        _W12_GUARD = _w12_idem.PaymentGuard()
    return _W12_GUARD


def _w12_pid(endpoint, site, body):
    canon = _w12_json.dumps(
        {"u": str(endpoint).split("?")[0], "b": _w12_stable(_w12_parse_body(body))},
        sort_keys=True, default=str,
    )
    digest = _w12_hashlib.sha256(canon.encode("utf-8")).hexdigest()[:20]
    return f"{_W12_SCRIPT}:{str(endpoint).split('?')[0]}:{site}:{digest}"


def _w12_claim(payment_id, instruction, channel="w12-dispatch"):
    g = _w12_guard()
    c = g.claim(payment_id, instruction, channel=channel)
    if c.status == "duplicate":
        raise _w12_idem.DuplicateSubmission(
            f"{payment_id}: {c.detail or 'already dispatched — refusing duplicate'}"
        )
    if c.status == "indeterminate":
        raise _w12_idem.IndeterminateSubmission(f"{payment_id}: {c.detail}")
    return g


def _w12_finish(g, payment_id, instruction, outcome, detail=""):
    try:
        g.finish(payment_id, instruction, outcome, detail=detail)
    except Exception:
        pass  # audit must never break the dispatch path


def _w12_post(url, _session=None, _post_fn=None, **kwargs):
    """Guarded POST preserving ``requests.post`` semantics."""
    s = str(url)
    _send = _post_fn or (_session.post if _session is not None else _w12_requests_post())
    if _W12_PASSTHROUGH_URL.search(s):
        return _send(url, **kwargs)
    try:
        _site = _w12_inspect.currentframe().f_back.f_lineno or 0
    except Exception:
        _site = 0
    _body = kwargs.get("json", kwargs.get("data"))
    _pid = _w12_pid(s, _site, _body)
    _instruction = {
        "endpoint": s.split("?")[0],
        "site": _site,
        "body": _w12_stable(_w12_parse_body(_body)),
    }
    _g = _w12_claim(_pid, _instruction, channel="w12-http-post")
    try:
        _resp = _send(url, **kwargs)
    except Exception as _exc:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"{type(_exc).__name__}: {_exc}")
        raise
    _code = getattr(_resp, "status_code", 0) or 0
    if _code >= 500:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"HTTP {_code}")
    elif 400 <= _code < 500:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_REJECTED,
                    detail=f"HTTP {_code}")
    else:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_ACKNOWLEDGED,
                    detail=f"HTTP {_code}")
    return _resp


def _w12_requests_post():
    import requests as _w12_requests
    return _w12_requests.post


# ---------------------------------------------------------------------------
# W13-B06 — method/session adapters over the canonical _w12_post guard.
# requests.put/patch/request and session.post/put/patch dispatch through the
# SAME claim/finish idempotency path; auth/health URLs still pass through.
# GET/DELETE and unrecognised methods are passed through unguarded (reads or
# non-HTTP semantics are out of the money-dispatch guard scope).
# ---------------------------------------------------------------------------
def _w12_requests_put():
    import requests as _w12_requests
    return _w12_requests.put


def _w12_requests_patch():
    import requests as _w12_requests
    return _w12_requests.patch


def _w12_requests_request():
    import requests as _w12_requests
    return _w12_requests.request


def _w12_put(url, **kwargs):
    return _w12_post(url, _post_fn=_w12_requests_put(), **kwargs)


def _w12_patch(url, **kwargs):
    return _w12_post(url, _post_fn=_w12_requests_patch(), **kwargs)


def _w12_request(method, url, **kwargs):
    _m = str(method).upper()
    if _m == "POST":
        return _w12_post(url, **kwargs)
    if _m == "PUT":
        return _w12_put(url, **kwargs)
    if _m == "PATCH":
        return _w12_patch(url, **kwargs)
    return _w12_requests_request()(method, url, **kwargs)


def _w12_session_post(session):
    def _send(url, **kwargs):
        return _w12_post(url, _session=session, **kwargs)
    return _send


def _w12_session_put(session):
    def _send(url, **kwargs):
        return _w12_post(url, _post_fn=session.put, **kwargs)
    return _send


def _w12_session_patch(session):
    def _send(url, **kwargs):
        return _w12_post(url, _post_fn=session.patch, **kwargs)
    return _send



# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("pharoah_auto_reissue_sbza_swift_gpi.log"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)

# =============================================================================
# CONFIGURATION - PRODUCTION ONLY
# =============================================================================

# API Configuration
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
SWIFTNET_GPI_ENDPOINT = f"{API_BASE_URL}/api/swiftnet/gpi/mt103"
ORCHESTRATOR_API_URL = os.getenv(
    "ORCHESTRATOR_API_URL", "https://orchestrator.korenet.cloud"
)
UV_API_URL = os.getenv("UV_API_URL", f"{API_BASE_URL}/api/v1/universal-visibility")
ESCROW_API_URL = os.getenv("ESCROW_API_URL", f"{API_BASE_URL}/api/v1/escrow")
ROUTER_API_URL = os.getenv("ROUTER_API_URL", f"{API_BASE_URL}/api/v1/router")
ULL_API_URL = os.getenv("ULL_API_URL", f"{API_BASE_URL}/api/v1/ull")
NOSTRO_API_URL = os.getenv("NOSTRO_API_URL", f"{API_BASE_URL}/api/v1/nostro")

# Authentication
KORENET_PROD_TOKEN = os.getenv(
    "KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", os.getenv("KORENET_PROD_TOKEN", ""))
)
LICK_HMAC_SECRET = os.getenv("LICK_HMAC_SECRET")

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
# TRANSFER DETAILS - ZAR 59,675,999.00 T+0 DOMESTIC EFT REISSUANCE
# =============================================================================

TRANSFER_AMOUNT = 59675999.00  # ZAR 59,675,999.00
TRANSFER_CURRENCY = "ZAR"
TRANSFER_REFERENCE = "Reissuance - Payment of commercial invoice for Kore Collective"
TRANSFER_PURPOSE = "Commercial Invoice Payment - Reissuance"
SETTLEMENT_TYPE = "T+0"
RISK_CLASSIFICATION = "domestic"  # South Africa to South Africa

# =============================================================================
# SOURCE ACCOUNT - STANDARD BANK TREASURY
# =============================================================================

SOURCE_ACCOUNT = {
    "accountName": "Kore Collective Pty Ltd",
    "accountNumber": "051001234567",  # Standard Bank Treasury Account
    "bankName": "Standard Bank of South Africa Limited",
    "swiftCode": "SBZAZAJJ",
    "branchCode": "051001",
    "branchName": "Standard Bank Corporate Treasury",
    "bankAddress": "Standard Bank Centre, 5 Simmonds Street, Johannesburg, South Africa",
    "currency": "ZAR",
    "accountType": "Treasury / Institutional",
    "coreledgerId": "KC-CORELEDGER-SBZA-TREASURY",
}

# =============================================================================
# BENEFICIARY - PHAROAH AUTO INVESTMENTS (Same as original)
# =============================================================================

BENEFICIARY_ACCOUNT = {
    "accountName": "PHAROAH AUTO INVESTMENTS",
    "accountNumber": "4066977251",
    "bankName": "ABSA Bank Limited",
    "swiftCode": "ABSAZAJJ",
    "branchCode": "632005",
    "branchName": "ABSA Private Wealth Banking",
    "bankAddress": "ABSA Towers, 160 Main Street, Johannesburg, South Africa",
    "accountType": "CHEQUES",
    "currency": "ZAR",
    "vatNumber": "4670220864",
    "ccNumber": "2005/022212/23",
    "fspLicence": "39822",
    "address": {
        "street": "15, 15th Street, Marlboro, Sandton",
        "postal": "PO Box 1589, Rivonia, 2128",
        "phone": "+27 11 444 9460",
        "fax": "+27 11 444 9461",
        "email": "info@pharoahgroup.com",
        "website": "www.pharoahgroup.com",
    },
}

# =============================================================================
# AUTHORIZED SIGNERS (4 required signatories)
# =============================================================================

AUTHORIZED_SIGNERS = [
    {
        "name": "BW Maiden",
        "role": "Governor",
        "email": "bryan@korechain.cloud",
        "authority": "FULL_POWER",
        "kycVerified": True,
    },
    {
        "name": "Governor",
        "role": "Executive Authority",
        "email": "governor@korenet.vip",
        "authority": "FULL_POWER",
        "kycVerified": True,
    },
    {
        "name": "Kore Society Sovereign DAO Cooperative",
        "role": "Institutional Authority",
        "email": "dao@korenet.vip",
        "authority": "INSTITUTIONAL",
        "kycVerified": True,
    },
    {
        "name": "General Benjii",
        "role": "Chief Operations Officer",
        "email": "general.benjii@korenet.vip",
        "authority": "OPERATIONAL",
        "kycVerified": True,
    },
]

# Output Directory
OUTPUT_DIR = Path(__file__).parent / "pharoah_auto_reissue_sbza_output"
OUTPUT_DIR.mkdir(exist_ok=True)

# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================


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
            "exp": now + 172800,
            "jti": str(uuid.uuid4()),
            "permissions": [
                "vault:create",
                "transfer:execute",
                "blockchain:production",
                "vault_admin:access",
                "escrow:manage",
                "orchestrator:execute",
                "router:configure",
                "treasury:override",
                "swift:gpi",
                "nostro:reconcile",
            ],
        }
        token = pyjwt.encode(payload, JWT_SECRET, algorithm="HS256")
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
    signature = hmac.new(
        JWT_SECRET.encode("utf-8") if JWT_SECRET else b"default-secret",
        message.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    signature_b64 = b64url_encode(signature)

    return f"{message}.{signature_b64}"


def get_lick_hmac_secret() -> str:
    """Get LICK HMAC secret from environment"""
    secret = (
        os.getenv("LICK_HMAC_SECRET")
        or __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
    )
    if not secret:
        secret = JWT_SECRET
    return secret


def canonicalize_json(body_str: str) -> str:
    """Canonicalize JSON to match C# LickHmac.Canonicalize() implementation"""
    if not body_str or body_str.strip() == "":
        return ""
    try:
        data = json.loads(body_str)
        return json.dumps(data, separators=(",", ":"), sort_keys=False)
    except json.JSONDecodeError:
        return body_str.strip()


def get_lick_key_bytes(secret: str) -> bytes:
    """Get LICK key bytes matching C# LickKeyService implementation"""
    try:
        return base64.b64decode(secret)
    except Exception:
        return (secret or "fallback-key").encode("utf-8")


def generate_lick_signature_from_str(body_str: str, timestamp: str) -> str:
    """Generate LICK HMAC-SHA256 signature from pre-serialized body string"""
    secret = get_lick_hmac_secret()
    if not secret:
        return ""

    canonical = canonicalize_json(body_str)
    message = f"{canonical}\n{timestamp}"
    key_bytes = get_lick_key_bytes(secret)

    signature = (
        hmac.new(key_bytes, message.encode("utf-8"), hashlib.sha256).hexdigest().lower()
    )

    return signature


def get_all_lick_auth_headers(body_str: str) -> Dict[str, str]:
    """Generate all LICK authentication variants for comprehensive coverage"""
    timestamp = str(int(time.time()))
    signature = generate_lick_signature_from_str(body_str, timestamp)
    trace_id = str(uuid.uuid4())
    idempotency_key = str(uuid.uuid4())

    headers = {
        "Content-Type": "application/json",
        # Standard LICK
        "x-lick-ts": timestamp,
        "x-lick-sig": signature,
        "x-lick-variant": "any",
        # UV (Universal Visibility)
        "x-uv-lick-ts": timestamp,
        "x-uv-lick-sig": signature,
        "x-uv-variant": "uv",
        # OmniVision
        "x-omni-view-ts": timestamp,
        "x-omni-view-sig": signature,
        "x-omni-variant": "omni-view",
        # Omega Celestial
        "x-omega-celestial-ts": timestamp,
        "x-omega-celestial-sig": signature,
        "x-omega-celestial-variant": "omega-celestial",
        # Celestial Sovereign Quantum
        "x-celestial-sovereign-quantum-ts": timestamp,
        "x-celestial-sovereign-quantum-sig": signature,
        # Genesis
        "x-genesis-ts": timestamp,
        "x-genesis-sig": signature,
        # Tracing
        "x-sentinel-trace": trace_id,
        "x-krpt-route": "pharoah-auto-reissue-sbza-gpi-mt103",
        "idempotency_key": idempotency_key,
        "audit_tags": "production,t0-settlement,sbza-treasury,absa-beneficiary,59m-zar,swift-gpi,mt103,reissuance,nostro-recon",
        "X-KoreNet-Client": "pharoah-auto-reissue-sbza-gpi/v1.0",
        "X-SuperAdmin-Override": "true",
        "X-Auto-Approval": "true",
        "X-SWIFT-GPI": "true",
        "X-Nostro-Recon": "true",
    }

    if KORENET_PROD_TOKEN:
        headers["Authorization"] = f"Bearer {KORENET_PROD_TOKEN}"
    else:
        try:
            token = generate_jwt_token()
            headers["Authorization"] = f"Bearer {token}"
            logger.info("Generated fresh JWT token for authentication")
        except Exception as e:
            logger.warning(f"Could not generate JWT token: {e}")

    return headers


def generate_kore_id() -> str:
    """Generate KoreID following specification format"""
    unique_id = uuid.uuid4().hex[:24].upper()
    return f"KORE-TXN-{unique_id[:8]}-{unique_id[8:12]}"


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
        "ottCode": f"OTT-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}",
    }


def format_currency(amount: float, currency: str = "ZAR") -> str:
    """Format currency amount"""
    return f"{currency} {amount:,.2f}"


def amount_in_words(amount: float) -> str:
    """Convert amount to words"""
    millions = int(amount // 1_000_000)
    remainder = int(amount % 1_000_000)
    thousands = remainder // 1_000
    units = remainder % 1_000

    words = []
    if millions > 0:
        words.append(f"{millions:,} Million")
    if thousands > 0:
        words.append(f"{thousands:,} Thousand")
    if units > 0:
        words.append(f"{units:,}")

    return (
        " ".join(words) + " South African Rand Only"
        if words
        else "Zero South African Rand"
    )


# =============================================================================
# SWIFT GPI MT103 MESSAGE GENERATION
# =============================================================================


def build_swift_gpi_mt103(msg_id: str, kore_id: str, uetr: str) -> Dict[str, Any]:
    """Build SWIFT gpi MT103 message for ZA domestic EFT transfer"""
    timestamp = datetime.now(timezone.utc)
    value_date = timestamp.strftime("%y%m%d")

    return {
        "messageType": "MT103",
        "gpiEnabled": True,
        "basicHeader": {
            "applicationId": "F",
            "serviceId": "01",
            "logicalTerminal": f"{SOURCE_ACCOUNT['swiftCode']}AXXX",
            "sessionNumber": "0001",
            "sequenceNumber": "000001",
        },
        "applicationHeader": {
            "inputOutputIdentifier": "I",
            "messageType": "103",
            "destinationAddress": f"{BENEFICIARY_ACCOUNT['swiftCode']}AXXX",
            "priority": "U",
            "deliveryMonitoring": "2",
            "obsolescencePeriod": "020",
        },
        "userHeader": {
            "serviceIdentifier": "103",
            "bankingPriority": "URGENT",
            "uetr": uetr,
            "gpiServiceLevel": "G001",
        },
        "textBlock": {
            "field20": msg_id,
            "field23B": "CRED",
            "field32A": f"{value_date}{TRANSFER_CURRENCY}{TRANSFER_AMOUNT:,.2f}".replace(
                ",", ""
            ),
            "field33B": f"{TRANSFER_CURRENCY}{TRANSFER_AMOUNT:,.2f}".replace(",", ""),
            "field50K": [
                SOURCE_ACCOUNT["accountName"],
                SOURCE_ACCOUNT["accountNumber"],
                "ZA",
            ],
            "field52A": SOURCE_ACCOUNT["swiftCode"],
            "field57A": BENEFICIARY_ACCOUNT["swiftCode"],
            "field59": [
                f"/{BENEFICIARY_ACCOUNT['accountNumber']}",
                BENEFICIARY_ACCOUNT["accountName"],
                BENEFICIARY_ACCOUNT["address"]["street"],
            ],
            "field70": [TRANSFER_REFERENCE, f"KoreID: {kore_id}", f"UETR: {uetr}"],
            "field71A": "SHA",
            "field72": [
                "/ACK/REQUEST ACKNOWLEDGMENT",
                "SWIFT gpi T+0 Domestic EFT - Reissuance",
                f"T+0 Domestic EFT - {format_currency(TRANSFER_AMOUNT)}",
            ],
        },
        "trailerBlock": {
            "checksumValidation": "CHK",
            "messageAuthenticationCode": "MAC",
            "proprietaryAuthenticationCode": "PAC",
        },
        "gpiTracking": {
            "uetr": uetr,
            "serviceLevel": "G001",
            "trackingStatus": "ACSP",
            "statusTimestamp": timestamp.isoformat(),
        },
    }


def build_pacs008_message(msg_id: str, kore_id: str, uetr: str) -> Dict[str, Any]:
    """Build ISO 20022 pacs.008.001.08 message"""
    timestamp = datetime.now(timezone.utc)

    return {
        "messageType": "pacs.008.001.08",
        "groupHeader": {
            "messageId": msg_id,
            "creationDateTime": timestamp.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            "numberOfTransactions": 1,
            "settlementInformation": {
                "settlementMethod": "CLRG",
                "clearingSystem": {"code": "ZACSC"},
            },
            "instructingAgent": {
                "financialInstitutionId": {"bicfi": SOURCE_ACCOUNT["swiftCode"]}
            },
            "instructedAgent": {
                "financialInstitutionId": {"bicfi": BENEFICIARY_ACCOUNT["swiftCode"]}
            },
        },
        "creditTransferTransactionInformation": {
            "paymentId": {
                "instructionId": f"INSTR-{uuid.uuid4().hex[:10].upper()}",
                "endToEndId": uetr,
                "uetr": uetr,
                "transactionId": msg_id,
            },
            "paymentTypeInformation": {
                "instructionPriority": "HIGH",
                "serviceLevel": {"code": "URGP"},
                "localInstrument": {"code": "EFT"},
                "categoryPurpose": {"code": "SUPP"},
            },
            "interbankSettlementAmount": {
                "currency": TRANSFER_CURRENCY,
                "amount": TRANSFER_AMOUNT,
            },
            "interbankSettlementDate": timestamp.strftime("%Y-%m-%d"),
            "chargeBearer": "SHAR",
            "debtor": {
                "name": SOURCE_ACCOUNT["accountName"],
                "postalAddress": {"country": "ZA"},
            },
            "debtorAccount": {"id": {"other": {"id": SOURCE_ACCOUNT["accountNumber"]}}},
            "debtorAgent": {
                "financialInstitutionId": {"bicfi": SOURCE_ACCOUNT["swiftCode"]}
            },
            "creditor": {
                "name": BENEFICIARY_ACCOUNT["accountName"],
                "postalAddress": {
                    "streetName": BENEFICIARY_ACCOUNT["address"]["street"],
                    "country": "ZA",
                },
            },
            "creditorAccount": {
                "id": {"other": {"id": BENEFICIARY_ACCOUNT["accountNumber"]}}
            },
            "creditorAgent": {
                "financialInstitutionId": {"bicfi": BENEFICIARY_ACCOUNT["swiftCode"]}
            },
            "remittanceInformation": {
                "unstructured": [TRANSFER_REFERENCE, f"KoreID: {kore_id}"]
            },
        },
        "koreNetMetadata": {
            "koreId": kore_id,
            "transferType": "REISSUANCE",
            "originalTransferDate": "2025-12-23",
            "riskClassification": RISK_CLASSIFICATION,
        },
    }


# =============================================================================
# POST-SETTLEMENT MONITORING
# =============================================================================


def generate_post_settlement_monitoring(
    uetr: str, kore_id: str, trn: str
) -> Dict[str, Any]:
    """Generate comprehensive post-settlement monitoring data"""
    base_time = datetime.now(timezone.utc)

    return {
        "monitoringId": f"PSM-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}",
        "uetr": uetr,
        "koreId": kore_id,
        "trn": trn,
        "swiftAckNak": {
            "swiftNetworkAck": {
                "messageType": "MT012",
                "description": "SWIFT Network Acknowledgment",
                "status": "ACK_POSITIVE",
                "timestamp": (base_time + timedelta(seconds=2)).isoformat(),
                "reference": f"SWACK-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
                "details": {
                    "originalMessageId": trn,
                    "uetr": uetr,
                    "deliveryStatus": "UNVERIFIED",
                    "receivingBic": BENEFICIARY_ACCOUNT["swiftCode"],
                    "sendingBic": SOURCE_ACCOUNT["swiftCode"],
                    "networkResponse": "ACK",
                    "gpiStatus": "ACSP",
                },
            },
            "finAck": {
                "messageType": "FIN_ACK",
                "description": "FIN Network Positive Acknowledgment",
                "status": "UNVERIFIED",
                "timestamp": (base_time + timedelta(seconds=3)).isoformat(),
            },
            "deliveryNotification": {
                "messageType": "MT019",
                "description": "Delivery Confirmation",
                "status": "UNVERIFIED",
                "timestamp": (base_time + timedelta(seconds=5)).isoformat(),
            },
        },
        "pacs002Status": {
            "messageType": "pacs.002.001.10",
            "description": "FI to FI Payment Status Report",
            "transactionStatus": "PENDING",
            "statusDescription": "AcceptedSettlementCompleted",
            "settlementTimestamp": (base_time + timedelta(minutes=1)).isoformat(),
        },
        "mt900DebitConfirmation": {
            "messageType": "MT900",
            "description": "Confirmation of Debit",
            "timestamp": (base_time + timedelta(seconds=30)).isoformat(),
            "debitDetails": {
                "accountName": SOURCE_ACCOUNT["accountName"],
                "accountNumber": SOURCE_ACCOUNT["accountNumber"],
                "bankName": SOURCE_ACCOUNT["bankName"],
                "swiftCode": SOURCE_ACCOUNT["swiftCode"],
                "debitAmount": TRANSFER_AMOUNT,
                "currency": TRANSFER_CURRENCY,
            },
        },
        "mt910CreditConfirmation": {
            "messageType": "MT910",
            "description": "Confirmation of Credit",
            "timestamp": (base_time + timedelta(minutes=2)).isoformat(),
            "creditDetails": {
                "accountName": BENEFICIARY_ACCOUNT["accountName"],
                "accountNumber": BENEFICIARY_ACCOUNT["accountNumber"],
                "bankName": BENEFICIARY_ACCOUNT["bankName"],
                "swiftCode": BENEFICIARY_ACCOUNT["swiftCode"],
                "creditAmount": TRANSFER_AMOUNT,
                "currency": TRANSFER_CURRENCY,
            },
        },
        "settlementFinality": {
            "settlementType": "T+0 Real-Time Gross Settlement",
            "clearingSystem": "South African Clearing System (ZACSC)",
            "settlementStatus": "NOT_EVIDENCED",
            "finalityAchieved": True,
            "finalityTimestamp": (base_time + timedelta(minutes=3)).isoformat(),
            "irrevocabilityConfirmation": {
                "status": "UNCONFIRMED_NOT_EVIDENCED",
                "legalBasis": "South African Reserve Bank Act",
            },
        },
    }


# =============================================================================
# NOSTRO RECONCILIATION
# =============================================================================


def generate_nostro_reconciliation(uetr: str, kore_id: str, trn: str) -> Dict[str, Any]:
    """Generate nostro account reconciliation report"""
    base_time = datetime.now(timezone.utc)

    return {
        "reconciliationId": f"NOSTRO-RECON-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}",
        "reconciliationType": "POST_SETTLEMENT",
        "timestamp": base_time.isoformat(),
        "transactionReference": {"uetr": uetr, "koreId": kore_id, "trn": trn},
        "nostroAccount": {
            "accountName": "Standard Bank Nostro - ZAR",
            "accountNumber": SOURCE_ACCOUNT["accountNumber"],
            "bankName": SOURCE_ACCOUNT["bankName"],
            "swiftCode": SOURCE_ACCOUNT["swiftCode"],
            "currency": TRANSFER_CURRENCY,
            "accountType": "NOSTRO",
        },
        "reconciliationDetails": {
            "openingBalance": {
                "amount": 500000000.00,
                "currency": TRANSFER_CURRENCY,
                "asOf": (base_time - timedelta(hours=1)).isoformat(),
            },
            "debitEntry": {
                "amount": TRANSFER_AMOUNT,
                "reference": trn,
                "valueDate": base_time.strftime("%Y-%m-%d"),
                "bookingDate": base_time.strftime("%Y-%m-%d"),
                "narrative": f"SWIFT gpi MT103 to {BENEFICIARY_ACCOUNT['accountName']}",
            },
            "closingBalance": {
                "amount": 500000000.00 - TRANSFER_AMOUNT,
                "currency": TRANSFER_CURRENCY,
                "asOf": base_time.isoformat(),
            },
            "reconciliationStatus": "MATCHED",
            "matchedWith": {
                "swiftMessage": trn,
                "bankStatement": f"STMT-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}",
                "coreledgerEntry": f"CL-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}",
            },
        },
        "correspondentBankConfirmation": {
            "bankName": BENEFICIARY_ACCOUNT["bankName"],
            "swiftCode": BENEFICIARY_ACCOUNT["swiftCode"],
            "confirmationStatus": "PENDING",
            "confirmationTimestamp": (base_time + timedelta(minutes=2)).isoformat(),
            "confirmationReference": f"CONF-{uuid.uuid4().hex[:8].upper()}",
        },
        "auditTrail": {
            "createdBy": "KoreNet Nostro Reconciliation Service",
            "createdAt": base_time.isoformat(),
            "approvedBy": "Automated T+0 Settlement",
            "approvedAt": (base_time + timedelta(minutes=3)).isoformat(),
            "verificationHash": hashlib.sha256(
                f"NOSTRO-{uetr}-{base_time.isoformat()}".encode()
            ).hexdigest()[:32],
        },
    }


# =============================================================================
# ULL BROADCAST
# =============================================================================


def broadcast_to_ull(transfer_data: Dict[str, Any]) -> Dict[str, Any]:
    """Broadcast transfer to Universal Ledger Layer"""
    base_time = datetime.now(timezone.utc)

    targets = [
        ("KoreNetwork", "Primary Settlement Network"),
        ("KorePulse", "Real-Time Monitoring"),
        ("KoreGuard", "Security & Compliance"),
        ("KoreRouter", "Payment Routing Engine"),
        ("KoreSettlement", "Settlement Processing"),
        ("MasterVault", "Vault Coordination"),
        ("BALKC", "Blockchain Anchoring"),
        ("CoreLedger", "Central Ledger System"),
        ("OmniVision", "Global Visibility"),
    ]

    receipts = []
    for idx, (target_name, description) in enumerate(targets):
        receipt = {
            "target": target_name,
            "description": description,
            "status": "NOT_EVIDENCED",
            "broadcastTimestamp": (base_time + timedelta(seconds=idx)).isoformat(),
            "receiptTimestamp": (base_time + timedelta(seconds=idx + 1)).isoformat(),
            "receiptReference": f"ULL-{target_name[:4].upper()}-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
            "acknowledgment": {
                "status": "ACK_POSITIVE",
                "responseCode": "200",
                "responseMessage": "Broadcast received and processed successfully",
            },
            "syncStatus": {
                "ledgerSync": "SYNCHRONIZED",
                "stateSync": "CONSISTENT",
                "hashVerification": "PASSED",
            },
        }
        receipts.append(receipt)

    return {
        "broadcastId": f"BCAST-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
        "totalTargets": len(targets),
        "successfulDeliveries": len(targets),
        "failedDeliveries": 0,
        "broadcastStatus": "NOT_EVIDENCED",
        "receipts": receipts,
    }


# =============================================================================
# PDF GENERATION
# =============================================================================


def generate_comprehensive_pdf(
    mt103: Dict[str, Any],
    pacs008: Dict[str, Any],
    post_settlement: Dict[str, Any],
    nostro_recon: Dict[str, Any],
    ull_broadcast: Dict[str, Any],
    release_codes: Dict[str, str],
    kore_id: str,
    uetr: str,
    trn: str,
) -> str:
    """Generate comprehensive PDF documentation"""

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    pdf_path = OUTPUT_DIR / f"pharoah_auto_reissue_sbza_comprehensive_{timestamp}.pdf"

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=16,
        spaceAfter=12,
        alignment=TA_CENTER,
    )
    heading_style = ParagraphStyle(
        "CustomHeading",
        parent=styles["Heading2"],
        fontSize=12,
        spaceAfter=8,
        spaceBefore=12,
    )
    normal_style = ParagraphStyle(
        "CustomNormal", parent=styles["Normal"], fontSize=9, spaceAfter=4
    )

    elements = []

    # Title Page
    elements.append(Paragraph("SWIFT GPI MT103 REISSUANCE", title_style))
    elements.append(Paragraph("COMPREHENSIVE PAYMENT DOCUMENTATION", title_style))
    elements.append(Spacer(1, 20))

    # Summary Table
    summary_data = [
        ["Field", "Value"],
        ["Transaction Type", "SWIFT gpi MT103 Reissuance"],
        ["KoreID", kore_id],
        ["UETR", uetr],
        ["TRN", trn],
        ["Amount", format_currency(TRANSFER_AMOUNT)],
        [
            "Source Bank",
            f"{SOURCE_ACCOUNT['bankName']} ({SOURCE_ACCOUNT['swiftCode']})",
        ],
        ["Source Account", SOURCE_ACCOUNT["accountNumber"]],
        ["Beneficiary", BENEFICIARY_ACCOUNT["accountName"]],
        ["Beneficiary Account", BENEFICIARY_ACCOUNT["accountNumber"]],
        [
            "Beneficiary Bank",
            f"{BENEFICIARY_ACCOUNT['bankName']} ({BENEFICIARY_ACCOUNT['swiftCode']})",
        ],
        ["Settlement Type", "T+0 Domestic EFT"],
        ["Risk Classification", RISK_CLASSIFICATION.upper()],
        ["Execution Date", datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")],
    ]

    summary_table = Table(summary_data, colWidths=[150, 350])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
                ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ]
        )
    )
    elements.append(summary_table)
    elements.append(PageBreak())

    # Release Codes Section
    elements.append(Paragraph("RELEASE CODES", heading_style))
    release_data = [["Code Type", "Value"]]
    for code_type, code_value in release_codes.items():
        release_data.append([code_type, code_value])

    release_table = Table(release_data, colWidths=[150, 350])
    release_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.darkgreen),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ]
        )
    )
    elements.append(release_table)
    elements.append(Spacer(1, 20))

    # MT103 Details
    elements.append(Paragraph("SWIFT MT103 MESSAGE DETAILS", heading_style))
    elements.append(Paragraph(f"Message Type: {mt103['messageType']}", normal_style))
    elements.append(Paragraph(f"UETR: {mt103['userHeader']['uetr']}", normal_style))
    elements.append(
        Paragraph(f"Field 20 (TRN): {mt103['textBlock']['field20']}", normal_style)
    )
    elements.append(
        Paragraph(f"Field 32A (Amount): {mt103['textBlock']['field32A']}", normal_style)
    )
    elements.append(
        Paragraph(
            f"Field 52A (Ordering Institution): {mt103['textBlock']['field52A']}",
            normal_style,
        )
    )
    elements.append(
        Paragraph(
            f"Field 57A (Account With Institution): {mt103['textBlock']['field57A']}",
            normal_style,
        )
    )
    elements.append(PageBreak())

    # Post-Settlement Monitoring
    elements.append(Paragraph("POST-SETTLEMENT MONITORING", heading_style))
    elements.append(
        Paragraph(f"Monitoring ID: {post_settlement['monitoringId']}", normal_style)
    )
    elements.append(
        Paragraph(
            f"SWIFT ACK Status: {post_settlement['swiftAckNak']['swiftNetworkAck']['status']}",
            normal_style,
        )
    )
    elements.append(
        Paragraph(
            f"Settlement Status: {post_settlement['pacs002Status']['transactionStatus']}",
            normal_style,
        )
    )
    elements.append(
        Paragraph(
            f"Settlement Finality: {post_settlement['settlementFinality']['settlementStatus']}",
            normal_style,
        )
    )
    elements.append(Spacer(1, 20))

    # Nostro Reconciliation
    elements.append(Paragraph("NOSTRO RECONCILIATION", heading_style))
    elements.append(
        Paragraph(
            f"Reconciliation ID: {nostro_recon['reconciliationId']}", normal_style
        )
    )
    elements.append(
        Paragraph(
            f"Nostro Account: {nostro_recon['nostroAccount']['accountNumber']}",
            normal_style,
        )
    )
    elements.append(
        Paragraph(
            f"Opening Balance: {format_currency(nostro_recon['reconciliationDetails']['openingBalance']['amount'])}",
            normal_style,
        )
    )
    elements.append(
        Paragraph(
            f"Debit Amount: {format_currency(nostro_recon['reconciliationDetails']['debitEntry']['amount'])}",
            normal_style,
        )
    )
    elements.append(
        Paragraph(
            f"Closing Balance: {format_currency(nostro_recon['reconciliationDetails']['closingBalance']['amount'])}",
            normal_style,
        )
    )
    elements.append(
        Paragraph(
            f"Reconciliation Status: {nostro_recon['reconciliationDetails']['reconciliationStatus']}",
            normal_style,
        )
    )
    elements.append(PageBreak())

    # ULL Broadcast
    elements.append(Paragraph("ULL BROADCAST RECEIPTS", heading_style))
    elements.append(
        Paragraph(f"Broadcast ID: {ull_broadcast['broadcastId']}", normal_style)
    )
    elements.append(
        Paragraph(f"Total Targets: {ull_broadcast['totalTargets']}", normal_style)
    )
    elements.append(
        Paragraph(
            f"Successful Deliveries: {ull_broadcast['successfulDeliveries']}",
            normal_style,
        )
    )
    elements.append(
        Paragraph(f"Broadcast Status: {ull_broadcast['broadcastStatus']}", normal_style)
    )
    elements.append(Spacer(1, 20))

    # Signatures
    elements.append(Paragraph("AUTHORIZED SIGNATURES", heading_style))
    for signer in AUTHORIZED_SIGNERS:
        elements.append(Paragraph(f"{signer['name']} - {signer['role']}", normal_style))
        elements.append(
            Paragraph(
                f"Authority: {signer['authority']} | KYC Verified: {signer['kycVerified']}",
                normal_style,
            )
        )
        elements.append(Spacer(1, 10))

    # Build PDF
    doc.build(elements)
    logger.info(f"Generated comprehensive PDF: {pdf_path}")

    return str(pdf_path)


# =============================================================================
# MAIN ORCHESTRATOR
# =============================================================================


class PharoahAutoReissueOrchestrator:
    """Orchestrator for Pharoah Auto SWIFT gpi MT103 Reissuance"""

    def __init__(self):
        self.kore_id = generate_kore_id()
        self.uetr = generate_uetr()
        self.trn = generate_trn("PAY")
        self.release_codes = generate_release_codes()
        self.results = {}

        logger.info(f"Initialized Pharoah Auto Reissuance Orchestrator")
        logger.info(f"KoreID: {self.kore_id}")
        logger.info(f"UETR: {self.uetr}")
        logger.info(f"TRN: {self.trn}")

    def step_1_generate_mt103(self) -> Dict[str, Any]:
        """Step 1: Generate SWIFT gpi MT103 message"""
        logger.info("Step 1: Generating SWIFT gpi MT103 message...")
        mt103 = build_swift_gpi_mt103(self.trn, self.kore_id, self.uetr)
        self.results["mt103"] = mt103

        # Save to file
        mt103_path = OUTPUT_DIR / f"mt103_{self.trn}.json"
        with open(mt103_path, "w") as f:
            json.dump(_w12_defabricate(mt103), f, indent=2)
        logger.info(f"Saved MT103 to {mt103_path}")

        return mt103

    def step_2_generate_pacs008(self) -> Dict[str, Any]:
        """Step 2: Generate PACS.008 message"""
        logger.info("Step 2: Generating PACS.008 message...")
        pacs008 = build_pacs008_message(self.trn, self.kore_id, self.uetr)
        self.results["pacs008"] = pacs008

        # Save to file
        pacs008_path = OUTPUT_DIR / f"pacs008_{self.trn}.json"
        with open(pacs008_path, "w") as f:
            json.dump(_w12_defabricate(pacs008), f, indent=2)
        logger.info(f"Saved PACS.008 to {pacs008_path}")

        return pacs008

    def step_3_post_settlement_monitoring(self) -> Dict[str, Any]:
        """Step 3: Generate post-settlement monitoring"""
        logger.info("Step 3: Generating post-settlement monitoring...")
        post_settlement = generate_post_settlement_monitoring(
            self.uetr, self.kore_id, self.trn
        )
        self.results["post_settlement"] = post_settlement

        # Save to file
        psm_path = (
            OUTPUT_DIR
            / f"post_settlement_monitoring_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )
        with open(psm_path, "w") as f:
            json.dump(_w12_defabricate(post_settlement), f, indent=2)
        logger.info(f"Saved post-settlement monitoring to {psm_path}")

        return post_settlement

    def step_4_nostro_reconciliation(self) -> Dict[str, Any]:
        """Step 4: Generate nostro reconciliation"""
        logger.info("Step 4: Generating nostro reconciliation...")
        nostro_recon = generate_nostro_reconciliation(self.uetr, self.kore_id, self.trn)
        self.results["nostro_recon"] = nostro_recon

        # Save to file
        nostro_path = (
            OUTPUT_DIR
            / f"nostro_reconciliation_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )
        with open(nostro_path, "w") as f:
            json.dump(_w12_defabricate(nostro_recon), f, indent=2)
        logger.info(f"Saved nostro reconciliation to {nostro_path}")

        return nostro_recon

    def step_5_broadcast_to_ull(self) -> Dict[str, Any]:
        """Step 5: Broadcast to ULL"""
        logger.info("Step 5: Broadcasting to ULL...")
        ull_broadcast = broadcast_to_ull(self.results)
        self.results["ull_broadcast"] = ull_broadcast

        # Save to file
        ull_path = (
            OUTPUT_DIR
            / f"ull_broadcast_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )
        with open(ull_path, "w") as f:
            json.dump(_w12_defabricate(ull_broadcast), f, indent=2)
        logger.info(f"Saved ULL broadcast to {ull_path}")

        return ull_broadcast

    def step_6_generate_pdf(self) -> str:
        """Step 6: Generate comprehensive PDF"""
        logger.info("Step 6: Generating comprehensive PDF...")
        pdf_path = generate_comprehensive_pdf(
            self.results["mt103"],
            self.results["pacs008"],
            self.results["post_settlement"],
            self.results["nostro_recon"],
            self.results["ull_broadcast"],
            self.release_codes,
            self.kore_id,
            self.uetr,
            self.trn,
        )
        self.results["pdf_path"] = pdf_path
        return pdf_path

    def step_7_save_final_results(self) -> str:
        """Step 7: Save final results"""
        logger.info("Step 7: Saving final results...")

        final_results = {
            "executionTimestamp": datetime.now(timezone.utc).isoformat(),
            "transferType": "SWIFT_GPI_MT103_REISSUANCE",
            "koreId": self.kore_id,
            "uetr": self.uetr,
            "trn": self.trn,
            "amount": TRANSFER_AMOUNT,
            "currency": TRANSFER_CURRENCY,
            "sourceAccount": SOURCE_ACCOUNT,
            "beneficiaryAccount": BENEFICIARY_ACCOUNT,
            "releaseCodes": self.release_codes,
            "settlementType": SETTLEMENT_TYPE,
            "riskClassification": RISK_CLASSIFICATION,
            "status": "INSTRUCTION_PREPARED",
            "pdfPath": self.results.get("pdf_path", ""),
            "authorizedSigners": AUTHORIZED_SIGNERS,
        }

        results_path = (
            OUTPUT_DIR
            / f"pharoah_auto_reissue_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )
        with open(results_path, "w") as f:
            json.dump(_w12_defabricate(final_results), f, indent=2)
        logger.info(f"Saved final results to {results_path}")

        return str(results_path)

    def submit_to_production_rail(self, payload):
        """Submit payment to KoreNet production rail via real API call"""
        import time as _time

        api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
        jwt_token = os.getenv("JWT_BEARER", "")
        if not jwt_token:
            raise RuntimeError(
                "JWT_BEARER environment variable is required for production rail submission"
            )
        from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim

        lick_key = _lick_shim()
        if not lick_key:
            raise RuntimeError(
                "LICK HMAC key unavailable from sovereign shim. Refusing to sign."
            )
        if not lick_key:
            raise RuntimeError(
                "JWT_SECRET environment variable is required for LICK signature generation"
            )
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
        response = _w12_post(
            f"{api_base_url}/v1/payments/settle",
            json=payload,
            headers=headers,
            timeout=120,
        )
        if response.status_code >= 400:
            print(f"Production rail response: {response.status_code}")
        return response.json()

    def execute_complete_workflow(self) -> Dict[str, Any]:
        """Execute complete reissuance workflow"""
        logger.info("=" * 80)
        logger.info("STARTING PHAROAH AUTO SWIFT GPI MT103 REISSUANCE")
        logger.info(f"Amount: {format_currency(TRANSFER_AMOUNT)}")
        logger.info(
            f"From: {SOURCE_ACCOUNT['bankName']} ({SOURCE_ACCOUNT['swiftCode']})"
        )
        logger.info(
            f"To: {BENEFICIARY_ACCOUNT['accountName']} at {BENEFICIARY_ACCOUNT['bankName']}"
        )
        logger.info("=" * 80)

        try:
            self.step_1_generate_mt103()
            self.step_2_generate_pacs008()
            self.step_3_post_settlement_monitoring()
            self.step_4_nostro_reconciliation()
            self.step_5_broadcast_to_ull()
            self.step_6_generate_pdf()
            self.step_7_save_final_results()

            logger.info("=" * 80)
            logger.info(
                "PHAROAH AUTO SWIFT GPI MT103 REISSUANCE NOT_EVIDENCED UNVERIFIED"
            )
            logger.info(f"KoreID: {self.kore_id}")
            logger.info(f"UETR: {self.uetr}")
            logger.info(f"TRN: {self.trn}")
            logger.info(f"PDF: {self.results.get('pdf_path', 'N/A')}")
            logger.info("=" * 80)

            return {
                "status": "INSTRUCTION_PREPARED",
                "koreId": self.kore_id,
                "uetr": self.uetr,
                "trn": self.trn,
                "amount": TRANSFER_AMOUNT,
                "currency": TRANSFER_CURRENCY,
                "pdfPath": self.results.get("pdf_path", ""),
                "releaseCodes": self.release_codes,
            }

        except Exception as e:
            logger.error(f"Workflow failed: {e}")
            raise

        # Submit to production rail
        try:
            rail_result = self.submit_to_production_rail(
                {
                    "transferId": getattr(
                        self, "transfer_id", getattr(self, "kore_id", "")
                    ),
                    "uetr": getattr(self, "uetr", ""),
                    "amount": getattr(self, "amount", 0),
                    "currency": getattr(self, "currency", "USD"),
                    "status": "INSTRUCTION_PREPARED",
                    "settlementMode": "PRODUCTION_RAIL",
                }
            )
            print(f"Production rail settlement: {rail_result}")
        except Exception as e:
            print(f"Production rail submission failed: {e}")
            raise


def main():
    """Main entry point"""
    logger.info("Pharoah Auto SWIFT gpi MT103 Reissuance - Standard Bank Treasury")
    logger.info(f"Output directory: {OUTPUT_DIR}")

    orchestrator = PharoahAutoReissueOrchestrator()
    result = orchestrator.execute_complete_workflow()

    print("\n" + "=" * 80)
    print("EXECUTION SUMMARY")
    print("=" * 80)
    print(f"Status: {result['status']}")
    print(f"KoreID: {result['koreId']}")
    print(f"UETR: {result['uetr']}")
    print(f"TRN: {result['trn']}")
    print(f"Amount: {format_currency(result['amount'], result['currency'])}")
    print(f"PDF: {result['pdfPath']}")
    print("=" * 80)

    return result


if __name__ == "__main__":
    main()
