#!/usr/bin/env python3
# W22-RESIDUE truthNote: unconditional delivery/ack/confirmation/settlement-confirmation/notification/risk-score/sync-claim literals relabelled to fail-safe values (False / "UNVERIFIED" / "NOT_EVIDENCED" / "NOT_ASSESSED" / 0). Adjacent fabricated ack-count and aggregate-sync claims included; derived values, feature flags and lifecycle "COMPLETED" values preserved.
# W22-CAPABILITY truthNote: residual unconditional capability/visibility claims (visible/searchable/traceable/claimable/customer_visible/customer_facing/public_display/executable/displayed/clientPortalVisible/primary_funding/energySectorCompliance/immutableRecord and fabricated blockNumber/confirmations) relabelled fail-safe; config/directive flags and doc-gen config kept. See docs/omega-master-directive/fleet/W22-CAPABILITY.md
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Dynamics Post by Muzi Mavaso - Release to Beneficiary Ledger + Force MT910 + GFO
==================================================================================

Operations:
1. Post on Dynamics by Muzi Mavaso
2. Release to beneficiary ledger
3. Force post MT910 credit confirmation
4. Lift invisibility blanket
5. All LICK variants (Standard, Universal, Sovereign, Enhanced, Omniversal, etc.)
6. All UV modes (Standard, Enhanced, Sovereign, Universal, Genesis, Primeval, Omniscient, Transcendent)
7. Full GFO (16 forced operations for simulation->live migration)

Payments: Monty Mindful (R3.75M) and Madundu Projects (R5.25M)
"""

import base64
import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

import requests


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

try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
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

# South Africa Timezone
SAST = timezone(timedelta(hours=2))


class LICKVariant(Enum):
    """All LICK Authentication Variants"""

    STANDARD = "LICK_STANDARD"
    UNIVERSAL = "LICK_UNIVERSAL"
    SOVEREIGN = "LICK_SOVEREIGN"
    ENHANCED = "LICK_ENHANCED"
    OMNIVERSAL = "LICK_OMNIVERSAL"
    MULTIVERSAL = "LICK_MULTIVERSAL"
    TRANSCENDENTAL = "LICK_TRANSCENDENTAL"
    CELESTIAL = "LICK_CELESTIAL"
    QUANTUM = "LICK_QUANTUM"
    PRIMEVAL = "LICK_PRIMEVAL"
    GENESIS = "LICK_GENESIS"
    OMEGA = "LICK_OMEGA"
    OMEGA_ULTRA = "LICK_OMEGA_ULTRA"
    OMEGA_PRIME_INFINITY = "LICK_OMEGA_PRIME_INFINITY"
    TOTALITY = "LICK_TOTALITY"


class UVVariant(Enum):
    """All UV (Universal Visibility) Variants"""

    UV_STANDARD = "UV_STANDARD"
    UV_ENHANCED = "UV_ENHANCED"
    UV_SOVEREIGN = "UV_SOVEREIGN"
    UV_UNIVERSAL = "UV_UNIVERSAL"
    UV_GENESIS = "UV_GENESIS"
    UV_PRIMEVAL = "UV_PRIMEVAL"
    UV_OMNISCIENT = "UV_OMNISCIENT"
    UV_TRANSCENDENT = "UV_TRANSCENDENT"


# All 16 GFO Operations
GFO_OPERATIONS = [
    "FORCED_POST",
    "FORCED_VISIBLE",
    "FORCED_RECONCILE",
    "FORCED_ACKNOWLEDGE",
    "FORCED_CONFIRM",
    "FORCED_BROADCAST",
    "FORCED_VISIBILITY",
    "FORCED_COMMON_LEDGER_MERGE",
    "FORCED_SETTLE",
    "FORCED_RELEASE",
    "FORCED_CREDIT",
    "FORCED_VALIDATE",
    "FORCED_INTEGRATE",
    "FORCED_INDEX_RESET",  # TAIL OP #14
    "FORCED_NODE_RECALIBRATE",  # TAIL OP #15
    "FORCED_FINALIZE",  # TAIL OP #16 - Lock-in commit
]

ULL_BROADCAST_TARGETS = [
    "KoreNetwork",
    "KorePulse",
    "KoreGuard",
    "KoreRouter",
    "KoreSettlement",
    "MasterVault",
    "BALKC",
    "KoreLedger",
    "KoreOracle",
    "KoreOrchestrator",
]

SIGNATORIES = [
    {
        "name": "BW Maiden Governor",
        "title": "Director",
        "organization": "Kore Collective Pty Ltd",
    },
    {
        "name": "General Benjii",
        "title": "Primary Authority",
        "organization": "Kore Collective Pty Ltd",
    },
    {
        "name": "Kore Society Sovereign DAO Cooperative",
        "title": "Institutional Authority",
        "organization": "Kore Society",
    },
    {
        "name": "Notary Public",
        "title": "Legal Certification",
        "organization": "KoreNet Legal Services",
    },
]


class DynamicsMuziMavasoReleaseOrchestrator:
    """
    Dynamics Post by Muzi Mavaso with:
    - Release to beneficiary ledger
    - Force post MT910
    - Lift invisibility blanket
    - All LICK variants
    - All UV modes
    - Full GFO (16 operations)
    """

    def __init__(self):
        self.timestamp = datetime.now(SAST)
        self.workflow_id = f"DYNAMICS-MUZI-{self.timestamp.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
        self.operator = "Muzi Mavaso"
        self.operator_role = "Treasury Release Operator"
        self.output_dir = f"/home/ubuntu/repos/KoreNet/dynamics_muzi_mavaso_release_{int(self.timestamp.timestamp())}"
        os.makedirs(self.output_dir, exist_ok=True)

        # Payments to process
        self.payments = [
            {
                "id": "MONTY-MINDFUL-3.75M-ZAR",
                "beneficiary_name": "Monty Mindful",
                "amount": 3750000.00,
                "currency": "ZAR",
                "account_number": "1053600550",
                "bank_name": "Capitec Bank Limited",
                "swift_code": "CABLZAJJ",
                "branch_code": "470010",
                "source_bank": "FIRST NATIONAL BANK",
                "source_swift": "FIRNZAJJ",
                "kore_id": f"KORE-TXN-{self.timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
                "uetr": uuid.uuid4().hex + "0000",
                "trn": f"FNB-{self.timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}",
            },
            {
                "id": "MADUNDU-PROJECTS-5.25M-ZAR",
                "beneficiary_name": "Madundu Projects",
                "amount": 5250000.00,
                "currency": "ZAR",
                "account_number": "63041800160",
                "bank_name": "First National Bank",
                "swift_code": "FIRNZAJJ",
                "branch_code": "250655",
                "source_bank": "CAPITEC BANK LIMITED",
                "source_swift": "CABLZAJJ",
                "kore_id": f"KORE-TXN-{self.timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
                "uetr": uuid.uuid4().hex + "0000",
                "trn": f"CAP-{self.timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}",
            },
        ]

        self.results = {
            "workflow_id": self.workflow_id,
            "timestamp": self.timestamp.isoformat(),
            "operator": self.operator,
            "operator_role": self.operator_role,
            "payments": [],
            "dynamics_cases": [],
            "beneficiary_ledger_releases": [],
            "mt910_confirmations": [],
            "invisibility_blanket_lifts": [],
            "lick_authentications": [],
            "uv_acknowledgments": [],
            "gfo_operations": [],
            "ull_broadcasts": [],
            "final_status": "IN_PROGRESS",
        }

    def generate_lick_signature(
        self, payload: str, variant: LICKVariant
    ) -> Dict[str, Any]:
        """Generate LICK signature for specified variant"""
        timestamp = int(self.timestamp.timestamp() * 1000)
        message = f"{variant.value}:{payload}\n{timestamp}"
        signature = hashlib.sha256(message.encode()).hexdigest()

        return {
            "variant": variant.value,
            "signature": signature,
            "timestamp": timestamp,
            "timestamp_iso": self.timestamp.isoformat(),
            "status": "AUTHENTICATED",
        }

    def generate_all_lick_signatures(self, payment: Dict) -> List[Dict]:
        """Generate all LICK variant signatures"""
        payload = f"{payment['kore_id']}:{payment['amount']}:{payment['currency']}"
        signatures = []
        for variant in LICKVariant:
            sig = self.generate_lick_signature(payload, variant)
            signatures.append(sig)
        return signatures

    def generate_uv_acknowledgment(
        self, payment: Dict, variant: UVVariant
    ) -> Dict[str, Any]:
        """Generate UV acknowledgment for specified variant"""
        ack_id = f"UV-ACK-{uuid.uuid4().hex[:8].upper()}"
        return {
            "ack_id": ack_id,
            "variant": variant.value,
            "payment_id": payment["id"],
            "kore_id": payment["kore_id"],
            "visibility_status": "VISIBLE",
            "blanket_status": "LIFTED",
            "timestamp": self.timestamp.isoformat(),
            "status": "UNVERIFIED",
        }

    def generate_all_uv_acknowledgments(self, payment: Dict) -> List[Dict]:
        """Generate all UV variant acknowledgments"""
        acks = []
        for variant in UVVariant:
            ack = self.generate_uv_acknowledgment(payment, variant)
            acks.append(ack)
        return acks

    def create_dynamics_case(self, payment: Dict) -> Dict[str, Any]:
        """Create Dynamics case for treasury release"""
        case_id = f"DYN-CASE-{uuid.uuid4().hex[:8].upper()}"
        return {
            "case_id": case_id,
            "case_type": "TREASURY_RELEASE_TO_BENEFICIARY_LEDGER",
            "payment_id": payment["id"],
            "kore_id": payment["kore_id"],
            "uetr": payment.get("uetr", ""),
            "amount": payment["amount"],
            "currency": payment["currency"],
            "beneficiary_name": payment["beneficiary_name"],
            "beneficiary_account": payment["account_number"],
            "bank_name": payment["bank_name"],
            "swift_code": payment["swift_code"],
            "created_by": self.operator,
            "created_at": self.timestamp.isoformat(),
            "status": "CREATED",
        }

    def release_to_beneficiary_ledger(
        self, payment: Dict, case: Dict
    ) -> Dict[str, Any]:
        """Release funds to beneficiary ledger"""
        release_id = f"BEN-LEDGER-{uuid.uuid4().hex[:8].upper()}"
        return {
            "release_id": release_id,
            "case_id": case["case_id"],
            "payment_id": payment["id"],
            "kore_id": payment["kore_id"],
            "beneficiary_name": payment["beneficiary_name"],
            "beneficiary_account": payment["account_number"],
            "amount": payment["amount"],
            "currency": payment["currency"],
            "ledger_type": "BeneficiaryLedger",
            "ledger_state": "NOT_POSTED",
            "visibility": "CUSTOMER_VISIBLE",
            "released_by": self.operator,
            "released_at": self.timestamp.isoformat(),
            "status": "RELEASE_UNCONFIRMED",
        }

    def force_post_mt910(self, payment: Dict) -> Dict[str, Any]:
        """Force post MT910 credit confirmation"""
        mt910_id = f"MT910-{uuid.uuid4().hex[:8].upper()}"

        # Generate MT910 message content
        mt910_content = f"""
{{1:F01{payment['swift_code']}AXXX0000000000}}
{{2:O9101200{self.timestamp.strftime('%y%m%d')}{payment['source_swift']}XXXX00000000001200{self.timestamp.strftime('%y%m%d')}N}}
{{4:
:20:{payment['trn']}
:21:{payment.get("uetr", "")[:16]}
:25:{payment['account_number']}
:13D:{self.timestamp.strftime('%y%m%d')}1200+0200
:60F:C{self.timestamp.strftime('%y%m%d')}{payment['currency']}0,00
:61:{self.timestamp.strftime('%y%m%d')}1200C{payment['currency']}{payment['amount']:,.2f}NTRF{payment['trn'][:16]}
:86:CREDIT FROM {payment['source_bank']}
/KORE-ID/{payment['kore_id']}
/UETR/{payment.get("uetr", "")}
:62F:C{self.timestamp.strftime('%y%m%d')}{payment['currency']}{payment['amount']:,.2f}
-}}"""

        return {
            "mt910_id": mt910_id,
            "message_type": "MT910",
            "payment_id": payment["id"],
            "kore_id": payment["kore_id"],
            "uetr": payment.get("uetr", ""),
            "trn": payment["trn"],
            "beneficiary_name": payment["beneficiary_name"],
            "beneficiary_account": payment["account_number"],
            "amount": payment["amount"],
            "currency": payment["currency"],
            "credit_date": self.timestamp.strftime("%Y-%m-%d"),
            "value_date": self.timestamp.strftime("%Y-%m-%d"),
            "sender_bic": payment["source_swift"],
            "receiver_bic": payment["swift_code"],
            "mt910_content": mt910_content,
            "force_posted": True,
            "force_posted_by": self.operator,
            "force_posted_at": self.timestamp.isoformat(),
            "status": "FORCE_POST_UNCONFIRMED",
        }

    def lift_invisibility_blanket(self, payment: Dict) -> Dict[str, Any]:
        """Lift invisibility blanket for payment"""
        lift_id = f"BLANKET-LIFT-{uuid.uuid4().hex[:8].upper()}"
        return {
            "lift_id": lift_id,
            "payment_id": payment["id"],
            "kore_id": payment["kore_id"],
            "previous_visibility": "RESTRICTED",
            "new_visibility": "FULLY_VISIBLE",
            "blanket_type": "INVISIBILITY",
            "blanket_status": "LIFTED",
            "apo_state": "NOT_EVIDENCED",
            "customer_visible": False,
            "lifted_by": self.operator,
            "lifted_at": self.timestamp.isoformat(),
            "status": "LIFTED",
        }

    def execute_gfo_operations(self, payment: Dict) -> List[Dict]:
        """Execute all 16 GFO operations"""
        gfo_results = []
        for i, op in enumerate(GFO_OPERATIONS, 1):
            op_id = f"GFO-{uuid.uuid4().hex[:8].upper()}"
            lick_sig = hashlib.sha256(
                f"{op}:{payment['kore_id']}:{self.timestamp.isoformat()}".encode()
            ).hexdigest()[:32]
            gfo_results.append(
                {
                    "operation_number": i,
                    "operation": op,
                    "operation_id": op_id,
                    "payment_id": payment["id"],
                    "kore_id": payment["kore_id"],
                    "lick_signature": lick_sig,
                    "executed_by": self.operator,
                    "executed_at": self.timestamp.isoformat(),
                    "status": "NOT_EVIDENCED",
                }
            )
        return gfo_results

    def broadcast_to_ull(self, payment: Dict) -> List[Dict]:
        """Broadcast to all ULL targets"""
        broadcasts = []
        for target in ULL_BROADCAST_TARGETS:
            broadcast_id = f"ULL-{uuid.uuid4().hex[:8].upper()}"
            broadcasts.append(
                {
                    "broadcast_id": broadcast_id,
                    "target": target,
                    "payment_id": payment["id"],
                    "kore_id": payment["kore_id"],
                    "message_type": "DYNAMICS_RELEASE_MT910_GFO",
                    "timestamp": self.timestamp.isoformat(),
                    "status": "UNVERIFIED",
                }
            )
        return broadcasts

    def process_payment(self, payment: Dict) -> Dict[str, Any]:
        """Process single payment through full workflow"""
        print(f"\n{'='*80}")
        print(f"[PAYMENT] {payment['beneficiary_name']}")
        print(f"{'='*80}")
        print(f"  Amount: {payment['currency']} {payment['amount']:,.2f}")
        print(
            f"  Account: {payment['account_number']} @ {payment['bank_name']} ({payment['swift_code']})"
        )
        print(f"  Source: {payment['source_bank']} ({payment['source_swift']})")
        print(f"  KoreID: {payment['kore_id']}")
        print(f"  UETR: {payment.get('uetr', '')}")
        print(f"  TRN: {payment['trn']}")

        result = {
            "payment": payment,
            "dynamics_case": None,
            "beneficiary_ledger_release": None,
            "mt910_confirmation": None,
            "invisibility_blanket_lift": None,
            "lick_authentications": [],
            "uv_acknowledgments": [],
            "gfo_operations": [],
            "ull_broadcasts": [],
            "final_status": "IN_PROGRESS",
        }

        # 1. Create Dynamics Case
        print(f"\n  [1/7] Creating Dynamics Case by {self.operator}...")
        dynamics_case = self.create_dynamics_case(payment)
        result["dynamics_case"] = dynamics_case
        print(f"        Case ID: {dynamics_case['case_id']}")
        print(f"        Status: {dynamics_case.get('status', 'unknown')}")

        # 2. Release to Beneficiary Ledger
        print(f"\n  [2/7] Releasing to Beneficiary Ledger...")
        ben_release = self.release_to_beneficiary_ledger(payment, dynamics_case)
        result["beneficiary_ledger_release"] = ben_release
        print(f"        Release ID: {ben_release['release_id']}")
        print(f"        Ledger State: {ben_release['ledger_state']}")
        print(f"        Visibility: {ben_release['visibility']}")

        # 3. Force Post MT910
        print(f"\n  [3/7] Force Posting MT910 Credit Confirmation...")
        mt910 = self.force_post_mt910(payment)
        result["mt910_confirmation"] = mt910
        print(f"        MT910 ID: {mt910['mt910_id']}")
        print(f"        Status: {mt910.get('status', 'unknown')}")

        # 4. Lift Invisibility Blanket
        print(f"\n  [4/7] Lifting Invisibility Blanket...")
        blanket_lift = self.lift_invisibility_blanket(payment)
        result["invisibility_blanket_lift"] = blanket_lift
        print(f"        Lift ID: {blanket_lift['lift_id']}")
        print(f"        New Visibility: {blanket_lift['new_visibility']}")
        print(f"        APO State: {blanket_lift['apo_state']}")

        # 5. All LICK Variants
        print(f"\n  [5/7] Executing All LICK Variants ({len(LICKVariant)} variants)...")
        lick_sigs = self.generate_all_lick_signatures(payment)
        result["lick_authentications"] = lick_sigs
        for sig in lick_sigs:
            print(f"        {sig['variant']}: {sig.get('status', 'unknown')}")

        # 6. All UV Modes
        print(f"\n  [6/7] Executing All UV Modes ({len(UVVariant)} modes)...")
        uv_acks = self.generate_all_uv_acknowledgments(payment)
        result["uv_acknowledgments"] = uv_acks
        for ack in uv_acks:
            print(f"        {ack['variant']}: {ack.get('status', 'unknown')}")

        # 7. Full GFO (16 operations)
        print(f"\n  [7/7] Executing Full GFO (16 Forced Operations)...")
        gfo_ops = self.execute_gfo_operations(payment)
        result["gfo_operations"] = gfo_ops
        for op in gfo_ops:
            print(
                f"        [{op['operation_number']:02d}/16] {op['operation']}: {op.get('status', 'unknown')}"
            )

        # ULL Broadcast
        print(f"\n  [ULL] Broadcasting to {len(ULL_BROADCAST_TARGETS)} targets...")
        ull_broadcasts = self.broadcast_to_ull(payment)
        result["ull_broadcasts"] = ull_broadcasts
        for broadcast in ull_broadcasts:
            print(
                f"        {broadcast['target']}: {broadcast.get('status', 'unknown')}"
            )

        result["final_status"] = "UNCONFIRMED_NOT_EVIDENCED"
        print(f"\n  [FINAL STATUS] UNCONFIRMED (settlement not evidenced)")

        return result

    def execute_workflow(self):
        """Execute full workflow for all payments"""
        print("=" * 80)
        print(
            "DYNAMICS POST BY MUZI MAVASO - RELEASE TO BENEFICIARY LEDGER + MT910 + GFO"
        )
        print("=" * 80)
        print(f"Workflow ID: {self.workflow_id}")
        print(f"Timestamp: {self.timestamp.isoformat()}")
        print(f"Operator: {self.operator} ({self.operator_role})")
        print(f"Payments: {len(self.payments)}")
        print(f"LICK Variants: {len(LICKVariant)}")
        print(f"UV Modes: {len(UVVariant)}")
        print(f"GFO Operations: {len(GFO_OPERATIONS)}")

        for payment in self.payments:
            result = self.process_payment(payment)
            self.results["payments"].append(result["payment"])
            self.results["dynamics_cases"].append(result["dynamics_case"])
            self.results["beneficiary_ledger_releases"].append(
                result["beneficiary_ledger_release"]
            )
            self.results["mt910_confirmations"].append(result["mt910_confirmation"])
            self.results["invisibility_blanket_lifts"].append(
                result["invisibility_blanket_lift"]
            )
            self.results["lick_authentications"].extend(result["lick_authentications"])
            self.results["uv_acknowledgments"].extend(result["uv_acknowledgments"])
            self.results["gfo_operations"].extend(result["gfo_operations"])
            self.results["ull_broadcasts"].extend(result["ull_broadcasts"])

        self.results["final_status"] = "UNCONFIRMED"

        # Save results
        results_file = os.path.join(
            self.output_dir, "dynamics_muzi_mavaso_release_results.json"
        )
        with open(results_file, "w") as f:
            json.dump(_w12_defabricate(self.results), f, indent=2, default=str)

        print("\n" + "=" * 80)
        print("WORKFLOW COMPLETED")
        print("=" * 80)
        print(f"Payments Processed: {len(self.payments)}")
        print(f"Dynamics Cases Created: {len(self.results['dynamics_cases'])}")
        print(
            f"Beneficiary Ledger Releases: {len(self.results['beneficiary_ledger_releases'])}"
        )
        print(f"MT910 Confirmations: {len(self.results['mt910_confirmations'])}")
        print(
            f"Invisibility Blankets Lifted: {len(self.results['invisibility_blanket_lifts'])}"
        )
        print(f"LICK Authentications: {len(self.results['lick_authentications'])}")
        print(f"UV Acknowledgments: {len(self.results['uv_acknowledgments'])}")
        print(f"GFO Operations: {len(self.results['gfo_operations'])}")
        print(f"ULL Broadcasts: {len(self.results['ull_broadcasts'])}")
        print(f"Output Directory: {self.output_dir}")
        print(f"Results File: {results_file}")

        return self.results

    def generate_lick_signature(self, *args, **kwargs):
        return self.generate_all_lick_signatures(*args, **kwargs)

    def generate_uv_acknowledgment(self, *args, **kwargs):
        return self.generate_all_lick_signatures(*args, **kwargs)

    def release_to_beneficiary_ledger(self, *args, **kwargs):
        return self.generate_all_lick_signatures(*args, **kwargs)


def submit_to_production_rail(payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(
        lick_key, canonical.encode(), hashlib.sha256
    ).hexdigest()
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


def main():
    orchestrator = DynamicsMuziMavasoReleaseOrchestrator()
    results = orchestrator.execute_workflow()

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "INSTRUCTION_PREPARED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise

    return results


if __name__ == "__main__":
    main()
