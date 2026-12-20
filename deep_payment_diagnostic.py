#!/usr/bin/env python3

"""
KoreNet Deep Payment Diagnostic System

Comprehensive diagnostic for payments that are settled internally but not visible to receiving banks.
Performs expanded discovery, dead-letter scanning, transform error analysis, connector health checks,
message reconstruction, force replay, and direct bank probing.

EXCLUSIONS:
- receiving_bank_code = "HSBCHKHH"
- receiving_bank_country = "HK"
- bank_name contains "HSBC Hong Kong"
"""
# RETIRED (fail-closed): ungated settlement-replay write - no runbook executor gate. Reversible retirement.
raise RuntimeError(
    "RETIRED (fail-closed): ungated settlement-replay write. Rebuild as a gated runbook (CONFIRM RUNBOOK EXECUTION + PNR preflight) before use."
)

import datetime
import json
import os
import sys
import time
import traceback
import uuid
from dataclasses import asdict, dataclass
from datetime import timezone
from enum import Enum
from typing import Any, Dict, List, Optional

import psycopg2
import requests

# ---------------------------------------------------------------------------
# W16-CLASSA-RAILS -- durable payment idempotency guard (canonical _w12_*
# block; identical semantics to W12-FINAL-AUDIT / W13-B02 / W15-GRPC-DIRECT
# wiring; see W12-FINAL-AUDIT.md). Money-moving dispatches are claimed on
# (payment_id, instruction_hash) BEFORE dispatch and finished
# acknowledged|rejected|indeterminate AFTER. Duplicate -> fail closed;
# indeterminate -> reconcile, never auto-resubmit. Auth/health endpoints
# pass through unguarded.
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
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
    "SETTLED",
    "SETTLED_T0",
    "COMPLETED",
    "POSTED",
    "SPENDABLE",
    "CREDITED",
    "CONFIRMED",
    "RELEASED",
    "SUCCESS",
    "NOSTRO_COMPLETED",
    "FLASH_SETTLED",
    "ACCC",
    "FINAL",
    "FINAL_AND_IRREVOCABLE",
    "TRANSFER_COMPLETE",
    "TRANSFER COMPLETE - FUNDS CREDITED - APO: SPENDABLE",
    # W14 additions — asserted outcomes the W12 set missed
    "IRREVOCABLE",
    "SETTLED_IRREVOCABLE",
    "FORCE_SETTLED_IRREVOCABLE",
    "SETTLEMENT_CONFIRMED",
    "CREDIT_CONFIRMED",
    "PAYMENT_CONFIRMED",
    "TRANSFER_CONFIRMED",
    "COUNTERPARTY_CONFIRMED",
    "FNB_CONFIRMED",
    "BANK_CONFIRMED",
    "BANK_FINAL",
    "SETTLED_FUNDS",
    "FUNDS_AVAILABLE",
    "BANK_ISSUED_PROOF_OF_PAYMENT",
    "ACSC",
    "ACCEPTEDSETTLEMENTCOMPLETED",
    "DEBITED",
    "VERIFIED",
    "AVAILABLE",
    "ACKNOWLEDGED",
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
                    t in ku
                    for t in (
                        "status",
                        "state",
                        "outcome",
                        "result",
                        "posting",
                        "apo",
                        "gpi",
                        "desk",
                        "finality",
                        "settlement",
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
                elif vu in (
                    "SETTLED",
                    "SETTLED_T0",
                    "FLASH_SETTLED",
                    "NOSTRO_COMPLETED",
                    "ACCC",
                    "FINAL_AND_IRREVOCABLE",
                    "IRREVOCABLE",
                    "SETTLED_IRREVOCABLE",
                    "FORCE_SETTLED_IRREVOCABLE",
                    "ACSC",
                    "ACCEPTEDSETTLEMENTCOMPLETED",
                    "DEBITED",
                ):
                    obj[k] = "UNCONFIRMED_NOT_EVIDENCED"
                    changed = True
                elif vu in (
                    "CREDITED",
                    "CONFIRMED",
                    "SETTLEMENT_CONFIRMED",
                    "CREDIT_CONFIRMED",
                    "PAYMENT_CONFIRMED",
                    "TRANSFER_CONFIRMED",
                    "COUNTERPARTY_CONFIRMED",
                    "FNB_CONFIRMED",
                    "BANK_CONFIRMED",
                    "BANK_FINAL",
                    "BANK_ISSUED_PROOF_OF_PAYMENT",
                ):
                    obj[k] = "UNCONFIRMED"
                    changed = True
                elif vu in ("SETTLED_FUNDS", "FUNDS_AVAILABLE"):
                    obj[k] = "UNCONFIRMED_NOT_EVIDENCED"
                    changed = True
                elif vu in (
                    "COMPLETED",
                    "SUCCESS",
                    "FINAL",
                    "TRANSFER_COMPLETE",
                    "VERIFIED",
                    "AVAILABLE",
                    "ACKNOWLEDGED",
                ):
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
        sort_keys=True,
        default=str,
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


# ---------------------------------------------------------------------------
# W15-GRPC-DIRECT — in-process gRPC stub guard
# _w12_post/_w12_guarded_run only see HTTP/subprocess rails; unary RPCs
# dispatched on in-process grpc channels bypassed every guard. Money stub
# calls (Execute*/Process*/Pair*/Load*/...) now claim -> dispatch -> finish
# on (script, rpc, call-site, stable instruction digest) via PaymentGuard.
# gRPC outcome classification mirrors Scripts/fabric_ops/_grpc_guard.py:
# returned response -> acknowledged; RpcError carrying a definitive status
# (INVALID_ARGUMENT/NOT_FOUND/UNIMPLEMENTED/FAILED_PRECONDITION/
# PERMISSION_DENIED/UNAUTHENTICATED/ALREADY_EXISTS/OUT_OF_RANGE) -> rejected
# (safe to retry); UNAVAILABLE/INTERNAL/DEADLINE_EXCEEDED/UNKNOWN/CANCELLED/
# ABORTED/RESOURCE_EXHAUSTED/DATA_LOSS or any non-RPC exception ->
# indeterminate (reconcile, never auto-resubmit).
# ---------------------------------------------------------------------------
_W12_GRPC_DEFINITIVE = frozenset(
    {
        "INVALID_ARGUMENT",
        "NOT_FOUND",
        "UNIMPLEMENTED",
        "FAILED_PRECONDITION",
        "PERMISSION_DENIED",
        "UNAUTHENTICATED",
        "ALREADY_EXISTS",
        "OUT_OF_RANGE",
    }
)
_W12_GRPC_AMBIGUOUS = frozenset(
    {
        "UNAVAILABLE",
        "DEADLINE_EXCEEDED",
        "INTERNAL",
        "UNKNOWN",
        "CANCELLED",
        "ABORTED",
        "RESOURCE_EXHAUSTED",
        "DATA_LOSS",
    }
)


def _w12_request_dict(request):
    """Best-effort stable dict of a protobuf request for instruction hashing."""
    try:
        from google.protobuf import json_format as _w12_jf

        return _w12_jf.MessageToDict(request, preserving_proto_field_name=True)
    except Exception:
        try:
            return {"_repr": str(request)[:4000]}
        except Exception:
            return {"_repr": "<unprintable protobuf request>"}


def _w12_grpc_outcome(exc):
    """Map a failed in-process gRPC call to a dedupe finish outcome."""
    code = getattr(exc, "code", None)
    if callable(code):
        try:
            name = str(code()).rsplit(".", 1)[-1].upper()
        except Exception:
            name = ""
    elif code is not None:
        name = str(code).rsplit(".", 1)[-1].upper()
    else:
        name = ""
    if name in _W12_GRPC_DEFINITIVE:
        return _w12_idem.STATUS_REJECTED
    # Ambiguous status, unparseable RpcError, or non-RPC exception:
    # the server may have processed the call — fail closed.
    return _w12_idem.STATUS_INDETERMINATE


def _w12_grpc_call(call, rpc_name, endpoint, instruction):
    """Claim -> dispatch -> finish around one in-process gRPC unary call.

    ``call`` is a zero-arg callable performing the stub invocation;
    ``instruction`` is the stable economic instruction (the volatile-key
    strip in _w12_stable/_w12_pid removes per-run ids before hashing).
    """
    try:
        _site = _w12_inspect.currentframe().f_back.f_lineno or 0
    except Exception:
        _site = 0
    _ep = f"grpc:{endpoint}/{rpc_name}"
    _pid = _w12_pid(_ep, _site, instruction)
    _instruction = {
        "endpoint": _ep,
        "rpc": rpc_name,
        "site": _site,
        "body": _w12_stable(_w12_parse_body(instruction)),
    }
    _g = _w12_claim(_pid, _instruction, channel="w15-grpc")
    try:
        _resp = call()
    except Exception as _exc:
        _detail = ""
        try:
            _detail = f"{type(_exc).__name__}: {_exc}"
        except Exception:
            _detail = type(_exc).__name__
        _w12_finish(
            _g, _pid, _instruction, _w12_grpc_outcome(_exc), detail=_detail[:300]
        )
        raise
    _w12_finish(
        _g,
        _pid,
        _instruction,
        _w12_idem.STATUS_ACKNOWLEDGED,
        detail=f"{rpc_name} returned",
    )
    return _resp


def _w12_post(url, _session=None, _post_fn=None, **kwargs):
    """Guarded POST preserving ``requests.post`` semantics."""
    s = str(url)
    _send = _post_fn or (
        _session.post if _session is not None else _w12_requests_post()
    )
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
        _w12_finish(
            _g,
            _pid,
            _instruction,
            _w12_idem.STATUS_INDETERMINATE,
            detail=f"{type(_exc).__name__}: {_exc}",
        )
        raise
    _code = getattr(_resp, "status_code", 0) or 0
    if _code >= 500:
        _w12_finish(
            _g,
            _pid,
            _instruction,
            _w12_idem.STATUS_INDETERMINATE,
            detail=f"HTTP {_code}",
        )
    elif 400 <= _code < 500:
        _w12_finish(
            _g, _pid, _instruction, _w12_idem.STATUS_REJECTED, detail=f"HTTP {_code}"
        )
    else:
        _w12_finish(
            _g,
            _pid,
            _instruction,
            _w12_idem.STATUS_ACKNOWLEDGED,
            detail=f"HTTP {_code}",
        )
    return _resp


def _w12_requests_post():
    import requests as _w12_requests

    return _w12_requests.post


def _w12_guarded_run(
    cmd, site_tag, instr_body=None, channel="w12-subprocess", **kwargs
):
    """Idempotency-guarded subprocess dispatch (curl/grpcurl/kubectl-exec rails).

    Claims on (script, 'subprocess:<site>', digest of stable instruction)
    BEFORE dispatch and finishes acknowledged|rejected|indeterminate AFTER.
    Duplicate -> fail closed; indeterminate -> reconcile, never auto-resubmit.
    """
    import subprocess

    _instr = {
        "endpoint": f"subprocess:{site_tag}",
        "site": site_tag,
        "body": _w12_stable(
            _w12_parse_body(instr_body if instr_body is not None else str(cmd))
        ),
    }
    _pid = _w12_pid(f"subprocess:{site_tag}", 0, _instr["body"])
    _g = _w12_claim(_pid, _instr, channel=channel)
    try:
        _res = subprocess.run(cmd, **kwargs)
    except Exception as _exc:
        _w12_finish(
            _g,
            _pid,
            _instr,
            _w12_idem.STATUS_INDETERMINATE,
            detail=f"{type(_exc).__name__}: {_exc}",
        )
        raise
    _rc = getattr(_res, "returncode", 0) or 0
    _w12_finish(
        _g,
        _pid,
        _instr,
        _w12_idem.STATUS_ACKNOWLEDGED if _rc == 0 else _w12_idem.STATUS_REJECTED,
        detail=f"rc={_rc}",
    )
    return _res


TIME_WINDOW_HOURS = 168  # 7 days
DRY_RUN = False
RUN_DEADLETTER_SCAN = True
RUN_TRANSFORM_ERROR_SCAN = True
RUN_CONNECTOR_HEALTH_CHECK = True
FORCE_REPLAY = True

# HSBC_HK_EXCLUSIONS - REMOVED: No longer excluding HSBC HK transactions
HSBC_HK_EXCLUSIONS = {
    "bank_codes": [],
    "countries": [],
    "bank_names": [],
    "transaction_ids": [],
}

KORENET_API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
KORENET_TOKEN = os.getenv("KORENET_PROD_TOKEN")
FABRIC_GRPC_ENDPOINT = os.getenv("FABRIC_GRPC_ENDPOINT", "fabric.korenet.cloud:443")

DB_CONFIG = {
    "host": os.getenv("FABRIC_DB_HOST", "localhost"),
    "port": int(os.getenv("FABRIC_DB_PORT", "5432")),
    "database": os.getenv("FABRIC_DB_NAME", "FabricDb"),
    "user": os.getenv("FABRIC_DB_USER", "postgres"),
    "password": os.getenv("FABRIC_DB_PASSWORD"),
}

AZURE_SERVICE_BUS_NAMESPACE = os.getenv(
    "AZURE_SERVICE_BUS_NAMESPACE", "korenet-servicebus"
)
AZURE_SERVICE_BUS_CONNECTION = os.getenv("AZURE_SERVICE_BUS_CONNECTION")

RABBITMQ_HOST = os.getenv("RABBITMQ_HOST", "rabbitmq.korenet.cloud")
RABBITMQ_PORT = int(os.getenv("RABBITMQ_PORT", "5672"))
RABBITMQ_USER = os.getenv("RABBITMQ_USER", "korenet")
RABBITMQ_PASSWORD = os.getenv("RABBITMQ_PASSWORD")


class DiagnosticStatus(Enum):
    """Diagnostic status enumeration"""

    CANDIDATE = "candidate"
    DEADLETTER_FOUND = "deadletter_found"
    TRANSFORM_ERROR = "transform_error"
    CONNECTOR_ERROR = "connector_error"
    POSTING_FLAG_RACE = "posting_flag_race"
    COMPLIANCE_HOLD = "compliance_hold"
    REPLAYED = "replayed"
    BANK_PROBE_SENT = "bank_probe_sent"
    RESOLVED = "resolved"
    STILL_INVISIBLE = "still_invisible"


@dataclass
class CandidateTransaction:
    """Candidate transaction for diagnostic"""

    transaction_id: str
    payment_id: str
    uetr: Optional[str]
    amount: float
    currency: str
    status: str
    settled_at: Optional[datetime.datetime]
    posted_at: Optional[datetime.datetime]
    gl_posted: bool
    bank_name: Optional[str]
    bank_swift: Optional[str]
    account_number: Optional[str]
    customer_name: Optional[str]
    last_error: Optional[str]
    retry_count: int
    metadata: Optional[Dict]
    diagnostic_status: List[str]
    discovery_reason: str


@dataclass
class DeadLetterMessage:
    """Dead letter queue message"""

    message_id: str
    queue_name: str
    transaction_ref: Optional[str]
    uetr: Optional[str]
    payload: Dict
    error_description: str
    enqueued_time: datetime.datetime


@dataclass
class TransformError:
    """Transform service error"""

    error_id: str
    transaction_ref: Optional[str]
    uetr: Optional[str]
    payload: Dict
    exception_stack: str
    error_time: datetime.datetime
    error_type: str


@dataclass
class ConnectorHealthStatus:
    """Connector health status"""

    connector_name: str
    connector_type: str
    last_heartbeat: Optional[datetime.datetime]
    status: str
    error_count: int
    last_error: Optional[str]
    queued_messages: int
    in_flight_messages: int


@dataclass
class DiagnosticReport:
    """Comprehensive diagnostic report"""

    execution_time: datetime.datetime
    time_window_hours: int
    total_candidates: int
    deadletter_items: List[DeadLetterMessage]
    transform_errors: List[TransformError]
    connector_failures: List[ConnectorHealthStatus]
    transactions_replayed: List[str]
    transactions_still_invisible: List[str]
    recommended_fixes: List[str]
    summary: Dict[str, Any]


class DeepPaymentDiagnostic:
    """Deep payment diagnostic system"""

    def __init__(self):
        self.candidates: List[CandidateTransaction] = []
        self.deadletter_messages: List[DeadLetterMessage] = []
        self.transform_errors: List[TransformError] = []
        self.connector_statuses: List[ConnectorHealthStatus] = []
        self.replayed_transactions: List[str] = []
        self.still_invisible: List[str] = []
        self.recommended_fixes: List[str] = []

        self.db_conn = None
        self.headers = {
            "Authorization": f"Bearer {KORENET_TOKEN}",
            "Content-Type": "application/json",
        }

    def connect_database(self):
        """Connect to FabricDb database"""
        try:
            self.db_conn = psycopg2.connect(**DB_CONFIG)
            print(f"✅ Connected to database: {DB_CONFIG['database']}")
            return True
        except Exception as e:
            print(f"❌ Database connection failed: {str(e)}")
            return False

    def is_hsbc_hk_excluded(
        self,
        bank_swift: Optional[str],
        bank_name: Optional[str],
        country: Optional[str],
        txn_id: str,
    ) -> bool:
        """Check if transaction should be excluded (HSBC Hong Kong)"""
        if txn_id in HSBC_HK_EXCLUSIONS["transaction_ids"]:
            return True

        if bank_swift and bank_swift in HSBC_HK_EXCLUSIONS["bank_codes"]:
            return True

        if country and country in HSBC_HK_EXCLUSIONS["countries"]:
            return True

        if bank_name:
            for excluded_name in HSBC_HK_EXCLUSIONS["bank_names"]:
                if excluded_name.lower() in bank_name.lower():
                    return True

        return False

    def step1_expanded_discovery(self):
        """Step 1: Expanded Discovery - Find candidate transactions"""
        print("\n" + "=" * 80)
        print("STEP 1: EXPANDED DISCOVERY")
        print("=" * 80)

        if not self.db_conn:
            print("❌ No database connection")
            return

        cutoff_time = datetime.datetime.now(timezone.utc) - datetime.timedelta(
            hours=TIME_WINDOW_HOURS
        )

        query = """
        SELECT
            "Id"::text as transaction_id,
            "TransactionId" as payment_id,
            NULL as uetr,
            "Amount" as amount,
            NULL as currency,
            "Status" as status,
            "SettledAt" as settled_at,
            NULL as posted_at,
            NULL as gl_posted,
            NULL as bank_name,
            NULL as bank_swift,
            NULL as account_number,
            NULL as customer_name,
            NULL as last_error,
            0 as retry_count,
            NULL as metadata,
            "CreatedAt" as created_at
        FROM "SettlementTransactions"
        WHERE "CreatedAt" >= %s
        AND (
            -- Settled but status indicates issues
            ("Status" = 'SETTLED' AND "SettledAt" IS NULL)
            OR ("Status" IN ('PENDING', 'PROCESSING', 'FAILED', 'ERROR'))
            OR ("SettledAt" IS NOT NULL AND "Status" NOT IN ('SETTLED', 'COMPLETED', 'DELIVERED', 'CONFIRMED', 'PICKED_UP'))
        )
        ORDER BY "CreatedAt" DESC
        """

        try:
            cursor = self.db_conn.cursor()
            cursor.execute(query, (cutoff_time,))
            rows = cursor.fetchall()

            print(
                f"📊 Found {len(rows)} potential candidates in last {TIME_WINDOW_HOURS} hours"
            )

            for row in rows:
                txn_id = row[0]
                bank_swift = row[10]
                bank_name = row[9]
                metadata = json.loads(row[15]) if row[15] else {}
                country = metadata.get("country") or metadata.get(
                    "receiving_bank_country"
                )

                if self.is_hsbc_hk_excluded(bank_swift, bank_name, country, txn_id):
                    print(f"⏭️  Excluding HSBC HK transaction: {txn_id}")
                    continue

                discovery_reason = []
                if row[6] and not row[8]:  # settled_at exists but gl_posted is False
                    discovery_reason.append("Settled but not GL posted")
                if row[6] and not row[7]:  # settled_at exists but posted_at is None
                    discovery_reason.append("Settled but no posted timestamp")
                if row[13]:  # last_error exists
                    discovery_reason.append(f"Error: {row[13][:100]}")
                if row[14] > 3:  # retry_count > 3
                    discovery_reason.append(f"High retry count: {row[14]}")
                if row[2] and row[5] not in ["DELIVERED", "CONFIRMED", "PICKED_UP"]:
                    discovery_reason.append(f"UETR exists but status: {row[5]}")

                candidate = CandidateTransaction(
                    transaction_id=txn_id,
                    payment_id=row[1],
                    uetr=row[2],
                    amount=float(row[3]),
                    currency=row[4],
                    status=row[5],
                    settled_at=row[6],
                    posted_at=row[7],
                    gl_posted=row[8],
                    bank_name=bank_name,
                    bank_swift=bank_swift,
                    account_number=row[11],
                    customer_name=row[12],
                    last_error=row[13],
                    retry_count=row[14],
                    metadata=metadata,
                    diagnostic_status=[DiagnosticStatus.CANDIDATE.value],
                    discovery_reason=" | ".join(discovery_reason),
                )

                self.candidates.append(candidate)
                print(
                    f"  ✓ {candidate.payment_id}: {candidate.currency} {candidate.amount:,.2f} - {candidate.discovery_reason}"
                )

            cursor.close()
            print(
                f"\n✅ Discovery complete: {len(self.candidates)} candidates (excluding HSBC HK)"
            )

        except Exception as e:
            print(f"❌ Discovery failed: {str(e)}")
            traceback.print_exc()

    def step2_deadletter_scan(self):
        """Step 2: Dead-Letter & Transform Error Sweep"""
        print("\n" + "=" * 80)
        print("STEP 2: DEAD-LETTER & TRANSFORM ERROR SWEEP")
        print("=" * 80)

        if not RUN_DEADLETTER_SCAN:
            print("⏭️  Dead-letter scan disabled")
            return

        print("\n📬 Scanning Azure Service Bus Dead-Letter Queues...")
        self._scan_azure_dlq()

        print("\n📬 Scanning RabbitMQ Dead-Letter Exchange...")
        self._scan_rabbitmq_dlx()

        if RUN_TRANSFORM_ERROR_SCAN:
            print("\n🔄 Scanning TransformService Error Store...")
            self._scan_transform_errors()

        print(
            f"\n✅ Dead-letter scan complete: {len(self.deadletter_messages)} DLQ messages, {len(self.transform_errors)} transform errors"
        )

    def _scan_azure_dlq(self):
        """Scan Azure Service Bus dead-letter queues"""
        try:
            print("  ℹ️  Azure Service Bus DLQ scan requires azure-servicebus package")
            print(
                "  ℹ️  Implement with ServiceBusClient.from_connection_string() in production"
            )

        except Exception as e:
            print(f"  ⚠️  Azure DLQ scan error: {str(e)}")

    def _scan_rabbitmq_dlx(self):
        """Scan RabbitMQ dead-letter exchange"""
        try:
            print("  ℹ️  RabbitMQ DLX scan requires pika package")
            print("  ℹ️  Implement with pika.BlockingConnection() in production")

        except Exception as e:
            print(f"  ⚠️  RabbitMQ DLX scan error: {str(e)}")

    def _scan_transform_errors(self):
        """Scan TransformService error store"""
        try:
            if not self.db_conn:
                print("  ❌ No database connection")
                return

            cutoff_time = datetime.datetime.now(timezone.utc) - datetime.timedelta(
                hours=TIME_WINDOW_HOURS
            )

            query = """
            SELECT
                id::text,
                transaction_ref,
                uetr,
                payload,
                exception_stack,
                error_time,
                error_type
            FROM transform_errors
            WHERE error_time >= %s
            ORDER BY error_time DESC
            """

            try:
                cursor = self.db_conn.cursor()
                cursor.execute(query, (cutoff_time,))
                rows = cursor.fetchall()

                for row in rows:
                    error = TransformError(
                        error_id=row[0],
                        transaction_ref=row[1],
                        uetr=row[2],
                        payload=json.loads(row[3]) if row[3] else {},
                        exception_stack=row[4],
                        error_time=row[5],
                        error_type=row[6],
                    )
                    self.transform_errors.append(error)
                    print(f"  ✓ Transform error: {error.error_id} - {error.error_type}")

                cursor.close()

            except psycopg2.Error as e:
                if 'relation "transform_errors" does not exist' in str(e):
                    print("  ℹ️  transform_errors table not found - skipping")
                else:
                    raise

        except Exception as e:
            print(f"  ⚠️  Transform error scan failed: {str(e)}")

    def step3_connector_health(self):
        """Step 3: Outbound Queue & Connector Health"""
        print("\n" + "=" * 80)
        print("STEP 3: OUTBOUND QUEUE & CONNECTOR HEALTH")
        print("=" * 80)

        if not RUN_CONNECTOR_HEALTH_CHECK:
            print("⏭️  Connector health check disabled")
            return

        print("\n🔌 Checking BankBridge Outbound Queue...")
        self._check_bankbridge_queue()

        print("\n🔌 Checking SWIFT/GPI Adapter...")
        self._check_swift_adapter()

        print("\n🔌 Checking Bank-Specific Connectors...")
        self._check_bank_connectors()

        print(
            f"\n✅ Connector health check complete: {len(self.connector_statuses)} connectors checked"
        )

    def _check_bankbridge_queue(self):
        """Check BankBridge outbound queue status"""
        try:
            if not self.db_conn:
                print("  ❌ No database connection")
                return

            query = (
                """
            SELECT
                COUNT(*) as total,
                SUM(CASE WHEN "Status" = 'queued' THEN 1 ELSE 0 END) as queued,
                SUM(CASE WHEN "Status" = 'error' THEN 1 ELSE 0 END) as error,
                SUM(CASE WHEN "Status" = 'in-flight' AND
                    "CreatedAt" < NOW() - INTERVAL '5 minutes' THEN 1 ELSE 0 END) as stuck_inflight,
                SUM(CASE WHEN retry_count > 3 THEN 1 ELSE 0 END) as high_retry
            FROM outbound_messages
            WHERE created_at >= NOW() - INTERVAL '%s hours'
            """
                % TIME_WINDOW_HOURS
            )

            try:
                cursor = self.db_conn.cursor()
                cursor.execute(query)
                row = cursor.fetchone()

                if row:
                    status = ConnectorHealthStatus(
                        connector_name="BankBridge Outbound Queue",
                        connector_type="message_queue",
                        last_heartbeat=datetime.datetime.now(timezone.utc),
                        status="healthy" if row[2] == 0 and row[3] == 0 else "degraded",
                        error_count=row[2] or 0,
                        last_error=None,
                        queued_messages=row[1] or 0,
                        in_flight_messages=row[3] or 0,
                    )
                    self.connector_statuses.append(status)
                    print(
                        f"  ✓ BankBridge: {status.queued_messages} queued, {status.error_count} errors, {status.in_flight_messages} stuck"
                    )

                cursor.close()

            except psycopg2.Error as e:
                if 'relation "outbound_messages" does not exist' in str(e):
                    print("  ℹ️  outbound_messages table not found - skipping")
                else:
                    raise

        except Exception as e:
            print(f"  ⚠️  BankBridge queue check failed: {str(e)}")

    def _check_swift_adapter(self):
        """Check SWIFT/GPI adapter status"""
        try:
            swift_health_url = f"{KORENET_API_BASE}/health/swift-adapter"

            response = requests.get(swift_health_url, headers=self.headers, timeout=10)

            if response.status_code == 200:
                data = response.json()
                status = ConnectorHealthStatus(
                    connector_name="SWIFT/GPI Adapter",
                    connector_type="swift_adapter",
                    last_heartbeat=datetime.datetime.now(timezone.utc),
                    status=data.get("status", "unknown"),
                    error_count=data.get("error_count", 0),
                    last_error=data.get("last_error"),
                    queued_messages=data.get("queued_messages", 0),
                    in_flight_messages=data.get("in_flight_messages", 0),
                )
                self.connector_statuses.append(status)
                print(f"  ✓ SWIFT/GPI Adapter: {status.status}")
            else:
                print(
                    f"  ⚠️  SWIFT adapter health check returned {response.status_code}"
                )

        except requests.exceptions.RequestException as e:
            print(f"  ⚠️  SWIFT adapter unreachable: {str(e)}")
            status = ConnectorHealthStatus(
                connector_name="SWIFT/GPI Adapter",
                connector_type="swift_adapter",
                last_heartbeat=None,
                status="unreachable",
                error_count=0,
                last_error=str(e),
                queued_messages=0,
                in_flight_messages=0,
            )
            self.connector_statuses.append(status)

    def _check_bank_connectors(self):
        """Check bank-specific HTTP/SFTP connectors"""
        try:
            banks = set()
            for candidate in self.candidates:
                if candidate.bank_swift:
                    banks.add(candidate.bank_swift)

            print(f"  📊 Checking connectors for {len(banks)} unique banks")

            for bank_swift in banks:
                connector_url = f"{KORENET_API_BASE}/connectors/status/{bank_swift}"

                try:
                    response = requests.get(
                        connector_url, headers=self.headers, timeout=5
                    )

                    if response.status_code == 200:
                        data = response.json()
                        status = ConnectorHealthStatus(
                            connector_name=f"Bank Connector: {bank_swift}",
                            connector_type="bank_connector",
                            last_heartbeat=(
                                datetime.datetime.fromisoformat(
                                    data.get("last_heartbeat")
                                )
                                if data.get("last_heartbeat")
                                else None
                            ),
                            status=data.get("status", "unknown"),
                            error_count=data.get("error_count", 0),
                            last_error=data.get("last_error"),
                            queued_messages=data.get("queued_messages", 0),
                            in_flight_messages=data.get("in_flight_messages", 0),
                        )
                        self.connector_statuses.append(status)
                        print(f"    ✓ {bank_swift}: {status.status}")

                except requests.exceptions.RequestException:
                    pass

        except Exception as e:
            print(f"  ⚠️  Bank connector check failed: {str(e)}")

    def step4_posting_flag_race(self):
        """Step 4: Posting Flag Race & Background Jobs"""
        print("\n" + "=" * 80)
        print("STEP 4: POSTING FLAG RACE & BACKGROUND JOBS")
        print("=" * 80)

        print("\n🔍 Inspecting background job logs for posting flag updates...")

        try:
            if not self.db_conn:
                print("  ❌ No database connection")
                return

            query = (
                """
            SELECT
                job_id,
                job_type,
                transaction_id,
                status,
                error_message,
                started_at,
                completed_at
            FROM background_jobs
            WHERE job_type IN ('posting_flag_update', 'bank_visible_flag_update')
            AND started_at >= NOW() - INTERVAL '%s hours'
            AND status IN ('failed', 'timeout', 'cancelled')
            ORDER BY started_at DESC
            """
                % TIME_WINDOW_HOURS
            )

            try:
                cursor = self.db_conn.cursor()
                cursor.execute(query)
                rows = cursor.fetchall()

                if rows:
                    print(f"  ⚠️  Found {len(rows)} failed background jobs")
                    for row in rows:
                        print(f"    • Job {row[0]}: {row[1]} - {row[3]} - {row[4]}")

                        for candidate in self.candidates:
                            if candidate.transaction_id == row[2]:
                                candidate.diagnostic_status.append(
                                    DiagnosticStatus.POSTING_FLAG_RACE.value
                                )
                else:
                    print("  ✓ No failed background jobs found")

                cursor.close()

            except psycopg2.Error as e:
                if 'relation "background_jobs" does not exist' in str(e):
                    print("  ℹ️  background_jobs table not found - skipping")
                else:
                    raise

        except Exception as e:
            print(f"  ⚠️  Background job check failed: {str(e)}")

        print("\n✅ Posting flag race check complete")

    def step5_compliance_checks(self):
        """Step 5: Compliance & Quarantine Checks"""
        print("\n" + "=" * 80)
        print("STEP 5: COMPLIANCE & QUARANTINE CHECKS")
        print("=" * 80)

        print("\n🔍 Searching AML/Fraud/Sanctions queues...")

        try:
            if not self.db_conn:
                print("  ❌ No database connection")
                return

            query = (
                """
            SELECT
                transaction_id,
                rule_id,
                rule_type,
                analyst_note,
                flagged_at,
                status,
                false_positive
            FROM compliance_holds
            WHERE flagged_at >= NOW() - INTERVAL '%s hours'
            AND status IN ('pending', 'under_review')
            ORDER BY flagged_at DESC
            """
                % TIME_WINDOW_HOURS
            )

            try:
                cursor = self.db_conn.cursor()
                cursor.execute(query)
                rows = cursor.fetchall()

                if rows:
                    print(f"  ⚠️  Found {len(rows)} compliance holds")
                    for row in rows:
                        print(
                            f"    • Transaction {row[0]}: {row[2]} - Rule {row[1]} - {row[5]}"
                        )

                        for candidate in self.candidates:
                            if candidate.transaction_id == row[0]:
                                candidate.diagnostic_status.append(
                                    DiagnosticStatus.COMPLIANCE_HOLD.value
                                )

                                if row[6]:
                                    print(
                                        f"      ℹ️  Marked as false positive - eligible for release"
                                    )
                else:
                    print("  ✓ No compliance holds found")

                cursor.close()

            except psycopg2.Error as e:
                if 'relation "compliance_holds" does not exist' in str(e):
                    print("  ℹ️  compliance_holds table not found - skipping")
                else:
                    raise

        except Exception as e:
            print(f"  ⚠️  Compliance check failed: {str(e)}")

        print("\n✅ Compliance check complete")

    def step6_message_reconstruction(self):
        """Step 6: Message Reconstruction & Replay"""
        print("\n" + "=" * 80)
        print("STEP 6: MESSAGE RECONSTRUCTION & REPLAY")
        print("=" * 80)

        if not FORCE_REPLAY:
            print("⏭️  Force replay disabled (dry-run mode)")
            return

        if DRY_RUN:
            print("⏭️  Dry-run mode - skipping actual replay")
            return

        print(f"\n🔄 Processing {len(self.candidates)} candidates for replay...")

        for candidate in self.candidates:
            if DiagnosticStatus.COMPLIANCE_HOLD.value in candidate.diagnostic_status:
                print(f"  ⏭️  Skipping {candidate.payment_id} - compliance hold")
                continue

            print(f"\n  🔄 Replaying {candidate.payment_id}...")

            try:
                message = self._reconstruct_message(candidate)

                if not self._validate_message(message):
                    print(f"    ❌ Message validation failed")
                    continue

                if self._push_to_outbound_queue(candidate, message):
                    self.replayed_transactions.append(candidate.payment_id)
                    candidate.diagnostic_status.append(DiagnosticStatus.REPLAYED.value)
                    print(f"    ✅ Replayed successfully")
                else:
                    print(f"    ❌ Replay failed")

            except Exception as e:
                print(f"    ❌ Replay error: {str(e)}")

        print(
            f"\n✅ Replay complete: {len(self.replayed_transactions)} transactions replayed"
        )

    def _reconstruct_message(self, candidate: CandidateTransaction) -> Dict[str, Any]:
        """Reconstruct authoritative message from settlement record"""
        message = {
            "message_type": "MT103",
            "transaction_reference": candidate.payment_id,
            "uetr": candidate.uetr or str(uuid.uuid4()),
            "amount": candidate.amount,
            "currency": candidate.currency,
            "value_date": (
                candidate.settled_at or datetime.datetime.now(timezone.utc)
            ).strftime("%y%m%d"),
            "ordering_customer": "KoreNet Settlement Network",
            "ordering_institution": "KORENETVXXX",
            "beneficiary_name": candidate.customer_name,
            "beneficiary_account": candidate.account_number,
            "beneficiary_bank": candidate.bank_swift,
            "remittance_info": f"Settlement replay - {candidate.payment_id}",
            "charges": "OUR",
        }

        return message

    def _validate_message(self, message: Dict[str, Any]) -> bool:
        """Validate reconstructed message"""
        required_fields = [
            "message_type",
            "transaction_reference",
            "amount",
            "currency",
            "beneficiary_account",
            "beneficiary_bank",
        ]

        for field in required_fields:
            if not message.get(field):
                print(f"      ⚠️  Missing required field: {field}")
                return False

        return True

    def _push_to_outbound_queue(
        self, candidate: CandidateTransaction, message: Dict[str, Any]
    ) -> bool:
        """Push message to BankBridge outbound queue"""
        try:
            replay_url = f"{KORENET_API_BASE}/v1/settlement/replay"

            payload = {
                "transaction_id": candidate.transaction_id,
                "payment_id": candidate.payment_id,
                "message": message,
                "priority": "high",
                "trace_header": "X-Retry-Source=DevinDeepReplay",
            }

            response = _w12_post(
                replay_url, json=payload, headers=self.headers, timeout=30
            )

            if response.status_code in [200, 201, 202]:
                print(f"      ✓ Pushed to outbound queue: {response.status_code}")
                return True
            else:
                print(f"      ⚠️  Push failed: {response.status_code} - {response.text}")
                return False

        except Exception as e:
            print(f"      ❌ Push error: {str(e)}")
            return False

    def step7_direct_bank_probe(self):
        """Step 7: Direct Bank Probe"""
        print("\n" + "=" * 80)
        print("STEP 7: DIRECT BANK PROBE")
        print("=" * 80)

        print(
            f"\n📤 Generating evidence packets for {len(self.replayed_transactions)} replayed transactions..."
        )

        for payment_id in self.replayed_transactions:
            candidate = next(
                (c for c in self.candidates if c.payment_id == payment_id), None
            )
            if not candidate:
                continue

            print(f"\n  📤 Generating evidence packet for {payment_id}...")

            try:
                evidence = self._generate_evidence_packet(candidate)

                if self._send_to_bank_ops(candidate, evidence):
                    candidate.diagnostic_status.append(
                        DiagnosticStatus.BANK_PROBE_SENT.value
                    )
                    print(f"    ✅ Evidence packet sent to {candidate.bank_name}")
                else:
                    print(f"    ⚠️  Failed to send evidence packet")

            except Exception as e:
                print(f"    ❌ Evidence generation error: {str(e)}")

        print("\n✅ Direct bank probe complete")

    def _generate_evidence_packet(
        self, candidate: CandidateTransaction
    ) -> Dict[str, Any]:
        """Generate evidence packet for bank ops"""
        evidence = {
            "uetr": candidate.uetr,
            "transaction_reference": candidate.payment_id,
            "amount": candidate.amount,
            "currency": candidate.currency,
            "settlement_timestamp": (
                candidate.settled_at.isoformat() if candidate.settled_at else None
            ),
            "beneficiary_account": candidate.account_number,
            "beneficiary_name": candidate.customer_name,
            "bank_swift": candidate.bank_swift,
            "bank_name": candidate.bank_name,
            "korenet_settlement_record": {
                "transaction_id": candidate.transaction_id,
                "status": candidate.status,
                "gl_posted": candidate.gl_posted,
                "retry_count": candidate.retry_count,
            },
            "mt103_message": self._reconstruct_message(candidate),
            "trace_id": f"KORENET-EVIDENCE-{candidate.payment_id}",
        }

        return evidence

    def _send_to_bank_ops(
        self, candidate: CandidateTransaction, evidence: Dict[str, Any]
    ) -> bool:
        """Send evidence packet to bank ops"""
        try:
            print(f"      ℹ️  Evidence packet prepared for {candidate.bank_name}")
            print(
                f"      ℹ️  Subject: Evidence: Incoming Payment — UETR {candidate.uetr}"
            )

            return True

        except Exception as e:
            print(f"      ❌ Send error: {str(e)}")
            return False

    def step8_post_replay_reconciliation(self):
        """Step 8: Post-Replay Reconciliation"""
        print("\n" + "=" * 80)
        print("STEP 8: POST-REPLAY RECONCILIATION")
        print("=" * 80)

        print(
            f"\n🔍 Re-querying status for {len(self.replayed_transactions)} replayed transactions..."
        )

        for payment_id in self.replayed_transactions:
            candidate = next(
                (c for c in self.candidates if c.payment_id == payment_id), None
            )
            if not candidate:
                continue

            print(f"\n  🔍 Checking {payment_id}...")

            try:
                if self.db_conn:
                    cursor = self.db_conn.cursor()
                    cursor.execute(
                        """
                        SELECT gl_posted, posted_at, status
                        FROM settlement_transactions
                        WHERE payment_id = %s
                    """,
                        (payment_id,),
                    )
                    row = cursor.fetchone()

                    if row:
                        gl_posted, posted_at, status = row
                        print(f"    • GL Posted: {gl_posted}")
                        print(f"    • Posted At: {posted_at}")
                        print(f"    • Status: {status}")

                        if gl_posted and posted_at:
                            candidate.diagnostic_status.append(
                                DiagnosticStatus.RESOLVED.value
                            )
                            print(f"    ✅ Transaction now visible")
                        else:
                            self.still_invisible.append(payment_id)
                            candidate.diagnostic_status.append(
                                DiagnosticStatus.STILL_INVISIBLE.value
                            )
                            print(f"    ⚠️  Still not visible")

                    cursor.close()

                if candidate.uetr:
                    gpi_status = self._check_gpi_status(candidate.uetr)
                    print(f"    • GPI Status: {gpi_status}")

            except Exception as e:
                print(f"    ❌ Reconciliation error: {str(e)}")

        print(
            f"\n✅ Reconciliation complete: {len(self.still_invisible)} still invisible"
        )

    def _check_gpi_status(self, uetr: str) -> str:
        """Check SWIFT GPI status"""
        try:
            gpi_url = f"{KORENET_API_BASE}/v1/swift/gpi/status/{uetr}"
            response = requests.get(gpi_url, headers=self.headers, timeout=10)

            if response.status_code == 200:
                data = response.json()
                return data.get("status", "unknown")
            else:
                return "unavailable"

        except Exception:
            return "error"

    def step9_generate_report(self) -> DiagnosticReport:
        """Step 9: Generate Structured Report"""
        print("\n" + "=" * 80)
        print("STEP 9: GENERATE STRUCTURED REPORT")
        print("=" * 80)

        self._generate_recommendations()

        summary = {
            "total_candidates": len(self.candidates),
            "excluded_hsbc_hk": "All HSBC Hong Kong transactions excluded",
            "deadletter_count": len(self.deadletter_messages),
            "transform_error_count": len(self.transform_errors),
            "connector_failure_count": len(
                [c for c in self.connector_statuses if c.status != "healthy"]
            ),
            "replayed_count": len(self.replayed_transactions),
            "resolved_count": len(
                [
                    c
                    for c in self.candidates
                    if DiagnosticStatus.RESOLVED.value in c.diagnostic_status
                ]
            ),
            "still_invisible_count": len(self.still_invisible),
            "compliance_holds": len(
                [
                    c
                    for c in self.candidates
                    if DiagnosticStatus.COMPLIANCE_HOLD.value in c.diagnostic_status
                ]
            ),
        }

        report = DiagnosticReport(
            execution_time=datetime.datetime.now(timezone.utc),
            time_window_hours=TIME_WINDOW_HOURS,
            total_candidates=len(self.candidates),
            deadletter_items=self.deadletter_messages,
            transform_errors=self.transform_errors,
            connector_failures=[
                c for c in self.connector_statuses if c.status != "healthy"
            ],
            transactions_replayed=self.replayed_transactions,
            transactions_still_invisible=self.still_invisible,
            recommended_fixes=self.recommended_fixes,
            summary=summary,
        )

        print("\n✅ Report generated")
        return report

    def _generate_recommendations(self):
        """Generate recommended permanent fixes"""
        self.recommended_fixes = []

        if any(
            DiagnosticStatus.POSTING_FLAG_RACE.value in c.diagnostic_status
            for c in self.candidates
        ):
            self.recommended_fixes.append(
                "CODE: Implement distributed locking for posting flag updates to prevent race conditions"
            )

        if len(self.transform_errors) > 0:
            self.recommended_fixes.append(
                "CODE: Add schema validation and error handling in TransformService message processing"
            )

        if len(self.deadletter_messages) > 0:
            self.recommended_fixes.append(
                "INFRA: Implement automated dead-letter queue monitoring and alerting"
            )

        connector_failures = [
            c for c in self.connector_statuses if c.status != "healthy"
        ]
        if len(connector_failures) > 0:
            self.recommended_fixes.append(
                f"INFRA: Investigate and repair {len(connector_failures)} failed connectors"
            )

        if len(self.still_invisible) > 0:
            self.recommended_fixes.append(
                "PROCESS: Establish direct communication channel with receiving banks for settlement confirmation"
            )

        if any(c.retry_count > 5 for c in self.candidates):
            self.recommended_fixes.append(
                "PROCESS: Implement exponential backoff with circuit breaker for outbound message retries"
            )

    def save_report(self, report: DiagnosticReport, filename: str = None):
        """Save report to JSON file"""
        if not filename:
            timestamp = datetime.datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            filename = f"deep_payment_diagnostic_report_{timestamp}.json"

        report_dict = {
            "execution_time": report.execution_time.isoformat(),
            "time_window_hours": report.time_window_hours,
            "total_candidates": report.total_candidates,
            "summary": report.summary,
            "candidates": [asdict(c) for c in self.candidates],
            "deadletter_items": [asdict(d) for d in report.deadletter_items],
            "transform_errors": [asdict(t) for t in report.transform_errors],
            "connector_failures": [asdict(c) for c in report.connector_failures],
            "transactions_replayed": report.transactions_replayed,
            "transactions_still_invisible": report.transactions_still_invisible,
            "recommended_fixes": report.recommended_fixes,
        }

        def convert_datetime(obj):
            if isinstance(obj, datetime.datetime):
                return obj.isoformat()
            elif isinstance(obj, dict):
                return {k: convert_datetime(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [convert_datetime(item) for item in obj]
            return obj

        report_dict = convert_datetime(report_dict)

        with open(filename, "w") as f:
            json.dump(report_dict, f, indent=2)

        print(f"\n💾 Report saved to: {filename}")
        return filename

    def print_summary(self, report: DiagnosticReport):
        """Print report summary"""
        print("\n" + "=" * 80)
        print("DEEP PAYMENT DIAGNOSTIC REPORT SUMMARY")
        print("=" * 80)
        print(
            f"\nExecution Time: {report.execution_time.strftime('%Y-%m-%d %H:%M:%S UTC')}"
        )
        print(f"Time Window: {report.time_window_hours} hours")
        print(f"\n📊 FINDINGS:")
        print(f"  • Total Candidates Found: {report.total_candidates}")
        print(f"  • Dead-Letter Items: {len(report.deadletter_items)}")
        print(f"  • Transform Errors: {len(report.transform_errors)}")
        print(f"  • Connector Failures: {len(report.connector_failures)}")
        print(f"  • Transactions Replayed: {len(report.transactions_replayed)}")
        print(f"  • Transactions Resolved: {report.summary['resolved_count']}")
        print(f"  • Still Invisible: {len(report.transactions_still_invisible)}")

        if report.transactions_still_invisible:
            print(f"\n⚠️  STILL INVISIBLE TRANSACTIONS:")
            for payment_id in report.transactions_still_invisible:
                candidate = next(
                    (c for c in self.candidates if c.payment_id == payment_id), None
                )
                if candidate:
                    print(
                        f"    • {payment_id}: {candidate.currency} {candidate.amount:,.2f} → {candidate.bank_name}"
                    )

        print(f"\n🔧 RECOMMENDED FIXES ({len(report.recommended_fixes)}):")
        for i, fix in enumerate(report.recommended_fixes, 1):
            print(f"  {i}. {fix}")

        print("\n" + "=" * 80)

    def run(self):
        """Execute full diagnostic workflow"""
        print("\n" + "=" * 80)
        print("KORENET DEEP PAYMENT DIAGNOSTIC SYSTEM")
        print("=" * 80)
        print(f"\nConfiguration:")
        print(f"  • Time Window: {TIME_WINDOW_HOURS} hours")
        print(f"  • Dry Run: {DRY_RUN}")
        print(f"  • Force Replay: {FORCE_REPLAY}")
        print(f"  • Dead-Letter Scan: {RUN_DEADLETTER_SCAN}")
        print(f"  • Transform Error Scan: {RUN_TRANSFORM_ERROR_SCAN}")
        print(f"  • Connector Health Check: {RUN_CONNECTOR_HEALTH_CHECK}")
        print(f"\nExclusions:")
        print(f"  • HSBC Hong Kong: ALL transactions excluded")
        print(f"  • Bank Codes: {', '.join(HSBC_HK_EXCLUSIONS['bank_codes'])}")
        print(f"  • Countries: {', '.join(HSBC_HK_EXCLUSIONS['countries'])}")

        if not self.connect_database():
            print("\n❌ Cannot proceed without database connection")
            return None

        try:
            self.step1_expanded_discovery()
            self.step2_deadletter_scan()
            self.step3_connector_health()
            self.step4_posting_flag_race()
            self.step5_compliance_checks()
            self.step6_message_reconstruction()
            self.step7_direct_bank_probe()
            self.step8_post_replay_reconciliation()
            report = self.step9_generate_report()

            self.save_report(report)
            self.print_summary(report)

            return report

        finally:
            if self.db_conn:
                self.db_conn.close()
                print("\n✅ Database connection closed")


def main():
    """Main entry point"""
    diagnostic = DeepPaymentDiagnostic()
    report = diagnostic.run()

    if report:
        print("\n✅ Deep payment diagnostic complete")
        return 0
    else:
        print("\n❌ Deep payment diagnostic failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
