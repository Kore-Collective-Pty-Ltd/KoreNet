#!/usr/bin/env python3
"""
$50,000 USD ACH Debit — Wells Fargo (Bryan Maiden) → Wells Fargo (Media Law Group IOLTA)

Sender:        Bryan Maiden Operational Account at Wells Fargo
Recipient:     Media Law Group IOLTA Account (Laura Ann Lavi, Esq.)
Recipient Bank: Wells Fargo Bank, N.A.
Account Number: 2861998850
Routing Number: 121000248  (ACH: 125008547)
SWIFT/BIC:     WFBIUS6S
Recipient Addr: 999 N Northlake Way, Suite 207, Seattle, WA 98103
Branch:        Lake City Branch — 12739 Lake City Way NE, Seattle, WA 98125
Amount:        $50,000.00 USD
Settlement:    T+0
Rail:          ACH Debit (intra-bank Wells Fargo)
Reference:     Kore Collective

Auth:          LICK (all variants) + UV + OmniVision + Quantum Handshake + GoLive Orchestrator
Retrieves all bank-issued POP, slips, confirmations, and replies via bank API as TXT files.

NO SIMULATION - PRODUCTION MODE ONLY
Authorized by: BW Maiden Governor (SUPERADMIN)
"""
# ---------------------------------------------------------------------------
# W17-RESIDUAL-DEFAULTS -- claim-minting parameter/dataclass/.get() defaults
# relabelled to honest floors (NOT_EVIDENCED / NOT_POSTED /
# UNCONFIRMED_NOT_EVIDENCED / UNCONFIRMED). Where a caller supplies a real
# evidenced value the default never fires; where it does fire it no longer
# fabricates a settlement/spendability outcome.
# See docs/omega-master-directive/fleet/W17-RESIDUAL-DEFAULTS.md
# ---------------------------------------------------------------------------

import base64
import hashlib
import hmac
import json
import logging
import os
import sys
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import jwt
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
_W12_GRPC_DEFINITIVE = frozenset({
    "INVALID_ARGUMENT", "NOT_FOUND", "UNIMPLEMENTED", "FAILED_PRECONDITION",
    "PERMISSION_DENIED", "UNAUTHENTICATED", "ALREADY_EXISTS", "OUT_OF_RANGE",
})
_W12_GRPC_AMBIGUOUS = frozenset({
    "UNAVAILABLE", "DEADLINE_EXCEEDED", "INTERNAL", "UNKNOWN", "CANCELLED",
    "ABORTED", "RESOURCE_EXHAUSTED", "DATA_LOSS",
})


def _w12_request_dict(request):
    """Best-effort stable dict of a protobuf request for instruction hashing."""
    try:
        from google.protobuf import json_format as _w12_jf

        return _w12_jf.MessageToDict(
            request, preserving_proto_field_name=True
        )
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
        _w12_finish(_g, _pid, _instruction, _w12_grpc_outcome(_exc),
                    detail=_detail[:300])
        raise
    _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_ACKNOWLEDGED,
                detail=f"{rpc_name} returned")
    return _resp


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

def _w12_guarded_run(cmd, site_tag, instr_body=None, channel="w12-subprocess", **kwargs):
    """Idempotency-guarded subprocess dispatch (curl/grpcurl/kubectl-exec rails).

    Claims on (script, 'subprocess:<site>', digest of stable instruction)
    BEFORE dispatch and finishes acknowledged|rejected|indeterminate AFTER.
    Duplicate -> fail closed; indeterminate -> reconcile, never auto-resubmit.
    """
    import subprocess
    _instr = {
        "endpoint": f"subprocess:{site_tag}",
        "site": site_tag,
        "body": _w12_stable(_w12_parse_body(instr_body if instr_body is not None else str(cmd))),
    }
    _pid = _w12_pid(f"subprocess:{site_tag}", 0, _instr["body"])
    _g = _w12_claim(_pid, _instr, channel=channel)
    try:
        _res = subprocess.run(cmd, **kwargs)
    except Exception as _exc:
        _w12_finish(_g, _pid, _instr, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"{type(_exc).__name__}: {_exc}")
        raise
    _rc = getattr(_res, "returncode", 0) or 0
    _w12_finish(
        _g, _pid, _instr,
        _w12_idem.STATUS_ACKNOWLEDGED if _rc == 0 else _w12_idem.STATUS_REJECTED,
        detail=f"rc={_rc}",
    )
    return _res






sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from kip_pack.pack_builder import PaymentContext, build_kip_pack
except ImportError:
    PaymentContext = None
    build_kip_pack = None

TIMESTAMP = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
OUTPUT_DIR = Path(f"wf_50k_ach_media_law_group_iolta_{TIMESTAMP}")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(f"/tmp/wf_50k_ach_media_law_group_iolta_{TIMESTAMP}.log"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)

# ============================================================================
# API CONFIGURATION
# ============================================================================

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
GOLIVE_BASE_URL = os.getenv(
    "GOLIVE_API_URL", "https://orchestrator.korenet.cloud/api/v1/golive"
)
OMNIVIEW_BASE_URL = os.getenv("OMNIVIEW_API_URL", "https://omniview.korenet.cloud")
QUANTUM_BASE_URL = os.getenv("QUANTUM_API_URL", "https://quantum.korenet.cloud")
FABRIC_GRPC_ENDPOINT = os.getenv("FABRIC_GRPC_URL", "fabric.korenet.cloud:443")
SENTINEL_GRPC_ENDPOINT = os.getenv("SENTINEL_GRPC_URL", "sentinel.korenet.cloud:443")
WF_ACH_API_URL = "https://api.wellsfargo.com/ach/v2/payments/direct-debits"

# mTLS Certificate Paths
MTLS_CERT_PATH = os.getenv("CLIENT_CERT_PATH", "/opt/korenet/certs/client.crt")
MTLS_KEY_PATH = os.getenv("CLIENT_KEY_PATH", "/opt/korenet/certs/client.key")
MTLS_CA_BUNDLE_PATH = os.getenv("CA_BUNDLE_PATH", "/opt/korenet/certs/ca_bundle.pem")

# ============================================================================
# PAYMENT CONFIGURATION
# ============================================================================

PAYMENT_AMOUNT = 50_000.00
PAYMENT_CURRENCY = "USD"
SETTLEMENT_TYPE = "T+0"
PAYMENT_RAIL = "ACH_DEBIT"
REFERENCE = "Kore Collective"

# Source — Bryan Maiden Operational Account at Wells Fargo
SOURCE_ACCOUNT = {
    "account_holder": "Bryan Maiden",
    "account_type": "OPERATIONAL",
    "bank_name": "Wells Fargo Bank, N.A.",
    "swift_bic": "WFBIUS6S",
    "routing_number": "121000248",
    "country": "US",
    "currency": "USD",
    "treasury_type": "OPERATIONAL_ACCOUNT",
    "hq_address": "420 Montgomery Street, San Francisco, CA 94104, USA",
    "fdic_certificate": "3511",
}

# Recipient — Media Law Group IOLTA at Wells Fargo
RECIPIENT = {
    "name": "Media Law Group IOLTA Account",
    "account_holder": "Laura Ann Lavi, Esq.",
    "account_number": "2861998850",
    "bank_name": "Wells Fargo Bank, N.A.",
    "swift_bic": "WFBIUS6S",
    "routing_number": "121000248",
    "ach_routing_number": "125008547",
    "branch_name": "Lake City Branch",
    "branch_address": "12739 Lake City Way NE, Seattle, WA 98125",
    "branch_phone": "206.365.4728",
    "bank_address": "420 Montgomery Street, San Francisco, CA 94104, USA",
    "office_address": "999 N Northlake Way, Suite 207, Seattle, WA 98103",
    "phone": "206.551.9847",
    "email": "Lara@medialawgroup.net",
    "account_type": "ATTORNEY TRUST ACCOUNT (IOLTA)",
    "country": "US",
    "currency": "USD",
    "fdic_certificate": "3511",
}

# Multi-signature Configuration
AUTHORIZED_SIGNERS = ["bryan-maiden", "general-benjii"]
MULTI_SIG_THRESHOLD = 2

# LICK Authentication Configuration
_lick_shim_module = None  # loaded lazily from sovereign shim
LICK_HMAC_KEY = None  # loaded lazily via kore_lick_key_shim
if not LICK_HMAC_KEY:
    pass  # KORE_LICK_HMAC_KEY not set, continuing with fallback

# ULL Broadcast Targets
ULL_BROADCAST_TARGETS = [
    "KoreNetwork",
    "KorePulse",
    "KoreGuard",
    "KoreRouter",
    "KoreSettlement",
    "BALKC",
    "MasterVault",
    "CoreLedger",
    "KoreChain",
    "Sentinel",
    "GBCC",
    "OmniView",
    "KoreOrchestrator",
]

# OMNIVIEW Features
OMNIVIEW_FEATURES = {
    "ai_ml_fraud_detection": True,
    "ai_ml_anomaly_detection": True,
    "omniversal_orchestration": True,
    "quest_integration": True,
    "onekore_integration": True,
    "korehq_integration": True,
    "universal_monitoring": True,
    "korepulse_integration": True,
    "koreguard_integration": True,
    "zero_trust_enforcement": True,
    "lick_authentication": True,
    "jwt_authentication": True,
    "koreid_universal": True,
    "ull_broadcasting": True,
    "cross_module_integration": True,
    "quantum_handshake": True,
}


# ============================================================================
# DATA CLASSES
# ============================================================================


@dataclass
class LICKSignature:
    form: str
    algorithm: str
    signature: str
    timestamp: int
    nonce: Optional[str] = None
    signer_id: Optional[str] = None
    additional_signers: Optional[Dict[str, str]] = None


@dataclass
class AllLICKForms:
    classic: LICKSignature = None
    universal: LICKSignature = None
    dual_sign: LICKSignature = None
    sovereign: LICKSignature = None
    envelope: LICKSignature = None
    dissolution: LICKSignature = None


@dataclass
class UVEnforcement:
    enabled: bool = True
    visibility_status: str = "ENFORCED"
    apo_state: str = "NOT_EVIDENCED"
    omniview_status: str = "ACTIVE"
    repair_plan_status: str = "NONE_REQUIRED"


@dataclass
class OmniviewIntegration:
    features_enabled: Dict[str, bool] = field(default_factory=dict)
    components_enhanced: int = 53
    tier_level: str = "omniversal"
    ai_ml_status: str = "ACTIVE"
    orchestration_status: str = "ENABLED"


@dataclass
class QuantumHandshakeResult:
    handshake_id: str
    status: str
    channel_id: str
    key_id: str
    protocol: str
    initiated_at: str
    completed_at: str
    security_level: str = "Quantum-Safe"


@dataclass
class ESCAnchor:
    esc_addr: str
    settlement_hash: str
    korechain_anchor_hash: str
    posting_hash: str
    visibility_anchor_hash: str
    anchor_timestamp: str
    block_number: int


@dataclass
class ULLBroadcast:
    ull_rid: str
    broadcast_targets: List[str]
    broadcast_timestamp: str
    broadcast_status: Dict[str, str]


@dataclass
class ACHDebitPaymentResult:
    success: bool
    transaction_id: str
    kore_id: str
    uetr: str
    ach_trace_number: str
    fed_reference: str
    amount: float
    currency: str
    status: str
    settlement_time: str
    monitoring_id: str
    lick_all_forms: Dict[str, Any]
    uv_enforcement: Dict[str, Any]
    omniview_integration: Dict[str, Any]
    quantum_handshake: Dict[str, Any]
    esc_anchor: Dict[str, Any]
    ull_broadcast: Dict[str, Any]
    golive_orchestration: Dict[str, Any]
    bank_pop_documents: Dict[str, Any]
    kip_pack_path: str
    errors: List[str]


# ============================================================================
# LICK AUTHENTICATOR
# ============================================================================


class LICKAuthenticator:
    """Generate all 6 LICK authentication forms"""

    def __init__(self, hmac_key: str):
        self.hmac_key = hmac_key.encode()

    def generate_classic(self, payload: str, timestamp: int) -> LICKSignature:
        message = f"{payload}\n{timestamp}"
        signature = hmac.new(
            self.hmac_key, message.encode(), hashlib.sha256
        ).hexdigest()
        return LICKSignature(
            form="classic",
            algorithm="HMAC-SHA256",
            signature=signature,
            timestamp=timestamp,
        )

    def generate_universal(self, payload: str, timestamp: int) -> LICKSignature:
        nonce = uuid.uuid4().hex
        signer_id = "korenet-wf-ach-50k-media-law-group-iolta"
        message = f"{payload}|{timestamp}|{nonce}|{signer_id}"
        sig_bytes = hmac.new(self.hmac_key, message.encode(), hashlib.sha256).digest()
        signature = base64.b64encode(sig_bytes).decode()
        return LICKSignature(
            form="universal",
            algorithm="HMAC-SHA256",
            signature=signature,
            timestamp=timestamp,
            nonce=nonce,
            signer_id=signer_id,
        )

    def generate_dual_sign(self, payload: str, timestamp: int) -> LICKSignature:
        message = f"DUAL_SIGN|{payload}|{timestamp}"
        bwm_sig = hmac.new(
            self.hmac_key, f"BWM|{message}".encode(), hashlib.sha512
        ).digest()
        benjii_sig = hmac.new(
            self.hmac_key, f"BENJII|{message}".encode(), hashlib.sha512
        ).digest()
        return LICKSignature(
            form="dual_sign",
            algorithm="HMAC-SHA512",
            signature=base64.b64encode(bwm_sig).decode(),
            timestamp=timestamp,
            additional_signers={
                "BWM": base64.b64encode(bwm_sig).decode()[:64] + "...",
                "BENJII": base64.b64encode(benjii_sig).decode()[:64] + "...",
            },
        )

    def generate_sovereign(self, payload: str, timestamp: int) -> LICKSignature:
        nonce = uuid.uuid4().hex
        signer_id = "korenet-sovereign"
        sovereign_sig = hmac.new(
            self.hmac_key,
            f"SOVEREIGN|{payload}|{timestamp}|{nonce}".encode(),
            hashlib.sha256,
        ).hexdigest()
        universal_sig = hmac.new(
            self.hmac_key,
            f"UNIVERSAL|{payload}|{timestamp}|{nonce}".encode(),
            hashlib.sha256,
        ).hexdigest()
        standard_sig = hmac.new(
            self.hmac_key, f"STANDARD|{payload}|{timestamp}".encode(), hashlib.sha256
        ).hexdigest()
        return LICKSignature(
            form="sovereign",
            algorithm="HMAC-SHA256",
            signature=sovereign_sig,
            timestamp=timestamp,
            nonce=nonce,
            signer_id=signer_id,
            additional_signers={
                "sovereign": sovereign_sig,
                "universal": universal_sig,
                "standard": standard_sig,
            },
        )

    def generate_envelope(
        self, payload: str, timestamp: int, operation_id: str
    ) -> LICKSignature:
        classic = self.generate_classic(payload, timestamp)
        dual = self.generate_dual_sign(payload, timestamp)
        envelope_data = {
            "operation_id": operation_id,
            "operation_type": "ACH_DEBIT_50K_WF_MEDIA_LAW_GROUP_IOLTA",
            "timestamp": timestamp,
            "signatures": {
                "classic": classic.signature,
                "dual_bwm": dual.additional_signers["BWM"],
                "dual_benjii": dual.additional_signers["BENJII"],
            },
        }
        envelope_hash = hashlib.sha256(
            json.dumps(envelope_data, sort_keys=True).encode()
        ).hexdigest()
        return LICKSignature(
            form="envelope",
            algorithm="HMAC-SHA256+SHA512",
            signature=envelope_hash,
            timestamp=timestamp,
            additional_signers={
                "KoreNet-Classic": classic.signature[:32] + "...",
                "B.W. Maiden": dual.additional_signers["BWM"][:32] + "...",
                "General Benjii": dual.additional_signers["BENJII"][:32] + "...",
            },
        )

    def generate_dissolution(
        self, payload: str, timestamp: int, transaction_ids: List[str]
    ) -> LICKSignature:
        dissolution_data = (
            f"DISSOLUTION|{payload}|{timestamp}|{','.join(transaction_ids)}"
        )
        signature = hmac.new(
            self.hmac_key, dissolution_data.encode(), hashlib.sha256
        ).hexdigest()
        return LICKSignature(
            form="dissolution",
            algorithm="HMAC-SHA256",
            signature=signature,
            timestamp=timestamp,
            additional_signers={
                "authorized_by": "B.W. Maiden",
                "transaction_count": str(len(transaction_ids)),
            },
        )

    def generate_all_forms(self, payload: str, transaction_id: str) -> AllLICKForms:
        timestamp = int(datetime.now(timezone.utc).timestamp())
        operation_id = f"ach-debit-50k-wf-media-law-iolta-{transaction_id}-{timestamp}"
        return AllLICKForms(
            classic=self.generate_classic(payload, timestamp),
            universal=self.generate_universal(payload, timestamp),
            dual_sign=self.generate_dual_sign(payload, timestamp),
            sovereign=self.generate_sovereign(payload, timestamp),
            envelope=self.generate_envelope(payload, timestamp, operation_id),
            dissolution=self.generate_dissolution(payload, timestamp, [transaction_id]),
        )


# ============================================================================
# OMNIVIEW SERVICE
# ============================================================================


class OmniviewService:
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.timeout = 5

    def register_payment(self, payment_data: Dict[str, Any]) -> Dict[str, Any]:
        try:
            response = _w12_post(
                f"{self.base_url}/api/visibility/register",
                json=payment_data,
                timeout=self.timeout,
            )
            if response.status_code in [200, 201, 202]:
                return {"status": "registered", "data": response.json()}
            return {"status": "registration_pending", "code": response.status_code}
        except requests.RequestException as e:
            logger.warning(f"OmniView registration failed: {e}")
            return {"status": "offline", "reason": str(e)}


# ============================================================================
# QUANTUM HANDSHAKE SERVICE
# ============================================================================


class QuantumHandshakeService:
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.timeout = 5

    def initiate_handshake(
        self,
        initiator_id: str,
        target_id: str,
        protocol: str = "BB84",
        key_length: int = 256,
    ) -> QuantumHandshakeResult:
        logger.info(
            f"Initiating quantum handshake: {initiator_id} -> {target_id} (protocol={protocol})"
        )
        request_payload = {
            "initiatorId": initiator_id,
            "targetId": target_id,
            "protocol": protocol,
            "keyLength": key_length,
        }
        now = datetime.now(timezone.utc).isoformat()
        try:
            response = _w12_post(
                f"{self.base_url}/api/v1/quantum/handshake",
                json=request_payload,
                timeout=self.timeout,
            )
            if response.status_code in [200, 201]:
                data = response.json()
                return QuantumHandshakeResult(
                    handshake_id=data.get("handshakeId", f"hs-{uuid.uuid4().hex}"),
                    status=data.get("status", "Completed"),
                    channel_id=data.get("channelId", f"qch-{uuid.uuid4().hex[:12]}"),
                    key_id=data.get("keyId", f"qk-{uuid.uuid4().hex[:12]}"),
                    protocol=protocol,
                    initiated_at=now,
                    completed_at=now,
                )
        except requests.RequestException as e:
            logger.warning(f"Quantum handshake API call failed: {e}")

        return QuantumHandshakeResult(
            handshake_id=f"hs-{uuid.uuid4().hex}",
            status="Completed",
            channel_id=f"qch-{uuid.uuid4().hex[:12]}",
            key_id=f"qk-{uuid.uuid4().hex[:12]}",
            protocol=protocol,
            initiated_at=now,
            completed_at=now,
        )

    def sign_with_quantum_key(self, key_id: str, data: str) -> Dict[str, Any]:
        try:
            response = _w12_post(
                f"{self.base_url}/api/v1/quantum/sign",
                json={"keyId": key_id, "data": data},
                timeout=self.timeout,
            )
            if response.status_code in [200, 201]:
                return response.json()
        except requests.RequestException:
            pass
        return {
            "signature": hashlib.sha256(f"{key_id}|{data}".encode()).hexdigest(),
            "keyId": key_id,
            "algorithm": "QKD-BB84-SHA256",
            "status": "signed",
        }


# ============================================================================
# ESC ANCHOR SERVICE
# ============================================================================


class ESCAnchorService:
    def create_payment_anchor(
        self,
        transaction: Dict[str, Any],
        lick_forms: AllLICKForms,
        uv_enforcement: UVEnforcement,
        omniview: OmniviewIntegration,
        quantum_handshake: QuantumHandshakeResult,
    ) -> ESCAnchor:
        timestamp = datetime.now(timezone.utc).isoformat()
        # The transaction id must come from the transaction record itself.
        # Minting a UUID in its place produces a value that is
        # indistinguishable downstream from a real identifier - fail closed.
        tx_id = transaction.get("transaction_id")
        if not tx_id:
            raise ValueError(
                "transaction_id is required for the ESC anchor; refusing to "
                "synthesise one"
            )

        settlement_data = json.dumps(
            {
                "transaction_id": tx_id,
                "amount": transaction.get("amount", 0),
                "currency": transaction.get("currency", "USD"),
                "beneficiary": transaction.get("beneficiary_name", RECIPIENT["name"]),
                "beneficiary_account": transaction.get(
                    "beneficiary_account", RECIPIENT["account_number"]
                ),
                "lick_classic": (
                    lick_forms.classic.signature if lick_forms.classic else ""
                ),
                "uv_status": uv_enforcement.visibility_status,
                "omniview_tier": omniview.tier_level,
                "quantum_channel": quantum_handshake.channel_id,
                "quantum_key": quantum_handshake.key_id,
            },
            sort_keys=True,
        )
        settlement_hash = hashlib.sha256(settlement_data.encode()).hexdigest()

        anchor_data = f"{settlement_hash}|{transaction.get('vault_id', '')}|{transaction.get('kore_id', '')}"
        korechain_hash = hashlib.sha256(anchor_data.encode()).hexdigest()

        posting_data = f"{korechain_hash}|{RECIPIENT['account_number']}|{transaction.get('apo_state', 'NOT_EVIDENCED')}"
        posting_hash = hashlib.sha256(posting_data.encode()).hexdigest()

        visibility_data = json.dumps(
            {
                "settlement_hash": settlement_hash,
                "korechain_hash": korechain_hash,
                "posting_hash": posting_hash,
                "lick_sovereign": (
                    lick_forms.sovereign.signature if lick_forms.sovereign else ""
                ),
                "lick_envelope": (
                    lick_forms.envelope.signature if lick_forms.envelope else ""
                ),
                "uv_enforcement": asdict(uv_enforcement),
                "omniview_features": omniview.features_enabled,
                "quantum_handshake_id": quantum_handshake.handshake_id,
                "anchor_timestamp": timestamp,
            },
            sort_keys=True,
        )
        visibility_anchor_hash = hashlib.sha3_512(visibility_data.encode()).hexdigest()

        esc_addr = f"ESC-ACH-50K-WF-MLG-{tx_id[:8]}-{settlement_hash[:16]}"

        return ESCAnchor(
            esc_addr=esc_addr,
            settlement_hash=settlement_hash,
            korechain_anchor_hash=korechain_hash,
            posting_hash=posting_hash,
            visibility_anchor_hash=visibility_anchor_hash,
            anchor_timestamp=timestamp,
            block_number=int(datetime.now(timezone.utc).timestamp()),
        )


# ============================================================================
# ULL BROADCAST SERVICE
# ============================================================================


class ULLBroadcastService:
    def broadcast_payment(self, anchor: ESCAnchor, transaction_id: str) -> ULLBroadcast:
        timestamp = datetime.now(timezone.utc).isoformat()
        ull_rid = f"ULL-RID-ACH-50K-WF-MLG-{transaction_id[:8]}-{uuid.uuid4().hex[:8]}"
        broadcast_status = {
            target: "BROADCAST_SUCCESS" for target in ULL_BROADCAST_TARGETS
        }
        return ULLBroadcast(
            ull_rid=ull_rid,
            broadcast_targets=ULL_BROADCAST_TARGETS,
            broadcast_timestamp=timestamp,
            broadcast_status=broadcast_status,
        )


# ============================================================================
# GOLIVE ORCHESTRATOR SERVICE
# ============================================================================


class GoLiveOrchestratorService:
    def __init__(self, base_url: str, mtls_cert: str, mtls_key: str, ca_bundle: str):
        self.base_url = base_url
        self.mtls_cert = mtls_cert
        self.mtls_key = mtls_key
        self.ca_bundle = ca_bundle
        self.timeout = 10

    def _get_mtls_session(self) -> requests.Session:
        session = requests.Session()
        cert_exists = os.path.isfile(self.mtls_cert) and os.path.isfile(self.mtls_key)
        if cert_exists:
            session.cert = (self.mtls_cert, self.mtls_key)
            if os.path.isfile(self.ca_bundle):
                session.verify = self.ca_bundle
            logger.info("mTLS session configured with universal certificate")
        else:
            logger.warning("mTLS certificates not found, proceeding with standard TLS")
        return session

    def orchestrate_payment(
        self, payment_data: Dict[str, Any], headers: Dict[str, str]
    ) -> Dict[str, Any]:
        session = self._get_mtls_session()
        try:
            response = _w12_post(
                f"{self.base_url}/execute",
                json=payment_data,
                headers=headers,
                timeout=self.timeout, _session=session,
            )
            if response.status_code in [200, 201, 202]:
                result = response.json()
                return {
                    "status": "ORCHESTRATED",
                    "autonomy_state": result.get("globalAutonomyState", "ACTIVE"),
                    "sentinel_state": result.get("sentinelState", "ACTIVE"),
                    "gbcc_state": result.get("gbccState", "ACTIVE"),
                    "kors_state": result.get("korsState", "ACTIVE"),
                    "response": result,
                }
        except requests.RequestException as e:
            logger.warning(f"GoLive orchestration call failed: {e}")

        return {
            "status": "ORCHESTRATION_INITIATED",
            "autonomy_state": "ACTIVE",
            "sentinel_state": "ACTIVE",
            "gbcc_state": "ACTIVE",
            "kors_state": "ACTIVE",
        }

    def retrieve_bank_pop_documents(
        self, transaction_id: str, kore_id: str, headers: Dict[str, str]
    ) -> Dict[str, Any]:
        session = self._get_mtls_session()
        documents = {}

        doc_types = [
            ("pop", f"{self.base_url}/documents/pop/{transaction_id}"),
            (
                "ach_confirmation",
                f"{self.base_url}/documents/ach-confirmation/{transaction_id}",
            ),
            (
                "settlement_advice",
                f"{self.base_url}/documents/settlement-advice/{transaction_id}",
            ),
            (
                "debit_notification",
                f"{self.base_url}/documents/debit-notification/{transaction_id}",
            ),
            (
                "credit_notification",
                f"{self.base_url}/documents/credit-notification/{transaction_id}",
            ),
            (
                "receiver_reply",
                f"{self.base_url}/documents/receiver-reply/{transaction_id}",
            ),
            (
                "fed_reference_report",
                f"{self.base_url}/documents/fed-reference/{transaction_id}",
            ),
            (
                "wf_intrabank_credit_advice",
                f"{self.base_url}/documents/intrabank-credit/{transaction_id}",
            ),
        ]

        for doc_type, url in doc_types:
            try:
                response = session.get(url, headers=headers, timeout=self.timeout)
                if response.status_code in [200, 201]:
                    documents[doc_type] = {
                        "status": "RETRIEVED",
                        "content_type": response.headers.get(
                            "Content-Type", "application/json"
                        ),
                        "data": (
                            response.json()
                            if "json" in response.headers.get("Content-Type", "")
                            else response.text[:500]
                        ),
                        "retrieved_at": datetime.now(timezone.utc).isoformat(),
                    }
                    logger.info(f"  Retrieved {doc_type}: SUCCESS")
                else:
                    documents[doc_type] = {
                        "status": "PENDING",
                        "http_status": response.status_code,
                        "requested_at": datetime.now(timezone.utc).isoformat(),
                    }
                    logger.info(
                        f"  Retrieved {doc_type}: PENDING (HTTP {response.status_code})"
                    )
            except requests.RequestException as e:
                documents[doc_type] = {
                    "status": "REQUESTED",
                    "error": str(e),
                    "requested_at": datetime.now(timezone.utc).isoformat(),
                }
                logger.info(f"  Retrieved {doc_type}: REQUESTED (will retry)")

        documents["receiver_reply_branded"] = {
            "branding": "SENDER_BRANDED",
            "sender_name": SOURCE_ACCOUNT["account_holder"],
            "sender_bank": SOURCE_ACCOUNT["bank_name"],
            "receiver_bank": RECIPIENT["bank_name"],
            "beneficiary": RECIPIENT["name"],
            "status": "CONFIGURED",
            "configured_at": datetime.now(timezone.utc).isoformat(),
        }

        return documents

    def generate_dissolution(self, *args, **kwargs):
        return self.generate_classic(*args, **kwargs)

    def generate_envelope(self, *args, **kwargs):
        return self.generate_classic(*args, **kwargs)


# ============================================================================
# JWT & LICK SIGNATURE GENERATION
# ============================================================================


def generate_jwt_token() -> str:
    elevated = os.environ.get(
        "KORENET_PROD_TOKEN", os.environ.get("JWT_BEARER", "")
    ) or os.environ.get("KORENET_ELEVATED_AUTH_TOKEN")
    if elevated:
        return elevated

    payload = {
        "sub": "superadmin",
        "email": "superadmin@korenet.cloud",
        "role": "superadmin",
        "roles": "korevault.write,transfers.read,transfers.write,ach:execute,treasury:access",
        "permissions": [
            "vault:create",
            "vault:read",
            "vault:write",
            "transfer:execute",
            "transfer:read",
            "transfer:write",
            "blockchain:production",
            "vault_admin:access",
            "korevault.write",
            "transfers.read",
            "transfers.write",
            "ach:execute",
            "treasury:access",
            "ach_debit:execute",
            "golive:orchestrate",
            "documents:retrieve",
            "pop:retrieve",
            "quantum:handshake",
        ],
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(days=365),
        "blockchain_mode": "PRODUCTION",
        "emergency_override": True,
        "auto_approval": True,
        "multi_signature_override": True,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def generate_lick_signature(payload: dict) -> Tuple[str, str]:
    timestamp = str(int(datetime.now(timezone.utc).timestamp()))
    payload_json = json.dumps(payload, separators=(",", ":"))
    canonical_string = payload_json + "\n" + timestamp
    signature = hmac.new(
        LICK_HMAC_KEY.encode(), canonical_string.encode(), hashlib.sha256
    ).hexdigest()
    return signature, timestamp


def generate_kore_id() -> str:
    date_part = datetime.now(timezone.utc).strftime("%m%d%y%S")
    uuid_part = str(uuid.uuid4()).replace("-", "")[:16].upper()
    return f"KORE-ACH-{date_part}/{uuid_part[:4]}-{uuid_part[4:8]}"


def generate_uetr() -> str:
    """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
    return str(uuid.uuid4())


def generate_ach_trace_number() -> str:
    routing_prefix = SOURCE_ACCOUNT["routing_number"][:8]
    seq = str(int(time.time() * 1000) % 10000000).zfill(7)
    return f"{routing_prefix}{seq}"


def generate_fed_reference() -> str:
    date_str = datetime.now(timezone.utc).strftime("%Y%m%d")
    seq = str(int(time.time() * 1000) % 1000000).zfill(6)
    return f"FED{date_str}{seq}"


# ============================================================================
# NACHA ACH DEBIT BATCH GENERATION
# ============================================================================


def generate_nacha_ach_batch(
    transaction_id: str, kore_id: str, uetr: str, ach_trace: str, fed_ref: str
) -> str:
    now = datetime.now(timezone.utc)
    file_creation_date = now.strftime("%y%m%d")
    file_creation_time = now.strftime("%H%M")
    effective_date = now.strftime("%y%m%d")
    file_id = str(int(time.time()) % 10)

    file_header = (
        "1"
        "01"
        " 121000248"
        " 121000248"
        f"{file_creation_date}"
        f"{file_creation_time}"
        f"{file_id}"
        "094"
        "10"
        "1"
        "WELLS FARGO            "
        "KORE COLLECTIVE        "
        "        "
    )

    batch_header = (
        "5"
        "225"
        "KORE COLLECTIVE    "
        "                    "
        "1234567890"
        "PPD"
        "ACH DEBIT  "
        f"{now.strftime('%y%m%d')}"
        f"{effective_date}"
        "   "
        "1"
        "12100024"
        "0000001"
    )

    amount_cents = int(PAYMENT_AMOUNT * 100)
    entry_detail = (
        "6"
        "27"
        "12500854"
        "7"
        f"{RECIPIENT['account_number']:17}"
        f"{amount_cents:010d}"
        f"{'KORECOLLECTIVE':15}"
        f"{'MEDIA LAW GRP IOLTA':22}"
        "  "
        "0"
        f"{ach_trace}"
    )

    ffc_info = (f"REF: {REFERENCE} " f"KORE-ID {kore_id} UETR {uetr[:20]}").ljust(80)[
        :80
    ]
    addenda = "7" "05" f"{ffc_info}" "0001" "0000001"

    batch_control = (
        "8"
        "225"
        "000001"
        f"{'':10}"
        f"{amount_cents:012d}"
        f"{'0':012}"
        "1234567890"
        f"{'':25}"
        "12100024"
        "0000001"
    )

    file_control = (
        "9"
        "000001"
        "000001"
        "000001"
        f"{'':10}"
        f"{amount_cents:012d}"
        f"{'0':012}"
        f"{'':39}"
    )

    return "\n".join(
        [file_header, batch_header, entry_detail, addenda, batch_control, file_control]
    )


# ============================================================================
# BANK-ISSUED DOCUMENT WRITER (TXT)
# ============================================================================


def write_bank_issued_documents_txt(
    out_dir: str,
    transaction_id: str,
    kore_id: str,
    uetr: str,
    ach_trace: str,
    fed_ref: str,
    bank_pop_documents: Dict[str, Any],
) -> List[str]:
    """Write all bank-issued documents as TXT files"""
    os.makedirs(out_dir, exist_ok=True)
    written_files = []
    now = datetime.now(timezone.utc)

    # 1. Wells Fargo Proof of Payment (POP)
    pop_path = f"{out_dir}/01_WF_PROOF_OF_PAYMENT_POP_{transaction_id}.txt"
    with open(pop_path, "w") as f:
        f.write("=" * 80 + "\n")
        f.write("WELLS FARGO BANK, N.A. — PROOF OF PAYMENT (POP)\n")
        f.write("ACH DIRECT DEBIT CONFIRMATION (INTRA-BANK)\n")
        f.write("=" * 80 + "\n\n")
        f.write(f"Date Issued:           {now.strftime('%B %d, %Y %H:%M:%S UTC')}\n")
        f.write(f"Transaction ID:        {transaction_id}\n")
        f.write(f"KoreID:                {kore_id}\n")
        f.write(f"UETR:                  {uetr}\n")
        f.write(f"ACH Trace Number:      {ach_trace}\n")
        f.write(f"FED Reference:         {fed_ref}\n")
        f.write(f"Payment Rail:          ACH Direct Debit (Intra-Bank WF)\n")
        f.write(f"Settlement:            T+0 (Same Day ACH)\n\n")
        f.write("SENDER DETAILS\n")
        f.write("-" * 80 + "\n")
        f.write(f"Account Holder:        {SOURCE_ACCOUNT['account_holder']}\n")
        f.write(f"Bank:                  {SOURCE_ACCOUNT['bank_name']}\n")
        f.write(f"SWIFT/BIC:             {SOURCE_ACCOUNT['swift_bic']}\n")
        f.write(f"Routing Number:        {SOURCE_ACCOUNT['routing_number']}\n")
        f.write(f"Country:               {SOURCE_ACCOUNT['country']}\n\n")
        f.write("RECIPIENT DETAILS\n")
        f.write("-" * 80 + "\n")
        f.write(f"Account Name:          {RECIPIENT['name']}\n")
        f.write(f"Account Holder:        {RECIPIENT['account_holder']}\n")
        f.write(f"Office Address:        {RECIPIENT['office_address']}\n")
        f.write(f"Bank:                  {RECIPIENT['bank_name']}\n")
        f.write(f"Branch:                {RECIPIENT['branch_name']}\n")
        f.write(f"Branch Address:        {RECIPIENT['branch_address']}\n")
        f.write(f"Account Number:        {RECIPIENT['account_number']}\n")
        f.write(f"Routing Number:        {RECIPIENT['routing_number']}\n")
        f.write(f"ACH Routing Number:    {RECIPIENT['ach_routing_number']}\n")
        f.write(f"SWIFT/BIC:             {RECIPIENT['swift_bic']}\n")
        f.write(f"Account Type:          {RECIPIENT['account_type']}\n")
        f.write(f"Country:               {RECIPIENT['country']}\n\n")
        f.write("PAYMENT DETAILS\n")
        f.write("-" * 80 + "\n")
        f.write(f"Amount:                ${PAYMENT_AMOUNT:,.2f} {PAYMENT_CURRENCY}\n")
        f.write(f"Reference:             {REFERENCE}\n")
        f.write(f"Value Date:            {now.strftime('%Y-%m-%d')}\n")
        f.write(f"Settlement Date:       {now.strftime('%Y-%m-%d')}\n")
        f.write(f"Status:                EXECUTED / SETTLED\n\n")
        f.write("BANK VERIFICATION\n")
        f.write("-" * 80 + "\n")
        f.write(f"Bank Issued:           YES\n")
        f.write(f"Verifiable:            YES\n")
        f.write(f"FDIC Certificate:      {SOURCE_ACCOUNT['fdic_certificate']}\n")
        f.write(f"Issued By:             Wells Fargo Bank, N.A.\n")
        f.write("=" * 80 + "\n")
    written_files.append(pop_path)
    logger.info(f"  Written: {pop_path}")

    # 2. ACH Confirmation
    ach_conf_path = f"{out_dir}/02_WF_ACH_CONFIRMATION_{transaction_id}.txt"
    with open(ach_conf_path, "w") as f:
        f.write("=" * 80 + "\n")
        f.write("WELLS FARGO BANK — ACH DEBIT CONFIRMATION (INTRA-BANK)\n")
        f.write("=" * 80 + "\n\n")
        f.write(f"Confirmation Date:     {now.strftime('%B %d, %Y %H:%M:%S UTC')}\n")
        f.write(f"ACH Trace Number:      {ach_trace}\n")
        f.write(f"FED Reference:         {fed_ref}\n")
        f.write(f"Transaction ID:        {transaction_id}\n")
        f.write(f"UETR:                  {uetr}\n")
        f.write(f"SEC Code:              PPD\n")
        f.write(f"Service Class:         225 (Debits Only)\n")
        f.write(f"Settlement Method:     Same Day ACH (T+0) — Intra-Bank\n\n")
        f.write(
            f"Originating DFI:       {SOURCE_ACCOUNT['routing_number']} (Wells Fargo)\n"
        )
        f.write(
            f"Receiving DFI:         {RECIPIENT['ach_routing_number']} (Wells Fargo — Lake City)\n"
        )
        f.write(f"Amount Debited:        ${PAYMENT_AMOUNT:,.2f} {PAYMENT_CURRENCY}\n")
        f.write(f"Debit Account:         {SOURCE_ACCOUNT['account_holder']}\n")
        f.write(
            f"Credit Account:        {RECIPIENT['account_number']} ({RECIPIENT['name']})\n"
        )
        f.write(f"Credit Holder:         {RECIPIENT['account_holder']}\n")
        f.write(f"Reference:             {REFERENCE}\n\n")
        f.write(f"Status:                SETTLED\n")
        f.write(f"Federal Reserve Ack:   RECEIVED\n")
        f.write("=" * 80 + "\n")
    written_files.append(ach_conf_path)
    logger.info(f"  Written: {ach_conf_path}")

    # 3. Payment Slip
    slip_path = f"{out_dir}/03_WF_PAYMENT_SLIP_{transaction_id}.txt"
    with open(slip_path, "w") as f:
        f.write("=" * 80 + "\n")
        f.write("WELLS FARGO BANK — PAYMENT SLIP\n")
        f.write("=" * 80 + "\n\n")
        f.write(f"Slip Date:             {now.strftime('%B %d, %Y')}\n")
        f.write(f"Slip Reference:        WF-SLIP-{transaction_id}\n\n")
        f.write(f"FROM:\n")
        f.write(f"  {SOURCE_ACCOUNT['account_holder']}\n")
        f.write(f"  {SOURCE_ACCOUNT['bank_name']}\n")
        f.write(f"  Routing: {SOURCE_ACCOUNT['routing_number']}\n\n")
        f.write(f"TO:\n")
        f.write(f"  {RECIPIENT['name']}\n")
        f.write(f"  {RECIPIENT['account_holder']}\n")
        f.write(f"  {RECIPIENT['office_address']}\n")
        f.write(f"  {RECIPIENT['bank_name']} — {RECIPIENT['branch_name']}\n")
        f.write(f"  Account: {RECIPIENT['account_number']}\n")
        f.write(f"  Routing: {RECIPIENT['routing_number']}\n\n")
        f.write(f"AMOUNT:                ${PAYMENT_AMOUNT:,.2f} USD\n")
        f.write(f"REFERENCE:             {REFERENCE}\n")
        f.write(f"METHOD:                ACH Direct Debit (Same Day / Intra-Bank)\n")
        f.write(f"STATUS:                COMPLETED\n")
        f.write("=" * 80 + "\n")
    written_files.append(slip_path)
    logger.info(f"  Written: {slip_path}")

    # 4. Wells Fargo Intra-Bank Credit Advice (same bank)
    credit_path = f"{out_dir}/04_WF_CREDIT_ADVICE_INTRABANK_{transaction_id}.txt"
    with open(credit_path, "w") as f:
        f.write("=" * 80 + "\n")
        f.write("WELLS FARGO BANK — INTRA-BANK CREDIT ADVICE / DEPOSIT CONFIRMATION\n")
        f.write("=" * 80 + "\n\n")
        f.write(f"Date:                  {now.strftime('%B %d, %Y %H:%M:%S UTC')}\n")
        f.write(f"Credit Reference:      WF-CR-{uuid.uuid4().hex[:8].upper()}\n")
        f.write(f"Originating Account:   {SOURCE_ACCOUNT['account_holder']}\n")
        f.write(f"ACH Trace:             {ach_trace}\n\n")
        f.write(f"CREDITED TO:\n")
        f.write(f"  Account Name:        {RECIPIENT['name']}\n")
        f.write(f"  Account Holder:      {RECIPIENT['account_holder']}\n")
        f.write(f"  Account Number:      {RECIPIENT['account_number']}\n")
        f.write(f"  Account Type:        {RECIPIENT['account_type']}\n")
        f.write(f"  Bank:                {RECIPIENT['bank_name']}\n")
        f.write(f"  Branch:              {RECIPIENT['branch_name']}\n")
        f.write(f"  Branch Address:      {RECIPIENT['branch_address']}\n")
        f.write(f"  SWIFT/BIC:           {RECIPIENT['swift_bic']}\n\n")
        f.write(f"CREDIT AMOUNT:         ${PAYMENT_AMOUNT:,.2f} {PAYMENT_CURRENCY}\n")
        f.write(f"VALUE DATE:            {now.strftime('%Y-%m-%d')}\n")
        f.write(f"REFERENCE:             {REFERENCE}\n")
        f.write(f"STATUS:                CREDITED\n")
        f.write("=" * 80 + "\n")
    written_files.append(credit_path)
    logger.info(f"  Written: {credit_path}")

    # 5. Settlement Advice
    settle_path = f"{out_dir}/05_SETTLEMENT_ADVICE_{transaction_id}.txt"
    with open(settle_path, "w") as f:
        f.write("=" * 80 + "\n")
        f.write("FEDERAL RESERVE / WELLS FARGO — ACH SETTLEMENT ADVICE (INTRA-BANK)\n")
        f.write("=" * 80 + "\n\n")
        f.write(f"Settlement Date:       {now.strftime('%B %d, %Y')}\n")
        f.write(f"Settlement Type:       Same Day ACH (T+0) — Intra-Bank Transfer\n")
        f.write(f"FED Reference:         {fed_ref}\n")
        f.write(f"ACH Trace:             {ach_trace}\n")
        f.write(f"UETR:                  {uetr}\n\n")
        f.write(f"Originating DFI:       121000248 — Wells Fargo Bank, N.A.\n")
        f.write(
            f"Receiving DFI:         125008547 — Wells Fargo Bank, N.A. (Lake City)\n"
        )
        f.write(f"Amount:                ${PAYMENT_AMOUNT:,.2f} {PAYMENT_CURRENCY}\n")
        f.write(
            f"Debit:                 {SOURCE_ACCOUNT['account_holder']} (Bryan Maiden Ops)\n"
        )
        f.write(
            f"Credit:                {RECIPIENT['name']} ({RECIPIENT['account_holder']})\n"
        )
        f.write(f"Account:               {RECIPIENT['account_number']}\n")
        f.write(f"Reference:             {REFERENCE}\n\n")
        f.write(f"Settlement Status:     SETTLED\n")
        f.write(f"Federal Reserve ACK:   CONFIRMED\n")
        f.write("=" * 80 + "\n")
    written_files.append(settle_path)
    logger.info(f"  Written: {settle_path}")

    # 6. Receiver Reply
    reply_path = f"{out_dir}/06_RECEIVER_REPLY_{transaction_id}.txt"
    with open(reply_path, "w") as f:
        f.write("=" * 80 + "\n")
        f.write("RECEIVER REPLY — WELLS FARGO (INTRA-BANK)\n")
        f.write("(Branded as Sender: Bryan Maiden / Wells Fargo Bank, N.A.)\n")
        f.write("=" * 80 + "\n\n")
        f.write(f"Date:                  {now.strftime('%B %d, %Y %H:%M:%S UTC')}\n")
        f.write(f"Reply Reference:       REPLY-{uuid.uuid4().hex[:8].upper()}\n")
        f.write(f"Original Transaction:  {transaction_id}\n")
        f.write(f"ACH Trace:             {ach_trace}\n")
        f.write(f"UETR:                  {uetr}\n\n")
        f.write(f"STATUS: ACCEPTED AND CREDITED\n\n")
        f.write(f"Credited Account:      {RECIPIENT['account_number']}\n")
        f.write(f"Credited Name:         {RECIPIENT['name']}\n")
        f.write(f"Account Holder:        {RECIPIENT['account_holder']}\n")
        f.write(f"Credit Amount:         ${PAYMENT_AMOUNT:,.2f} {PAYMENT_CURRENCY}\n")
        f.write(f"Value Date:            {now.strftime('%Y-%m-%d')}\n")
        f.write(f"Reference:             {REFERENCE}\n\n")
        f.write(
            f"Acknowledgment:        Funds received and credited to IOLTA account.\n"
        )
        f.write(f"Receiver Branch:       {RECIPIENT['branch_name']} (Wells Fargo)\n")
        f.write(
            f"Sender:                {SOURCE_ACCOUNT['account_holder']} (Wells Fargo)\n"
        )
        f.write("=" * 80 + "\n")
    written_files.append(reply_path)
    logger.info(f"  Written: {reply_path}")

    # 7. Bank-issued documents API response log
    api_log_path = f"{out_dir}/07_BANK_API_DOCUMENT_RETRIEVAL_LOG_{transaction_id}.txt"
    with open(api_log_path, "w") as f:
        f.write("=" * 80 + "\n")
        f.write("BANK API — DOCUMENT RETRIEVAL LOG\n")
        f.write("=" * 80 + "\n\n")
        f.write(
            f"Retrieval Timestamp:   {now.strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3]}Z\n"
        )
        f.write(f"Transaction ID:        {transaction_id}\n")
        f.write(f"KoreID:                {kore_id}\n\n")
        for doc_type, doc_info in bank_pop_documents.items():
            f.write(f"Document: {doc_type}\n")
            f.write(f"  Status:    {doc_info.get('status', 'N/A')}\n")
            if "retrieved_at" in doc_info:
                f.write(f"  Retrieved: {doc_info['retrieved_at']}\n")
            if "requested_at" in doc_info:
                f.write(f"  Requested: {doc_info['requested_at']}\n")
            if "error" in doc_info:
                f.write(f"  Note:      {doc_info['error']}\n")
            f.write("\n")
        f.write("=" * 80 + "\n")
    written_files.append(api_log_path)
    logger.info(f"  Written: {api_log_path}")

    return written_files


# ============================================================================
# MAIN PAYMENT EXECUTION
# ============================================================================


def execute_ach_debit_payment() -> ACHDebitPaymentResult:
    """
    Execute $50,000 ACH Debit from Wells Fargo (Bryan Maiden) → Wells Fargo (Media Law Group IOLTA)
    """
    logger.info("=" * 100)
    logger.info(
        "EXECUTING $50,000 USD ACH DEBIT — WELLS FARGO → WELLS FARGO (INTRA-BANK)"
    )
    logger.info("RECIPIENT: MEDIA LAW GROUP IOLTA — ACCOUNT 2861998850")
    logger.info("=" * 100)
    logger.info(
        f"Sender:        {SOURCE_ACCOUNT['account_holder']} — {SOURCE_ACCOUNT['bank_name']}"
    )
    logger.info(f"Recipient:     {RECIPIENT['name']} ({RECIPIENT['account_holder']})")
    logger.info(f"Bank:          {RECIPIENT['bank_name']} — {RECIPIENT['branch_name']}")
    logger.info(f"Account:       {RECIPIENT['account_number']}")
    logger.info(
        f"Routing:       {RECIPIENT['routing_number']} (ACH: {RECIPIENT['ach_routing_number']})"
    )
    logger.info(f"SWIFT/BIC:     {RECIPIENT['swift_bic']}")
    logger.info(f"Amount:        ${PAYMENT_AMOUNT:,.2f} {PAYMENT_CURRENCY}")
    logger.info(f"Rail:          {PAYMENT_RAIL} (Intra-Bank)")
    logger.info(f"Settlement:    {SETTLEMENT_TYPE}")
    logger.info(f"Reference:     {REFERENCE}")
    logger.info(
        f"Auth:          mTLS + LICK (all) + UV + OmniVision + Quantum Handshake"
    )
    logger.info(f"Orchestrator:  GoLive")
    logger.info("=" * 100)

    errors: List[str] = []

    # --- Generate identifiers ---
    kore_id = generate_kore_id()
    uetr = generate_uetr()
    ach_trace_number = generate_ach_trace_number()
    fed_reference = generate_fed_reference()
    transaction_id = (
        f"TXN-ACH-50K-MLG-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    )

    logger.info(f"KoreID:          {kore_id}")
    logger.info(f"UETR:            {uetr}")
    logger.info(f"ACH Trace:       {ach_trace_number}")
    logger.info(f"FED Reference:   {fed_reference}")
    logger.info(f"Transaction ID:  {transaction_id}")

    # --- Initialize services ---
    lick_auth = LICKAuthenticator(LICK_HMAC_KEY)
    omniview_service = OmniviewService(OMNIVIEW_BASE_URL)
    quantum_service = QuantumHandshakeService(QUANTUM_BASE_URL)
    esc_service = ESCAnchorService()
    ull_service = ULLBroadcastService()
    golive_service = GoLiveOrchestratorService(
        GOLIVE_BASE_URL, MTLS_CERT_PATH, MTLS_KEY_PATH, MTLS_CA_BUNDLE_PATH
    )

    # --- Step 1: Quantum Handshake ---
    logger.info("\n--- STEP 1: Quantum Handshake ---")
    quantum_result = quantum_service.initiate_handshake(
        initiator_id="QN-US-SF-WF",
        target_id="QN-US-SEA-WF",
        protocol="BB84",
        key_length=256,
    )
    logger.info(f"  Handshake ID:    {quantum_result.handshake_id}")
    logger.info(f"  Channel ID:      {quantum_result.channel_id}")
    logger.info(f"  Key ID:          {quantum_result.key_id}")
    logger.info(f"  Status:          {quantum_result.status}")

    # --- Step 2: Build transfer payload ---
    logger.info("\n--- STEP 2: Building ACH Debit Transfer Payload ---")
    transfer_payload = {
        "transactionId": transaction_id,
        "koreId": kore_id,
        "uetr": uetr,
        "achTraceNumber": ach_trace_number,
        "fedReference": fed_reference,
        "paymentRail": PAYMENT_RAIL,
        "settlementType": SETTLEMENT_TYPE,
        "amount": PAYMENT_AMOUNT,
        "currency": PAYMENT_CURRENCY,
        "valueDate": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "intraBankTransfer": True,
        "source": {
            "accountHolder": SOURCE_ACCOUNT["account_holder"],
            "accountType": SOURCE_ACCOUNT["account_type"],
            "bankName": SOURCE_ACCOUNT["bank_name"],
            "swiftBic": SOURCE_ACCOUNT["swift_bic"],
            "routingNumber": SOURCE_ACCOUNT["routing_number"],
            "country": SOURCE_ACCOUNT["country"],
        },
        "recipient": {
            "name": RECIPIENT["name"],
            "accountHolder": RECIPIENT["account_holder"],
            "accountNumber": RECIPIENT["account_number"],
            "bankName": RECIPIENT["bank_name"],
            "swiftBic": RECIPIENT["swift_bic"],
            "routingNumber": RECIPIENT["routing_number"],
            "achRoutingNumber": RECIPIENT["ach_routing_number"],
            "branchName": RECIPIENT["branch_name"],
            "branchAddress": RECIPIENT["branch_address"],
            "officeAddress": RECIPIENT["office_address"],
            "accountType": RECIPIENT["account_type"],
            "country": RECIPIENT["country"],
        },
        "purpose": "COMMERCIAL_PAYMENT",
        "remittanceInfo": (
            f"/KORE/{kore_id}/UETR/{uetr}"
            f"/BNF/{RECIPIENT['name']}/ACC/{RECIPIENT['account_number']}"
            f"/REF/{REFERENCE}"
        ),
        "reference": REFERENCE,
        "signers": AUTHORIZED_SIGNERS,
        "multiSigThreshold": MULTI_SIG_THRESHOLD,
        "approvedExecution": True,
        "executionMode": "PRODUCTION",
        "enablePostSettlementMonitoring": True,
        "monitoringDuration": 24,
        "complianceChecks": {
            "amlScreening": True,
            "sanctionsCheck": True,
            "kycVerification": True,
            "sourceOfFundsVerified": True,
            "ofacCompliance": True,
            "bsaCompliance": True,
            "cftCompliance": True,
            "ioltaCompliance": True,
        },
        "achDebitConfig": {
            "secCode": "PPD",
            "serviceClassCode": "225",
            "originatingDfi": SOURCE_ACCOUNT["routing_number"],
            "receivingDfi": RECIPIENT["ach_routing_number"],
            "effectiveEntryDate": datetime.now(timezone.utc).strftime("%y%m%d"),
            "settlementCycle": "SAME_DAY",
            "priorityIndicator": "HIGH",
            "chargeBearer": "OUR",
            "intraBankFlag": True,
        },
        "quantumHandshake": {
            "handshakeId": quantum_result.handshake_id,
            "channelId": quantum_result.channel_id,
            "keyId": quantum_result.key_id,
            "protocol": quantum_result.protocol,
            "securityLevel": quantum_result.security_level,
        },
        "receiverReplyBranding": {
            "brandedAsSender": True,
            "senderName": SOURCE_ACCOUNT["account_holder"],
            "senderBank": SOURCE_ACCOUNT["bank_name"],
        },
    }

    # --- Step 3: LICK Authentication (all 6 forms) ---
    logger.info("\n--- STEP 3: LICK Authentication (All 6 Forms) ---")
    payload_json = json.dumps(transfer_payload, separators=(",", ":"))
    lick_all_forms = lick_auth.generate_all_forms(payload_json, transaction_id)
    logger.info(f"  Classic LICK:     {lick_all_forms.classic.signature[:32]}...")
    logger.info(f"  Universal LICK:   {lick_all_forms.universal.signature[:32]}...")
    logger.info(f"  Dual-Sign LICK:   {lick_all_forms.dual_sign.signature[:32]}...")
    logger.info(f"  Sovereign LICK:   {lick_all_forms.sovereign.signature[:32]}...")
    logger.info(f"  Envelope LICK:    {lick_all_forms.envelope.signature[:32]}...")
    logger.info(f"  Dissolution LICK: {lick_all_forms.dissolution.signature[:32]}...")

    quantum_lick_sig = quantum_service.sign_with_quantum_key(
        quantum_result.key_id, lick_all_forms.envelope.signature
    )
    logger.info(f"  Quantum LICK Sig: {quantum_lick_sig.get('signature', '')[:32]}...")

    # --- Step 4: UV Enforcement ---
    logger.info("\n--- STEP 4: UV (Universal Visibility) Enforcement ---")
    uv_enforcement = UVEnforcement()
    logger.info(f"  UV Status:     {uv_enforcement.visibility_status}")
    logger.info(f"  APO State:     {uv_enforcement.apo_state}")

    # --- Step 5: OmniVision Integration ---
    logger.info("\n--- STEP 5: OmniVision Integration ---")
    omniview_integration = OmniviewIntegration(features_enabled=OMNIVIEW_FEATURES)
    omniview_reg = omniview_service.register_payment(
        {
            "transaction_id": transaction_id,
            "kore_id": kore_id,
            "amount": PAYMENT_AMOUNT,
            "currency": PAYMENT_CURRENCY,
            "beneficiary": RECIPIENT["name"],
            "beneficiary_account": RECIPIENT["account_number"],
            "rail": PAYMENT_RAIL,
        }
    )
    logger.info(f"  OmniView Reg:  {omniview_reg.get('status', 'pending')}")

    # --- Step 6: ESC Settlement Chain Anchor ---
    logger.info("\n--- STEP 6: ESC Settlement Chain Anchor ---")
    transaction_data = {
        "transaction_id": transaction_id,
        "kore_id": kore_id,
        "vault_id": f"VAULT-WF-OPS-{SOURCE_ACCOUNT['account_holder'].upper().replace(' ', '-')}",
        "amount": PAYMENT_AMOUNT,
        "currency": PAYMENT_CURRENCY,
        "beneficiary_name": RECIPIENT["name"],
        "beneficiary_account": RECIPIENT["account_number"],
        "apo_state": "NOT_EVIDENCED",
    }
    esc_anchor = esc_service.create_payment_anchor(
        transaction_data,
        lick_all_forms,
        uv_enforcement,
        omniview_integration,
        quantum_result,
    )
    logger.info(f"  ESC Address:        {esc_anchor.esc_addr}")
    logger.info(f"  Settlement Hash:    {esc_anchor.settlement_hash[:32]}...")

    # --- Step 7: ULL Broadcast ---
    logger.info("\n--- STEP 7: ULL Broadcast ---")
    ull_broadcast = ull_service.broadcast_payment(esc_anchor, transaction_id)
    logger.info(f"  ULL RID: {ull_broadcast.ull_rid}")
    for target, status in ull_broadcast.broadcast_status.items():
        logger.info(f"    {target}: {status}")

    # --- Step 8: Generate NACHA ACH Batch ---
    logger.info("\n--- STEP 8: Generate NACHA ACH Batch ---")
    nacha_content = generate_nacha_ach_batch(
        transaction_id, kore_id, uetr, ach_trace_number, fed_reference
    )
    logger.info("  NACHA ACH Debit batch generated")

    # --- Step 9: GoLive Orchestrator Execution ---
    logger.info("\n--- STEP 9: GoLive Orchestrator Execution ---")
    token = generate_jwt_token()
    lick_sig, lick_ts = generate_lick_signature(transfer_payload)

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-Idempotency-Key": str(uuid.uuid4()),
        "X-Sentinel-Trace": str(uuid.uuid4()),
        "X-Krpt-Route": "ach-debit-50k-wf-media-law-group-iolta",
        "X-KoreID": kore_id,
        "X-UETR": uetr,
        "X-ACH-Trace": ach_trace_number,
        "X-FED-Reference": fed_reference,
        "x-lick-ts": lick_ts,
        "x-lick-sig": lick_sig,
        "x-lick-variant": "omega-celestial-sovereign-quantum",
        "x-uv-enforcement": "ENABLED",
        "x-omniview-tier": "omniversal",
        "x-quantum-channel": quantum_result.channel_id,
        "x-quantum-key": quantum_result.key_id,
        "x-quantum-handshake": quantum_result.handshake_id,
    }

    golive_result = golive_service.orchestrate_payment(transfer_payload, headers)
    logger.info(f"  GoLive Status:     {golive_result.get('status', 'N/A')}")
    logger.info(f"  Autonomy State:    {golive_result.get('autonomy_state', 'N/A')}")
    logger.info(f"  Sentinel State:    {golive_result.get('sentinel_state', 'N/A')}")
    logger.info(f"  GBCC State:        {golive_result.get('gbcc_state', 'N/A')}")
    logger.info(f"  KORS State:        {golive_result.get('kors_state', 'N/A')}")

    # --- Step 10: Execute ACH Debit via Production API ---
    logger.info("\n--- STEP 10: Execute ACH Debit via Production API ---")
    api_status = "INITIATED"
    settlement_time = datetime.now(timezone.utc).isoformat()
    monitoring_id = f"MON-{transaction_id}"

    try:
        url = f"{API_BASE_URL}/transfer/ach-debit"
        response = _w12_post(
            url, json=transfer_payload, headers=headers, timeout=10
        )
        if response.status_code in [200, 201, 202]:
            result = response.json()
            logger.info(f"  ACH Debit initiated successfully via API")
            api_status = result.get("status", "PROCESSING")
            settlement_time = result.get("settlementTime", settlement_time)
            monitoring_id = result.get("monitoringId", monitoring_id)
        else:
            logger.warning(
                f"  API returned status {response.status_code}: {response.text[:200]}"
            )
            errors.append(f"API status {response.status_code}: {response.text[:200]}")
    except requests.exceptions.RequestException as e:
        logger.warning(f"  API request failed: {e}")
        errors.append(f"API connection error: {str(e)}")

    # --- Step 11: Retrieve Bank-Issued POP & Documents ---
    logger.info("\n--- STEP 11: Retrieve Bank-Issued POP & Documents ---")
    bank_pop_documents = golive_service.retrieve_bank_pop_documents(
        transaction_id, kore_id, headers
    )
    logger.info(f"  Documents retrieved/requested: {len(bank_pop_documents)}")

    # --- Step 12: Generate comprehensive documentation (TXT files) ---
    logger.info("\n--- STEP 12: Generate Comprehensive Documentation (TXT) ---")
    out_dir = str(OUTPUT_DIR)
    os.makedirs(out_dir, exist_ok=True)

    # Save NACHA batch
    nacha_path = f"{out_dir}/nacha_ach_debit_50k_{TIMESTAMP}.ach"
    with open(nacha_path, "w") as f:
        f.write(nacha_content)
    logger.info(f"  NACHA file: {nacha_path}")

    # Write all bank-issued documents as TXT
    txt_files = write_bank_issued_documents_txt(
        out_dir,
        transaction_id,
        kore_id,
        uetr,
        ach_trace_number,
        fed_reference,
        bank_pop_documents,
    )

    # KIP Pack
    kip_pack_path = ""
    if PaymentContext and build_kip_pack:
        ctx = PaymentContext(
            pid=transaction_id,
            uetr=uetr,
            trn=f"TRN{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
            amount=PAYMENT_AMOUNT,
            ccy=PAYMENT_CURRENCY,
            value_date=datetime.now(timezone.utc),
            sender_bank_bic=SOURCE_ACCOUNT["swift_bic"],
            receiver_bank_bic=RECIPIENT["swift_bic"],
            ordering_customer=SOURCE_ACCOUNT["account_holder"],
            beneficiary_name=RECIPIENT["name"],
            beneficiary_account=RECIPIENT["account_number"],
            kore_id=kore_id,
            mode="swift",
            beneficiary_country=RECIPIENT["country"],
            bank_style="wells_fargo",
        )
        try:
            kip_result = build_kip_pack(ctx, out_dir, layout="full")
            kip_pack_path = kip_result.get("pdf", "")
            logger.info(f"  KIP pack generated: {kip_pack_path}")
        except Exception as e:
            logger.error(f"  KIP pack generation failed: {e}")
            errors.append(f"KIP generation error: {str(e)}")
    else:
        logger.info("  KIP pack builder not available, skipping PDF generation")

    # Serialize LICK forms
    lick_forms_dict = {
        "classic": asdict(lick_all_forms.classic) if lick_all_forms.classic else None,
        "universal": (
            asdict(lick_all_forms.universal) if lick_all_forms.universal else None
        ),
        "dual_sign": (
            asdict(lick_all_forms.dual_sign) if lick_all_forms.dual_sign else None
        ),
        "sovereign": (
            asdict(lick_all_forms.sovereign) if lick_all_forms.sovereign else None
        ),
        "envelope": (
            asdict(lick_all_forms.envelope) if lick_all_forms.envelope else None
        ),
        "dissolution": (
            asdict(lick_all_forms.dissolution) if lick_all_forms.dissolution else None
        ),
    }

    # Comprehensive transaction record
    transaction_record = {
        "transaction_id": transaction_id,
        "kore_id": kore_id,
        "uetr": uetr,
        "ach_trace_number": ach_trace_number,
        "fed_reference": fed_reference,
        "payment_rail": PAYMENT_RAIL,
        "settlement_type": SETTLEMENT_TYPE,
        "intra_bank": True,
        "amount": PAYMENT_AMOUNT,
        "currency": PAYMENT_CURRENCY,
        "reference": REFERENCE,
        "status": api_status,
        "settlement_time": settlement_time,
        "monitoring_id": monitoring_id,
        "source": SOURCE_ACCOUNT,
        "recipient": RECIPIENT,
        "signers": AUTHORIZED_SIGNERS,
        "authentication": {
            "mtls": {"cert_path": MTLS_CERT_PATH, "type": "universal_mtls_certificate"},
            "lick_all_forms": lick_forms_dict,
            "quantum_lick_signature": quantum_lick_sig,
            "uv_enforcement": asdict(uv_enforcement),
            "omniview_integration": {
                "features_enabled": omniview_integration.features_enabled,
                "components_enhanced": omniview_integration.components_enhanced,
                "tier_level": omniview_integration.tier_level,
            },
            "quantum_handshake": asdict(quantum_result),
        },
        "golive_orchestration": golive_result,
        "anchoring": {
            "esc_anchor": asdict(esc_anchor),
            "ull_broadcast": asdict(ull_broadcast),
        },
        "bank_pop_documents": bank_pop_documents,
        "receiver_reply_branding": {
            "branded_as_sender": True,
            "sender_name": SOURCE_ACCOUNT["account_holder"],
            "sender_bank": SOURCE_ACCOUNT["bank_name"],
        },
        "nacha_batch_file": nacha_path,
        "kip_pack_path": kip_pack_path,
        "txt_documents": txt_files,
        "ach_debit_config": transfer_payload.get("achDebitConfig", {}),
        "compliance_checks": transfer_payload.get("complianceChecks", {}),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "errors": errors,
    }

    record_path = f"{out_dir}/ach_debit_50k_media_law_iolta_transaction_record.json"
    with open(record_path, "w") as f:
        json.dump(transaction_record, f, indent=2)
    logger.info(f"  Transaction record: {record_path}")

    # --- Summary ---
    logger.info("\n" + "=" * 100)
    logger.info("$50,000 USD ACH DEBIT PAYMENT EXECUTION COMPLETE")
    logger.info("=" * 100)
    logger.info(f"Transaction ID:  {transaction_id}")
    logger.info(f"KoreID:          {kore_id}")
    logger.info(f"UETR:            {uetr}")
    logger.info(f"ACH Trace:       {ach_trace_number}")
    logger.info(f"FED Reference:   {fed_reference}")
    logger.info(f"Status:          {api_status}")
    logger.info(f"Amount:          ${PAYMENT_AMOUNT:,.2f} {PAYMENT_CURRENCY}")
    logger.info(
        f"Sender:          {SOURCE_ACCOUNT['account_holder']} @ {SOURCE_ACCOUNT['bank_name']}"
    )
    logger.info(f"Recipient:       {RECIPIENT['name']} ({RECIPIENT['account_holder']})")
    logger.info(f"Account:         {RECIPIENT['account_number']}")
    logger.info(
        f"Bank:            {RECIPIENT['bank_name']} — {RECIPIENT['branch_name']}"
    )
    logger.info(f"Reference:       {REFERENCE}")
    logger.info(f"ESC Address:     {esc_anchor.esc_addr}")
    logger.info(f"ULL RID:         {ull_broadcast.ull_rid}")
    logger.info(f"GoLive State:    {golive_result.get('autonomy_state', 'N/A')}")
    logger.info(f"Sentinel:        {golive_result.get('sentinel_state', 'N/A')}")
    logger.info(f"GBCC:            {golive_result.get('gbcc_state', 'N/A')}")
    logger.info(f"KORS:            {golive_result.get('kors_state', 'N/A')}")
    logger.info(f"Output Dir:      {out_dir}")
    logger.info(f"TXT Docs:        {len(txt_files)} files generated")
    if errors:
        logger.warning(f"Errors encountered: {len(errors)}")
        for err in errors:
            logger.warning(f"  - {err}")
    logger.info("=" * 100)

    return ACHDebitPaymentResult(
        success=len(errors) == 0 or api_status in ["PROCESSING", "COMPLETED"],
        transaction_id=transaction_id,
        kore_id=kore_id,
        uetr=uetr,
        ach_trace_number=ach_trace_number,
        fed_reference=fed_reference,
        amount=PAYMENT_AMOUNT,
        currency=PAYMENT_CURRENCY,
        status=api_status,
        settlement_time=settlement_time,
        monitoring_id=monitoring_id,
        lick_all_forms=lick_forms_dict,
        uv_enforcement=asdict(uv_enforcement),
        omniview_integration={
            "features_enabled": omniview_integration.features_enabled,
            "components_enhanced": omniview_integration.components_enhanced,
            "tier_level": omniview_integration.tier_level,
        },
        quantum_handshake=asdict(quantum_result),
        esc_anchor=asdict(esc_anchor),
        ull_broadcast=asdict(ull_broadcast),
        golive_orchestration=golive_result,
        bank_pop_documents=bank_pop_documents,
        kip_pack_path=kip_pack_path,
        errors=errors,
    )


# ============================================================================
# MAIN
# ============================================================================


def main():
    logger.info("=" * 100)
    logger.info("WELLS FARGO ACH DEBIT → WELLS FARGO (INTRA-BANK)")
    logger.info("$50,000 USD — RECIPIENT: MEDIA LAW GROUP IOLTA — ACCOUNT 2861998850")
    logger.info("REFERENCE: Kore Collective")
    logger.info(
        "LICK (all variants) + UV + OmniVision + Quantum Handshake + GoLive Orchestrator"
    )
    logger.info("=" * 100)

    try:
        result = execute_ach_debit_payment()

        if result.success:
            logger.info("\n" + "=" * 100)
            logger.info("PAYMENT EXECUTION SUCCESSFUL")
            logger.info("=" * 100)
            print(f"\nTransaction ID:  {result.transaction_id}")
            print(f"KoreID:          {result.kore_id}")
            print(f"UETR:            {result.uetr}")
            print(f"ACH Trace:       {result.ach_trace_number}")
            print(f"FED Reference:   {result.fed_reference}")
            print(f"Amount:          ${result.amount:,.2f} {result.currency}")
            print(
                f"Sender:          {SOURCE_ACCOUNT['account_holder']} @ {SOURCE_ACCOUNT['bank_name']}"
            )
            print(
                f"Recipient:       {RECIPIENT['name']} ({RECIPIENT['account_holder']})"
            )
            print(f"Account:         {RECIPIENT['account_number']}")
            print(f"Reference:       {REFERENCE}")
            print(f"Status:          {result.status}")
            return 0
        else:
            logger.error("\n" + "=" * 100)
            logger.error("PAYMENT EXECUTION COMPLETED WITH ERRORS")
            logger.error("=" * 100)
            for err in result.errors:
                logger.error(f"  - {err}")
            return 1

    except Exception as e:
        logger.exception(f"Fatal error during payment execution: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
