#!/usr/bin/env python3
"""
Omega Omega Prime Infinity UV - Dual Payment Execution via gRPC Fabric
======================================================================
Server-side execution with LICK HMAC authentication for:
1. R2,500,000 ZAR to DR LI STRYDOM at ABSA (4051895797) - T+0 Domestic
2. EUR 45,000 to Stefano Ravera at Revolut (IT94J0366901600659444437565) - T+0 International

Uses gRPC Fabric service with proper LICK signature (hex HMAC-SHA256).
"""

import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone

# Add proto path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "Fabric.Data/Protos"))

import grpc
import requests

from payments_pb2 import ExecuteTreasuryTransferRequest
from payments_pb2_grpc import PaymentsStub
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



# Configuration - Multiple endpoints to try
FABRIC_ENDPOINTS = [
    "fabric.korenet.cloud:443",
]

# Get credentials from environment
JWT_TOKEN = os.getenv("JWT_BEARER", "")
LICK_HMAC_SECRET = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()# Payment configurations
PAYMENT_1_ZAR = {
    "name": "Payment 1: R2.5M ZAR to DR LI STRYDOM",
    "from_vault_id": "INVESTEC-NOSTRO-MARJORIE-20B",
    "to_recipient_code": "ABSA-ZA",
    "account_holder": "DR LI STRYDOM",
    "account_number": "4051895797",
    "swift_bic": "ABSAZAJJ",
    "bank_name": "ABSA Bank Limited",
    "currency": "ZAR",
    "amount": 2500000.0,
    "reference": "OMEGA OMEGA PRIME INFINITY UV - DR LI STRYDOM T+0 Settlement",
    "payout_route": "sarb-samos->absa",
    "transfer_type": "NOSTRO_BANK_TRANSFER",
    "risk": "domestic",
}

PAYMENT_2_EUR = {
    "name": "Payment 2: EUR 45,000 to Stefano Ravera",
    "from_vault_id": "INVESTEC-NOSTRO-MARJORIE-20B",
    "to_recipient_code": "REVOLUT-IT",
    "account_holder": "Stefano Ravera",
    "account_number": "IT94J0366901600659444437565",  # IBAN
    "iban": "IT94J0366901600659444437565",
    "swift_bic": "REVOITM2",
    "bank_name": "Revolut Bank UAB",
    "bank_address": "Via Dante 7, 20123, Milano (MI), Italy",
    "correspondent_bic": "CHASDEFX",
    "currency": "EUR",
    "amount": 45000.0,
    "reference": "OMEGA OMEGA PRIME INFINITY UV - Stefano Ravera T+0 Settlement",
    "payout_route": "investec->chasdefx->revoitm2",
    "transfer_type": "SWIFT_SEPA_TRANSFER",
    "risk": "international",
}


def generate_lick_signature(body_json: str, timestamp: int, hmac_secret: str) -> str:
    """
    Generate LICK HMAC-SHA256 signature matching Fabric gRPC requirements.
    Canonical string: body_json + newline + timestamp
    Output: lowercase hex digest
    """
    secret_bytes = hmac_secret.encode("utf-8")
    canonical_string = f"{body_json}\n{timestamp}"

    signature = hmac.new(
        secret_bytes, canonical_string.encode("utf-8"), hashlib.sha256
    ).hexdigest()  # Lowercase hex as per runbook

    return signature


def create_grpc_channel(endpoint: str):
    """Create gRPC channel with TLS"""
    credentials = grpc.ssl_channel_credentials()
    channel = grpc.secure_channel(endpoint, credentials)
    return channel


def execute_payment_grpc(channel, payment_config: dict) -> dict:
    """Execute a single payment via gRPC Fabric with LICK authentication"""
    print(f"\n{'='*80}")
    print(f"EXECUTING: {payment_config['name']}")
    print(f"{'='*80}")

    stub = PaymentsStub(channel)

    # Generate identifiers
    kore_id = f"{datetime.now().strftime('%d%m%y%H')}/{uuid.uuid4().hex[:8]}"
    uetr = str(uuid.uuid4())

    # Build request
    request = ExecuteTreasuryTransferRequest(
        from_vault_id=payment_config["from_vault_id"],
        to_recipient_code=payment_config["to_recipient_code"],
        account_holder=payment_config["account_holder"],
        account_number=payment_config["account_number"],
        swift_bic=payment_config["swift_bic"],
        bank_name=payment_config["bank_name"],
        currency=payment_config["currency"],
        amount=payment_config["amount"],
        reference=payment_config.get("reference", ""),
        flash_settle=True,
        anchoring=True,
        source_bridge="investec-nostro",
        payout_route=payment_config["payout_route"],
        signers=["bryan-maiden", "general-benjii"],
        approved_execution=True,
        dry_run=False,
        transfer_type=payment_config["transfer_type"],
    )

    # Build canonical JSON for LICK signature
    timestamp = int(time.time())
    request_dict = {
        "from_vault_id": request.from_vault_id,
        "to_recipient_code": request.to_recipient_code,
        "account_holder": request.account_holder,
        "account_number": request.account_number,
        "swift_bic": request.swift_bic,
        "bank_name": request.bank_name,
        "currency": request.currency,
        "amount": request.amount,
        "reference": request.reference,
        "flash_settle": request.flash_settle,
        "anchoring": request.anchoring,
        "source_bridge": request.source_bridge,
        "payout_route": request.payout_route,
        "signers": list(request.signers),
        "approved_execution": request.approved_execution,
        "dry_run": request.dry_run,
        "transfer_type": request.transfer_type,
    }
    body_json = json.dumps(request_dict, separators=(",", ":"), sort_keys=True)

    # Generate LICK signature
    signature = generate_lick_signature(body_json, timestamp, LICK_HMAC_SECRET)

    print(f"Payment Details:")
    print(f"   Amount: {payment_config['currency']} {payment_config['amount']:,.2f}")
    print(f"   Beneficiary: {payment_config['account_holder']}")
    print(f"   Account: {payment_config['account_number']}")
    print(f"   Bank: {payment_config['bank_name']} ({payment_config['swift_bic']})")
    print(f"   Route: {payment_config['payout_route']}")
    print(f"   Risk: {payment_config['risk']}")
    print(f"   KoreID: {kore_id}")
    print(f"   UETR: {uetr}")
    print(f"\nLICK Authentication:")
    print(f"   Timestamp: {timestamp}")
    print(f"   Signature: {signature[:32]}...")

    # Build gRPC metadata
    metadata = [
        ("authorization", f"Bearer {JWT_TOKEN}"),
        ("x-lick-ts", str(timestamp)),
        ("x-lick-sig", signature),
        ("x-sentinel-trace", str(uuid.uuid4())),
        ("x-krpt-route", payment_config["payout_route"].split("->")[0]),
        ("idempotency_key", str(uuid.uuid4())),
        ("content-type", "application/grpc"),
    ]

    try:
        print(f"\nExecuting gRPC call...")
        response = _w12_grpc_call(
            lambda: stub.ExecuteTreasuryTransfer(request, metadata=metadata, timeout=120),
            "ExecuteTreasuryTransfer", "fabric-payments",
            {"request": _w12_request_dict(request)},
        )

        print(f"\nPayment Successful!")
        print(f"   Transfer ID: {response.transfer_id}")
        print(f"   Status: {response.status}")
        print(f"   KoreID: {response.kore_id}")
        print(f"   Provider Reference: {response.provider_reference}")

        return {
            "success": True,
            "payment": payment_config["name"],
            "transfer_id": response.transfer_id,
            "status": response.status,
            "kore_id": response.kore_id or kore_id,
            "uetr": uetr,
            "provider_reference": response.provider_reference,
            "mt103_base64": response.mt103_base64,
            "created_at": response.created_at,
            "completed_at": response.completed_at,
            "amount": payment_config["amount"],
            "currency": payment_config["currency"],
            "beneficiary": payment_config["account_holder"],
            "account": payment_config["account_number"],
            "bank": payment_config["bank_name"],
            "swift_bic": payment_config["swift_bic"],
            "risk": payment_config["risk"],
        }
    except grpc.RpcError as e:
        print(f"\nPayment Failed (gRPC Error)!")
        print(f"   Status Code: {e.code()}")
        print(f"   Details: {e.details()}")
        return {
            "success": False,
            "payment": payment_config["name"],
            "error": f"{e.code()}: {e.details()}",
            "kore_id": kore_id,
            "uetr": uetr,
            "amount": payment_config["amount"],
            "currency": payment_config["currency"],
            "beneficiary": payment_config["account_holder"],
            "account": payment_config["account_number"],
            "bank": payment_config["bank_name"],
            "swift_bic": payment_config["swift_bic"],
            "risk": payment_config["risk"],
        }
    except Exception as e:
        print(f"\nPayment Failed (Exception)!")
        print(f"   Error: {str(e)}")
        return {
            "success": False,
            "payment": payment_config["name"],
            "error": str(e),
            "kore_id": kore_id,
            "uetr": uetr,
            "amount": payment_config["amount"],
            "currency": payment_config["currency"],
            "beneficiary": payment_config["account_holder"],
            "account": payment_config["account_number"],
            "bank": payment_config["bank_name"],
            "swift_bic": payment_config["swift_bic"],
            "risk": payment_config["risk"],
        }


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
    """Execute dual payments via gRPC Fabric with LICK authentication"""
    print("\n" + "=" * 80)
    print("OMEGA OMEGA PRIME INFINITY UV - DUAL PAYMENT EXECUTION")
    print("gRPC Fabric with LICK HMAC Authentication (Server-Side)")
    print("=" * 80)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print(
        f"Execution ID: OMEGA-GRPC-{datetime.now().strftime('%Y%m%d_%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
    )
    print("=" * 80)

    # Validate credentials
    if not JWT_TOKEN:
        print("\nERROR: JWT_BEARER environment variable not set")
        print("Please set JWT_BEARER with a valid production token")
        sys.exit(1)

    if not LICK_HMAC_SECRET:
        print("\nERROR: KORE_LICK_HMAC_KEY environment variable not set")
        print("Please set KORE_LICK_HMAC_KEY with the LICK HMAC secret")
        sys.exit(1)

    print(f"\nCredentials loaded:")
    print(
        f"   JWT Token: {JWT_TOKEN[:20]}...{JWT_TOKEN[-10:]}"
        if len(JWT_TOKEN) > 30
        else f"   JWT Token: [set]"
    )
    print(f"   LICK HMAC Key: [set, {len(LICK_HMAC_SECRET)} chars]")

    results = []

    # Try each endpoint until one works
    for endpoint in FABRIC_ENDPOINTS:
        print(f"\n{'='*80}")
        print(f"Connecting to gRPC Fabric: {endpoint}")
        print("=" * 80)

        try:
            channel = create_grpc_channel(endpoint)

            # Test channel connectivity
            try:
                grpc.channel_ready_future(channel).result(timeout=10)
                print(f"Channel ready: {endpoint}")
            except grpc.FutureTimeoutError:
                print(f"Channel timeout: {endpoint}, trying next...")
                channel.close()
                continue

            # Execute Payment 1: ZAR Domestic
            result1 = execute_payment_grpc(channel, PAYMENT_1_ZAR)
            results.append(result1)

            # Execute Payment 2: EUR International
            result2 = execute_payment_grpc(channel, PAYMENT_2_EUR)
            results.append(result2)

            channel.close()
            break  # Success, don't try other endpoints

        except Exception as e:
            print(f"Failed to connect to {endpoint}: {str(e)}")
            continue

    if not results:
        print("\nERROR: Could not connect to any Fabric gRPC endpoint")
        sys.exit(1)

    # Print summary
    print("\n" + "=" * 80)
    print("DUAL PAYMENT EXECUTION SUMMARY")
    print("=" * 80)

    for result in results:
        if result.get("success"):
            print(f"\n[SUCCESS] {result['payment']}")
            print(f"   Transfer ID: {result.get('transfer_id', 'N/A')}")
            print(f"   KoreID: {result.get('kore_id', 'N/A')}")
            print(f"   UETR: {result.get('uetr', 'N/A')}")
            print(f"   Status: {result.get('status', 'N/A')}")
            print(f"   Amount: {result['currency']} {result['amount']:,.2f}")
            print(f"   Beneficiary: {result['beneficiary']}")
            print(f"   Account: {result['account']}")
        else:
            print(f"\n[FAILED] {result['payment']}")
            print(f"   Error: {result.get('error', 'Unknown error')}")
            print(f"   KoreID: {result.get('kore_id', 'N/A')}")
            print(f"   UETR: {result.get('uetr', 'N/A')}")

    # Save results
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    output_dir = os.path.join(
        os.path.dirname(__file__), "omega_omega_prime_infinity_output"
    )
    os.makedirs(output_dir, exist_ok=True)

    results_file = os.path.join(
        output_dir, f"omega_grpc_dual_payments_{timestamp}.json"
    )
    with open(results_file, "w") as f:
        json.dump(
            _w12_defabricate({
                "execution_id": f"OMEGA-GRPC-{timestamp}",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "endpoints_tried": FABRIC_ENDPOINTS,
                "results": results,
                "summary": {
                    "total": len(results),
                    "successful": sum(1 for r in results if r.get("success")),
                    "failed": sum(1 for r in results if not r.get("success")),
                },
            }),
            f,
            indent=2,
        )

    print(f"\nResults saved to: {results_file}")
    print("=" * 80)

    # Return appropriate exit code
    all_success = all(r.get("success") for r in results)
    sys.exit(0 if all_success else 1)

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


if __name__ == "__main__":
    main()
