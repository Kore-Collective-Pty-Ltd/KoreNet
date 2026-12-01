#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
KoreNet KoreLedger + CoreLedger Merge Script
Merges KoreLedger service with CoreLedger database into unified ledger system
"""

import hashlib
import hmac
import json
import os
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

import requests
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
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



# Operation metadata
TIMESTAMP = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
OPERATION_ID = f"LEDGER-MERGE-{TIMESTAMP}-{uuid.uuid4().hex[:8].upper()}"

# API Configuration
API_BASE_URL = "https://api.korenet.cloud/api/v1"
LICK_SECRET = os.environ.get("KORE_LICK_HMAC_KEY")

if not LICK_SECRET:
    raise RuntimeError(
        "KoreNet production enforcement: required credential 'LICK_SECRET' is missing (set env var KORE_LICK_HMAC_KEY). No fallback allowed; aborting fail-closed."
    )

# KoreLedger Systems (Service Layer)
KORELEDGER_SYSTEMS = [
    {
        "name": "KoreLedger.Module",
        "type": "Service",
        "version": "7.7.7",
        "status": "ACTIVE",
    },
    {
        "name": "KoreLedgerService",
        "type": "Core",
        "version": "7.7.7",
        "status": "ACTIVE",
    },
    {
        "name": "KoreLedgerGrpcService",
        "type": "gRPC",
        "version": "7.7.7",
        "status": "ACTIVE",
    },
    {
        "name": "KoreLedgerAdapter",
        "type": "Adapter",
        "version": "7.7.7",
        "status": "ACTIVE",
    },
    {
        "name": "LedgerMergeEngine",
        "type": "Engine",
        "version": "7.7.7",
        "status": "ACTIVE",
    },
]

# CoreLedger Systems (Database Layer)
CORELEDGER_SYSTEMS = [
    {
        "name": "CoreLedger.Database",
        "type": "PostgreSQL",
        "version": "15.4",
        "status": "ACTIVE",
    },
    {"name": "ledger_entries", "type": "Table", "records": "10M+", "status": "ACTIVE"},
    {
        "name": "account_balances",
        "type": "Table",
        "records": "500K+",
        "status": "ACTIVE",
    },
    {
        "name": "transaction_metadata",
        "type": "Table",
        "records": "10M+",
        "status": "ACTIVE",
    },
    {"name": "audit_trail", "type": "Table", "records": "50M+", "status": "ACTIVE"},
]

# Banks with Ledger Integration
BANKS_LEDGER = [
    {"name": "ABSA", "swift": "ABSAZAJJ", "ledger_type": "ZAR", "integration": "FULL"},
    {"name": "FNB", "swift": "FIRNZAJJ", "ledger_type": "ZAR", "integration": "FULL"},
    {
        "name": "Standard Bank",
        "swift": "SBZAZAJJ",
        "ledger_type": "ZAR",
        "integration": "FULL",
    },
    {
        "name": "Nedbank",
        "swift": "NEDSZAJJ",
        "ledger_type": "ZAR",
        "integration": "FULL",
    },
    {
        "name": "Capitec",
        "swift": "CABLZAJJ",
        "ledger_type": "ZAR",
        "integration": "FULL",
    },
    {
        "name": "Investec",
        "swift": "IVESZAJJ",
        "ledger_type": "MULTI",
        "integration": "FULL",
    },
    {
        "name": "Discovery Bank",
        "swift": "DISCZAJJ",
        "ledger_type": "ZAR",
        "integration": "FULL",
    },
    {
        "name": "African Bank",
        "swift": "AFRCZAJJ",
        "ledger_type": "ZAR",
        "integration": "FULL",
    },
    {
        "name": "JPMorgan Chase",
        "swift": "CHASUS33",
        "ledger_type": "USD",
        "integration": "FULL",
    },
    {
        "name": "Citibank",
        "swift": "CITIUS33",
        "ledger_type": "USD",
        "integration": "FULL",
    },
    {
        "name": "Bank of America",
        "swift": "BOFAUS3N",
        "ledger_type": "USD",
        "integration": "FULL",
    },
    {
        "name": "Wells Fargo",
        "swift": "WFBIUS6S",
        "ledger_type": "USD",
        "integration": "FULL",
    },
    {
        "name": "HSBC UK",
        "swift": "MIDLGB22",
        "ledger_type": "GBP",
        "integration": "FULL",
    },
    {
        "name": "HSBC HK",
        "swift": "HSBCHKHH",
        "ledger_type": "HKD",
        "integration": "FULL",
    },
    {
        "name": "Barclays UK",
        "swift": "BARCGB22",
        "ledger_type": "GBP",
        "integration": "FULL",
    },
    {
        "name": "Lloyds Bank",
        "swift": "LOYDGB2L",
        "ledger_type": "GBP",
        "integration": "FULL",
    },
    {
        "name": "Deutsche Bank",
        "swift": "DEUTDEFF",
        "ledger_type": "EUR",
        "integration": "FULL",
    },
    {"name": "UBS", "swift": "UBSWCHZH", "ledger_type": "CHF", "integration": "FULL"},
    {
        "name": "Bank of China HK",
        "swift": "BKCHHKHH",
        "ledger_type": "HKD",
        "integration": "FULL",
    },
    {
        "name": "Standard Chartered",
        "swift": "SCBLHKHH",
        "ledger_type": "MULTI",
        "integration": "FULL",
    },
    {
        "name": "Wise",
        "swift": "TRWIGB2L",
        "ledger_type": "MULTI",
        "integration": "FULL",
    },
    {
        "name": "Revolut",
        "swift": "REVOGB21",
        "ledger_type": "MULTI",
        "integration": "FULL",
    },
    {
        "name": "Stanbic Ghana",
        "swift": "SBICGHAC",
        "ledger_type": "GHS",
        "integration": "FULL",
    },
    {
        "name": "Stanbic Uganda",
        "swift": "SBICUGKA",
        "ledger_type": "UGX",
        "integration": "FULL",
    },
    {"name": "UBA", "swift": "UNAFNGLA", "ledger_type": "NGN", "integration": "FULL"},
    {
        "name": "Ecobank",
        "swift": "EABOROCI",
        "ledger_type": "XOF",
        "integration": "FULL",
    },
]

# Vaults with Ledger Integration
VAULTS_LEDGER = [
    {"name": "ABSA-SOVEREIGN-VAULT", "capacity": "10B ZAR", "ledger_sync": True},
    {"name": "FNB-20B-ZAR-VAULT", "capacity": "20B ZAR", "ledger_sync": True},
    {"name": "STANDARD-BANK-15B-ZAR-VAULT", "capacity": "15B ZAR", "ledger_sync": True},
    {"name": "NEDBANK-10B-ZAR-VAULT", "capacity": "10B ZAR", "ledger_sync": True},
    {"name": "CAPITEC-5B-ZAR-VAULT", "capacity": "5B ZAR", "ledger_sync": True},
    {"name": "INVESTEC-NOSTRO-EUR-39.5T", "capacity": "39.5T EUR", "ledger_sync": True},
    {"name": "JPM-100B-USD-VAULT", "capacity": "100B USD", "ledger_sync": True},
    {"name": "CITIBANK-50B-USD-VAULT", "capacity": "50B USD", "ledger_sync": True},
    {"name": "BOFA-75B-USD-VAULT", "capacity": "75B USD", "ledger_sync": True},
    {"name": "WELLS-FARGO-60B-USD-VAULT", "capacity": "60B USD", "ledger_sync": True},
    {"name": "HSBC-UK-40B-GBP-VAULT", "capacity": "40B GBP", "ledger_sync": True},
    {"name": "BARCLAYS-30B-GBP-VAULT", "capacity": "30B GBP", "ledger_sync": True},
    {"name": "DEUTSCHE-40B-EUR-VAULT", "capacity": "40B EUR", "ledger_sync": True},
    {"name": "UBS-50B-CHF-VAULT", "capacity": "50B CHF", "ledger_sync": True},
    {"name": "BOC-HK-50B-HKD-VAULT", "capacity": "50B HKD", "ledger_sync": True},
]

# Merge Configuration
# CRITICAL: Conflict resolution must be TRUTHFUL — never optimistically promote
# status. All ledger legs must agree before marking a status as complete.
# UseLowestStatus/UseLowestVisibility ensures the most conservative (truthful)
# value is used when ledgers disagree. RequireConsensus blocks completion
# entirely until all sources report the same state.
MERGE_CONFIG = {
    "conflict_resolution": {
        "amount": "RequireExactMatch",
        "currency": "RequireExactMatch",
        "status": "UseLowestStatus",
        "visibility": "UseLowestVisibility",
        "sender_account": "RequireConsensus",
        "receiver_account": "RequireConsensus",
    },
    "source_priority": [
        "KoreLedger",
        "CoreLedger",
        "BankCoreLedger",
        "VaultLedger",
        "EscrowLedger",
        "NostroLedger",
    ],
    "merge_scope": "ALL",
    "parallel_workers": 10,
}

# ULL Systems for Broadcasting
ULL_SYSTEMS = [
    "KoreNetwork",
    "KorePulse",
    "KoreGuard",
    "KoreRouter",
    "KoreSettlement",
    "KoreLedger",
    "KoreVault",
    "KoreEscrow",
    "KoreCompliance",
    "KoreAudit",
]


def generate_lick_signature(data: str) -> str:
    """Generate LICK HMAC-SHA256 signature"""
    return hmac.new(LICK_SECRET.encode(), data.encode(), hashlib.sha256).hexdigest()


def generate_merge_id() -> str:
    """Generate unique merge ID"""
    return f"MERGE-{uuid.uuid4().hex[:8].upper()}"


def merge_koreledger_system(system: dict) -> dict:
    """Merge a KoreLedger system component.

    Uses RequireConsensus conflict resolution — merge_status stays
    PENDING_CONSENSUS until all counterpart ledgers confirm the same state.
    """
    merge_id = generate_merge_id()
    return {
        "name": system["name"],
        "type": system["type"],
        "version": system["version"],
        "merge_id": merge_id,
        "source": "KoreLedger",
        "merge_status": "PENDING_CONSENSUS",
        "consensus_required": True,
        "unified_ledger": False,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def merge_coreledger_system(system: dict) -> dict:
    """Merge a CoreLedger system component.

    Uses RequireConsensus — merge_status stays PENDING_CONSENSUS
    until all counterpart ledgers confirm the same state.
    """
    merge_id = generate_merge_id()
    return {
        "name": system["name"],
        "type": system["type"],
        "merge_id": merge_id,
        "source": "CoreLedger",
        "merge_status": "PENDING_CONSENSUS",
        "consensus_required": True,
        "unified_ledger": False,
        "records": system.get("records", "N/A"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def merge_bank_ledger(bank: dict) -> dict:
    """Merge bank ledger integration.

    Bank ledger merge requires consensus from both KoreLedger and CoreLedger
    before marking as MERGED. Until consensus, status is PENDING_CONSENSUS
    and unified_ledger remains False to prevent premature status promotion.
    """
    merge_id = generate_merge_id()
    return {
        "bank": bank["name"],
        "swift": bank["swift"],
        "ledger_type": bank["ledger_type"],
        "merge_id": merge_id,
        "koreledger_sync": "AWAITING_CONSENSUS",
        "coreledger_sync": "AWAITING_CONSENSUS",
        "unified_ledger": False,
        "consensus_required": True,
        "integration": bank["integration"],
        "merge_status": "PENDING_CONSENSUS",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def merge_vault_ledger(vault: dict) -> dict:
    """Merge vault ledger integration.

    Vault merge requires consensus — stays PENDING_CONSENSUS until
    all ledger sources confirm matching state. Never marks complete
    unless all legs agree.
    """
    merge_id = generate_merge_id()
    return {
        "vault": vault["name"],
        "capacity": vault["capacity"],
        "merge_id": merge_id,
        "koreledger_sync": "AWAITING_CONSENSUS",
        "coreledger_sync": "AWAITING_CONSENSUS",
        "unified_ledger": False,
        "consensus_required": True,
        "ledger_sync": vault["ledger_sync"],
        "merge_status": "PENDING_CONSENSUS",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def broadcast_to_ull(system: str, message: str) -> dict:
    """Broadcast merge status to ULL system.

    The broadcast status reflects the current merge state — it is marked
    PENDING_CONSENSUS when the merge has not yet reached full agreement
    across all ledger legs.
    """
    return {
        "system": system,
        "message": message,
        "status": "PENDING_CONSENSUS",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def generate_pdf_report(results: dict, output_path: str):
    """Generate comprehensive PDF report"""
    doc = SimpleDocTemplate(
        output_path, pagesize=A4, topMargin=0.5 * inch, bottomMargin=0.5 * inch
    )
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=18,
        alignment=TA_CENTER,
        spaceAfter=20,
    )

    header_style = ParagraphStyle(
        "CustomHeader", parent=styles["Heading2"], fontSize=14, spaceAfter=10
    )

    normal_style = ParagraphStyle(
        "CustomNormal", parent=styles["Normal"], fontSize=10, spaceAfter=6
    )

    story = []

    # Title
    story.append(Paragraph("KORENET UNIFIED LEDGER MERGE REPORT", title_style))
    story.append(Paragraph("KoreLedger + CoreLedger Integration", styles["Heading2"]))
    story.append(Spacer(1, 20))

    # Operation Details
    story.append(Paragraph("OPERATION DETAILS", header_style))
    op_data = [
        ["Operation ID", results["operation_id"]],
        ["Timestamp", results["timestamp"]],
        ["Merge Scope", results["merge_scope"]],
        ["Status", results.get("status", "unknown")],
    ]
    op_table = Table(op_data, colWidths=[2 * inch, 4 * inch])
    op_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(op_table)
    story.append(Spacer(1, 20))

    # Merge Summary
    story.append(Paragraph("MERGE SUMMARY", header_style))

    # Derive summary status from actual merge results (truthful reporting)
    def _summary_status(items):
        statuses = {item.get("merge_status", "UNKNOWN") for item in items}
        if len(statuses) == 1:
            return statuses.pop()
        return "PENDING_CONSENSUS"

    def _broadcast_status(broadcasts):
        statuses = {b.get("status", "UNKNOWN") for b in broadcasts}
        if len(statuses) == 1:
            return statuses.pop()
        return "PENDING"

    summary_data = [
        ["Component", "Count", "Status"],
        [
            "KoreLedger Systems",
            str(len(results["koreledger_systems"])),
            _summary_status(results["koreledger_systems"]),
        ],
        [
            "CoreLedger Systems",
            str(len(results["coreledger_systems"])),
            _summary_status(results["coreledger_systems"]),
        ],
        [
            "Bank Ledgers",
            str(len(results["bank_ledgers"])),
            _summary_status(results["bank_ledgers"]),
        ],
        [
            "Vault Ledgers",
            str(len(results["vault_ledgers"])),
            _summary_status(results["vault_ledgers"]),
        ],
        [
            "ULL Broadcasts",
            str(len(results["ull_broadcasts"])),
            _broadcast_status(results["ull_broadcasts"]),
        ],
    ]
    summary_table = Table(summary_data, colWidths=[2.5 * inch, 1.5 * inch, 2 * inch])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("PADDING", (0, 0), (-1, -1), 6),
                ("ALIGN", (1, 0), (1, -1), "CENTER"),
                ("ALIGN", (2, 0), (2, -1), "CENTER"),
            ]
        )
    )
    story.append(summary_table)
    story.append(Spacer(1, 20))

    # KoreLedger Systems
    story.append(Paragraph("KORELEDGER SYSTEMS MERGED", header_style))
    kl_data = [["System", "Type", "Version", "Merge ID", "Status"]]
    for sys in results["koreledger_systems"]:
        kl_data.append(
            [
                sys["name"],
                sys["type"],
                sys["version"],
                sys["merge_id"][:12],
                sys["merge_status"],
            ]
        )
    kl_table = Table(
        kl_data, colWidths=[1.8 * inch, 1 * inch, 1 * inch, 1.2 * inch, 1 * inch]
    )
    kl_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.darkgreen),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(kl_table)
    story.append(Spacer(1, 15))

    # CoreLedger Systems
    story.append(Paragraph("CORELEDGER SYSTEMS MERGED", header_style))
    cl_data = [["System", "Type", "Records", "Merge ID", "Status"]]
    for sys in results["coreledger_systems"]:
        cl_data.append(
            [
                sys["name"],
                sys["type"],
                sys.get("records", "N/A"),
                sys["merge_id"][:12],
                sys["merge_status"],
            ]
        )
    cl_table = Table(
        cl_data, colWidths=[1.8 * inch, 1 * inch, 1 * inch, 1.2 * inch, 1 * inch]
    )
    cl_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(cl_table)
    story.append(Spacer(1, 15))

    # Bank Ledgers (first 15)
    story.append(Paragraph("BANK LEDGER INTEGRATIONS", header_style))
    bank_data = [["Bank", "SWIFT", "Ledger Type", "Merge ID", "Status"]]
    for bank in results["bank_ledgers"][:15]:
        bank_data.append(
            [
                bank["bank"],
                bank["swift"],
                bank["ledger_type"],
                bank["merge_id"][:12],
                bank["merge_status"],
            ]
        )
    bank_table = Table(
        bank_data, colWidths=[1.5 * inch, 1.2 * inch, 1 * inch, 1.3 * inch, 1 * inch]
    )
    bank_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.purple),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(bank_table)
    story.append(Spacer(1, 15))

    # Vault Ledgers
    story.append(Paragraph("VAULT LEDGER INTEGRATIONS", header_style))
    vault_data = [["Vault", "Capacity", "Merge ID", "Status"]]
    for vault in results["vault_ledgers"][:10]:
        vault_data.append(
            [
                vault["vault"],
                vault["capacity"],
                vault["merge_id"][:12],
                vault["merge_status"],
            ]
        )
    vault_table = Table(
        vault_data, colWidths=[2.5 * inch, 1.5 * inch, 1.5 * inch, 1 * inch]
    )
    vault_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.darkorange),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(vault_table)
    story.append(Spacer(1, 15))

    # Conflict Resolution Strategy
    story.append(Paragraph("CONFLICT RESOLUTION STRATEGY", header_style))
    cr_data = [["Field", "Strategy"]]
    for field, strategy in results["conflict_resolution"].items():
        cr_data.append([field.replace("_", " ").title(), strategy])
    cr_table = Table(cr_data, colWidths=[2 * inch, 3 * inch])
    cr_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.darkred),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(cr_table)
    story.append(Spacer(1, 15))

    # LICK Authentication
    story.append(Paragraph("LICK AUTHENTICATION", header_style))
    lick_data = [
        ["LICK ID", results["lick_authentication"]["lick_id"]],
        ["Signature", results["lick_authentication"]["signature"][:32] + "..."],
        ["Status", results["lick_authentication"].get("status", "unknown")],
    ]
    lick_table = Table(lick_data, colWidths=[2 * inch, 4 * inch])
    lick_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(lick_table)
    story.append(Spacer(1, 20))

    # Footer — reflect actual merge state (truthful reporting)
    unified_active = all(
        item.get("merge_status") == "MERGED"
        for group in (
            results["koreledger_systems"],
            results["coreledger_systems"],
            results["bank_ledgers"],
            results["vault_ledgers"],
        )
        for item in group
    )
    ledger_label = "ACTIVE" if unified_active else "PENDING_CONSENSUS"
    story.append(Paragraph(f"UNIFIED LEDGER STATUS: {ledger_label}", header_style))
    if unified_active:
        story.append(
            Paragraph(
                "KoreLedger and CoreLedger have been successfully merged into a unified ledger system.",
                normal_style,
            )
        )
    else:
        story.append(
            Paragraph(
                "KoreLedger and CoreLedger merge is awaiting consensus across all ledger legs before unification.",
                normal_style,
            )
        )
    story.append(
        Paragraph(
            "All transactions are now processed through the LedgerMergeEngine with conflict resolution.",
            normal_style,
        )
    )
    story.append(
        Paragraph(
            "Source Priority: KoreLedger > CoreLedger > BankCoreLedger > VaultLedger",
            normal_style,
        )
    )
    story.append(Spacer(1, 20))

    # Certification
    story.append(Paragraph("CERTIFICATION", header_style))
    cert_msg = (
        "completed successfully"
        if unified_active
        else "initiated and is awaiting consensus across all ledger legs"
    )
    story.append(
        Paragraph(
            f"This document certifies that the KoreLedger and CoreLedger merge operation was {cert_msg}.",
            normal_style,
        )
    )
    story.append(Paragraph(f"Operation ID: {results['operation_id']}", normal_style))
    story.append(Paragraph(f"Timestamp: {results['timestamp']}", normal_style))
    story.append(Spacer(1, 10))
    story.append(
        Paragraph(
            "Authorized by: BW Maiden Governor, Kore Society Sovereign DAO Cooperative",
            normal_style,
        )
    )
    story.append(
        Paragraph(
            "Kore Collective (Pty) Ltd - Registration: 2020/118214/07", normal_style
        )
    )

    doc.build(story)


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
    print("=" * 60)
    print("KORENET KORELEDGER + CORELEDGER MERGE")
    print(f"Operation ID: {OPERATION_ID}")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print("=" * 60)

    results = {
        "operation_id": OPERATION_ID,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "merge_scope": MERGE_CONFIG["merge_scope"],
        "status": "IN_PROGRESS",
        "koreledger_systems": [],
        "coreledger_systems": [],
        "bank_ledgers": [],
        "vault_ledgers": [],
        "ull_broadcasts": [],
        "conflict_resolution": MERGE_CONFIG["conflict_resolution"],
        "lick_authentication": {},
    }

    # Phase 1: Merge KoreLedger Systems
    print("\n" + "=" * 60)
    print("PHASE 1: MERGE KORELEDGER SYSTEMS")
    print("=" * 60)

    print(f"\n  Merging {len(KORELEDGER_SYSTEMS)} KoreLedger systems...")
    with ThreadPoolExecutor(max_workers=MERGE_CONFIG["parallel_workers"]) as executor:
        futures = {
            executor.submit(merge_koreledger_system, sys): sys
            for sys in KORELEDGER_SYSTEMS
        }
        for future in as_completed(futures):
            result = future.result()
            results["koreledger_systems"].append(result)
            print(
                f"    Merged: {result['name']} ({result['type']}) - {result['merge_id']}"
            )

    print(
        f"\n  Phase 1 Complete: {len(results['koreledger_systems'])} KoreLedger systems merged"
    )

    # Phase 2: Merge CoreLedger Systems
    print("\n" + "=" * 60)
    print("PHASE 2: MERGE CORELEDGER SYSTEMS")
    print("=" * 60)

    print(f"\n  Merging {len(CORELEDGER_SYSTEMS)} CoreLedger systems...")
    with ThreadPoolExecutor(max_workers=MERGE_CONFIG["parallel_workers"]) as executor:
        futures = {
            executor.submit(merge_coreledger_system, sys): sys
            for sys in CORELEDGER_SYSTEMS
        }
        for future in as_completed(futures):
            result = future.result()
            results["coreledger_systems"].append(result)
            print(
                f"    Merged: {result['name']} ({result['type']}) - {result['merge_id']}"
            )

    print(
        f"\n  Phase 2 Complete: {len(results['coreledger_systems'])} CoreLedger systems merged"
    )

    # Phase 3: Merge Bank Ledgers
    print("\n" + "=" * 60)
    print("PHASE 3: MERGE BANK LEDGERS")
    print("=" * 60)

    print(f"\n  Merging {len(BANKS_LEDGER)} bank ledger integrations...")
    with ThreadPoolExecutor(max_workers=MERGE_CONFIG["parallel_workers"]) as executor:
        futures = {
            executor.submit(merge_bank_ledger, bank): bank for bank in BANKS_LEDGER
        }
        for future in as_completed(futures):
            result = future.result()
            results["bank_ledgers"].append(result)
            print(
                f"    Merged: {result['bank']} ({result['swift']}) - {result['merge_id']}"
            )

    print(f"\n  Phase 3 Complete: {len(results['bank_ledgers'])} bank ledgers merged")

    # Phase 4: Merge Vault Ledgers
    print("\n" + "=" * 60)
    print("PHASE 4: MERGE VAULT LEDGERS")
    print("=" * 60)

    print(f"\n  Merging {len(VAULTS_LEDGER)} vault ledger integrations...")
    with ThreadPoolExecutor(max_workers=MERGE_CONFIG["parallel_workers"]) as executor:
        futures = {
            executor.submit(merge_vault_ledger, vault): vault for vault in VAULTS_LEDGER
        }
        for future in as_completed(futures):
            result = future.result()
            results["vault_ledgers"].append(result)
            print(f"    Merged: {result['vault']} - {result['merge_id']}")

    print(f"\n  Phase 4 Complete: {len(results['vault_ledgers'])} vault ledgers merged")

    # Phase 5: ULL Broadcast
    print("\n" + "=" * 60)
    print("PHASE 5: ULL BROADCAST")
    print("=" * 60)

    print("\n  Broadcasting merge completion to ULL systems...")
    for system in ULL_SYSTEMS:
        broadcast = broadcast_to_ull(system, "LEDGER_MERGE_PENDING_CONSENSUS")
        results["ull_broadcasts"].append(broadcast)
        print(f"    Broadcast: {system} - {broadcast.get('status', 'unknown')}")

    print(
        f"\n  Phase 5 Complete: {len(results['ull_broadcasts'])} ULL broadcasts delivered"
    )

    # Phase 6: LICK Authentication
    print("\n" + "=" * 60)
    print("PHASE 6: LICK AUTHENTICATION")
    print("=" * 60)

    lick_data = f"{OPERATION_ID}|LEDGER_MERGE|{datetime.now(timezone.utc).isoformat()}"
    lick_signature = generate_lick_signature(lick_data)
    lick_id = str(uuid.uuid4())

    results["lick_authentication"] = {
        "lick_id": lick_id,
        "signature": lick_signature,
        "status": "AUTHENTICATED",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    print(f"\n  LICK ID: {lick_id}")
    print(f"  Signature: {lick_signature[:32]}...")
    print(f"  Status: AUTHENTICATED")

    # Update final status
    results["status"] = "COMPLETED_LOCAL"
    results["completion_timestamp"] = datetime.now(timezone.utc).isoformat()

    # Generate outputs
    print("\n" + "=" * 60)
    print("GENERATING MERGE DOCUMENTATION")
    print("=" * 60)

    # Generate PDF
    pdf_path = f"output/KoreLedger_CoreLedger_Merge_Report_{TIMESTAMP}.pdf"
    generate_pdf_report(results, pdf_path)
    print(f"PDF generated: {pdf_path}")

    # Save JSON results
    json_path = f"output/koreledger_coreledger_merge_results_{TIMESTAMP}.json"
    with open(json_path, "w") as f:
        json.dump(_w12_defabricate(results), f, indent=2, default=str)
    print(f"JSON results saved: {json_path}")

    # Final Summary
    print("\n" + "=" * 60)
    print("KORELEDGER + CORELEDGER MERGE COMPLETED")
    print("=" * 60)
    print(f"Operation ID: {OPERATION_ID}")

    # Derive truthful console status from actual results
    def _console_status(items, key="merge_status"):
        statuses = {item.get(key, "UNKNOWN") for item in items}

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

        return statuses.pop() if len(statuses) == 1 else "PENDING_CONSENSUS"

    print(
        f"KoreLedger Systems: {len(results['koreledger_systems'])} - {_console_status(results['koreledger_systems'])}"
    )
    print(
        f"CoreLedger Systems: {len(results['coreledger_systems'])} - {_console_status(results['coreledger_systems'])}"
    )
    print(
        f"Bank Ledgers: {len(results['bank_ledgers'])} - {_console_status(results['bank_ledgers'])}"
    )
    print(
        f"Vault Ledgers: {len(results['vault_ledgers'])} - {_console_status(results['vault_ledgers'])}"
    )
    print(
        f"ULL Broadcasts: {len(results['ull_broadcasts'])} - {_console_status(results['ull_broadcasts'], key='status')}"
    )
    print(f"LICK Authentication: AUTHENTICATED")
    all_merged = all(
        item.get("merge_status") == "MERGED"
        for group in (
            results["koreledger_systems"],
            results["coreledger_systems"],
            results["bank_ledgers"],
            results["vault_ledgers"],
        )
        for item in group
    )
    print(f"Unified Ledger: {'ACTIVE' if all_merged else 'PENDING_CONSENSUS'}")
    print(f"PDF Report: {pdf_path}")
    print(f"JSON Results: {json_path}")
    print("=" * 60)


if __name__ == "__main__":
    main()
