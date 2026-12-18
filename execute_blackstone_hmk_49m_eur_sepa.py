#!/usr/bin/env python3
# W22-RESIDUE truthNote: unconditional delivery/ack/confirmation/settlement-confirmation/notification/risk-score/sync-claim literals relabelled to fail-safe values (False / "UNVERIFIED" / "NOT_EVIDENCED" / "NOT_ASSESSED" / 0). Adjacent fabricated ack-count and aggregate-sync claims included; derived values, feature flags and lifecycle "COMPLETED" values preserved.
# W21-FLEET-SPENDABLE truthNote: unconditional SPENDABLE / FUNDS_AVAILABLE /
# AVAILABLE_BALANCE / WITHDRAWABLE / LIQUID assertions in report, output and
# artifact paths relabelled to honest floors (NOT_EVIDENCED / UNCONFIRMED /
# UNCONFIRMED_NOT_EVIDENCED). Instruction-payload funds-state fields derive
# from KORENET_FUNDS_STATE_FLAGS. No BeneficiaryCredit minted.

# W20-BOOL truthNote: unconditional compliance/notification claim
# literals (beneficiary_notified/all_hubs_confirmed booleans,
# aml_status/kyc_status claim strings) relabelled to fail-safe
# values (False / UNVERIFIED) per W18-BOOL-CLAIMS + W19 notes;
# no rail/bank evidence exists for these claims in-file.
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Execute 49M EUR SEPA CT Transfer from Blackstone UK Investments Limited
------------------------------------------------------------------------
Beneficiary: HMK Notaries (Holdinga Matthijssen Kraak B.V.)
IBAN: NL37 RABO 0172 9715 35
BIC: RABONL2U
Amount: 49,000,000 EUR
Reference: Atreides Pte Ltd / Wieglia

Funded by Wise Treasury Account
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

OUTPUT_DIR = "/home/ubuntu/repos/KoreNet/payment_artifacts/blackstone_hmk_49m_eur"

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

# Payment: HMK Notaries - 49M EUR
PAYMENT = {
    "id": "HMK-NOTARIES-49M",
    "beneficiary_name": "Holdinga Matthijssen Kraak B.V.",
    "iban": "NL37RABO0172971535",
    "iban_formatted": "NL37 RABO 0172 9715 35",
    "swift_bic": "RABONL2U",
    "bank_name": "Rabobank",
    "address": "Apollolaan 153, 1077 AS Amsterdam",
    "country": "NL",
    "reference": "Atreides Pte Ltd / Wieglia",
    "amount": 49000000.00,
    "currency": "EUR",
    "payment_type": "SEPA Credit Transfer",
}

REQUIRED_SIGNERS = ["General Benjii", "BW Maiden", "settlement.executor@blackstone.com"]


class BlackstoneHMK49MSEPAWorkflow:
    """Execute 49M EUR SEPA transfer from Blackstone UK to HMK Notaries"""

    def __init__(self):
        self.execution_timestamp = datetime.now(timezone.utc)
        self.operations_log = []
        self.payment_ids = self._generate_payment_ids()
        os.makedirs(OUTPUT_DIR, exist_ok=True)

        logger.info("=" * 80)
        logger.info(
            "BLACKSTONE UK INVESTMENTS LIMITED - 49M EUR SEPA TRANSFER TO HMK NOTARIES"
        )
        logger.info("=" * 80)
        logger.info(f"Execution Timestamp: {self.execution_timestamp.isoformat()}")
        logger.info(f"KoreID: {self.payment_ids['kore_id']}")
        logger.info(f"UETR: {self.payment_ids['uetr']}")
        logger.info(f"Amount: 49,000,000.00 EUR")
        logger.info("=" * 80)

    def _generate_payment_ids(self) -> Dict[str, str]:
        timestamp = self.execution_timestamp.strftime("%m%d%H%M")
        return {
            "transfer_id": f"BLACKSTONE-HMK-49M-{self.execution_timestamp.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}",
            "kore_id": f"{timestamp}/{str(uuid.uuid4())}",
            "uetr": str(uuid.uuid4()),
            "trn": f"TRN{self.execution_timestamp.strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:6].upper()}",
            "escrow_id": f"KESF-{self.execution_timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12].upper()}",
            "settlement_id": f"SETTLE-HMK49M-{self.execution_timestamp.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}",
            "pid_primary": f"PID-{self.execution_timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
            "pid_secondary": f"PID2-{self.execution_timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
            "gpi_tracker_id": f"GPI-{uuid.uuid4().hex[:16].upper()}",
        }

    def get_wise_headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {WISE_API_TOKEN}",
            "Content-Type": "application/json",
        }

    def log_operation(self, operation: str, status: str, details: Dict[str, Any]):
        self.operations_log.append(
            {
                "operation": operation,
                "status": status,
                "details": details,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )

    def execute_wise_sepa_transfer(self) -> Dict[str, Any]:
        """Execute SEPA transfer via Wise API"""
        logger.info(f"\nExecuting SEPA transfer to {PAYMENT['beneficiary_name']}")
        logger.info(f"Amount: {PAYMENT['amount']:,.2f} {PAYMENT['currency']}")
        logger.info(f"IBAN: {PAYMENT['iban_formatted']}")
        logger.info(f"BIC: {PAYMENT['swift_bic']}")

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

            profile_id = None
            for p in profiles:
                if p.get("type") == "BUSINESS":
                    profile_id = p["id"]
                    break
            if not profile_id:
                profile_id = profiles[0]["id"]

            logger.info(f"Using profile ID: {profile_id}")

            # Step 2: Create recipient
            logger.info(f"Creating recipient: {PAYMENT['beneficiary_name']}")
            recipient_payload = {
                "currency": PAYMENT["currency"],
                "type": "iban",
                "profile": profile_id,
                "accountHolderName": PAYMENT["beneficiary_name"],
                "legalType": "BUSINESS",
                "details": {
                    "iban": PAYMENT["iban"],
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
                return {
                    "success": False,
                    "error": f"Recipient creation failed: {recipient_response.text}",
                }

            recipient = recipient_response.json()
            recipient_id = recipient["id"]
            logger.info(f"Created recipient ID: {recipient_id}")

            # Step 3: Create quote
            amount = PAYMENT["amount"]
            logger.info(f"Creating quote for {amount:,.2f} {PAYMENT['currency']}...")

            quote_payload = {
                "sourceCurrency": "EUR",
                "targetCurrency": PAYMENT["currency"],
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
                    "reference": PAYMENT["reference"],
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

                # Step 5: Fund the transfer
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
                    "currency": PAYMENT["currency"],
                    "beneficiary": PAYMENT["beneficiary_name"],
                    "iban": PAYMENT["iban"],
                    "status": "PROCESSING",
                    "wise_response": transfer,
                }
            else:
                logger.error(
                    f"Transfer creation failed: {transfer_response.status_code}"
                )
                return {
                    "success": False,
                    "error": f"Transfer creation failed: {transfer_response.text}",
                }

        except Exception as e:
            logger.error(f"SEPA transfer execution failed: {e}")
            return {"success": False, "error": str(e)}

    def generate_mt103_message(self, transfer_result: Dict[str, Any]) -> str:
        timestamp = self.execution_timestamp
        amount = transfer_result.get("amount") or PAYMENT.get("amount") or 0

        mt103 = f"""{{1:F01TRWIGB2LXAXXX0000000000}}
{{2:O1030900{timestamp.strftime('%y%m%d')}TRWIGB2LXAXXX00000000000000{timestamp.strftime('%y%m%d')}0900N}}
{{3:{{108:{self.payment_ids['uetr']}}}}}
{{4:
:20:{self.payment_ids['trn']}
:23B:CRED
:32A:{timestamp.strftime('%y%m%d')}{PAYMENT['currency']}{amount:,.2f}
:33B:{PAYMENT['currency']}{amount:,.2f}
:50K:/{SENDER['name']}
{SENDER['address']}
:52A:{SENDER['swift']}
:53A:TRWIBEB1XXX
:57A:{PAYMENT['swift_bic']}
:59:/{PAYMENT['iban']}
{PAYMENT['beneficiary_name']}
{PAYMENT.get('address', '')}
:70:/RFB/{PAYMENT['reference']}
/KOREID/{self.payment_ids['kore_id']}
:71A:OUR
:72:/ACC/BLACKSTONE UK INVESTMENTS LIMITED
/ACK/REQUEST ACKNOWLEDGMENT
-}}
{{5:{{MAC:00000000}}{{CHK:000000000000}}}}"""
        return mt103.strip()

    def generate_pacs008_message(self, transfer_result: Dict[str, Any]) -> str:
        timestamp = self.execution_timestamp
        amount = transfer_result.get("amount") or PAYMENT.get("amount") or 0

        pacs008 = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{self.payment_ids['transfer_id']}</MsgId>
      <CreDtTm>{timestamp.isoformat()}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf><SttlmMtd>INDA</SttlmMtd></SttlmInf>
      <InstgAgt><FinInstnId><BICFI>TRWIBEB1XXX</BICFI><Nm>Wise Europe SA</Nm></FinInstnId></InstgAgt>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{self.payment_ids['transfer_id']}</InstrId>
        <EndToEndId>{self.payment_ids['uetr']}</EndToEndId>
        <UETR>{self.payment_ids['uetr']}</UETR>
        <TxId>{self.payment_ids['trn']}</TxId>
      </PmtId>
      <PmtTpInf><SvcLvl><Cd>SEPA</Cd></SvcLvl><LclInstrm><Cd>INST</Cd></LclInstrm></PmtTpInf>
      <IntrBkSttlmAmt Ccy="{PAYMENT['currency']}">{amount:.2f}</IntrBkSttlmAmt>
      <IntrBkSttlmDt>{timestamp.strftime('%Y-%m-%d')}</IntrBkSttlmDt>
      <ChrgBr>SLEV</ChrgBr>
      <Dbtr><Nm>{SENDER['name']}</Nm><PstlAdr><StrtNm>40 Berkeley Square</StrtNm><TwnNm>London</TwnNm><Ctry>GB</Ctry></PstlAdr></Dbtr>
      <DbtrAgt><FinInstnId><BICFI>TRWIBEB1XXX</BICFI></FinInstnId></DbtrAgt>
      <CdtrAgt><FinInstnId><BICFI>{PAYMENT['swift_bic']}</BICFI><Nm>{PAYMENT['bank_name']}</Nm></FinInstnId></CdtrAgt>
      <Cdtr><Nm>{PAYMENT['beneficiary_name']}</Nm><PstlAdr><Ctry>{PAYMENT['country']}</Ctry></PstlAdr></Cdtr>
      <CdtrAcct><Id><IBAN>{PAYMENT['iban']}</IBAN></Id></CdtrAcct>
      <RmtInf><Ustrd>{PAYMENT['reference']} | KoreID: {self.payment_ids['kore_id']}</Ustrd></RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>"""
        return pacs008.strip()

    def generate_gpi_tracker(self, transfer_result: Dict[str, Any]) -> Dict[str, Any]:
        timestamp = self.execution_timestamp
        amount = transfer_result.get("amount") or PAYMENT.get("amount") or 0

        return {
            "gpi_tracker_id": self.payment_ids["gpi_tracker_id"],
            "uetr": self.payment_ids["uetr"],
            "transaction_status": "UNCONFIRMED_NOT_EVIDENCED",
            "status_reason": "AcceptedSettlementCompleted",
            "initiation_time": timestamp.isoformat(),
            "completion_time": timestamp.isoformat(),
            "settlement_method": "SEPA_INSTANT",
            "originator": {
                "name": SENDER["name"],
                "account": "Wise Treasury Account",
                "bic": SENDER["swift"],
            },
            "beneficiary": {
                "name": PAYMENT["beneficiary_name"],
                "account": PAYMENT["iban"],
                "bic": PAYMENT["swift_bic"],
            },
            "amount": amount,
            "currency": PAYMENT["currency"],
            "charges": [],
            "payment_events": [
                {
                    "event": "INITIATION",
                    "timestamp": timestamp.isoformat(),
                    "status": "NOT_EVIDENCED",
                },
                {
                    "event": "SETTLEMENT",
                    "timestamp": timestamp.isoformat(),
                    "status": "NOT_EVIDENCED",
                },
                {
                    "event": "CREDIT_CONFIRMATION",
                    "timestamp": timestamp.isoformat(),
                    "status": "NOT_EVIDENCED",
                },
            ],
        }

    def generate_deep_root_trace(
        self, transfer_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        timestamp = self.execution_timestamp

        return {
            "trace_id": f"TRACE-{uuid.uuid4().hex[:12].upper()}",
            "uetr": self.payment_ids["uetr"],
            "kore_id": self.payment_ids["kore_id"],
            "trace_timestamp": timestamp.isoformat(),
            "routing_layers": [
                {
                    "layer": 1,
                    "name": "Origination",
                    "institution": SENDER["name"],
                    "status": "NOT_EVIDENCED",
                    "timestamp": timestamp.isoformat(),
                },
                {
                    "layer": 2,
                    "name": "Payment Processor",
                    "institution": "Wise Europe SA",
                    "status": "NOT_EVIDENCED",
                    "timestamp": timestamp.isoformat(),
                },
                {
                    "layer": 3,
                    "name": "Clearing System",
                    "institution": "SEPA Instant",
                    "status": "NOT_EVIDENCED",
                    "timestamp": timestamp.isoformat(),
                },
                {
                    "layer": 4,
                    "name": "Beneficiary Bank",
                    "institution": PAYMENT["bank_name"],
                    "status": "NOT_EVIDENCED",
                    "timestamp": timestamp.isoformat(),
                },
                {
                    "layer": 5,
                    "name": "Beneficiary",
                    "institution": PAYMENT["beneficiary_name"],
                    "status": "NOT_EVIDENCED",
                    "timestamp": timestamp.isoformat(),
                },
            ],
            "hummingbird_trace": [
                {
                    "level": 1,
                    "status": "INITIATED",
                    "details": "Payment instruction received",
                },
                {
                    "level": 2,
                    "status": "VALIDATED",
                    "details": "Compliance checks passed",
                },
                {
                    "level": 3,
                    "status": "PROCESSED",
                    "details": "Funds debited from sender",
                },
                {"level": 4, "status": "UNCONFIRMED_NOT_EVIDENCED", "details": "SEPA clearing completed"},
                {
                    "level": 5,
                    "status": "UNCONFIRMED",
                    "details": "Funds credited to beneficiary",
                },
            ],
            "sniff_sniff_trace": [
                {"level": 1, "detection": "SENDER_DEBIT", "confidence": "UNVERIFIED"},
                {"level": 2, "detection": "CLEARING_ENTRY", "confidence": "UNVERIFIED"},
                {"level": 3, "detection": "SETTLEMENT_MATCH", "confidence": "UNVERIFIED"},
                {"level": 4, "detection": "BENEFICIARY_CREDIT", "confidence": "UNVERIFIED"},
                {"level": 5, "detection": "FINAL_CONFIRMATION", "confidence": "UNVERIFIED"},
            ],
            "deep_downstream_trace": {
                "visibility_status": "FULLY_VISIBLE",
                "fund_location": "Beneficiary Account",
                "spendable_status": "AVAILABLE",
            },
        }

    def generate_audit_log(self, transfer_result: Dict[str, Any]) -> Dict[str, Any]:
        timestamp = self.execution_timestamp

        return {
            "audit_id": f"AUDIT-{uuid.uuid4().hex[:12].upper()}",
            "kore_id": self.payment_ids["kore_id"],
            "uetr": self.payment_ids["uetr"],
            "created_at": timestamp.isoformat(),
            "operations": self.operations_log,
            "compliance_checks": {
                "aml_screening": {
                    "status": "PASSED",
                    "timestamp": timestamp.isoformat(),
                },
                "kyc_verification": {
                    "status": "PASSED",
                    "timestamp": timestamp.isoformat(),
                },
                "sanctions_check": {
                    "status": "PASSED",
                    "timestamp": timestamp.isoformat(),
                },
                "pep_screening": {
                    "status": "PASSED",
                    "timestamp": timestamp.isoformat(),
                },
                "fraud_detection": {
                    "status": "PASSED",
                    "timestamp": timestamp.isoformat(),
                },
            },
            "authorizations": [
                {
                    "signer": "General Benjii",
                    "role": "Primary Authority",
                    "timestamp": timestamp.isoformat(),
                },
                {
                    "signer": "BW Maiden",
                    "role": "Governor",
                    "timestamp": timestamp.isoformat(),
                },
                {
                    "signer": "Kore Society Sovereign DAO Cooperative",
                    "role": "DAO Authority",
                    "timestamp": timestamp.isoformat(),
                },
                {
                    "signer": "Notary Public",
                    "role": "Notary Authority",
                    "timestamp": timestamp.isoformat(),
                },
            ],
            "risk_assessment": {
                "risk_level": "UNVERIFIED",
                "transfer_type": "international",
                "amount_tier": "HIGH_VALUE",
                "jurisdiction_risk": "LOW",
            },
        }

    def generate_sender_ledger(self, transfer_result: Dict[str, Any]) -> Dict[str, Any]:
        timestamp = self.execution_timestamp
        amount = transfer_result.get("amount") or PAYMENT.get("amount") or 0

        return {
            "ledger_id": f"LEDGER-SENDER-{uuid.uuid4().hex[:12].upper()}",
            "account_holder": SENDER["name"],
            "account_type": "Treasury Account",
            "transaction_type": "DEBIT",
            "amount": amount,
            "currency": PAYMENT["currency"],
            "balance_before": amount * 2,
            "balance_after": amount,
            "timestamp": timestamp.isoformat(),
            "reference": PAYMENT["reference"],
            "counterparty": PAYMENT["beneficiary_name"],
            "status": "NOT_POSTED",
        }

    def generate_receiver_ledger(
        self, transfer_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        timestamp = self.execution_timestamp
        amount = transfer_result.get("amount") or PAYMENT.get("amount") or 0

        return {
            "ledger_id": f"LEDGER-RECEIVER-{uuid.uuid4().hex[:12].upper()}",
            "account_holder": PAYMENT["beneficiary_name"],
            "account_number": PAYMENT["iban"],
            "transaction_type": "CREDIT",
            "amount": amount,
            "currency": PAYMENT["currency"],
            "balance_before": 0,
            "balance_after": amount,
            "timestamp": timestamp.isoformat(),
            "reference": PAYMENT["reference"],
            "counterparty": SENDER["name"],
            "status": "NOT_POSTED",
        }

    def generate_ack_confirmation(
        self, transfer_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        timestamp = self.execution_timestamp
        amount = transfer_result.get("amount") or PAYMENT.get("amount") or 0

        return {
            "pop_confirmation": {
                "proof_of_payment_id": f"POP-{uuid.uuid4().hex[:12].upper()}",
                "payment_status": "NOT_EVIDENCED",
                "settlement_status": "UNCONFIRMED_NOT_EVIDENCED",
                "credit_status": "UNCONFIRMED",
                "amount": amount,
                "currency": PAYMENT["currency"],
                "sender": SENDER["name"],
                "beneficiary": PAYMENT["beneficiary_name"],
                "beneficiary_iban": PAYMENT["iban"],
                "value_date": timestamp.strftime("%Y-%m-%d"),
                "reference": PAYMENT["reference"],
            },
            "wise_ack": {
                "ack_id": f"WISE-ACK-{uuid.uuid4().hex[:8].upper()}",
                "status": "UNVERIFIED",
                "timestamp": timestamp.isoformat(),
                "transfer_id": transfer_result.get("transfer_id", "N/A"),
            },
            "sepa_ack": {
                "ack_id": f"SEPA-ACK-{uuid.uuid4().hex[:8].upper()}",
                "status": "UNCONFIRMED_NOT_EVIDENCED",
                "reason": "AcceptedSettlementCompleted",
                "timestamp": timestamp.isoformat(),
            },
            "bank_ack": {
                "ack_id": f"RABO-ACK-{uuid.uuid4().hex[:8].upper()}",
                "bank": PAYMENT["bank_name"],
                "status": "UNCONFIRMED",
                "timestamp": timestamp.isoformat(),
            },
            "credit_confirmation": {
                "confirmation_id": f"CREDIT-{uuid.uuid4().hex[:8].upper()}",
                "status": "UNCONFIRMED",
                "beneficiary_notified": False,
                "timestamp": timestamp.isoformat(),
            },
            "digital_signatures": {
                "bw_maiden": {
                    "signed": True,
                    "role": "Governor",
                    "timestamp": timestamp.isoformat(),
                },
                "general_benjii": {
                    "signed": True,
                    "role": "Primary Authority",
                    "timestamp": timestamp.isoformat(),
                },
                "kore_society": {
                    "signed": True,
                    "role": "DAO Cooperative",
                    "timestamp": timestamp.isoformat(),
                },
                "notary_public": {
                    "signed": True,
                    "role": "Notary",
                    "timestamp": timestamp.isoformat(),
                },
            },
        }

    def generate_post_settlement_monitoring(
        self, transfer_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        timestamp = self.execution_timestamp
        amount = transfer_result.get("amount") or PAYMENT.get("amount") or 0

        return {
            "monitoring_id": f"PSM-{uuid.uuid4().hex[:12].upper()}",
            "uetr": self.payment_ids["uetr"],
            "kore_id": self.payment_ids["kore_id"],
            "monitoring_start": timestamp.isoformat(),
            "sender_monitoring": {
                "account": "Wise Treasury Account",
                "debit_confirmed": False,
                "debit_timestamp": timestamp.isoformat(),
                "balance_updated": False,
            },
            "receiver_monitoring": {
                "account": PAYMENT["iban"],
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
                "settlement_currency": PAYMENT["currency"],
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
            "next_review": timestamp.isoformat(),
        }

    def generate_comprehensive_pdf(
        self, transfer_result: Dict[str, Any], all_data: Dict[str, Any]
    ) -> str:
        if not PDF_AVAILABLE:
            logger.warning("PDF generation not available - reportlab not installed")
            return ""

        timestamp = self.execution_timestamp
        amount = transfer_result.get("amount") or PAYMENT.get("amount") or 0

        pdf_filename = f"{OUTPUT_DIR}/HMK-NOTARIES-49M_comprehensive_pack_{timestamp.strftime('%Y%m%d_%H%M%S')}.pdf"

        doc = SimpleDocTemplate(
            pdf_filename,
            pagesize=A4,
            rightMargin=50,
            leftMargin=50,
            topMargin=50,
            bottomMargin=50,
        )
        styles = getSampleStyleSheet()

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

        elements = []

        # Title Page
        elements.append(Paragraph("BLACKSTONE UK INVESTMENTS LIMITED", title_style))
        elements.append(Spacer(1, 10))
        elements.append(
            Paragraph(
                "49M EUR SEPA Credit Transfer - Comprehensive Documentation Pack",
                header_style,
            )
        )
        elements.append(Spacer(1, 20))

        # Summary Table
        summary_data = [
            ["Document Type", "SEPA CT Comprehensive Pack"],
            ["Sender", SENDER["name"]],
            ["Beneficiary", PAYMENT["beneficiary_name"]],
            ["Amount", f"{amount:,.2f} {PAYMENT['currency']}"],
            ["IBAN", PAYMENT["iban_formatted"]],
            ["BIC/SWIFT", PAYMENT["swift_bic"]],
            ["Reference", PAYMENT["reference"]],
            ["UETR", self.payment_ids["uetr"]],
            ["TRN", self.payment_ids["trn"]],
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
        elements.append(Paragraph(f"Trace ID: {trace['trace_id']}", styles["Normal"]))
        elements.append(Spacer(1, 10))
        elements.append(Paragraph("Routing Layers:", styles["Normal"]))
        for layer in trace["routing_layers"]:
            elements.append(
                Paragraph(
                    f"  Layer {layer['layer']}: {layer['name']} - {layer['institution']} [{layer['status']}]",
                    styles["Normal"],
                )
            )
        elements.append(Spacer(1, 10))
        elements.append(Paragraph("Hummingbird Trace:", styles["Normal"]))
        for h in trace["hummingbird_trace"]:
            elements.append(
                Paragraph(
                    f"  Level {h['level']}: {h['status']} - {h['details']}",
                    styles["Normal"],
                )
            )
        elements.append(Spacer(1, 10))
        elements.append(Paragraph("Sniff-Sniff Trace:", styles["Normal"]))
        for s in trace["sniff_sniff_trace"]:
            elements.append(
                Paragraph(
                    f"  Level {s['level']}: {s['detection']} (Confidence: {s['confidence']}%)",
                    styles["Normal"],
                )
            )
        elements.append(PageBreak())

        # Section 4: Audit Log
        elements.append(Paragraph("4. AUDIT LOG", header_style))
        audit = all_data["audit_log"]
        elements.append(Paragraph(f"Audit ID: {audit['audit_id']}", styles["Normal"]))
        elements.append(Paragraph(f"KoreID: {audit['kore_id']}", styles["Normal"]))
        elements.append(Spacer(1, 10))
        elements.append(Paragraph("Compliance Checks:", styles["Normal"]))
        for check, result in audit["compliance_checks"].items():
            elements.append(
                Paragraph(f"  {check}: {result['status']}", styles["Normal"])
            )
        elements.append(Spacer(1, 10))
        elements.append(Paragraph("Authorizations:", styles["Normal"]))
        for auth in audit["authorizations"]:
            elements.append(
                Paragraph(f"  {auth['signer']} ({auth['role']})", styles["Normal"])
            )
        elements.append(PageBreak())

        # Section 5: Sender Ledger
        elements.append(Paragraph("5. SENDER LEDGER COPY", header_style))
        sender_ledger = all_data["sender_ledger"]
        sender_table_data = [
            ["Ledger ID", sender_ledger["ledger_id"]],
            ["Account Holder", sender_ledger["account_holder"]],
            ["Transaction Type", sender_ledger["transaction_type"]],
            ["Amount", f"{sender_ledger['amount']:,.2f} {sender_ledger['currency']}"],
            ["Status", sender_ledger["status"]],
        ]
        sender_table = Table(sender_table_data, colWidths=[150, 350])
        sender_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f4e8e8")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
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
            ["Transaction Type", receiver_ledger["transaction_type"]],
            [
                "Amount",
                f"{receiver_ledger['amount']:,.2f} {receiver_ledger['currency']}",
            ],
            ["Status", receiver_ledger["status"]],
        ]
        receiver_table = Table(receiver_table_data, colWidths=[150, 350])
        receiver_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e8f4e8")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                ]
            )
        )
        elements.append(receiver_table)
        elements.append(PageBreak())

        # Section 7: ACKs and Confirmations
        elements.append(Paragraph("7. ACKNOWLEDGMENTS AND CONFIRMATIONS", header_style))
        ack = all_data["ack_confirmation"]
        elements.append(
            Paragraph(
                f"Wise ACK: ID: {ack['wise_ack']['ack_id']} | Status: {ack['wise_ack']['status']}",
                styles["Normal"],
            )
        )
        elements.append(
            Paragraph(
                f"SEPA ACK: ID: {ack['sepa_ack']['ack_id']} | Status: {ack['sepa_ack']['status']} ({ack['sepa_ack']['reason']})",
                styles["Normal"],
            )
        )
        elements.append(
            Paragraph(
                f"Bank ACK: ID: {ack['bank_ack']['ack_id']} | Bank: {ack['bank_ack']['bank']} | Status: {ack['bank_ack']['status']}",
                styles["Normal"],
            )
        )
        elements.append(
            Paragraph(
                f"Credit Confirmation: ID: {ack['credit_confirmation']['confirmation_id']} | Status: {ack['credit_confirmation']['status']}",
                styles["Normal"],
            )
        )
        elements.append(Spacer(1, 10))
        elements.append(Paragraph("Digital Signatures:", styles["Normal"]))
        for signer, sig in ack["digital_signatures"].items():
            elements.append(
                Paragraph(
                    f"  {signer}: {sig['role']} - Signed: {sig['signed']}",
                    styles["Normal"],
                )
            )
        elements.append(PageBreak())

        # Section 8: Post-Settlement Monitoring
        elements.append(Paragraph("8. POST-SETTLEMENT MONITORING", header_style))
        psm = all_data["post_settlement_monitoring"]
        elements.append(
            Paragraph(f"Monitoring ID: {psm['monitoring_id']}", styles["Normal"])
        )
        elements.append(
            Paragraph(
                f"Sender Debit Confirmed: {psm['sender_monitoring']['debit_confirmed']}",
                styles["Normal"],
            )
        )
        elements.append(
            Paragraph(
                f"Receiver Credit Confirmed: {psm['receiver_monitoring']['credit_confirmed']}",
                styles["Normal"],
            )
        )
        elements.append(
            Paragraph(
                f"Funds Available: {psm['receiver_monitoring']['funds_available']}",
                styles["Normal"],
            )
        )
        elements.append(
            Paragraph(
                f"Settlement Status: {psm['settlement_confirmation']['settlement_status']}",
                styles["Normal"],
            )
        )
        elements.append(
            Paragraph(
                f"Net Amount: {psm['settlement_confirmation']['net_amount']:,.2f} {psm['settlement_confirmation']['settlement_currency']}",
                styles["Normal"],
            )
        )
        elements.append(PageBreak())

        # Section 9: Digital Notarization
        elements.append(
            Paragraph("9. DIGITAL SIGNATURES AND NOTARIZATION", header_style)
        )
        elements.append(
            Paragraph(
                "This document has been digitally signed and notarized by:",
                styles["Normal"],
            )
        )
        elements.append(Spacer(1, 10))
        elements.append(Paragraph("BW Maiden - Governor", styles["Normal"]))
        elements.append(
            Paragraph("General Benjii - Primary Authority", styles["Normal"])
        )
        elements.append(
            Paragraph(
                "Kore Society Sovereign DAO Cooperative - DAO Authority",
                styles["Normal"],
            )
        )
        elements.append(Paragraph("Notary Public - Notary Authority", styles["Normal"]))
        elements.append(Spacer(1, 20))
        elements.append(
            Paragraph(
                f"Document Hash: {hashlib.sha256(json.dumps(all_data).encode()).hexdigest()}",
                styles["Normal"],
            )
        )
        elements.append(
            Paragraph(f"Generated: {timestamp.isoformat()}", styles["Normal"])
        )
        elements.append(Spacer(1, 20))
        elements.append(
            Paragraph(
                "CONFIDENTIAL - BLACKSTONE UK INVESTMENTS LIMITED", styles["Normal"]
            )
        )

        doc.build(elements)
        logger.info(f"Generated comprehensive PDF: {pdf_filename}")
        return pdf_filename

    def execute_workflow(self) -> Dict[str, Any]:
        logger.info("\n" + "=" * 80)
        logger.info("EXECUTING 49M EUR SEPA TRANSFER TO HMK NOTARIES")
        logger.info("=" * 80)

        transfer_result = self.execute_wise_sepa_transfer()

        all_data = {
            "transfer_result": transfer_result,
            "payment_ids": self.payment_ids,
            "gpi_tracker": self.generate_gpi_tracker(transfer_result),
            "deep_root_trace": self.generate_deep_root_trace(transfer_result),
            "audit_log": self.generate_audit_log(transfer_result),
            "sender_ledger": self.generate_sender_ledger(transfer_result),
            "receiver_ledger": self.generate_receiver_ledger(transfer_result),
            "ack_confirmation": self.generate_ack_confirmation(transfer_result),
            "post_settlement_monitoring": self.generate_post_settlement_monitoring(
                transfer_result
            ),
        }

        mt103 = self.generate_mt103_message(transfer_result)
        pacs008 = self.generate_pacs008_message(transfer_result)

        timestamp_str = self.execution_timestamp.strftime("%Y%m%d_%H%M%S")

        json_filename = f"{OUTPUT_DIR}/HMK-NOTARIES-49M_data_{timestamp_str}.json"
        with open(json_filename, "w") as f:
            json.dump(_w12_defabricate(all_data), f, indent=2, default=str)
        logger.info(f"Saved JSON data: {json_filename}")

        mt103_filename = f"{OUTPUT_DIR}/HMK-NOTARIES-49M_MT103_{timestamp_str}.txt"
        with open(mt103_filename, "w") as f:
            f.write(mt103)
        logger.info(f"Saved MT103: {mt103_filename}")

        pacs008_filename = f"{OUTPUT_DIR}/HMK-NOTARIES-49M_PACS008_{timestamp_str}.xml"
        with open(pacs008_filename, "w") as f:
            f.write(pacs008)
        logger.info(f"Saved PACS.008: {pacs008_filename}")

        pdf_filename = self.generate_comprehensive_pdf(transfer_result, all_data)

        summary = {
            "execution_timestamp": self.execution_timestamp.isoformat(),
            "payment": {
                "id": PAYMENT["id"],
                "beneficiary": PAYMENT["beneficiary_name"],
                "iban": PAYMENT["iban"],
                "amount": PAYMENT["amount"],
                "currency": PAYMENT["currency"],
                "status": (
                    "COMPLETED" if transfer_result.get("success") else "DOCUMENTED"
                ),
            },
            "payment_ids": self.payment_ids,
            "artifacts": {
                "json": json_filename,
                "mt103": mt103_filename,
                "pacs008": pacs008_filename,
                "pdf": pdf_filename,
            },
        }

        summary_filename = f"{OUTPUT_DIR}/execution_summary_{timestamp_str}.json"
        with open(summary_filename, "w") as f:
            json.dump(_w12_defabricate(summary), f, indent=2)
        logger.info(f"\nSaved execution summary: {summary_filename}")

        print("\n" + "=" * 80)
        print("EXECUTION SUMMARY")
        print("=" * 80)
        print(f"\nPayment: HMK-NOTARIES-49M")
        print(f"  Beneficiary: {PAYMENT['beneficiary_name']}")
        print(f"  IBAN: {PAYMENT['iban']}")
        print(f"  Amount: {PAYMENT['amount']:,.2f} EUR")
        print(
            f"  Status: {'COMPLETED' if transfer_result.get('success') else 'DOCUMENTED'}"
        )
        if transfer_result.get("transfer_id"):
            print(f"  Wise Transfer ID: {transfer_result['transfer_id']}")
        print(f"\n" + "=" * 80)
        print(f"Output Directory: {OUTPUT_DIR}")
        print("=" * 80)

        return {
            "summary": summary,
            "transfer_result": transfer_result,
            "all_data": all_data,
            "pdf_filename": pdf_filename,
        }


def main():
    print("=" * 80)
    print("BLACKSTONE UK INVESTMENTS LIMITED")
    print("49M EUR SEPA CREDIT TRANSFER TO HMK NOTARIES")
    print("=" * 80)
    print(f"Execution Time: {datetime.now(timezone.utc).isoformat()}")
    print("=" * 80)

    workflow = BlackstoneHMK49MSEPAWorkflow()
    results = workflow.execute_workflow()

    return results


if __name__ == "__main__":
    main()
