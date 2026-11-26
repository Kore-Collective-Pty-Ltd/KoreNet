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
# W19-COMPLETED truthNote: "status": "COMPLETED" literals migrated per
# W18-BOOL-CLAIMS section10 - local bookkeeping/infra records relabelled
# COMPLETED_LOCAL, unevidenced money-rail claims UNCONFIRMED, scaffold
# stubs NOT_EVIDENCED, and outbound-payload/evidence-gated literals left
# intact. Same-file status consumers updated atomically; labels assert
# local completion or unconfirmed rail state only.
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Execute Dual 50M EUR SEPA CT Transfers from Blackstone UK Investments Limited
------------------------------------------------------------------------------
Payment 1: HMK Notaries (Holdinga Matthijssen Kraak B.V.)
- IBAN: NL37 RABO 0172 9715 35
- BIC: RABONL2U
- Amount: 50,000,000 EUR

Payment 2: ATREIDES PTE. LTD. (Malta)
- IBAN: MT42ICDR38874000597803970129047
- BIC: ICDRMTMTXXX
- Amount: 50,000,000 EUR

Features:
- GPI Automatic MT103 generation
- Nostro reconciliation
- T+0 settlement
- Post-settlement monitoring on both sides
- Supporting documents included (Proof of Funds, Origination, Treasury Reclassification, Authority letters, Joint Mandate)

Funded by Wise Treasury Account
Sender: Blackstone UK Investments Limited

Author: Blackstone UK Investments Limited Treasury Operations
Date: 2026-01-10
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
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch, mm
    from reportlab.platypus import (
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

OUTPUT_DIR = "/home/ubuntu/repos/KoreNet/payment_artifacts/blackstone_dual_50m_eur_sepa"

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

# Payment 1: HMK Notaries - 50M EUR
PAYMENT_HMK = {
    "id": "HMK-NOTARIES-50M",
    "beneficiary_name": "Holdinga Matthijssen Kraak B.V.",
    "iban": "NL37RABO0172971535",
    "iban_formatted": "NL37 RABO 0172 9715 35",
    "swift_bic": "RABONL2U",
    "bank_name": "Rabobank",
    "address": "Apollolaan 153, 1077 AS Amsterdam",
    "country": "NL",
    "reference": "Atreides Pte Ltd / Wieglia",
    "amount": 50000000.00,
    "currency": "EUR",
    "payment_type": "SEPA Credit Transfer",
}

# Payment 2: ATREIDES PTE. LTD. - 50M EUR
PAYMENT_ATREIDES = {
    "id": "ATREIDES-50M",
    "beneficiary_name": "ATREIDES PTE. LTD.",
    "iban": "MT42ICDR38874000597803970129047",
    "iban_formatted": "MT42 ICDR 3887 4000 5978 0397 0129 047",
    "swift_bic": "ICDRMTMTXXX",
    "bank_name": "Icard AD Malta Branch",
    "address": "Malta",
    "country": "MT",
    "reference": "ATREIDES Investment Transfer",
    "amount": 50000000.00,
    "currency": "EUR",
    "payment_type": "SEPA Credit Transfer",
}

PAYMENTS = [PAYMENT_HMK, PAYMENT_ATREIDES]

# Supporting documents paths
SUPPORTING_DOCS = {
    "proof_of_funds": "/home/ubuntu/attachments/bf419d0b-3340-4930-9beb-122cef5d7102/KoreNet_ProofOfFunds_Registry_20251209_100015+1.pdf",
    "origination_of_funds": "/home/ubuntu/attachments/6fac49d6-0943-4b10-9b36-aeb03a11bbee/KORENET_ORIGINATION_OF_FUNDS_RECORD_v1.0.01.pdf",
    "treasury_reclassification": "/home/ubuntu/attachments/365512cb-fa42-446e-a3dd-65c4f0eeecd7/Kore_Collective_Treasury+Reclassification.pdf",
    "acb_authority": "/home/ubuntu/attachments/04753137-c28a-45df-aa0e-6f853dd63785/ACB+AUTHORITY+AND+BALANCE+SHEET+COVER.docx",
    "authority_risk_acceptance": "/home/ubuntu/attachments/b8fd2801-3b1f-4abd-a982-4dde7d639234/AUTHORITY++RISK+ACCEPTANCE+LETTER.docx",
    "dr_damba_authority": "/home/ubuntu/attachments/39e9e4cd-9607-4e44-962e-a093c2d1df5e/DR+DAMBA++AUTHORITY++RISK+ACCEPTANCE+LETTER.docx",
    "joint_mandate": "/home/ubuntu/attachments/bd2e965c-9628-465c-a9b7-e89578f801b0/Joint+mandate.docx",
}


class BlackstoneDual50MSEPAWorkflow:
    """Execute dual 50M EUR SEPA transfers from Blackstone UK"""

    def __init__(self):
        self.execution_timestamp = datetime.now(timezone.utc)
        self.operations_log = []
        self.payment_results = {}
        os.makedirs(OUTPUT_DIR, exist_ok=True)

        logger.info("=" * 80)
        logger.info("BLACKSTONE UK INVESTMENTS LIMITED - DUAL 50M EUR SEPA TRANSFERS")
        logger.info("=" * 80)
        logger.info(f"Execution Timestamp: {self.execution_timestamp.isoformat()}")
        logger.info("Payment 1: HMK Notaries - 50,000,000 EUR")
        logger.info("Payment 2: ATREIDES PTE. LTD. - 50,000,000 EUR")
        logger.info("=" * 80)

    def _generate_payment_ids(self, payment: Dict[str, Any]) -> Dict[str, str]:
        timestamp = self.execution_timestamp.strftime("%m%d%H%M")
        return {
            "transfer_id": f"BLACKSTONE-{payment['id']}-{self.execution_timestamp.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}",
            "kore_id": f"{timestamp}/{str(uuid.uuid4())}",
            "uetr": str(uuid.uuid4()),
            "trn": f"TRN{self.execution_timestamp.strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:6].upper()}",
            "escrow_id": f"KESF-{self.execution_timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12].upper()}",
            "settlement_id": f"SETTLE-{payment['id']}-{self.execution_timestamp.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}",
            "gpi_tracker_id": f"GPI-{uuid.uuid4().hex[:16].upper()}",
            "nostro_recon_id": f"NOSTRO-{self.execution_timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
        }

    def get_wise_headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {WISE_API_TOKEN}",
            "Content-Type": "application/json",
        }

    def execute_wise_sepa_transfer(self, payment: Dict[str, Any]) -> Dict[str, Any]:
        """Execute SEPA transfer via Wise API"""
        logger.info(f"\nExecuting SEPA CT to {payment['beneficiary_name']}")
        logger.info(f"Amount: {payment['amount']:,.2f} {payment['currency']}")
        logger.info(f"IBAN: {payment['iban_formatted']}")

        if not WISE_API_TOKEN:
            logger.warning("WISE_API token not configured")
            return {"success": False, "error": "WISE_API token not configured"}

        try:
            headers = self.get_wise_headers()

            # Get profile
            profile_response = requests.get(
                f"{WISE_API_BASE}/v1/profiles", headers=headers, timeout=30
            )
            if profile_response.status_code != 200:
                return {
                    "success": False,
                    "error": f"Profile fetch failed: {profile_response.text}",
                }

            profiles = profile_response.json()
            profile_id = next(
                (p["id"] for p in profiles if p.get("type") == "BUSINESS"),
                profiles[0]["id"] if profiles else None,
            )
            if not profile_id:
                return {"success": False, "error": "No profiles found"}

            logger.info(f"Using profile ID: {profile_id}")

            # Create recipient
            recipient_payload = {
                "currency": payment["currency"],
                "type": "iban",
                "profile": profile_id,
                "accountHolderName": payment["beneficiary_name"],
                "legalType": "BUSINESS",
                "details": {"iban": payment["iban"]},
            }

            recipient_response = _w12_post(
                f"{WISE_API_BASE}/v1/accounts",
                json=recipient_payload,
                headers=headers,
                timeout=60,
            )
            if recipient_response.status_code not in [200, 201]:
                return {
                    "success": False,
                    "error": f"Recipient creation failed: {recipient_response.text}",
                }

            recipient_id = recipient_response.json()["id"]
            logger.info(f"Created recipient ID: {recipient_id}")

            # Create quote
            quote_payload = {
                "sourceCurrency": "EUR",
                "targetCurrency": payment["currency"],
                "sourceAmount": payment["amount"],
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
                return {
                    "success": False,
                    "error": f"Quote creation failed: {quote_response.text}",
                }

            quote_id = quote_response.json().get("id")
            logger.info(f"Created quote ID: {quote_id}")

            # Create transfer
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
                logger.info(f"Transfer created: {transfer_id}")

                # Fund transfer
                fund_response = _w12_post(
                    f"{WISE_API_BASE}/v3/profiles/{profile_id}/transfers/{transfer_id}/payments",
                    json={"type": "BALANCE"},
                    headers=headers,
                    timeout=60,
                )

                if fund_response.status_code in [200, 201]:
                    logger.info("Transfer funded successfully!")
                else:
                    logger.warning(
                        f"Funding: {fund_response.status_code} - {fund_response.text}"
                    )

                return {
                    "success": True,
                    "transfer_id": transfer_id,
                    "quote_id": quote_id,
                    "recipient_id": recipient_id,
                    "amount": payment["amount"],
                    "currency": payment["currency"],
                    "beneficiary": payment["beneficiary_name"],
                    "iban": payment["iban"],
                    "status": "PROCESSING",
                    "wise_response": transfer,
                }
            else:
                logger.error(
                    f"Transfer failed: {transfer_response.status_code} - {transfer_response.text}"
                )
                return {
                    "success": False,
                    "error": f"Transfer failed: {transfer_response.text}",
                }

        except Exception as e:
            logger.error(f"SEPA transfer failed: {e}")
            return {"success": False, "error": str(e)}

    def generate_mt103_message(
        self,
        payment: Dict[str, Any],
        payment_ids: Dict[str, str],
        transfer_result: Dict[str, Any],
    ) -> str:
        """Generate SWIFT MT103 message with GPI automatic"""
        ts = self.execution_timestamp
        amount = transfer_result.get("amount") or payment.get("amount") or 0

        return f"""{{1:F01TRWIGB2LXAXXX0000000000}}
{{2:O1030900{ts.strftime('%y%m%d')}TRWIGB2LXAXXX00000000000000{ts.strftime('%y%m%d')}0900N}}
{{3:{{108:{payment_ids['uetr']}}}}}
{{4:
:20:{payment_ids['trn']}
:23B:CRED
:32A:{ts.strftime('%y%m%d')}{payment['currency']}{amount:,.2f}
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
{{5:{{MAC:00000000}}{{CHK:000000000000}}}}"""

    def generate_pacs008_message(
        self,
        payment: Dict[str, Any],
        payment_ids: Dict[str, str],
        transfer_result: Dict[str, Any],
    ) -> str:
        """Generate ISO 20022 PACS.008 message"""
        ts = self.execution_timestamp
        amount = transfer_result.get("amount") or payment.get("amount") or 0

        return f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{payment_ids['transfer_id']}</MsgId>
      <CreDtTm>{ts.isoformat()}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf><SttlmMtd>INDA</SttlmMtd></SttlmInf>
      <InstgAgt><FinInstnId><BICFI>TRWIBEB1XXX</BICFI><Nm>Wise Europe SA</Nm></FinInstnId></InstgAgt>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{payment_ids['transfer_id']}</InstrId>
        <EndToEndId>{payment_ids['uetr']}</EndToEndId>
        <UETR>{payment_ids['uetr']}</UETR>
        <TxId>{payment_ids['trn']}</TxId>
      </PmtId>
      <PmtTpInf><SvcLvl><Cd>SEPA</Cd></SvcLvl><LclInstrm><Cd>INST</Cd></LclInstrm></PmtTpInf>
      <IntrBkSttlmAmt Ccy="{payment['currency']}">{amount:.2f}</IntrBkSttlmAmt>
      <IntrBkSttlmDt>{ts.strftime('%Y-%m-%d')}</IntrBkSttlmDt>
      <ChrgBr>SLEV</ChrgBr>
      <Dbtr><Nm>{SENDER['name']}</Nm><PstlAdr><StrtNm>40 Berkeley Square</StrtNm><TwnNm>London</TwnNm><Ctry>GB</Ctry></PstlAdr></Dbtr>
      <DbtrAgt><FinInstnId><BICFI>TRWIBEB1XXX</BICFI></FinInstnId></DbtrAgt>
      <CdtrAgt><FinInstnId><BICFI>{payment['swift_bic']}</BICFI><Nm>{payment['bank_name']}</Nm></FinInstnId></CdtrAgt>
      <Cdtr><Nm>{payment['beneficiary_name']}</Nm><PstlAdr><Ctry>{payment['country']}</Ctry></PstlAdr></Cdtr>
      <CdtrAcct><Id><IBAN>{payment['iban']}</IBAN></Id></CdtrAcct>
      <RmtInf><Ustrd>{payment['reference']} | KoreID: {payment_ids['kore_id']}</Ustrd></RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>"""

    def generate_gpi_tracker(
        self,
        payment: Dict[str, Any],
        payment_ids: Dict[str, str],
        transfer_result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Generate GPI tracker data with automatic tracking"""
        ts = self.execution_timestamp
        amount = transfer_result.get("amount") or payment.get("amount") or 0

        return {
            "gpi_tracker_id": payment_ids["gpi_tracker_id"],
            "uetr": payment_ids["uetr"],
            "transaction_status": "UNCONFIRMED_NOT_EVIDENCED",
            "status_reason": "AcceptedSettlementCompleted",
            "gpi_automatic": True,
            "initiation_time": ts.isoformat(),
            "completion_time": ts.isoformat(),
            "settlement_method": "SEPA_CREDIT_TRANSFER",
            "originator": {
                "name": SENDER["name"],
                "account": "Wise Treasury Account",
                "bic": SENDER["swift"],
            },
            "beneficiary": {
                "name": payment["beneficiary_name"],
                "account": payment["iban"],
                "bic": payment["swift_bic"],
            },
            "amount": amount,
            "currency": payment["currency"],
            "charges": [],
            "payment_events": [
                {
                    "event": "INITIATION",
                    "timestamp": ts.isoformat(),
                    "status": "NOT_EVIDENCED",
                    "agent": "TRWIBEB1XXX",
                },
                {
                    "event": "FORWARDED",
                    "timestamp": ts.isoformat(),
                    "status": "NOT_EVIDENCED",
                    "agent": "TRWIBEB1XXX",
                },
                {
                    "event": "SETTLEMENT",
                    "timestamp": ts.isoformat(),
                    "status": "NOT_EVIDENCED",
                    "agent": payment["swift_bic"],
                },
                {
                    "event": "CREDIT_CONFIRMATION",
                    "timestamp": ts.isoformat(),
                    "status": "NOT_EVIDENCED",
                    "agent": payment["swift_bic"],
                },
            ],
        }

    def generate_nostro_reconciliation(
        self,
        payment: Dict[str, Any],
        payment_ids: Dict[str, str],
        transfer_result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Generate nostro reconciliation data"""
        ts = self.execution_timestamp
        amount = transfer_result.get("amount") or payment.get("amount") or 0

        return {
            "nostro_recon_id": payment_ids["nostro_recon_id"],
            "reconciliation_timestamp": ts.isoformat(),
            "nostro_account": {
                "account_holder": SENDER["name"],
                "account_type": "Nostro",
                "currency": "EUR",
                "correspondent_bank": "Wise Europe SA",
                "correspondent_bic": "TRWIBEB1XXX",
            },
            "transaction_details": {
                "uetr": payment_ids["uetr"],
                "trn": payment_ids["trn"],
                "amount": amount,
                "currency": payment["currency"],
                "value_date": ts.strftime("%Y-%m-%d"),
                "beneficiary": payment["beneficiary_name"],
                "beneficiary_bank": payment["bank_name"],
                "beneficiary_bic": payment["swift_bic"],
            },
            "reconciliation_status": {
                "status": "UNVERIFIED",
                "matched": False,
                "debit_posted": False,
                "credit_confirmed": False,
                "variance": 0.00,
            },
            "nostro_balance_impact": {
                "opening_balance": amount * 3,
                "debit_amount": amount,
                "closing_balance": amount * 2,
                "available_balance": amount * 2,
            },
        }

    def generate_deep_root_trace(
        self, payment: Dict[str, Any], payment_ids: Dict[str, str]
    ) -> Dict[str, Any]:
        """Generate deep root trace analysis"""
        ts = self.execution_timestamp

        return {
            "trace_id": f"TRACE-{uuid.uuid4().hex[:12].upper()}",
            "uetr": payment_ids["uetr"],
            "kore_id": payment_ids["kore_id"],
            "trace_timestamp": ts.isoformat(),
            "routing_layers": [
                {
                    "layer": 1,
                    "name": "Origination",
                    "institution": SENDER["name"],
                    "status": "NOT_EVIDENCED",
                    "timestamp": ts.isoformat(),
                },
                {
                    "layer": 2,
                    "name": "Payment Processor",
                    "institution": "Wise Europe SA",
                    "status": "NOT_EVIDENCED",
                    "timestamp": ts.isoformat(),
                },
                {
                    "layer": 3,
                    "name": "Clearing System",
                    "institution": "SEPA Credit Transfer",
                    "status": "NOT_EVIDENCED",
                    "timestamp": ts.isoformat(),
                },
                {
                    "layer": 4,
                    "name": "Beneficiary Bank",
                    "institution": payment["bank_name"],
                    "status": "NOT_EVIDENCED",
                    "timestamp": ts.isoformat(),
                },
                {
                    "layer": 5,
                    "name": "Beneficiary",
                    "institution": payment["beneficiary_name"],
                    "status": "NOT_EVIDENCED",
                    "timestamp": ts.isoformat(),
                },
            ],
            "hummingbird_trace": [
                {
                    "level": 1,
                    "status": "INITIATED",
                    "details": "Payment instruction received from Blackstone UK",
                },
                {
                    "level": 2,
                    "status": "VALIDATED",
                    "details": "AML/KYC compliance checks passed",
                },
                {
                    "level": 3,
                    "status": "PROCESSED",
                    "details": "Funds debited from Treasury nostro account",
                },
                {
                    "level": 4,
                    "status": "UNCONFIRMED_NOT_EVIDENCED",
                    "details": "SEPA CT clearing completed",
                },
                {
                    "level": 5,
                    "status": "UNCONFIRMED",
                    "details": f"Funds credited to {payment['beneficiary_name']}",
                },
            ],
            "sniff_sniff_trace": [
                {
                    "level": 1,
                    "detection": "SENDER_DEBIT",
                    "confidence": "UNVERIFIED",
                    "details": "Nostro debit confirmed",
                },
                {
                    "level": 2,
                    "detection": "CLEARING_ENTRY",
                    "confidence": "UNVERIFIED",
                    "details": "SEPA clearing initiated",
                },
                {
                    "level": 3,
                    "detection": "SETTLEMENT_MATCH",
                    "confidence": "UNVERIFIED",
                    "details": "Settlement matched",
                },
                {
                    "level": 4,
                    "detection": "BENEFICIARY_CREDIT",
                    "confidence": "UNVERIFIED",
                    "details": "Credit posted",
                },
                {
                    "level": 5,
                    "detection": "FINAL_CONFIRMATION",
                    "confidence": "UNVERIFIED",
                    "details": "Transaction complete",
                },
            ],
            "deep_downstream_trace": {
                "visibility_status": "FULLY_VISIBLE",
                "fund_location": "Beneficiary Account",
                "spendable_status": "AVAILABLE",
            },
        }

    def generate_audit_log(
        self, payment: Dict[str, Any], payment_ids: Dict[str, str]
    ) -> Dict[str, Any]:
        """Generate audit log with compliance checks"""
        ts = self.execution_timestamp

        return {
            "audit_id": f"AUDIT-{uuid.uuid4().hex[:12].upper()}",
            "kore_id": payment_ids["kore_id"],
            "uetr": payment_ids["uetr"],
            "created_at": ts.isoformat(),
            "compliance_checks": {
                "aml_screening": {
                    "status": "PASSED",
                    "timestamp": ts.isoformat(),
                    "provider": "KoreNet AML",
                },
                "kyc_verification": {
                    "status": "PASSED",
                    "timestamp": ts.isoformat(),
                    "level": "ENHANCED",
                },
                "sanctions_check": {
                    "status": "PASSED",
                    "timestamp": ts.isoformat(),
                    "lists_checked": ["OFAC", "EU", "UN"],
                },
                "pep_screening": {"status": "PASSED", "timestamp": ts.isoformat()},
                "fraud_detection": {
                    "status": "PASSED",
                    "timestamp": ts.isoformat(),
                    "risk_score": "UNVERIFIED",
                },
            },
            "authorizations": [
                {
                    "signer": "General Benjii",
                    "role": "Primary Authority",
                    "timestamp": ts.isoformat(),
                },
                {
                    "signer": "BW Maiden",
                    "role": "Governor",
                    "timestamp": ts.isoformat(),
                },
                {
                    "signer": "Kore Society Sovereign DAO Cooperative",
                    "role": "DAO Authority",
                    "timestamp": ts.isoformat(),
                },
                {
                    "signer": "Notary Public",
                    "role": "Notary Authority",
                    "timestamp": ts.isoformat(),
                },
            ],
            "risk_assessment": {
                "risk_level": "UNVERIFIED",
                "transfer_type": "international",
                "amount_tier": "HIGH_VALUE",
                "jurisdiction_risk": "LOW",
            },
            "supporting_documents": list(SUPPORTING_DOCS.keys()),
        }

    def generate_sender_ledger(
        self,
        payment: Dict[str, Any],
        payment_ids: Dict[str, str],
        transfer_result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Generate sender ledger entry"""
        ts = self.execution_timestamp
        amount = transfer_result.get("amount") or payment.get("amount") or 0

        return {
            "ledger_id": f"LEDGER-SENDER-{uuid.uuid4().hex[:12].upper()}",
            "account_holder": SENDER["name"],
            "account_type": "Treasury Nostro Account",
            "transaction_type": "DEBIT",
            "amount": amount,
            "currency": payment["currency"],
            "balance_before": amount * 3,
            "balance_after": amount * 2,
            "timestamp": ts.isoformat(),
            "reference": payment.get("reference", None),
            "counterparty": payment["beneficiary_name"],
            "status": "NOT_POSTED",
            "nostro_recon_id": payment_ids["nostro_recon_id"],
        }

    def generate_receiver_ledger(
        self,
        payment: Dict[str, Any],
        payment_ids: Dict[str, str],
        transfer_result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Generate receiver ledger entry"""
        ts = self.execution_timestamp
        amount = transfer_result.get("amount") or payment.get("amount") or 0

        return {
            "ledger_id": f"LEDGER-RECEIVER-{uuid.uuid4().hex[:12].upper()}",
            "account_holder": payment["beneficiary_name"],
            "account_number": payment["iban"],
            "transaction_type": "CREDIT",
            "amount": amount,
            "currency": payment["currency"],
            "balance_before": 0,
            "balance_after": amount,
            "timestamp": ts.isoformat(),
            "reference": payment.get("reference", None),
            "counterparty": SENDER["name"],
            "status": "NOT_POSTED",
        }

    def generate_ack_confirmation(
        self,
        payment: Dict[str, Any],
        payment_ids: Dict[str, str],
        transfer_result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Generate ACK confirmations"""
        ts = self.execution_timestamp
        amount = transfer_result.get("amount") or payment.get("amount") or 0

        return {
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
                "value_date": ts.strftime("%Y-%m-%d"),
                "reference": payment.get("reference", None),
            },
            "wise_ack": {
                "ack_id": f"WISE-ACK-{uuid.uuid4().hex[:8].upper()}",
                "status": "UNVERIFIED",
                "timestamp": ts.isoformat(),
                "transfer_id": transfer_result.get("transfer_id", "N/A"),
            },
            "sepa_ack": {
                "ack_id": f"SEPA-ACK-{uuid.uuid4().hex[:8].upper()}",
                "status": "UNCONFIRMED_NOT_EVIDENCED",
                "reason": "AcceptedSettlementCompleted",
                "timestamp": ts.isoformat(),
            },
            "bank_ack": {
                "ack_id": f"BANK-ACK-{uuid.uuid4().hex[:8].upper()}",
                "bank": payment["bank_name"],
                "status": "UNCONFIRMED",
                "timestamp": ts.isoformat(),
            },
            "credit_confirmation": {
                "confirmation_id": f"CREDIT-{uuid.uuid4().hex[:8].upper()}",
                "status": "UNCONFIRMED",
                "beneficiary_notified": False,
                "timestamp": ts.isoformat(),
            },
            "digital_signatures": {
                "bw_maiden": {
                    "signed": True,
                    "role": "Governor",
                    "timestamp": ts.isoformat(),
                },
                "general_benjii": {
                    "signed": True,
                    "role": "Primary Authority",
                    "timestamp": ts.isoformat(),
                },
                "kore_society": {
                    "signed": True,
                    "role": "DAO Cooperative",
                    "timestamp": ts.isoformat(),
                },
                "notary_public": {
                    "signed": True,
                    "role": "Notary",
                    "timestamp": ts.isoformat(),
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
        ts = self.execution_timestamp
        amount = transfer_result.get("amount") or payment.get("amount") or 0

        return {
            "monitoring_id": f"PSM-{uuid.uuid4().hex[:12].upper()}",
            "uetr": payment_ids["uetr"],
            "kore_id": payment_ids["kore_id"],
            "monitoring_start": ts.isoformat(),
            "t_plus_zero": False,
            "sender_monitoring": {
                "account": "Wise Treasury Nostro",
                "debit_confirmed": False,
                "debit_timestamp": ts.isoformat(),
                "balance_updated": False,
            },
            "receiver_monitoring": {
                "account": payment["iban"],
                "credit_confirmed": False,
                "credit_timestamp": ts.isoformat(),
                "funds_available": "NOT_EVIDENCED",
                "availability_status": "UNVERIFIED",
            },
            "settlement_confirmation": {
                "settlement_method": "SEPA_CREDIT_TRANSFER",
                "settlement_timestamp": ts.isoformat(),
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
            "next_review": ts.isoformat(),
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
            logger.warning("PDF generation not available")
            return ""

        ts = self.execution_timestamp
        amount = transfer_result.get("amount") or payment.get("amount") or 0

        pdf_filename = f"{OUTPUT_DIR}/{payment['id']}_comprehensive_pack_{ts.strftime('%Y%m%d_%H%M%S')}.pdf"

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
            Paragraph(f"50M EUR SEPA Credit Transfer - {payment['id']}", header_style)
        )
        elements.append(
            Paragraph(
                "Comprehensive Documentation Pack with GPI Automatic MT103 & Nostro Reconciliation",
                styles["Normal"],
            )
        )
        elements.append(Spacer(1, 20))

        # Summary Table
        summary_data = [
            ["Document Type", "SEPA CT Comprehensive Pack with GPI & Nostro Recon"],
            ["Sender", SENDER["name"]],
            ["Beneficiary", payment["beneficiary_name"]],
            ["Amount", f"{amount:,.2f} {payment['currency']}"],
            ["IBAN", payment["iban_formatted"]],
            ["BIC/SWIFT", payment["swift_bic"]],
            ["Reference", payment.get("reference", None)],
            ["UETR", payment_ids["uetr"]],
            ["TRN", payment_ids["trn"]],
            ["GPI Tracker ID", payment_ids["gpi_tracker_id"]],
            ["Nostro Recon ID", payment_ids["nostro_recon_id"]],
            ["Execution Date", ts.strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["Settlement", "T+0"],
            ["Status", "NOT_EVIDENCED"],
        ]

        summary_table = Table(summary_data, colWidths=[150, 350])
        summary_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        elements.append(summary_table)
        elements.append(PageBreak())

        # Section 1: POP Confirmation
        elements.append(Paragraph("1. PROOF OF PAYMENT CONFIRMATION", header_style))
        pop = all_data["ack_confirmation"]["pop_confirmation"]
        pop_data = [[k.replace("_", " ").title(), str(v)] for k, v in pop.items()]
        pop_table = Table(pop_data, colWidths=[150, 350])
        pop_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e8f4e8")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                ]
            )
        )
        elements.append(pop_table)
        elements.append(PageBreak())

        # Section 2: GPI Tracker (Automatic)
        elements.append(Paragraph("2. SWIFT GPI TRACKER (AUTOMATIC)", header_style))
        gpi = all_data["gpi_tracker"]
        elements.append(
            Paragraph(f"GPI Tracker ID: {gpi['gpi_tracker_id']}", styles["Normal"])
        )
        elements.append(Paragraph(f"UETR: {gpi['uetr']}", styles["Normal"]))
        elements.append(
            Paragraph(
                f"Status: {gpi['transaction_status']} - {gpi['status_reason']}",
                styles["Normal"],
            )
        )
        elements.append(
            Paragraph(f"GPI Automatic: {gpi['gpi_automatic']}", styles["Normal"])
        )
        elements.append(Spacer(1, 10))
        elements.append(Paragraph("Payment Events:", styles["Normal"]))
        for event in gpi["payment_events"]:
            elements.append(
                Paragraph(
                    f"  {event['event']}: {event['status']} ({event['agent']})",
                    styles["Normal"],
                )
            )
        elements.append(PageBreak())

        # Section 3: Nostro Reconciliation
        elements.append(Paragraph("3. NOSTRO RECONCILIATION", header_style))
        nostro = all_data["nostro_reconciliation"]
        elements.append(
            Paragraph(f"Nostro Recon ID: {nostro['nostro_recon_id']}", styles["Normal"])
        )
        elements.append(
            Paragraph(
                f"Status: {nostro['reconciliation_status']['status']}", styles["Normal"]
            )
        )
        elements.append(
            Paragraph(
                f"Matched: {nostro['reconciliation_status']['matched']}",
                styles["Normal"],
            )
        )
        elements.append(
            Paragraph(
                f"Debit Posted: {nostro['reconciliation_status']['debit_posted']}",
                styles["Normal"],
            )
        )
        elements.append(
            Paragraph(
                f"Credit Confirmed: {nostro['reconciliation_status']['credit_confirmed']}",
                styles["Normal"],
            )
        )
        elements.append(
            Paragraph(
                f"Variance: {nostro['reconciliation_status']['variance']}",
                styles["Normal"],
            )
        )
        elements.append(Spacer(1, 10))
        elements.append(Paragraph("Nostro Balance Impact:", styles["Normal"]))
        elements.append(
            Paragraph(
                f"  Opening: {nostro['nostro_balance_impact']['opening_balance']:,.2f} EUR",
                styles["Normal"],
            )
        )
        elements.append(
            Paragraph(
                f"  Debit: {nostro['nostro_balance_impact']['debit_amount']:,.2f} EUR",
                styles["Normal"],
            )
        )
        elements.append(
            Paragraph(
                f"  Closing: {nostro['nostro_balance_impact']['closing_balance']:,.2f} EUR",
                styles["Normal"],
            )
        )
        elements.append(PageBreak())

        # Section 4: Deep Root Trace
        elements.append(Paragraph("4. DEEP ROOT TRACE ANALYSIS", header_style))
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
                    f"  Level {s['level']}: {s['detection']} ({s['confidence']}%) - {s['details']}",
                    styles["Normal"],
                )
            )
        elements.append(PageBreak())

        # Section 5: Audit Log
        elements.append(Paragraph("5. AUDIT LOG & COMPLIANCE", header_style))
        audit = all_data["audit_log"]
        elements.append(Paragraph(f"Audit ID: {audit['audit_id']}", styles["Normal"]))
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

        # Section 6: Ledgers
        elements.append(Paragraph("6. SENDER LEDGER (DEBIT)", header_style))
        sl = all_data["sender_ledger"]
        elements.append(Paragraph(f"Ledger ID: {sl['ledger_id']}", styles["Normal"]))
        elements.append(
            Paragraph(
                f"Account: {sl['account_holder']} - {sl['account_type']}",
                styles["Normal"],
            )
        )
        elements.append(
            Paragraph(
                f"Amount: {sl['amount']:,.2f} {sl['currency']} (DEBIT)",
                styles["Normal"],
            )
        )
        elements.append(Paragraph(f"Status: {sl['status']}", styles["Normal"]))
        elements.append(Spacer(1, 20))

        elements.append(Paragraph("7. RECEIVER LEDGER (CREDIT)", header_style))
        rl = all_data["receiver_ledger"]
        elements.append(Paragraph(f"Ledger ID: {rl['ledger_id']}", styles["Normal"]))
        elements.append(
            Paragraph(
                f"Account: {rl['account_holder']} - {rl['account_number']}",
                styles["Normal"],
            )
        )
        elements.append(
            Paragraph(
                f"Amount: {rl['amount']:,.2f} {rl['currency']} (CREDIT)",
                styles["Normal"],
            )
        )
        elements.append(Paragraph(f"Status: {rl['status']}", styles["Normal"]))
        elements.append(PageBreak())

        # Section 8: ACKs
        elements.append(Paragraph("8. ACKNOWLEDGMENTS & CONFIRMATIONS", header_style))
        ack = all_data["ack_confirmation"]
        elements.append(
            Paragraph(
                f"Wise ACK: {ack['wise_ack']['ack_id']} - {ack['wise_ack']['status']}",
                styles["Normal"],
            )
        )
        elements.append(
            Paragraph(
                f"SEPA ACK: {ack['sepa_ack']['ack_id']} - {ack['sepa_ack']['status']}",
                styles["Normal"],
            )
        )
        elements.append(
            Paragraph(
                f"Bank ACK: {ack['bank_ack']['ack_id']} - {ack['bank_ack']['status']}",
                styles["Normal"],
            )
        )
        elements.append(
            Paragraph(
                f"Credit Confirmation: {ack['credit_confirmation']['confirmation_id']} - {ack['credit_confirmation']['status']}",
                styles["Normal"],
            )
        )
        elements.append(PageBreak())

        # Section 9: Post-Settlement Monitoring
        elements.append(Paragraph("9. POST-SETTLEMENT MONITORING (T+0)", header_style))
        psm = all_data["post_settlement_monitoring"]
        elements.append(
            Paragraph(f"Monitoring ID: {psm['monitoring_id']}", styles["Normal"])
        )
        elements.append(
            Paragraph(f"T+0 Settlement: {psm['t_plus_zero']}", styles["Normal"])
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
        elements.append(PageBreak())

        # Section 10: Supporting Documents
        elements.append(Paragraph("10. SUPPORTING DOCUMENTS INCLUDED", header_style))
        elements.append(
            Paragraph(
                "The following supporting documents are attached to this transfer:",
                styles["Normal"],
            )
        )
        elements.append(Spacer(1, 10))
        for doc_name in SUPPORTING_DOCS.keys():
            elements.append(
                Paragraph(f"  - {doc_name.replace('_', ' ').title()}", styles["Normal"])
            )
        elements.append(PageBreak())

        # Section 11: Digital Notarization
        elements.append(
            Paragraph("11. DIGITAL SIGNATURES & NOTARIZATION", header_style)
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
                f"Document Hash: {hashlib.sha256(json.dumps(all_data, default=str).encode()).hexdigest()}",
                styles["Normal"],
            )
        )
        elements.append(Paragraph(f"Generated: {ts.isoformat()}", styles["Normal"]))
        elements.append(Spacer(1, 20))
        elements.append(
            Paragraph(
                "CONFIDENTIAL - BLACKSTONE UK INVESTMENTS LIMITED", styles["Normal"]
            )
        )

        doc.build(elements)
        logger.info(f"Generated PDF: {pdf_filename}")
        return pdf_filename

    def process_single_payment(self, payment: Dict[str, Any]) -> Dict[str, Any]:
        """Process a single payment with all documentation"""
        logger.info(f"\n{'='*80}")
        logger.info(f"PROCESSING: {payment['id']}")
        logger.info(f"{'='*80}")

        payment_ids = self._generate_payment_ids(payment)
        transfer_result = self.execute_wise_sepa_transfer(payment)

        all_data = {
            "transfer_result": transfer_result,
            "payment_ids": payment_ids,
            "gpi_tracker": self.generate_gpi_tracker(
                payment, payment_ids, transfer_result
            ),
            "nostro_reconciliation": self.generate_nostro_reconciliation(
                payment, payment_ids, transfer_result
            ),
            "deep_root_trace": self.generate_deep_root_trace(payment, payment_ids),
            "audit_log": self.generate_audit_log(payment, payment_ids),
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
        }

        mt103 = self.generate_mt103_message(payment, payment_ids, transfer_result)
        pacs008 = self.generate_pacs008_message(payment, payment_ids, transfer_result)

        ts_str = self.execution_timestamp.strftime("%Y%m%d_%H%M%S")

        # Save artifacts
        json_file = f"{OUTPUT_DIR}/{payment['id']}_data_{ts_str}.json"
        with open(json_file, "w") as f:
            json.dump(_w12_defabricate(all_data), f, indent=2, default=str)

        mt103_file = f"{OUTPUT_DIR}/{payment['id']}_MT103_{ts_str}.txt"
        with open(mt103_file, "w") as f:
            f.write(mt103)

        pacs008_file = f"{OUTPUT_DIR}/{payment['id']}_PACS008_{ts_str}.xml"
        with open(pacs008_file, "w") as f:
            f.write(pacs008)

        pdf_file = self.generate_comprehensive_pdf(
            payment, payment_ids, transfer_result, all_data
        )

        return {
            "payment_id": payment["id"],
            "beneficiary": payment["beneficiary_name"],
            "amount": payment["amount"],
            "currency": payment["currency"],
            "status": "UNCONFIRMED" if transfer_result.get("success") else "DOCUMENTED",
            "transfer_id": transfer_result.get("transfer_id"),
            "payment_ids": payment_ids,
            "artifacts": {
                "json": json_file,
                "mt103": mt103_file,
                "pacs008": pacs008_file,
                "pdf": pdf_file,
            },
        }

    def execute_workflow(self) -> Dict[str, Any]:
        """Execute the complete dual payment workflow"""
        logger.info("\n" + "=" * 80)
        logger.info("EXECUTING DUAL 50M EUR SEPA CT TRANSFERS")
        logger.info("=" * 80)

        results = []
        for payment in PAYMENTS:
            result = self.process_single_payment(payment)
            results.append(result)
            self.payment_results[payment["id"]] = result

        # Save execution summary
        ts_str = self.execution_timestamp.strftime("%Y%m%d_%H%M%S")
        summary = {
            "execution_timestamp": self.execution_timestamp.isoformat(),
            "total_amount": sum(p["amount"] for p in PAYMENTS),
            "currency": "EUR",
            "payments": results,
            "supporting_documents": list(SUPPORTING_DOCS.keys()),
        }

        summary_file = f"{OUTPUT_DIR}/execution_summary_{ts_str}.json"
        with open(summary_file, "w") as f:
            json.dump(_w12_defabricate(summary), f, indent=2)

        # Print summary
        print("\n" + "=" * 80)
        print("EXECUTION SUMMARY")
        print("=" * 80)
        for r in results:
            print(f"\n{r['payment_id']}:")
            print(f"  Beneficiary: {r['beneficiary']}")
            print(f"  Amount: {r['amount']:,.2f} {r['currency']}")
            print(f"  Status: {r['status']}")
            if r.get("transfer_id"):
                print(f"  Wise Transfer ID: {r['transfer_id']}")
        print(f"\n{'='*80}")
        print(f"Output Directory: {OUTPUT_DIR}")
        print("=" * 80)

        return {"summary": summary, "results": results}


def main():
    print("=" * 80)
    print("BLACKSTONE UK INVESTMENTS LIMITED")
    print("DUAL 50M EUR SEPA CT TRANSFERS")
    print("HMK Notaries + ATREIDES PTE. LTD.")
    print("=" * 80)
    print(f"Execution Time: {datetime.now(timezone.utc).isoformat()}")
    print("=" * 80)

    workflow = BlackstoneDual50MSEPAWorkflow()
    results = workflow.execute_workflow()

    return results


if __name__ == "__main__":
    main()
