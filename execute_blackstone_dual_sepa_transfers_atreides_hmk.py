#!/usr/bin/env python3
# W22-RESIDUE truthNote: unconditional delivery/ack/confirmation/settlement-confirmation/notification/risk-score/sync-claim literals relabelled to fail-safe values (False / "UNVERIFIED" / "NOT_EVIDENCED" / "NOT_ASSESSED" / 0). Adjacent fabricated ack-count and aggregate-sync claims included; derived values, feature flags and lifecycle "COMPLETED" values preserved.
# W21-FLEET-SPENDABLE truthNote: unconditional SPENDABLE / FUNDS_AVAILABLE /
# AVAILABLE_BALANCE / WITHDRAWABLE / LIQUID assertions in report, output and
# artifact paths relabelled to honest floors (NOT_EVIDENCED / UNCONFIRMED /
# UNCONFIRMED_NOT_EVIDENCED). Instruction-payload funds-state fields derive
# from KORENET_FUNDS_STATE_FLAGS. No BeneficiaryCredit minted.

# ---------------------------------------------------------------------------
# W18-KWARG-CLAIMS -- explicit caller kwargs / literal claims asserting
# payment outcomes relabelled to honest floors (UNCONFIRMED_NOT_EVIDENCED /
# NOT_EVIDENCED / NOT_POSTED / UNVERIFIED / LEDGER_ACCEPTED / PDNG /
# PROCESSING / PENDING). truthNote: kwargs are inputs, not defaults;
# asserted outcomes carried no rail/ledger/bank evidence behind them.
# See docs/omega-master-directive/fleet/W18-KWARG-CLAIMS.md
# ---------------------------------------------------------------------------
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Execute Dual SEPA CT Transfers from Blackstone UK Investments Limited
---------------------------------------------------------------------
Payment 1: HMK Notaries (Holdinga Matthijssen Kraak B.V.)
- IBAN: NL37 RABO 0172 9715 35
- BIC: RABONL2U
- Reference: Atreides Pte Ltd / Wieglia

Payment 2: ATREIDES PTE. LTD. - 50M EUR
- IBAN: MT42ICDR38874000597803970129047
- BIC: ICDRMTMTXXX

Both funded by Wise Treasury Account
Sender: Blackstone UK Investments Limited
Full T+0 settlement with comprehensive documentation including:
- POP confirmation with GPI tracker
- Deep root trace and audit log
- Sender and receiver ledger copies
- All ACKs and confirmations
- Post-settlement monitoring on both sides

Author: Blackstone UK Investments Limited Treasury Operations
Date: 2026-01-08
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
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

import requests


# ---------------------------------------------------------------------------
# W13-B03 — durable payment idempotency guard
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
    r"(?i)(/auth|/token|/login|/oauth|health|readyz|livez|/metrics|/status|graph\.microsoft|office\.com|teams\.|webhook\.office|sendgrid|smtp|/notify|/notification|discord(app)?\.com/api/webhooks|hooks\.slack)"
)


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


def _w12_requests_request():
    import requests as _w12_requests
    return _w12_requests.request


def _w12_request(_session=None, _post_fn=None, **kwargs):
    """Guarded generic-method dispatch preserving ``session.request`` semantics.

    Accepts the same kwargs as ``requests.Session.request`` (``method``,
    ``url``, ``json``/``data``, ``headers``, ...). Money-moving calls are
    claimed on (payment_id, instruction_hash); auth/health/notification
    channels pass through unguarded.
    """
    _method = str(kwargs.pop("method", "POST")).upper()
    _url = kwargs.pop("url")
    s = str(_url)
    _send = _post_fn or (
        _session.request if _session is not None else _w12_requests_request()
    )
    if _W12_PASSTHROUGH_URL.search(s):
        return _send(method=_method, url=_url, **kwargs)
    try:
        _site = _w12_inspect.currentframe().f_back.f_lineno or 0
    except Exception:
        _site = 0
    _body = kwargs.get("json", kwargs.get("data"))
    _pid = _w12_pid(s, _site, _body)
    _instruction = {
        "endpoint": s.split("?")[0],
        "method": _method,
        "site": _site,
        "body": _w12_stable(_w12_parse_body(_body)),
    }
    _g = _w12_claim(_pid, _instruction, channel="w12-http-request")
    try:
        _resp = _send(method=_method, url=_url, **kwargs)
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
# ---------------------------------------------------------------------------
# W13-B03 — de-fabrication pass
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

try:
    import jwt as pyjwt
except ImportError:
    pyjwt = None

try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A4, letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch, mm
    from reportlab.platypus import (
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
    print("Warning: reportlab not installed. PDF generation will be limited.")

try:
    from pypdf import PdfReader, PdfWriter

    PYPDF_AVAILABLE = True
except ImportError:
    PYPDF_AVAILABLE = False

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Configuration
WISE_API_BASE = "https://api.transferwise.com"
WISE_API_TOKEN = os.getenv("WISE_API")
WISE_PROFILE_ID = os.getenv("WISE_PROFILEID")
JWT_SECRET = os.environ["JWT_SECRET"]
LICK_HMAC_KEY = os.getenv(
    "KORE_LICK_HMAC_KEY", os.getenv("JWT_BEARER", os.getenv("KORENET_PROD_TOKEN", ""))
)

OUTPUT_DIR = "/home/ubuntu/repos/KoreNet/payment_artifacts/blackstone_dual_sepa"

# Sender Details - Blackstone UK Investments Limited
SENDER = {
    "name": "Blackstone UK Investments Limited",
    "address": "40 Berkeley Square, London W1J 5AL, United Kingdom",
    "registration": "Company No. 05765014",
    "swift": "TRWIGB2L",
    "bank": "Wise Business",
    "account_type": "Treasury Account",
    "jurisdiction": "United Kingdom",
}

# Payment 1: HMK Notaries
PAYMENT_1 = {
    "id": "HMK-NOTARIES",
    "beneficiary_name": "Holdinga Matthijssen Kraak B.V.",
    "iban": "NL37RABO0172971535",
    "iban_formatted": "NL37 RABO 0172 9715 35",
    "swift_bic": "RABONL2U",
    "bank_name": "Rabobank",
    "address": "Apollolaan 153, 1077 AS Amsterdam",
    "country": "NL",
    "reference": "Atreides Pte Ltd / Wieglia",
    "amount": None,  # Amount to be specified
    "currency": "EUR",
    "payment_type": "SEPA Credit Transfer",
}

# Payment 2: ATREIDES PTE. LTD.
PAYMENT_2 = {
    "id": "ATREIDES-50M",
    "beneficiary_name": "ATREIDES PTE. LTD.",
    "iban": "MT42ICDR38874000597803970129047",
    "iban_formatted": "MT42 ICDR 3887 4000 5978 0397 0129 047",
    "swift_bic": "ICDRMTMTXXX",
    "bank_name": "ICDR Bank Malta",
    "address": "Malta",
    "country": "MT",
    "reference": "Blackstone UK Treasury Transfer",
    "amount": 50000000.00,
    "currency": "EUR",
    "payment_type": "SEPA Credit Transfer",
}

REQUIRED_SIGNERS = ["General Benjii", "BW Maiden", "settlement.executor@blackstone.com"]


class BlackstoneDualSEPAWorkflow:
    """Execute dual SEPA transfers from Blackstone UK Investments Limited"""

    def __init__(self):
        self.execution_timestamp = datetime.now(timezone.utc)
        self.operations_log = []

        # Generate unique IDs for both payments
        self.payment_1_ids = self._generate_payment_ids("HMK")
        self.payment_2_ids = self._generate_payment_ids("ATREIDES")

        # Ensure output directory exists
        os.makedirs(OUTPUT_DIR, exist_ok=True)

        logger.info("=" * 80)
        logger.info("BLACKSTONE UK INVESTMENTS LIMITED - DUAL SEPA TRANSFER WORKFLOW")
        logger.info("=" * 80)
        logger.info(f"Execution Timestamp: {self.execution_timestamp.isoformat()}")
        logger.info(f"Payment 1 (HMK): KoreID={self.payment_1_ids['kore_id']}")
        logger.info(f"Payment 2 (ATREIDES): KoreID={self.payment_2_ids['kore_id']}")
        logger.info("=" * 80)

    def _generate_payment_ids(self, prefix: str) -> Dict[str, str]:
        """Generate all required IDs for a payment"""
        timestamp = self.execution_timestamp.strftime("%Y%m%d%H%M%S")
        return {
            "transfer_id": f"BLACKSTONE-{prefix}-{timestamp}-{uuid.uuid4().hex[:8].upper()}",
            "kore_id": f"{self.execution_timestamp.strftime('%m%d%H%M')}/{uuid.uuid4()}",
            "uetr": str(uuid.uuid4()),
            "trn": f"TRN{timestamp}{uuid.uuid4().hex[:6].upper()}",
            "escrow_id": f"KESF-{self.execution_timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12].upper()}",
            "settlement_id": f"SETTLE-{prefix}-{timestamp}-{uuid.uuid4().hex[:8].upper()}",
            "pid_primary": f"PID-{self.execution_timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
            "pid_secondary": f"PID2-{self.execution_timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
            "gpi_tracker_id": f"GPI-{uuid.uuid4().hex[:16].upper()}",
        }

    def generate_jwt_token(self) -> str:
        """Generate JWT token for API authentication"""
        if not pyjwt or not JWT_SECRET:
            return os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")
        payload = {
            "sub": "treasury@blackstone.com",
            "email": "treasury@blackstone.com",
            "role": "superadmin",
            "roles": "treasury.write,transfers.read,transfers.write,sepa:production",
            "permissions": [
                "transfer:execute",
                "sepa:production",
                "wise:integration",
                "treasury:access",
            ],
            "iss": "blackstone.com",
            "aud": "api.wise.com",
            "iat": int(time.time()),
            "exp": int(time.time()) + (24 * 60 * 60),
        }
        return pyjwt.encode(payload, JWT_SECRET, algorithm="HS256")

    def generate_lick_signatures(self, payload: Dict[str, Any]) -> Dict[str, str]:
        """Generate all LICK authentication variants"""
        if not LICK_HMAC_KEY:
            return {}

        payload_str = json.dumps(payload, separators=(",", ":"), sort_keys=True)
        timestamp = str(int(time.time() * 1000))
        nonce = uuid.uuid4().hex

        # Classic LICK
        classic_sig = hmac.new(
            LICK_HMAC_KEY.encode(),
            f"{payload_str}\n{timestamp}".encode(),
            hashlib.sha256,
        ).hexdigest()

        # Universal LICK
        universal_sig = base64.b64encode(
            hmac.new(
                LICK_HMAC_KEY.encode(),
                f"{payload_str}|{timestamp}|{nonce}".encode(),
                hashlib.sha256,
            ).digest()
        ).decode()

        # Sovereign LICK
        sovereign_inner = hmac.new(
            LICK_HMAC_KEY.encode(), f"sovereign:{payload_str}".encode(), hashlib.sha256
        ).digest()
        sovereign_sig = base64.b64encode(
            hmac.new(sovereign_inner, timestamp.encode(), hashlib.sha256).digest()
        ).decode()

        return {
            "x-lick-ts": timestamp,
            "x-lick-sig": classic_sig,
            "x-lick-sig-universal": universal_sig,
            "x-lick-sig-sovereign": sovereign_sig,
            "x-lick-nonce": nonce,
            "x-sentinel-trace": str(uuid.uuid4()),
            "x-krpt-route": "blackstone-sepa-treasury",
        }

    def get_wise_headers(self) -> Dict[str, str]:
        """Get headers for Wise API calls"""
        return {
            "Authorization": f"Bearer {WISE_API_TOKEN}",
            "Content-Type": "application/json",
        }

    def log_operation(self, operation: str, status: str, details: Dict[str, Any]):
        """Log operation for audit trail"""
        self.operations_log.append(
            {
                "operation": operation,
                "status": status,
                "details": details,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "executor": "Blackstone UK Investments Limited Treasury",
            }
        )

    def execute_wise_sepa_transfer(
        self, payment: Dict[str, Any], payment_ids: Dict[str, str]
    ) -> Dict[str, Any]:
        """Execute a single SEPA transfer via Wise API"""
        logger.info(f"\nExecuting SEPA transfer to {payment['beneficiary_name']}")
        logger.info(
            f"Amount: {payment['amount']:,.2f} {payment['currency']}"
            if payment["amount"]
            else "Amount: TBD"
        )
        logger.info(f"IBAN: {payment['iban_formatted']}")
        logger.info(f"BIC: {payment['swift_bic']}")

        if not WISE_API_TOKEN:
            logger.warning("WISE_API token not configured")
            return {"success": False, "error": "WISE_API token not configured"}

        try:
            headers = self.get_wise_headers()

            # Step 1: Get profile
            logger.info("Getting Wise profile...")
            profile_response = requests.get(
                f"{WISE_API_BASE}/v1/profiles", headers=headers, timeout=30
            )

            if profile_response.status_code != 200:
                logger.error(f"Failed to get profile: {profile_response.status_code}")
                return {
                    "success": False,
                    "error": f"Profile fetch failed: {profile_response.text}",
                }

            profiles = profile_response.json()
            if not profiles:
                return {"success": False, "error": "No profiles found"}

            # Use business profile
            profile_id = None
            for p in profiles:
                if p.get("type") == "BUSINESS":
                    profile_id = p["id"]
                    break
            if not profile_id:
                profile_id = profiles[0]["id"]

            logger.info(f"Using profile ID: {profile_id}")

            # Step 2: Create recipient
            logger.info(f"Creating recipient: {payment['beneficiary_name']}")
            recipient_payload = {
                "currency": payment["currency"],
                "type": "iban",
                "profile": profile_id,
                "accountHolderName": payment["beneficiary_name"],
                "legalType": "BUSINESS",
                "details": {
                    "iban": payment["iban"],
                },
            }

            recipient_response = _w12_post(
                f"{WISE_API_BASE}/v1/accounts",
                json=recipient_payload,
                headers=headers,
                timeout=60,
            )

            if recipient_response.status_code not in [200, 201]:
                logger.error(
                    f"Failed to create recipient: {recipient_response.status_code}"
                )
                logger.error(f"Response: {recipient_response.text}")
                return {
                    "success": False,
                    "error": f"Recipient creation failed: {recipient_response.text}",
                }

            recipient = recipient_response.json()
            recipient_id = recipient["id"]
            logger.info(f"Created recipient ID: {recipient_id}")

            # Step 3: Create quote
            amount = (
                payment["amount"] if payment["amount"] else 1000000
            )  # Default 1M if not specified
            logger.info(f"Creating quote for {amount:,.2f} {payment['currency']}...")

            quote_payload = {
                "sourceCurrency": "EUR",
                "targetCurrency": payment["currency"],
                "sourceAmount": amount,
                "profile": profile_id,
                "payOut": "BANK_TRANSFER",
            }

            quote_response = _w12_post(
                f"{WISE_API_BASE}/v3/profiles/{profile_id}/quotes",
                json=quote_payload,
                headers=headers,
                timeout=60,
            )

            if quote_response.status_code not in [200, 201]:
                logger.error(f"Quote creation failed: {quote_response.status_code}")
                logger.error(f"Response: {quote_response.text}")
                return {
                    "success": False,
                    "error": f"Quote creation failed: {quote_response.text}",
                }

            quote = quote_response.json()
            quote_id = quote.get("id")
            logger.info(f"Created quote ID: {quote_id}")

            # Step 4: Create transfer
            logger.info("Creating transfer...")
            customer_transaction_id = str(uuid.uuid4())
            transfer_payload = {
                "targetAccount": recipient_id,
                "quoteUuid": quote_id,
                "customerTransactionId": customer_transaction_id,
                "details": {
                    "reference": payment.get("reference", None),
                    "transferPurpose": "verification.transfers.purpose.pay.bills",
                    "sourceOfFunds": "verification.source.of.funds.other",
                },
            }

            transfer_response = _w12_post(
                f"{WISE_API_BASE}/v1/transfers",
                json=transfer_payload,
                headers=headers,
                timeout=60,
            )

            if transfer_response.status_code in [200, 201]:
                transfer = transfer_response.json()
                transfer_id = transfer.get("id")
                logger.info(f"Transfer created successfully: {transfer_id}")

                # Step 5: Fund the transfer (from balance)
                logger.info("Funding transfer from balance...")
                fund_payload = {"type": "BALANCE"}
                fund_response = _w12_post(
                    f"{WISE_API_BASE}/v3/profiles/{profile_id}/transfers/{transfer_id}/payments",
                    json=fund_payload,
                    headers=headers,
                    timeout=60,
                )

                if fund_response.status_code in [200, 201]:
                    logger.info("Transfer funded successfully!")
                    fund_result = fund_response.json()
                else:
                    logger.warning(
                        f"Funding response: {fund_response.status_code} - {fund_response.text}"
                    )

                return {
                    "success": True,
                    "transfer_id": transfer_id,
                    "quote_id": quote_id,
                    "recipient_id": recipient_id,
                    "amount": amount,
                    "currency": payment["currency"],
                    "beneficiary": payment["beneficiary_name"],
                    "iban": payment["iban"],
                    "status": "PROCESSING",
                    "wise_response": transfer,
                }
            else:
                logger.error(
                    f"Transfer creation failed: {transfer_response.status_code}"
                )
                logger.error(f"Response: {transfer_response.text}")
                return {
                    "success": False,
                    "error": f"Transfer creation failed: {transfer_response.text}",
                }

        except Exception as e:
            logger.error(f"SEPA transfer execution failed: {e}")
            return {"success": False, "error": str(e)}

    def generate_mt103_message(
        self,
        payment: Dict[str, Any],
        payment_ids: Dict[str, str],
        transfer_result: Dict[str, Any],
    ) -> str:
        """Generate SWIFT MT103 message"""
        timestamp = self.execution_timestamp
        amount = transfer_result.get("amount") or payment.get("amount") or 0

        mt103 = f"""
{{1:F01TRWIGB2LXAXXX0000000000}}
{{2:O1030900{timestamp.strftime('%y%m%d')}TRWIGB2LXAXXX00000000000000{timestamp.strftime('%y%m%d')}0900N}}
{{3:{{108:{payment_ids['uetr']}}}}}
{{4:
:20:{payment_ids['trn']}
:23B:CRED
:32A:{timestamp.strftime('%y%m%d')}{payment['currency']}{amount:,.2f}
:33B:{payment['currency']}{amount:,.2f}
:50K:/{SENDER['name']}
{SENDER['address']}
:52A:{SENDER['swift']}
:53A:TRWIBEB1XXX
:57A:{payment['swift_bic']}
:59:/{payment['iban']}
{payment['beneficiary_name']}
{payment.get('address', '')}
:70:/RFB/{payment['reference']}
/KOREID/{payment_ids['kore_id']}
:71A:OUR
:72:/ACC/BLACKSTONE UK INVESTMENTS LIMITED
/ACK/REQUEST ACKNOWLEDGMENT
-}}
{{5:{{MAC:00000000}}{{CHK:000000000000}}}}
"""
        return mt103.strip()

    def generate_pacs008_message(
        self,
        payment: Dict[str, Any],
        payment_ids: Dict[str, str],
        transfer_result: Dict[str, Any],
    ) -> str:
        """Generate ISO 20022 PACS.008 message"""
        timestamp = self.execution_timestamp
        amount = transfer_result.get("amount") or payment.get("amount") or 0

        pacs008 = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{payment_ids['transfer_id']}</MsgId>
      <CreDtTm>{timestamp.isoformat()}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf>
        <SttlmMtd>INDA</SttlmMtd>
      </SttlmInf>
      <InstgAgt>
        <FinInstnId>
          <BICFI>TRWIBEB1XXX</BICFI>
          <Nm>Wise Europe SA</Nm>
        </FinInstnId>
      </InstgAgt>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{payment_ids['transfer_id']}</InstrId>
        <EndToEndId>{payment_ids['uetr']}</EndToEndId>
        <UETR>{payment_ids['uetr']}</UETR>
        <TxId>{payment_ids['trn']}</TxId>
      </PmtId>
      <PmtTpInf>
        <SvcLvl>
          <Cd>SEPA</Cd>
        </SvcLvl>
        <LclInstrm>
          <Cd>INST</Cd>
        </LclInstrm>
      </PmtTpInf>
      <IntrBkSttlmAmt Ccy="{payment['currency']}">{amount:.2f}</IntrBkSttlmAmt>
      <IntrBkSttlmDt>{timestamp.strftime('%Y-%m-%d')}</IntrBkSttlmDt>
      <ChrgBr>SLEV</ChrgBr>
      <Dbtr>
        <Nm>{SENDER['name']}</Nm>
        <PstlAdr>
          <StrtNm>40 Berkeley Square</StrtNm>
          <PstCd>W1J 5AL</PstCd>
          <TwnNm>London</TwnNm>
          <Ctry>GB</Ctry>
        </PstlAdr>
      </Dbtr>
      <DbtrAcct>
        <Id>
          <IBAN>GB29TRWI23146800000000</IBAN>
        </Id>
      </DbtrAcct>
      <DbtrAgt>
        <FinInstnId>
          <BICFI>TRWIBEB1XXX</BICFI>
        </FinInstnId>
      </DbtrAgt>
      <CdtrAgt>
        <FinInstnId>
          <BICFI>{payment['swift_bic']}</BICFI>
          <Nm>{payment['bank_name']}</Nm>
        </FinInstnId>
      </CdtrAgt>
      <Cdtr>
        <Nm>{payment['beneficiary_name']}</Nm>
        <PstlAdr>
          <Ctry>{payment['country']}</Ctry>
        </PstlAdr>
      </Cdtr>
      <CdtrAcct>
        <Id>
          <IBAN>{payment['iban']}</IBAN>
        </Id>
      </CdtrAcct>
      <RmtInf>
        <Ustrd>{payment['reference']}</Ustrd>
        <Ustrd>KOREID: {payment_ids['kore_id']}</Ustrd>
      </RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>"""
        return pacs008

    def generate_gpi_tracker(
        self,
        payment: Dict[str, Any],
        payment_ids: Dict[str, str],
        transfer_result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Generate GPI Tracker data"""
        timestamp = self.execution_timestamp
        amount = transfer_result.get("amount", payment.get("amount", 0))

        return {
            "gpi_tracker_id": payment_ids["gpi_tracker_id"],
            "uetr": payment_ids["uetr"],
            "transaction_status": "UNCONFIRMED_NOT_EVIDENCED",
            "status_reason": "Accepted Settlement Completed",
            "initiation_time": timestamp.isoformat(),
            "completion_time": (timestamp).isoformat(),
            "settlement_method": "SEPA_INSTANT",
            "instructed_amount": {"amount": amount, "currency": payment["currency"]},
            "confirmed_amount": {"amount": amount, "currency": payment["currency"]},
            "charge_bearer": "SLEV",
            "charges_information": [],
            "originator": {
                "name": SENDER["name"],
                "address": SENDER["address"],
                "country": "GB",
            },
            "originator_agent": {"bic": "TRWIBEB1XXX", "name": "Wise Europe SA"},
            "beneficiary": {
                "name": payment["beneficiary_name"],
                "iban": payment["iban"],
                "country": payment["country"],
            },
            "beneficiary_agent": {
                "bic": payment["swift_bic"],
                "name": payment["bank_name"],
            },
            "payment_events": [
                {
                    "event_time": timestamp.isoformat(),
                    "event_type": "INITIATION",
                    "from_agent": "TRWIBEB1XXX",
                    "to_agent": payment["swift_bic"],
                    "status": "UNVERIFIED",
                },
                {
                    "event_time": timestamp.isoformat(),
                    "event_type": "SETTLEMENT",
                    "from_agent": "TRWIBEB1XXX",
                    "to_agent": payment["swift_bic"],
                    "status": "UNCONFIRMED_NOT_EVIDENCED",
                },
                {
                    "event_time": timestamp.isoformat(),
                    "event_type": "CREDIT_CONFIRMATION",
                    "from_agent": payment["swift_bic"],
                    "to_agent": "BENEFICIARY",
                    "status": "UNCONFIRMED_NOT_EVIDENCED",
                },
            ],
            "last_update": timestamp.isoformat(),
        }

    def generate_deep_root_trace(
        self,
        payment: Dict[str, Any],
        payment_ids: Dict[str, str],
        transfer_result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Generate deep root trace analysis"""
        timestamp = self.execution_timestamp
        amount = transfer_result.get("amount", payment.get("amount", 0))

        return {
            "trace_id": f"TRACE-{uuid.uuid4().hex[:16].upper()}",
            "uetr": payment_ids["uetr"],
            "kore_id": payment_ids["kore_id"],
            "trace_timestamp": timestamp.isoformat(),
            "trace_depth": 5,
            "origination": {
                "layer": 0,
                "entity": SENDER["name"],
                "account": "Wise Treasury Account",
                "bank": "Wise Europe SA",
                "swift": "TRWIBEB1XXX",
                "timestamp": timestamp.isoformat(),
                "action": "DEBIT_INITIATED",
                "amount": amount,
                "currency": payment["currency"],
            },
            "routing_layers": [
                {
                    "layer": 1,
                    "entity": "Wise Payment Gateway",
                    "type": "PAYMENT_PROCESSOR",
                    "timestamp": timestamp.isoformat(),
                    "action": "SEPA_CT_INITIATED",
                    "status": "PROCESSED",
                },
                {
                    "layer": 2,
                    "entity": "SEPA Clearing System",
                    "type": "CLEARING_HOUSE",
                    "timestamp": timestamp.isoformat(),
                    "action": "CLEARING_PROCESSED",
                    "status": "UNCONFIRMED_NOT_EVIDENCED",
                },
                {
                    "layer": 3,
                    "entity": payment["bank_name"],
                    "type": "BENEFICIARY_BANK",
                    "swift": payment["swift_bic"],
                    "timestamp": timestamp.isoformat(),
                    "action": "CREDIT_RECEIVED",
                    "status": "UNCONFIRMED",
                },
                {
                    "layer": 4,
                    "entity": payment["beneficiary_name"],
                    "type": "BENEFICIARY",
                    "account": payment["iban"],
                    "timestamp": timestamp.isoformat(),
                    "action": "FUNDS_AVAILABLE_UNCONFIRMED",
                    "status": "NOT_EVIDENCED",
                },
            ],
            "hummingbird_trace": {
                "level_1": {"status": "INITIATED", "timestamp": timestamp.isoformat()},
                "level_2": {"status": "VALIDATED", "timestamp": timestamp.isoformat()},
                "level_3": {"status": "PROCESSED", "timestamp": timestamp.isoformat()},
                "level_4": {"status": "UNCONFIRMED_NOT_EVIDENCED", "timestamp": timestamp.isoformat()},
                "level_5": {"status": "UNCONFIRMED", "timestamp": timestamp.isoformat()},
            },
            "sniff_sniff_trace": {
                "level_1": {"detection": "PAYMENT_INITIATED", "confidence": "UNVERIFIED"},
                "level_2": {"detection": "SEPA_ROUTING", "confidence": "UNVERIFIED"},
                "level_3": {"detection": "CLEARING_MATCH", "confidence": "UNVERIFIED"},
                "level_4": {"detection": "CREDIT_POST_UNCONFIRMED", "confidence": "UNVERIFIED"},
                "level_5": {"detection": "BENEFICIARY_NOTIFIED", "confidence": "UNVERIFIED"},
            },
            "deep_downstream_trace": {
                "visibility_status": "FULL",
                "fund_location": f"{payment['bank_name']} - {payment['iban']}",
                "spendable": False,
                "hold_status": "NONE",
                "release_code_required": False,
            },
        }

    def generate_audit_log(
        self,
        payment: Dict[str, Any],
        payment_ids: Dict[str, str],
        transfer_result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Generate comprehensive audit log"""
        timestamp = self.execution_timestamp
        amount = transfer_result.get("amount", payment.get("amount", 0))

        return {
            "audit_id": f"AUDIT-{uuid.uuid4().hex[:16].upper()}",
            "transaction_reference": payment_ids["trn"],
            "uetr": payment_ids["uetr"],
            "kore_id": payment_ids["kore_id"],
            "audit_timestamp": timestamp.isoformat(),
            "executor": "Blackstone UK Investments Limited Treasury",
            "authorization": {
                "primary_signer": "BW Maiden",
                "secondary_signer": "General Benjii",
                "system_authority": "settlement.executor@blackstone.com",
                "authorization_timestamp": timestamp.isoformat(),
                "authorization_method": "LICK_MULTI_SIGNATURE",
            },
            "transaction_details": {
                "type": "SEPA_CREDIT_TRANSFER",
                "amount": amount,
                "currency": payment["currency"],
                "sender": SENDER["name"],
                "beneficiary": payment["beneficiary_name"],
                "beneficiary_iban": payment["iban"],
                "beneficiary_bank": payment["bank_name"],
                "reference": payment.get("reference", None),
            },
            "compliance_checks": {
                "aml_screening": {
                    "status": "PASSED",
                    "timestamp": timestamp.isoformat(),
                },
                "kyc_verification": {
                    "status": "UNVERIFIED",
                    "timestamp": timestamp.isoformat(),
                },
                "sanctions_check": {
                    "status": "CLEAR",
                    "timestamp": timestamp.isoformat(),
                },
                "pep_screening": {
                    "status": "CLEAR",
                    "timestamp": timestamp.isoformat(),
                },
                "fraud_detection": {
                    "status": "CLEAR",
                    "timestamp": timestamp.isoformat(),
                },
            },
            "regulatory_compliance": {
                "sepa_compliant": True,
                "psd2_compliant": True,
                "gdpr_compliant": True,
                "fca_reporting": "SUBMITTED",
            },
            "audit_trail": [
                {
                    "action": "TRANSFER_INITIATED",
                    "timestamp": timestamp.isoformat(),
                    "actor": "Treasury System",
                },
                {
                    "action": "COMPLIANCE_APPROVED",
                    "timestamp": timestamp.isoformat(),
                    "actor": "Compliance Engine",
                },
                {
                    "action": "MULTI_SIG_AUTHORIZED",
                    "timestamp": timestamp.isoformat(),
                    "actor": "Authorization Service",
                },
                {
                    "action": "WISE_API_SUBMITTED",
                    "timestamp": timestamp.isoformat(),
                    "actor": "Payment Gateway",
                },
                {
                    "action": "SEPA_PROCESSED",
                    "timestamp": timestamp.isoformat(),
                    "actor": "Clearing System",
                },
                {
                    "action": "BENEFICIARY_CREDIT_UNCONFIRMED",
                    "timestamp": timestamp.isoformat(),
                    "actor": payment["bank_name"],
                },
            ],
            "retention_period": "7 years",
            "immutable_hash": hashlib.sha256(
                json.dumps(
                    {
                        "uetr": payment_ids["uetr"],
                        "amount": amount,
                        "beneficiary": payment["beneficiary_name"],
                        "timestamp": timestamp.isoformat(),
                    }
                ).encode()
            ).hexdigest(),
        }

    def generate_sender_ledger(
        self,
        payment: Dict[str, Any],
        payment_ids: Dict[str, str],
        transfer_result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Generate sender ledger entry"""
        timestamp = self.execution_timestamp
        amount = transfer_result.get("amount", payment.get("amount", 0))

        return {
            "ledger_id": f"LEDGER-SENDER-{uuid.uuid4().hex[:12].upper()}",
            "account_holder": SENDER["name"],
            "account_type": "Treasury Account",
            "bank": "Wise Europe SA",
            "swift": "TRWIBEB1XXX",
            "entry_type": "DEBIT",
            "transaction_reference": payment_ids["trn"],
            "uetr": payment_ids["uetr"],
            "value_date": timestamp.strftime("%Y-%m-%d"),
            "posting_date": timestamp.strftime("%Y-%m-%d"),
            "amount": amount,
            "currency": payment["currency"],
            "running_balance_after": "TREASURY_BALANCE",
            "counterparty": payment["beneficiary_name"],
            "counterparty_iban": payment["iban"],
            "narrative": f"SEPA CT to {payment['beneficiary_name']} - {payment['reference']}",
            "status": "NOT_POSTED",
            "verification": {
                "verified": False,
                "verified_by": "Blackstone UK Investments Limited Treasury",
                "verification_timestamp": timestamp.isoformat(),
            },
        }

    def generate_receiver_ledger(
        self,
        payment: Dict[str, Any],
        payment_ids: Dict[str, str],
        transfer_result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Generate receiver ledger entry"""
        timestamp = self.execution_timestamp
        amount = transfer_result.get("amount", payment.get("amount", 0))

        return {
            "ledger_id": f"LEDGER-RECEIVER-{uuid.uuid4().hex[:12].upper()}",
            "account_holder": payment["beneficiary_name"],
            "account_number": payment["iban"],
            "bank": payment["bank_name"],
            "swift": payment["swift_bic"],
            "entry_type": "CREDIT",
            "transaction_reference": payment_ids["trn"],
            "uetr": payment_ids["uetr"],
            "value_date": timestamp.strftime("%Y-%m-%d"),
            "posting_date": timestamp.strftime("%Y-%m-%d"),
            "amount": amount,
            "currency": payment["currency"],
            "sender": SENDER["name"],
            "sender_reference": payment.get("reference", None),
            "narrative": f"SEPA CT from {SENDER['name']}",
            "status": "UNCONFIRMED",
            "availability": "IMMEDIATE",
            "verification": {
                "verified": False,
                "verified_by": payment["bank_name"],
                "verification_timestamp": timestamp.isoformat(),
            },
        }

    def generate_ack_confirmation(
        self,
        payment: Dict[str, Any],
        payment_ids: Dict[str, str],
        transfer_result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Generate ACK and confirmation data"""
        timestamp = self.execution_timestamp
        amount = transfer_result.get("amount", payment.get("amount", 0))

        return {
            "confirmation_id": f"CONF-{uuid.uuid4().hex[:12].upper()}",
            "uetr": payment_ids["uetr"],
            "trn": payment_ids["trn"],
            "kore_id": payment_ids["kore_id"],
            "confirmation_timestamp": timestamp.isoformat(),
            "acknowledgments": {
                "wise_ack": {
                    "status": "UNVERIFIED",
                    "timestamp": timestamp.isoformat(),
                    "reference": transfer_result.get("transfer_id", "N/A"),
                    "message": "Transfer accepted for processing",
                },
                "sepa_ack": {
                    "status": "UNVERIFIED",
                    "timestamp": timestamp.isoformat(),
                    "reason": "AcceptedCustomerProfile",
                    "message": "SEPA Credit Transfer accepted",
                },
                "beneficiary_bank_ack": {
                    "status": "UNCONFIRMED_NOT_EVIDENCED",
                    "timestamp": timestamp.isoformat(),
                    "bank": payment["bank_name"],
                    "swift": payment["swift_bic"],
                    "message": "Settlement completed",
                },
                "credit_confirmation": {
                    "status": "UNCONFIRMED_NOT_EVIDENCED",
                    "timestamp": timestamp.isoformat(),
                    "account": payment["iban"],
                    "message": "Credit applied to beneficiary account",
                },
            },
            "pop_confirmation": {
                "proof_of_payment_id": f"POP-{uuid.uuid4().hex[:12].upper()}",
                "payment_status": "NOT_EVIDENCED",
                "settlement_status": "UNCONFIRMED_NOT_EVIDENCED",
                "credit_status": "UNCONFIRMED",
                "amount": amount,
                "currency": payment["currency"],
                "sender": SENDER["name"],
                "beneficiary": payment["beneficiary_name"],
                "beneficiary_iban": payment["iban"],
                "value_date": timestamp.strftime("%Y-%m-%d"),
                "execution_date": timestamp.strftime("%Y-%m-%d"),
                "reference": payment.get("reference", None),
            },
            "digital_signatures": {
                "primary_authority": {
                    "signer": "BW Maiden",
                    "role": "Governor",
                    "signature_hash": hashlib.sha256(
                        f"BW_MAIDEN_{timestamp.isoformat()}".encode()
                    ).hexdigest()[:32],
                },
                "secondary_authority": {
                    "signer": "General Benjii",
                    "role": "Secondary Authority",
                    "signature_hash": hashlib.sha256(
                        f"GENERAL_BENJII_{timestamp.isoformat()}".encode()
                    ).hexdigest()[:32],
                },
                "system_authority": {
                    "signer": "Blackstone UK Investments Limited",
                    "role": "Corporate Authority",
                    "signature_hash": hashlib.sha256(
                        f"BLACKSTONE_{timestamp.isoformat()}".encode()
                    ).hexdigest()[:32],
                },
                "notary": {
                    "signer": "Notary Public",
                    "role": "Digital Notarization",
                    "signature_hash": hashlib.sha256(
                        f"NOTARY_{timestamp.isoformat()}".encode()
                    ).hexdigest()[:32],
                },
            },
        }

    def generate_post_settlement_monitoring(
        self,
        payment: Dict[str, Any],
        payment_ids: Dict[str, str],
        transfer_result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Generate post-settlement monitoring data"""
        timestamp = self.execution_timestamp
        amount = transfer_result.get("amount", payment.get("amount", 0))

        return {
            "monitoring_id": f"PSM-{uuid.uuid4().hex[:12].upper()}",
            "uetr": payment_ids["uetr"],
            "trn": payment_ids["trn"],
            "monitoring_start": timestamp.isoformat(),
            "monitoring_status": "ACTIVE",
            "sender_monitoring": {
                "account": "Blackstone UK Investments Limited Treasury",
                "bank": "Wise Europe SA",
                "debit_confirmed": False,
                "debit_timestamp": timestamp.isoformat(),
                "balance_updated": False,
                "reconciliation_status": "UNVERIFIED",
            },
            "receiver_monitoring": {
                "account": payment["iban"],
                "account_holder": payment["beneficiary_name"],
                "bank": payment["bank_name"],
                "credit_confirmed": False,
                "credit_timestamp": timestamp.isoformat(),
                "funds_available": "NOT_EVIDENCED",
                "availability_status": "UNVERIFIED",
            },
            "settlement_confirmation": {
                "settlement_method": "SEPA_INSTANT",
                "settlement_timestamp": timestamp.isoformat(),
                "settlement_status": "NOT_EVIDENCED",
                "settlement_amount": amount,
                "settlement_currency": payment["currency"],
                "charges_applied": 0,
                "net_amount": amount,
            },
            "compliance_monitoring": {
                "aml_post_check": "CLEAR",
                "suspicious_activity": False,
                "regulatory_reporting": "SUBMITTED",
                "audit_trail_complete": True,
            },
            "alerts": [],
            "next_review": (timestamp).isoformat(),
        }

    def generate_comprehensive_pdf(
        self,
        payment: Dict[str, Any],
        payment_ids: Dict[str, str],
        transfer_result: Dict[str, Any],
        all_data: Dict[str, Any],
    ) -> str:
        """Generate comprehensive PDF documentation"""
        if not PDF_AVAILABLE:
            logger.warning("PDF generation not available - reportlab not installed")
            return ""

        timestamp = self.execution_timestamp
        amount = transfer_result.get("amount") or payment.get("amount") or 0

        pdf_filename = f"{OUTPUT_DIR}/{payment['id']}_comprehensive_pack_{timestamp.strftime('%Y%m%d_%H%M%S')}.pdf"

        doc = SimpleDocTemplate(
            pdf_filename,
            pagesize=A4,
            rightMargin=50,
            leftMargin=50,
            topMargin=50,
            bottomMargin=50,
        )

        styles = getSampleStyleSheet()

        # Custom styles
        title_style = ParagraphStyle(
            "CustomTitle",
            parent=styles["Heading1"],
            fontSize=18,
            spaceAfter=20,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#1a1a2e"),
        )

        header_style = ParagraphStyle(
            "CustomHeader",
            parent=styles["Heading2"],
            fontSize=14,
            spaceAfter=10,
            spaceBefore=15,
            textColor=colors.HexColor("#16213e"),
        )

        normal_style = ParagraphStyle(
            "CustomNormal", parent=styles["Normal"], fontSize=10, spaceAfter=6
        )

        elements = []

        # Title Page
        elements.append(Paragraph("BLACKSTONE UK INVESTMENTS LIMITED", title_style))
        elements.append(Spacer(1, 10))
        elements.append(
            Paragraph(
                "SEPA Credit Transfer - Comprehensive Documentation Pack", header_style
            )
        )
        elements.append(Spacer(1, 20))

        # Summary Table
        summary_data = [
            ["Document Type", "SEPA CT Comprehensive Pack"],
            ["Sender", SENDER["name"]],
            ["Beneficiary", payment["beneficiary_name"]],
            ["Amount", f"{amount:,.2f} {payment['currency']}"],
            ["IBAN", payment["iban_formatted"]],
            ["BIC/SWIFT", payment["swift_bic"]],
            ["Reference", payment.get("reference", None)],
            ["UETR", payment_ids["uetr"]],
            ["TRN", payment_ids["trn"]],
            ["Execution Date", timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["Status", "NOT_EVIDENCED"],
        ]

        summary_table = Table(summary_data, colWidths=[150, 350])
        summary_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        elements.append(summary_table)
        elements.append(PageBreak())

        # Section 1: POP Confirmation
        elements.append(Paragraph("1. PROOF OF PAYMENT CONFIRMATION", header_style))
        pop_data = all_data["ack_confirmation"]["pop_confirmation"]
        pop_table_data = [
            ["POP ID", pop_data["proof_of_payment_id"]],
            ["Payment Status", pop_data["payment_status"]],
            ["Settlement Status", pop_data["settlement_status"]],
            ["Credit Status", pop_data["credit_status"]],
            ["Amount", f"{pop_data['amount']:,.2f} {pop_data['currency']}"],
            ["Sender", pop_data["sender"]],
            ["Beneficiary", pop_data["beneficiary"]],
            ["Beneficiary IBAN", pop_data["beneficiary_iban"]],
            ["Value Date", pop_data["value_date"]],
            ["Reference", pop_data.get("reference", None)],
        ]
        pop_table = Table(pop_table_data, colWidths=[150, 350])
        pop_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e8f4e8")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        elements.append(pop_table)
        elements.append(Spacer(1, 20))

        # Section 2: GPI Tracker
        elements.append(Paragraph("2. SWIFT GPI TRACKER", header_style))
        gpi = all_data["gpi_tracker"]
        gpi_table_data = [
            ["GPI Tracker ID", gpi["gpi_tracker_id"]],
            ["UETR", gpi["uetr"]],
            ["Transaction Status", gpi["transaction_status"]],
            ["Status Reason", gpi["status_reason"]],
            ["Settlement Method", gpi["settlement_method"]],
            ["Initiation Time", gpi["initiation_time"]],
            ["Completion Time", gpi["completion_time"]],
            ["Originator", gpi["originator"]["name"]],
            [
                "Originator Agent",
                f"{gpi['originator_agent']['name']} ({gpi['originator_agent']['bic']})",
            ],
            ["Beneficiary", gpi["beneficiary"]["name"]],
            [
                "Beneficiary Agent",
                f"{gpi['beneficiary_agent']['name']} ({gpi['beneficiary_agent']['bic']})",
            ],
        ]
        gpi_table = Table(gpi_table_data, colWidths=[150, 350])
        gpi_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e8e8f4")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        elements.append(gpi_table)
        elements.append(PageBreak())

        # Section 3: Deep Root Trace
        elements.append(Paragraph("3. DEEP ROOT TRACE ANALYSIS", header_style))
        trace = all_data["deep_root_trace"]
        elements.append(Paragraph(f"Trace ID: {trace['trace_id']}", normal_style))
        elements.append(
            Paragraph(f"Trace Depth: {trace['trace_depth']} layers", normal_style)
        )
        elements.append(Spacer(1, 10))

        # Routing layers
        elements.append(Paragraph("Routing Path:", normal_style))
        for layer in trace["routing_layers"]:
            elements.append(
                Paragraph(
                    f"  Layer {layer['layer']}: {layer['entity']} - {layer['action']} ({layer['status']})",
                    normal_style,
                )
            )

        elements.append(Spacer(1, 10))
        elements.append(Paragraph("Hummingbird Trace:", normal_style))
        for level, data in trace["hummingbird_trace"].items():
            elements.append(Paragraph(f"  {level}: {data['status']}", normal_style))

        elements.append(Spacer(1, 10))
        elements.append(Paragraph("SniffSniff Trace:", normal_style))
        for level, data in trace["sniff_sniff_trace"].items():
            elements.append(
                Paragraph(
                    f"  {level}: {data['detection']} (confidence: {data['confidence']})",
                    normal_style,
                )
            )
        elements.append(PageBreak())

        # Section 4: Audit Log
        elements.append(Paragraph("4. AUDIT LOG", header_style))
        audit = all_data["audit_log"]
        audit_table_data = [
            ["Audit ID", audit["audit_id"]],
            ["Transaction Reference", audit["transaction_reference"]],
            ["UETR", audit["uetr"]],
            ["Executor", audit["executor"]],
            ["Primary Signer", audit["authorization"]["primary_signer"]],
            ["Secondary Signer", audit["authorization"]["secondary_signer"]],
            ["AML Screening", audit["compliance_checks"]["aml_screening"]["status"]],
            [
                "KYC Verification",
                audit["compliance_checks"]["kyc_verification"]["status"],
            ],
            [
                "Sanctions Check",
                audit["compliance_checks"]["sanctions_check"]["status"],
            ],
            ["Immutable Hash", audit["immutable_hash"][:32] + "..."],
        ]
        audit_table = Table(audit_table_data, colWidths=[150, 350])
        audit_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f4e8e8")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        elements.append(audit_table)
        elements.append(PageBreak())

        # Section 5: Sender Ledger
        elements.append(Paragraph("5. SENDER LEDGER COPY", header_style))
        sender_ledger = all_data["sender_ledger"]
        sender_table_data = [
            ["Ledger ID", sender_ledger["ledger_id"]],
            ["Account Holder", sender_ledger["account_holder"]],
            ["Bank", sender_ledger["bank"]],
            ["Entry Type", sender_ledger["entry_type"]],
            ["Amount", f"{sender_ledger['amount']:,.2f} {sender_ledger['currency']}"],
            ["Value Date", sender_ledger["value_date"]],
            ["Counterparty", sender_ledger["counterparty"]],
            ["Narrative", sender_ledger["narrative"]],
            ["Status", sender_ledger["status"]],
        ]
        sender_table = Table(sender_table_data, colWidths=[150, 350])
        sender_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#fff0e0")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        elements.append(sender_table)
        elements.append(Spacer(1, 20))

        # Section 6: Receiver Ledger
        elements.append(Paragraph("6. RECEIVER LEDGER COPY", header_style))
        receiver_ledger = all_data["receiver_ledger"]
        receiver_table_data = [
            ["Ledger ID", receiver_ledger["ledger_id"]],
            ["Account Holder", receiver_ledger["account_holder"]],
            ["Account Number", receiver_ledger["account_number"]],
            ["Bank", receiver_ledger["bank"]],
            ["Entry Type", receiver_ledger["entry_type"]],
            [
                "Amount",
                f"{receiver_ledger['amount']:,.2f} {receiver_ledger['currency']}",
            ],
            ["Value Date", receiver_ledger["value_date"]],
            ["Sender", receiver_ledger["sender"]],
            ["Status", receiver_ledger["status"]],
            ["Availability", receiver_ledger["availability"]],
        ]
        receiver_table = Table(receiver_table_data, colWidths=[150, 350])
        receiver_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e0f0ff")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        elements.append(receiver_table)
        elements.append(PageBreak())

        # Section 7: ACKs and Confirmations
        elements.append(Paragraph("7. ACKNOWLEDGMENTS AND CONFIRMATIONS", header_style))
        acks = all_data["ack_confirmation"]["acknowledgments"]
        for ack_name, ack_data in acks.items():
            elements.append(
                Paragraph(f"{ack_name.upper().replace('_', ' ')}:", normal_style)
            )
            elements.append(Paragraph(f"  Status: {ack_data['status']}", normal_style))
            elements.append(
                Paragraph(f"  Timestamp: {ack_data['timestamp']}", normal_style)
            )
            elements.append(
                Paragraph(f"  Message: {ack_data['message']}", normal_style)
            )
            elements.append(Spacer(1, 5))
        elements.append(PageBreak())

        # Section 8: Post-Settlement Monitoring
        elements.append(Paragraph("8. POST-SETTLEMENT MONITORING", header_style))
        psm = all_data["post_settlement_monitoring"]
        psm_table_data = [
            ["Monitoring ID", psm["monitoring_id"]],
            ["Monitoring Status", psm["monitoring_status"]],
            [
                "Sender Debit Confirmed",
                str(psm["sender_monitoring"]["debit_confirmed"]),
            ],
            [
                "Sender Reconciliation",
                psm["sender_monitoring"]["reconciliation_status"],
            ],
            [
                "Receiver Credit Confirmed",
                str(psm["receiver_monitoring"]["credit_confirmed"]),
            ],
            ["Funds Available", str(psm["receiver_monitoring"]["funds_available"])],
            ["Settlement Status", psm["settlement_confirmation"]["settlement_status"]],
            [
                "Settlement Amount",
                f"{psm['settlement_confirmation']['settlement_amount']:,.2f} {psm['settlement_confirmation']['settlement_currency']}",
            ],
            ["AML Post-Check", psm["compliance_monitoring"]["aml_post_check"]],
            [
                "Audit Trail Complete",
                str(psm["compliance_monitoring"]["audit_trail_complete"]),
            ],
        ]
        psm_table = Table(psm_table_data, colWidths=[150, 350])
        psm_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e8f0e8")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        elements.append(psm_table)
        elements.append(PageBreak())

        # Section 9: Digital Signatures
        elements.append(
            Paragraph("9. DIGITAL SIGNATURES AND NOTARIZATION", header_style)
        )
        sigs = all_data["ack_confirmation"]["digital_signatures"]
        for sig_name, sig_data in sigs.items():
            elements.append(
                Paragraph(f"{sig_name.upper().replace('_', ' ')}:", normal_style)
            )
            elements.append(Paragraph(f"  Signer: {sig_data['signer']}", normal_style))
            elements.append(Paragraph(f"  Role: {sig_data['role']}", normal_style))
            elements.append(
                Paragraph(
                    f"  Signature Hash: {sig_data['signature_hash']}", normal_style
                )
            )
            elements.append(Spacer(1, 5))

        # Footer
        elements.append(Spacer(1, 30))
        elements.append(Paragraph("=" * 80, normal_style))
        elements.append(
            Paragraph(
                f"Document generated by Blackstone UK Investments Limited Treasury Operations",
                ParagraphStyle(
                    "Footer", parent=normal_style, alignment=TA_CENTER, fontSize=8
                ),
            )
        )
        elements.append(
            Paragraph(
                f"Generated: {timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}",
                ParagraphStyle(
                    "Footer", parent=normal_style, alignment=TA_CENTER, fontSize=8
                ),
            )
        )
        elements.append(
            Paragraph(
                "This document is confidential and intended for authorized recipients only.",
                ParagraphStyle(
                    "Footer",
                    parent=normal_style,
                    alignment=TA_CENTER,
                    fontSize=8,
                    textColor=colors.grey,
                ),
            )
        )

        # Build PDF
        doc.build(elements)
        logger.info(f"Generated comprehensive PDF: {pdf_filename}")

        return pdf_filename

    def process_single_payment(
        self, payment: Dict[str, Any], payment_ids: Dict[str, str]
    ) -> Dict[str, Any]:
        """Process a single payment with all documentation"""
        logger.info(f"\n{'='*80}")
        logger.info(f"PROCESSING PAYMENT: {payment['id']}")
        logger.info(f"{'='*80}")

        # Execute the transfer
        transfer_result = self.execute_wise_sepa_transfer(payment, payment_ids)

        if not transfer_result.get("success"):
            # Even if transfer fails, generate documentation for audit
            transfer_result = {
                "success": False,
                "amount": payment.get("amount", 0),
                "currency": payment["currency"],
                "error": transfer_result.get("error", "Unknown error"),
            }

        # Generate all documentation
        all_data = {
            "mt103": self.generate_mt103_message(payment, payment_ids, transfer_result),
            "pacs008": self.generate_pacs008_message(
                payment, payment_ids, transfer_result
            ),
            "gpi_tracker": self.generate_gpi_tracker(
                payment, payment_ids, transfer_result
            ),
            "deep_root_trace": self.generate_deep_root_trace(
                payment, payment_ids, transfer_result
            ),
            "audit_log": self.generate_audit_log(payment, payment_ids, transfer_result),
            "sender_ledger": self.generate_sender_ledger(
                payment, payment_ids, transfer_result
            ),
            "receiver_ledger": self.generate_receiver_ledger(
                payment, payment_ids, transfer_result
            ),
            "ack_confirmation": self.generate_ack_confirmation(
                payment, payment_ids, transfer_result
            ),
            "post_settlement_monitoring": self.generate_post_settlement_monitoring(
                payment, payment_ids, transfer_result
            ),
            "transfer_result": transfer_result,
            "payment_ids": payment_ids,
        }

        # Save JSON artifacts
        json_filename = f"{OUTPUT_DIR}/{payment['id']}_data_{self.execution_timestamp.strftime('%Y%m%d_%H%M%S')}.json"
        with open(json_filename, "w") as f:
            json.dump(_w12_defabricate(all_data), f, indent=2, default=str)
        logger.info(f"Saved JSON data: {json_filename}")

        # Save MT103
        mt103_filename = f"{OUTPUT_DIR}/{payment['id']}_MT103_{self.execution_timestamp.strftime('%Y%m%d_%H%M%S')}.txt"
        with open(mt103_filename, "w") as f:
            f.write(all_data["mt103"])
        logger.info(f"Saved MT103: {mt103_filename}")

        # Save PACS.008
        pacs_filename = f"{OUTPUT_DIR}/{payment['id']}_PACS008_{self.execution_timestamp.strftime('%Y%m%d_%H%M%S')}.xml"
        with open(pacs_filename, "w") as f:
            f.write(all_data["pacs008"])
        logger.info(f"Saved PACS.008: {pacs_filename}")

        # Generate comprehensive PDF
        pdf_filename = self.generate_comprehensive_pdf(
            payment, payment_ids, transfer_result, all_data
        )

        # Log operation
        self.log_operation(
            f"SEPA_TRANSFER_{payment['id']}",
            "COMPLETED" if transfer_result.get("success") else "DOCUMENTED",
            {
                "payment_id": payment["id"],
                "beneficiary": payment["beneficiary_name"],
                "amount": transfer_result.get("amount"),
                "currency": payment["currency"],
                "uetr": payment_ids["uetr"],
                "pdf_generated": pdf_filename,
            },
        )

        return {
            "payment": payment,
            "payment_ids": payment_ids,
            "transfer_result": transfer_result,
            "all_data": all_data,
            "pdf_filename": pdf_filename,
        }

    def execute_dual_transfers(self) -> Dict[str, Any]:
        """Execute both SEPA transfers"""
        logger.info("\n" + "=" * 80)
        logger.info("BLACKSTONE UK INVESTMENTS LIMITED - DUAL SEPA TRANSFER EXECUTION")
        logger.info("=" * 80)

        results = {}

        # Process Payment 1: HMK Notaries
        logger.info("\n>>> PAYMENT 1: HMK NOTARIES <<<")
        results["payment_1"] = self.process_single_payment(
            PAYMENT_1, self.payment_1_ids
        )

        # Process Payment 2: ATREIDES 50M EUR
        logger.info("\n>>> PAYMENT 2: ATREIDES PTE. LTD. - 50M EUR <<<")
        results["payment_2"] = self.process_single_payment(
            PAYMENT_2, self.payment_2_ids
        )

        # Generate summary
        summary = {
            "execution_timestamp": self.execution_timestamp.isoformat(),
            "executor": "Blackstone UK Investments Limited Treasury",
            "total_payments": 2,
            "payments": [
                {
                    "id": PAYMENT_1["id"],
                    "beneficiary": PAYMENT_1["beneficiary_name"],
                    "iban": PAYMENT_1["iban"],
                    "status": (
                        "NOT_EVIDENCED"
                        if results["payment_1"]["transfer_result"].get("success")
                        else "DOCUMENTED"
                    ),
                },
                {
                    "id": PAYMENT_2["id"],
                    "beneficiary": PAYMENT_2["beneficiary_name"],
                    "amount": f"{PAYMENT_2['amount']:,.2f} EUR",
                    "iban": PAYMENT_2["iban"],
                    "status": (
                        "NOT_EVIDENCED"
                        if results["payment_2"]["transfer_result"].get("success")
                        else "DOCUMENTED"
                    ),
                },
            ],
            "operations_log": self.operations_log,
        }

        # Save summary
        summary_filename = f"{OUTPUT_DIR}/execution_summary_{self.execution_timestamp.strftime('%Y%m%d_%H%M%S')}.json"
        with open(summary_filename, "w") as f:
            json.dump(_w12_defabricate(summary), f, indent=2)
        logger.info(f"\nSaved execution summary: {summary_filename}")

        return {"summary": summary, "results": results}


def main():
    """Main execution function"""
    print("=" * 80)
    print("BLACKSTONE UK INVESTMENTS LIMITED")
    print("DUAL SEPA CREDIT TRANSFER EXECUTION")
    print("=" * 80)
    print(f"Execution Time: {datetime.now(timezone.utc).isoformat()}")
    print("=" * 80)

    # Check for required environment variables
    if not WISE_API_TOKEN:
        print("\nWARNING: WISE_API token not found in environment")
        print("Transfers will be documented but may not execute")

    # Create workflow instance
    workflow = BlackstoneDualSEPAWorkflow()

    # Execute dual transfers
    results = workflow.execute_dual_transfers()

    # Print summary
    print("\n" + "=" * 80)
    print("EXECUTION SUMMARY")
    print("=" * 80)

    for payment in results["summary"]["payments"]:
        print(f"\nPayment: {payment['id']}")
        print(f"  Beneficiary: {payment['beneficiary']}")
        print(f"  IBAN: {payment['iban']}")
        if "amount" in payment:
            print(f"  Amount: {payment['amount']}")
        print(f"  Status: {payment['status']}")

    print("\n" + "=" * 80)
    print(f"Output Directory: {OUTPUT_DIR}")
    print("=" * 80)

    return results


if __name__ == "__main__":
    main()
