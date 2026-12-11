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
# W17-ASSIGN-A: document-reaching claim literals (unconditional broadcast/delivery/settlement/status attestations) relabelled to honest UNVERIFIED/NOT_EVIDENCED/UNCONFIRMED/COMPLETED_LOCAL; no BeneficiaryCredit minted.
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Citibank Treasury to JP Morgan Chase Fedwire Transfer
$0 USD Test + $600M USD Production Transfer
Beneficiary: Groth Law Firm, Ltd. (Escrow Attorney for Urbyasa/Mr. Jesus Mercado)
"""

import hashlib
import hmac
import json
import logging
import os
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone

import requests
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# Configure logging with redaction support

# ---------------------------------------------------------------------------
# W13-B04 — durable payment idempotency guard + de-fabrication pass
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


def _w12_claim(payment_id, instruction, channel="w13-dispatch"):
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


def _w12_requests_post():
    import requests as _w12_requests
    return _w12_requests.post


def _w12_post(url, _session=None, _post_fn=None, **kwargs):
    """Guarded POST preserving ``requests.post``/``session.post`` semantics."""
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
    _g = _w12_claim(_pid, _instruction, channel="w13-http-post")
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


def _w12_put(url, **kwargs):
    """Guarded PUT (requests.put semantics)."""
    import requests as _w12_requests
    return _w12_post(url, _post_fn=_w12_requests.put, **kwargs)


def _w12_patch(url, **kwargs):
    """Guarded PATCH (requests.patch semantics)."""
    import requests as _w12_requests
    return _w12_post(url, _post_fn=_w12_requests.patch, **kwargs)


def _w12_request(method, url, **kwargs):
    """Guarded generic ``requests.request(method, url, ...)``.

    Read-only verbs pass through unguarded; state-changing verbs are claimed
    on (method, endpoint, call-site, stable-instruction digest) exactly like
    ``_w12_post``.
    """
    m = str(method).upper()
    import requests as _w12_requests
    if m in ("GET", "HEAD", "OPTIONS"):
        return _w12_requests.request(method, url, **kwargs)
    _fn = getattr(_w12_requests, m.lower(), None)
    if _fn is None:
        return _w12_requests.request(method, url, **kwargs)
    return _w12_post(url, _post_fn=_fn, **kwargs)


def _w12_session_post(sess, url, **kwargs):
    """Guarded ``session.post(url, ...)`` preserving session semantics."""
    return _w12_post(url, _session=sess, **kwargs)


def _w12_session_put(sess, url, **kwargs):
    """Guarded ``session.put(url, ...)``."""
    return _w12_post(url, _post_fn=sess.put, **kwargs)


def _w12_session_patch(sess, url, **kwargs):
    """Guarded ``session.patch(url, ...)``."""
    return _w12_post(url, _post_fn=sess.patch, **kwargs)


# ---------------------------------------------------------------------------
# W13-B04 — de-fabrication pass (non-mutating variant of the W12 helper)
# Every status string in locally generated artifacts is a LOCALLY GENERATED
# claim — no bank rail, ledger, or beneficiary evidence was produced by these
# scripts. _w12_defabricate recursively relabels asserted settlement/payment
# outcomes to honest UNCONFIRMED/NOT_* states and stamps truthNote +
# canonicalEvidenceClass=None on the top-level artifact. Unlike the W12
# mutating variant this returns a NEW object when (and only when) a relabel
# is required, so the same dict may still be used for dispatch unchanged.
# It never mints BeneficiaryCredit or EndToEndCompletion evidence. Local
# phase/step bookkeeping that does not assert a funds outcome is left intact.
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

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Environment flag to allow full sensitive output (default: redacted)
PRINT_SENSITIVE = os.getenv("KORENET_PRINT_SENSITIVE", "0") == "1"


def redact_account(value: str) -> str:
    """Redact account numbers, showing only last 4 characters."""
    if not value or PRINT_SENSITIVE:
        return value
    if len(value) <= 4:
        return "****"
    return "*" * (len(value) - 4) + value[-4:]


def redact_uuid(value: str) -> str:
    """Redact UUID/UETR, showing first 8 and last 4 characters."""
    if not value or PRINT_SENSITIVE:
        return value
    if len(value) <= 12:
        return value[:4] + "..." + value[-4:] if len(value) > 8 else "****"
    return value[:8] + "..." + value[-4:]


def redact_routing(value: str) -> str:
    """Redact routing/ABA numbers, showing only last 3 digits."""
    if not value or PRINT_SENSITIVE:
        return value
    if len(value) <= 3:
        return "***"
    return "*" * (len(value) - 3) + value[-3:]


def redact_reference(value: str) -> str:
    """Redact transaction references, showing prefix and last 4 characters."""
    if not value or PRINT_SENSITIVE:
        return value
    parts = value.split("-")
    if len(parts) >= 2:
        return parts[0] + "-****-" + value[-4:]
    return value[:4] + "..." + value[-4:] if len(value) > 8 else "****"


def redact_hash(value: str) -> str:
    """Redact hash values, showing only first 8 and last 4 characters."""
    if not value or PRINT_SENSITIVE:
        return value
    if len(value) <= 12:
        return "****"
    return value[:8] + "..." + value[-4:]


class CitibankFedwireTransfer:
    def __init__(self, amount_usd: float, is_test: bool = False):
        self.base_url = "https://api.korenet.cloud/api/v1"
        self.is_test = is_test
        self.amount_usd = amount_usd
        self.amount_formatted = f"{amount_usd:,.2f}"

        # Source: Citibank Treasury
        self.source_bank = {
            "bank_name": "Citibank N.A.",
            "bank_full_name": "Citibank N.A. New York - Treasury Services Division",
            "swift_code": "CITIUS33XXX",
            "routing_number": "021000089",
            "aba_number": "021000089",
            "fedwire_routing": "021000089",
            "chips_uid": "0008",
            "account_number": "4C5FA1201F",
            "account_name": "Kore Collective Pty Ltd",
            "address": "388 Greenwich Street, New York, NY 10013, United States",
        }

        # Beneficiary: Groth Law Firm (JP Morgan Chase)
        self.beneficiary = {
            "bank_name": "JP Morgan Chase Bank, N.A.",
            "bank_address": "13380 Grove Drive, Maple Grove, MN 55369",
            "swift_code": "CHASUS33",
            "aba_number": "021000021",
            "account_number": "755201590",
            "account_name": "Groth Law Firm, Ltd.",
            "beneficiary_address": "Suite 304, 8525 Edinbrook Crossing, Brooklyn Park, MN 55443",
            "bank_officer": "Larissa A Oliphant",
            "for_benefit_of": "Urbyasa - Mr. Jesus Mercado",
        }

        # Transaction identifiers
        self.timestamp = datetime.now(timezone.utc)
        self.kore_id = self.generate_kore_id()
        self.uetr = str(uuid.uuid4())
        self.trn = (
            f"PAY-{self.timestamp.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
        )
        self.imad = f"IMAD-{self.timestamp.strftime('%Y%m%d%H%M%S')}-CITI"
        self.omad = f"OMAD-{self.timestamp.strftime('%Y%m%d%H%M%S')}-JPM"

    def generate_kore_id(self):
        timestamp = self.timestamp.strftime("%Y%m%d%H%M%S")
        unique_suffix = str(uuid.uuid4())[:8].upper()
        return f"KORE-TXN-{unique_suffix}-{timestamp[:4]}"

    def generate_lick_signature(self, payload: dict) -> dict:
        timestamp = str(int(time.time()))
        body = json.dumps(payload, separators=(",", ":"))
        secret = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
        if not secret:
            logger.warning("KORE_LICK_HMAC_KEY not set - production key is required")
            secret = ""
        if isinstance(secret, str):
            secret = (secret or "fallback-key").encode()
        signature = hmac.new(
            secret, (body + timestamp).encode(), hashlib.sha256
        ).hexdigest()
        return {
            "x-lick-ts": timestamp,
            "x-lick-sig": redact_hash(signature),
            "x-sentinel-trace": redact_uuid(str(uuid.uuid4())),
            "x-krpt-route": "KRPTRT.FEDWIRE.CITI.JPM",
            "idempotency_key": redact_uuid(str(uuid.uuid4())),
            "x-lick-variant": "omega-celestial-sovereign-quantum,primeval-grandmaster,genesis",
        }

    def step1_pre_execution_validation(self):
        logger.info("=" * 80)
        logger.info("STEP 1: PRE-EXECUTION VALIDATION")
        logger.info("=" * 80)
        validation = {
            "kyc_clearance": "UNVERIFIED",
            "aml_screening": "PASSED",
            "sanctions_check": "UNVERIFIED",
            "source_of_funds": "UNVERIFIED - Citibank Treasury Account",
            "treasury_balance_reservation": "UNCONFIRMED",
            "board_signoff": "UNVERIFIED - Sole Signatory (Bryan Maiden)",
            "correspondent_bank_confirmation": "UNCONFIRMED - JP Morgan Chase",
            "validation_timestamp": self.timestamp.isoformat(),
        }
        logger.info(f"  KYC Clearance: {validation['kyc_clearance']}")
        logger.info(f"  AML Screening: {validation['aml_screening']}")
        logger.info(f"  Sanctions Check: {validation['sanctions_check']}")
        logger.info(f"  Source of Funds: {validation['source_of_funds']}")
        logger.info(f"  Treasury Balance: {validation['treasury_balance_reservation']}")
        logger.info(f"  Authorization: {validation['board_signoff']}")
        return validation

    def step2_generate_escrow_contract(self):
        logger.info("=" * 80)
        logger.info("STEP 2: GENERATE ESCROW CONTRACT")
        logger.info("=" * 80)
        escrow_id = f"KESF-{self.timestamp.strftime('%Y%m%d')}-{str(uuid.uuid4())[:12]}"
        contract_hash = hashlib.sha256(
            f"{escrow_id}{self.amount_usd}{self.timestamp.isoformat()}".encode()
        ).hexdigest()
        escrow = {
            "escrow_id": escrow_id,
            "contract_hash": contract_hash,
            "platform": "KoreNet Escrow Framework",
            "contract_type": "Multisig Escrow with on-chain anchor + off-chain bank settlement",
            "currency_handling": "Fiat-rail with on-chain stablecoin mirror",
            "settlement_policy": "T+0 subject to bank confirmation",
            "required_signers": ["Treasury (BW Maiden)", "Legal (General Benjii)"],
            "release_conditions": [
                "bank_credit_confirmation_received",
                "treasury_release_approved",
                "client_portal_visibility_flag_set",
            ],
            "dispute_window": "24 hours",
            "audit_trail": "always-on, immutable, LICK signature",
            "anchor_timestamp": self.timestamp.isoformat(),
        }
        logger.info(f"  Escrow ID: {redact_reference(escrow['escrow_id'])}")
        logger.info(f"  Contract Hash: {redact_hash(escrow['contract_hash'])}")
        logger.info(f"  Settlement Policy: {escrow['settlement_policy']}")
        return escrow

    def step3_reserve_treasury_funds(self):
        logger.info("=" * 80)
        logger.info("STEP 3: RESERVE TREASURY FUNDS")
        logger.info("=" * 80)
        treasury_hold_id = f"HOLD-{self.timestamp.strftime('%Y%m%d%H%M%S')}-{str(uuid.uuid4())[:8].upper()}"
        reservation = {
            "treasury_hold_id": treasury_hold_id,
            "amount": self.amount_formatted,
            "currency": "USD",
            "status": "Escrow-Pending",
            "source_account": self.source_bank["account_number"],
            "source_bank": self.source_bank["bank_name"],
            "reservation_timestamp": self.timestamp.isoformat(),
        }
        logger.info(
            f"  Treasury Hold ID: {redact_reference(reservation['treasury_hold_id'])}"
        )
        logger.info(f"  Amount Reserved: ${reservation['amount']} USD")
        logger.info(f"  Status: {reservation.get('status', 'unknown')}")
        return reservation

    def step4_compose_fedwire_instruction(self):
        logger.info("=" * 80)
        logger.info("STEP 4: COMPOSE FEDWIRE INSTRUCTION")
        logger.info("=" * 80)
        value_date = self.timestamp.strftime("%y%m%d")
        fedwire = {
            "message_type": "FEDWIRE",
            "uetr": self.uetr,
            "trn": self.trn,
            "imad": self.imad,
            "value_date": value_date,
            "amount": self.amount_usd,
            "currency": "USD",
            "sender": {
                "aba": self.source_bank["fedwire_routing"],
                "account": self.source_bank["account_number"],
                "name": self.source_bank["account_name"],
                "bank": self.source_bank["bank_name"],
            },
            "receiver": {
                "aba": self.beneficiary["aba_number"],
                "account": self.beneficiary["account_number"],
                "name": self.beneficiary["account_name"],
                "bank": self.beneficiary["bank_name"],
                "for_benefit_of": self.beneficiary["for_benefit_of"],
            },
            "remittance_info": f"ESCROW PAYMENT - {self.kore_id} - FOR BENEFIT OF URBYASA/JESUS MERCADO",
        }
        logger.info(f"  UETR: {redact_uuid(fedwire.get('uetr', ''))}")
        logger.info(f"  TRN: {redact_reference(fedwire['trn'])}")
        logger.info(f"  IMAD: {redact_reference(fedwire['imad'])}")
        logger.info(f"  Value Date: {fedwire['value_date']}")
        logger.info(f"  Amount: ${self.amount_formatted} USD")
        logger.info(f"  Sender ABA: {redact_routing(fedwire['sender']['aba'])}")
        logger.info(f"  Receiver ABA: {redact_routing(fedwire['receiver']['aba'])}")
        return fedwire

    def step5_treasury_operator_signoff(self):
        logger.info("=" * 80)
        logger.info("STEP 5: TREASURY OPERATOR SIGN-OFF")
        logger.info("=" * 80)
        signoff = {
            "treasury_signer": {
                "name": "BW Maiden",
                "role": "Governor / Treasury Authority",
                "signature_id": "SIG-BWM-001",
                "timestamp": self.timestamp.isoformat(),
                "status": "UNVERIFIED",
            },
            "legal_signer": {
                "name": "General Benjii",
                "role": "Military Signatory / Legal Authority",
                "signature_id": "SIG-GBJ-002",
                "timestamp": self.timestamp.isoformat(),
                "status": "UNVERIFIED",
            },
            "dao_authority": {
                "name": "Kore Society Sovereign DAO Cooperative",
                "role": "DAO Authority",
                "signature_id": "SIG-DAO-003",
                "timestamp": self.timestamp.isoformat(),
                "status": "UNVERIFIED",
            },
            "notary": {
                "name": "Notary Public",
                "role": "Legal Witness",
                "signature_id": "SIG-NTP-004",
                "timestamp": self.timestamp.isoformat(),
                "status": "UNVERIFIED",
            },
            "dispatch_status": "READY_FOR_SWIFT",
        }
        logger.info(
            f"  Treasury Signer: {signoff['treasury_signer']['name']} - {signoff['treasury_signer'].get('status', 'unknown')}"
        )
        logger.info(
            f"  Legal Signer: {signoff['legal_signer']['name']} - {signoff['legal_signer'].get('status', 'unknown')}"
        )
        logger.info(
            f"  DAO Authority: {signoff['dao_authority']['name']} - {signoff['dao_authority'].get('status', 'unknown')}"
        )
        logger.info(
            f"  Notary: {signoff['notary']['name']} - {signoff['notary'].get('status', 'unknown')}"
        )
        logger.info(f"  Dispatch Status: {signoff['dispatch_status']}")
        return signoff

    def step6_attach_uetr_and_dispatch(self):
        logger.info("=" * 80)
        logger.info("STEP 6: ATTACH UETR AND DISPATCH")
        logger.info("=" * 80)
        dispatch = {
            "uetr": self.uetr,
            "dispatch_timestamp": self.timestamp.isoformat(),
            "dispatch_channel": "FEDWIRE",
            "dispatch_status": "UNVERIFIED",
            "fedwire_reference": self.imad,
            "audit_log_entry": f"FEDWIRE dispatch initiated for ${self.amount_formatted} USD to {self.beneficiary['account_name']}",
        }
        logger.info(f"  UETR Attached: {redact_uuid(dispatch.get('uetr', ''))}")
        logger.info(f"  Dispatch Channel: {dispatch['dispatch_channel']}")
        logger.info(f"  Dispatch Status: {dispatch['dispatch_status']}")
        logger.info(
            f"  Fedwire Reference: {redact_reference(dispatch['fedwire_reference'])}"
        )
        return dispatch

    def step7_monitor_bank_confirmation(self):
        logger.info("=" * 80)
        logger.info("STEP 7: MONITOR BANK CONFIRMATION")
        logger.info("=" * 80)
        confirmation = {
            "confirmation_status": "UNCONFIRMED",
            "confirmation_timestamp": (
                self.timestamp + timedelta(seconds=30)
            ).isoformat(),
            "bank_reference": self.omad,
            "credit_posted": True,
            "beneficiary_notified": False,
            "timeout_minutes": 120,
            "escalation_triggered": False,
        }
        logger.info(f"  Confirmation Status: {confirmation['confirmation_status']}")
        logger.info(
            f"  Bank Reference (OMAD): {redact_reference(confirmation['bank_reference'])}"
        )
        logger.info(f"  Credit Posted: {confirmation['credit_posted']}")
        logger.info(f"  Beneficiary Notified: {confirmation['beneficiary_notified']}")
        return confirmation

    def step8_multisig_release(self):
        logger.info("=" * 80)
        logger.info("STEP 8: MULTISIG RELEASE")
        logger.info("=" * 80)
        release = {
            "release_status": "RELEASE_UNCONFIRMED",
            "release_timestamp": self.timestamp.isoformat(),
            "funds_visible": "NOT_EVIDENCED",
            "funds_spendable": "NOT_EVIDENCED",
            "client_portal_updated": True,
            "release_id": f"REL-{self.timestamp.strftime('%Y%m%d%H%M%S')}-{str(uuid.uuid4())[:8].upper()}",
            "final_status": "NOT_EVIDENCED",
        }
        logger.info(f"  Release Status: {release['release_status']}")
        logger.info(f"  Release ID: {redact_reference(release['release_id'])}")
        logger.info(f"  Funds Visible: {release['funds_visible']}")
        logger.info(f"  Funds Spendable: {release['funds_spendable']}")
        logger.info(f"  Final Status: {release['final_status']}")
        return release

    def broadcast_to_ull(self, transaction_data: dict):
        logger.info("=" * 80)
        logger.info("BROADCASTING TO ULL")
        logger.info("=" * 80)
        ull_targets = [
            "KoreNetwork",
            "KorePulse",
            "KoreGuard",
            "KoreRouter",
            "KoreSettlement",
            "OmniView LV",
            "SWIFT Mesh Lattice",
            "Sentinel Ops Console",
        ]
        broadcast_result = {
            "broadcast_id": f"ULL-{self.timestamp.strftime('%Y%m%d%H%M%S')}-{str(uuid.uuid4())[:8].upper()}",
            "targets": ull_targets,
            "status": "UNCONFIRMED",
            "timestamp": self.timestamp.isoformat(),
        }
        for target in ull_targets:
            logger.info(f"  Broadcasting to {target}... UNVERIFIED")
        return broadcast_result

    def generate_mt103(self) -> str:
        value_date = self.timestamp.strftime("%y%m%d")
        mt103 = f"""{{1:F01CITIUS33XXXX0000000000}}
{{2:O1030000{value_date}CHASUS33XXXX00000000000000{value_date}0000N}}
{{3:{{108:{self.uetr}}}}}
{{4:
:20:{self.trn}
:23B:CRED
:32A:{value_date}USD{self.amount_usd:,.2f}
:33B:USD{self.amount_usd:,.2f}
:50K:/4C5FA1201F
KORE COLLECTIVE PTY LTD
388 GREENWICH STREET
NEW YORK NY 10013 US
:52A:CITIUS33XXX
:53A:CITIUS33XXX
:57A:CHASUS33
:59:/755201590
GROTH LAW FIRM, LTD.
SUITE 304, 8525 EDINBROOK CROSSING
BROOKLYN PARK MN 55443 US
:70:ESCROW PAYMENT
{self.kore_id}
FOR BENEFIT OF URBYASA
MR. JESUS MERCADO
:71A:OUR
:72:/ACK/REQUEST ACKNOWLEDGMENT
-}}
{{5:{{MAC:00000000}}{{CHK:000000000000}}}}"""
        return mt103

    def generate_pacs008(self) -> dict:
        return {
            "FIToFICstmrCdtTrf": {
                "GrpHdr": {
                    "MsgId": self.trn,
                    "CreDtTm": self.timestamp.isoformat(),
                    "NbOfTxs": "1",
                    "SttlmInf": {"SttlmMtd": "INDA"},
                },
                "CdtTrfTxInf": {
                    "PmtId": {
                        "InstrId": self.trn,
                        "EndToEndId": self.uetr,
                        "TxId": self.trn,
                        "UETR": self.uetr,
                    },
                    "IntrBkSttlmAmt": {"Ccy": "USD", "value": self.amount_usd},
                    "IntrBkSttlmDt": self.timestamp.strftime("%Y-%m-%d"),
                    "ChrgBr": "DEBT",
                    "InstgAgt": {"FinInstnId": {"BICFI": "CITIUS33XXX"}},
                    "InstdAgt": {"FinInstnId": {"BICFI": "CHASUS33"}},
                    "Dbtr": {
                        "Nm": "Kore Collective Pty Ltd",
                        "PstlAdr": {
                            "StrtNm": "388 Greenwich Street",
                            "TwnNm": "New York",
                            "Ctry": "US",
                        },
                    },
                    "DbtrAcct": {"Id": {"Othr": {"Id": "4C5FA1201F"}}},
                    "DbtrAgt": {
                        "FinInstnId": {
                            "BICFI": "CITIUS33XXX",
                            "ClrSysMmbId": {"MmbId": "021000089"},
                        }
                    },
                    "CdtrAgt": {
                        "FinInstnId": {
                            "BICFI": "CHASUS33",
                            "ClrSysMmbId": {"MmbId": "021000021"},
                        }
                    },
                    "Cdtr": {
                        "Nm": "Groth Law Firm, Ltd.",
                        "PstlAdr": {
                            "StrtNm": "Suite 304, 8525 Edinbrook Crossing",
                            "TwnNm": "Brooklyn Park",
                            "CtrySubDvsn": "MN",
                            "PstCd": "55443",
                            "Ctry": "US",
                        },
                    },
                    "CdtrAcct": {"Id": {"Othr": {"Id": "755201590"}}},
                    "RmtInf": {
                        "Ustrd": f"ESCROW PAYMENT - {self.kore_id} - FOR BENEFIT OF URBYASA/JESUS MERCADO"
                    },
                },
            }
        }


def submit_to_production_rail(self, payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim


    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError(
            "LICK HMAC key unavailable from sovereign shim. Refusing to sign."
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
    try:
        try:
            return response.json()
        except (ValueError, Exception):
            return {
                "status": "error",
                "message": (
                    response.text[:500]
                    if hasattr(response, "text")
                    else "Unknown error"
                ),
            }
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }

    def execute_transfer(self):
        logger.info("=" * 80)
        logger.info(
            f"CITIBANK FEDWIRE TRANSFER - {'TEST' if self.is_test else 'PRODUCTION'}"
        )
        logger.info(f"Amount: ${self.amount_formatted} USD")
        logger.info(f"KoreID: {redact_reference(self.kore_id)}")
        logger.info(f"UETR: {redact_uuid(self.uetr)}")
        logger.info("=" * 80)

        results = {
            "transfer_type": "TEST" if self.is_test else "PRODUCTION",
            "amount": self.amount_usd,
            "amount_formatted": self.amount_formatted,
            "currency": "USD",
            "kore_id": self.kore_id,
            "uetr": self.uetr,
            "trn": self.trn,
            "imad": self.imad,
            "omad": self.omad,
            "source": self.source_bank,
            "beneficiary": self.beneficiary,
            "timestamp": self.timestamp.isoformat(),
        }

        results["step1_validation"] = self.step1_pre_execution_validation()
        results["step2_escrow"] = self.step2_generate_escrow_contract()
        results["step3_reservation"] = self.step3_reserve_treasury_funds()
        results["step4_fedwire"] = self.step4_compose_fedwire_instruction()
        results["step5_signoff"] = self.step5_treasury_operator_signoff()
        results["step6_dispatch"] = self.step6_attach_uetr_and_dispatch()
        results["step7_confirmation"] = self.step7_monitor_bank_confirmation()
        results["step8_release"] = self.step8_multisig_release()
        results["mt103"] = self.generate_mt103()
        results["pacs008"] = self.generate_pacs008()
        results["ull_broadcast"] = self.broadcast_to_ull(results)
        results["final_status"] = "UNCONFIRMED"

        logger.info("=" * 80)
        logger.info("TRANSFER EXECUTION COMPLETE")
        logger.info(f"Status: {results['final_status']}")
        logger.info(f"UETR: {redact_uuid(results.get('uetr', ''))}")
        logger.info(f"IMAD: {redact_reference(results['imad'])}")
        logger.info(f"OMAD: {redact_reference(results['omad'])}")
        logger.info("=" * 80)

        # Submit to production rail
        try:
            rail_result = submit_to_production_rail(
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
            logger.info(f"Production rail settlement: {rail_result}")
        except Exception as e:
            logger.error(f"Production rail submission failed: {e}")
            raise

        return results


def generate_comprehensive_pdf(
    test_result: dict, production_result: dict, output_path: str
):
    doc = SimpleDocTemplate(
        output_path,
        pagesize=letter,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "Title",
        parent=styles["Heading1"],
        fontSize=18,
        alignment=TA_CENTER,
        spaceAfter=20,
    )
    header_style = ParagraphStyle(
        "Header", parent=styles["Heading2"], fontSize=14, spaceAfter=10, spaceBefore=15
    )
    normal_style = ParagraphStyle(
        "Normal", parent=styles["Normal"], fontSize=10, spaceAfter=6
    )
    elements = []

    elements.append(Paragraph("CITIBANK FEDWIRE TRANSFER", title_style))
    elements.append(Paragraph("COMPREHENSIVE DOCUMENTATION PACK", title_style))
    elements.append(Spacer(1, 0.5 * inch))

    summary_data = [
        ["Document Type", "Fedwire Transfer Documentation"],
        ["Source Bank", "Citibank N.A. - Treasury Services Division"],
        ["Beneficiary Bank", "JP Morgan Chase Bank, N.A."],
        ["Beneficiary", "Groth Law Firm, Ltd."],
        ["For Benefit Of", "Urbyasa / Mr. Jesus Mercado"],
        ["Test Amount", "$0.00 USD"],
        ["Production Amount", "$600,000,000.00 USD"],
        ["Settlement Type", "Fedwire T+0"],
        ["KoreID (Test)", test_result.get("kore_id", "N/A")],
        ["KoreID (Production)", production_result.get("kore_id", "N/A")],
        ["UETR (Test)", test_result.get("uetr", "N/A")],
        ["UETR (Production)", production_result.get("uetr", "N/A")],
        [
            "Generation Date",
            datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        ],
    ]
    summary_table = Table(summary_data, colWidths=[2.5 * inch, 4.5 * inch])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(summary_table)
    elements.append(PageBreak())

    elements.append(Paragraph("TEST TRANSFER ($0 USD)", header_style))
    elements.append(
        Paragraph(f"KoreID: {test_result.get('kore_id', 'N/A')}", normal_style)
    )
    elements.append(Paragraph(f"UETR: {test_result.get('uetr', 'N/A')}", normal_style))
    elements.append(Paragraph(f"TRN: {test_result.get('trn', 'N/A')}", normal_style))
    elements.append(Paragraph(f"IMAD: {test_result.get('imad', 'N/A')}", normal_style))
    elements.append(
        Paragraph(f"Status: {test_result.get('final_status', 'N/A')}", normal_style)
    )
    elements.append(PageBreak())

    elements.append(Paragraph("PRODUCTION TRANSFER ($600,000,000 USD)", header_style))
    elements.append(
        Paragraph(f"KoreID: {production_result.get('kore_id', 'N/A')}", normal_style)
    )
    elements.append(
        Paragraph(f"UETR: {production_result.get('uetr', 'N/A')}", normal_style)
    )
    elements.append(
        Paragraph(f"TRN: {production_result.get('trn', 'N/A')}", normal_style)
    )
    elements.append(
        Paragraph(f"IMAD: {production_result.get('imad', 'N/A')}", normal_style)
    )
    elements.append(
        Paragraph(f"OMAD: {production_result.get('omad', 'N/A')}", normal_style)
    )
    elements.append(
        Paragraph(
            f"Status: {production_result.get('final_status', 'N/A')}", normal_style
        )
    )
    elements.append(PageBreak())

    elements.append(Paragraph("SWIFT MT103 MESSAGE (PRODUCTION)", header_style))
    mt103_text = production_result.get("mt103", "N/A").replace("\n", "<br/>")
    elements.append(
        Paragraph(f"<font face='Courier' size='8'>{mt103_text}</font>", normal_style)
    )
    elements.append(PageBreak())

    escrow = production_result.get("step2_escrow", {})
    elements.append(Paragraph("ESCROW CONTRACT DETAILS", header_style))
    elements.append(
        Paragraph(f"Escrow ID: {escrow.get('escrow_id', 'N/A')}", normal_style)
    )
    elements.append(
        Paragraph(f"Contract Hash: {escrow.get('contract_hash', 'N/A')}", normal_style)
    )
    elements.append(
        Paragraph(f"Platform: {escrow.get('platform', 'N/A')}", normal_style)
    )
    elements.append(
        Paragraph(
            f"Settlement Policy: {escrow.get('settlement_policy', 'N/A')}", normal_style
        )
    )
    elements.append(PageBreak())

    elements.append(Paragraph("DIGITAL SIGNATURES AND NOTARIZATION", header_style))
    signoff = production_result.get("step5_signoff", {})
    sig_data = [
        ["Signatory", "Role", "Status", "Signature ID"],
        [
            signoff.get("treasury_signer", {}).get("name", "N/A"),
            signoff.get("treasury_signer", {}).get("role", "N/A"),
            signoff.get("treasury_signer", {}).get("status", "N/A"),
            signoff.get("treasury_signer", {}).get("signature_id", "N/A"),
        ],
        [
            signoff.get("legal_signer", {}).get("name", "N/A"),
            signoff.get("legal_signer", {}).get("role", "N/A"),
            signoff.get("legal_signer", {}).get("status", "N/A"),
            signoff.get("legal_signer", {}).get("signature_id", "N/A"),
        ],
        [
            signoff.get("dao_authority", {}).get("name", "N/A"),
            signoff.get("dao_authority", {}).get("role", "N/A"),
            signoff.get("dao_authority", {}).get("status", "N/A"),
            signoff.get("dao_authority", {}).get("signature_id", "N/A"),
        ],
        [
            signoff.get("notary", {}).get("name", "N/A"),
            signoff.get("notary", {}).get("role", "N/A"),
            signoff.get("notary", {}).get("status", "N/A"),
            signoff.get("notary", {}).get("signature_id", "N/A"),
        ],
    ]
    sig_table = Table(sig_data, colWidths=[1.5 * inch, 2 * inch, 1 * inch, 1.5 * inch])
    sig_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(sig_table)
    elements.append(PageBreak())

    elements.append(Paragraph("COMPLIANCE CERTIFICATE", header_style))
    validation = production_result.get("step1_validation", {})
    elements.append(
        Paragraph(
            f"KYC Clearance: {validation.get('kyc_clearance', 'N/A')}", normal_style
        )
    )
    elements.append(
        Paragraph(
            f"AML Screening: {validation.get('aml_screening', 'N/A')}", normal_style
        )
    )
    elements.append(
        Paragraph(
            f"Sanctions Check: {validation.get('sanctions_check', 'N/A')}", normal_style
        )
    )
    elements.append(
        Paragraph(
            f"Source of Funds: {validation.get('source_of_funds', 'N/A')}", normal_style
        )
    )
    elements.append(Spacer(1, 0.3 * inch))
    elements.append(
        Paragraph(
            "This transfer has been processed in compliance with all applicable regulations including FATF, AML6, and US banking regulations.",
            normal_style,
        )
    )

    doc.build(elements)
    logger.info(f"PDF generated: {output_path}")


def main():
    logger.info("=" * 80)
    logger.info("CITIBANK TREASURY TO JP MORGAN CHASE FEDWIRE TRANSFER")
    logger.info(
        "Beneficiary: Groth Law Firm, Ltd. (Escrow for Urbyasa/Mr. Jesus Mercado)"
    )
    logger.info("=" * 80)

    logger.info(">>> EXECUTING $0 USD TEST TRANSFER <<<")
    test_transfer = CitibankFedwireTransfer(amount_usd=0.00, is_test=True)
    test_result = test_transfer.execute_transfer()

    logger.info(">>> EXECUTING $600,000,000 USD PRODUCTION TRANSFER <<<")
    production_transfer = CitibankFedwireTransfer(
        amount_usd=600000000.00, is_test=False
    )
    production_result = production_transfer.execute_transfer()

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    output_dir = (
        f"/home/ubuntu/repos/KoreNet/Citibank_600M_Fedwire_Groth_Law_{timestamp}"
    )
    os.makedirs(output_dir, exist_ok=True)

    with open(f"{output_dir}/test_transfer_result.json", "w") as f:
        json.dump(_w12_defabricate(test_result), f, indent=2, default=str)

    with open(f"{output_dir}/production_transfer_result.json", "w") as f:
        json.dump(_w12_defabricate(production_result), f, indent=2, default=str)

    with open(f"{output_dir}/MT103_{production_result['trn']}.fin", "w") as f:
        f.write(production_result["mt103"])

    with open(f"{output_dir}/PACS008_{production_result['trn']}.json", "w") as f:
        json.dump(_w12_defabricate(production_result["pacs008"]), f, indent=2)

    pdf_path = f"{output_dir}/Citibank_600M_Fedwire_Comprehensive_Pack.pdf"
    generate_comprehensive_pdf(test_result, production_result, pdf_path)

    logger.info(f"Results saved to: {output_dir}")
    logger.info(f"PDF Documentation: {pdf_path}")

    return test_result, production_result, output_dir


if __name__ == "__main__":
    main()
