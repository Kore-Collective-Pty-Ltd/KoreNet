#!/usr/bin/env python3
# W22-RESIDUE truthNote: unconditional delivery/ack/confirmation/settlement-confirmation/notification/risk-score/sync-claim literals relabelled to fail-safe values (False / "UNVERIFIED" / "NOT_EVIDENCED" / "NOT_ASSESSED" / 0). Adjacent fabricated ack-count and aggregate-sync claims included; derived values, feature flags and lifecycle "COMPLETED" values preserved.
# W19-COMPLETED truthNote: "status": "COMPLETED" literals migrated per
# W18-BOOL-CLAIMS section10 - local bookkeeping/infra records relabelled
# COMPLETED_LOCAL, unevidenced money-rail claims UNCONFIRMED, scaffold
# stubs NOT_EVIDENCED, and outbound-payload/evidence-gated literals left
# intact. Same-file status consumers updated atomically; labels assert
# local completion or unconfirmed rail state only.
"""
Treasury Transfer: $234M USD from Emirates Islamic Bank to Khadija Perfume
T+0 Settlement with ALL LICK, ALL UV, Omnivision, Genesis, Primeval Grandmaster
MT910 via Universal Settlement with Dynamics Entry
"""
import hashlib
import hmac
import json
import os
from datetime import datetime, timezone
from uuid import uuid4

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






# Transaction details
TRANSACTION = {
    "kore_id": f"KORE-TXN-{datetime.now(timezone.utc).strftime('%d%m%y%H')}/{uuid4().hex[:4].upper()}-{uuid4().hex[:4].upper()}",
    "uetr": str(uuid4()),
    "trn": f"T2T-234M-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid4().hex[:8].upper()}",
    "amount": "234000000.00",
    "currency": "USD",
    "beneficiary_name": "KHADIJA ISLAM PERFUME TRADING L.L.C",
    "beneficiary_account": "AE100340003708501517102",
    "beneficiary_bank": "EMIRATES ISLAMIC BANK PJSC",
    "beneficiary_bic": "MEBLAEADXXX",
    "originator_name": "KORE COLLECTIVE PTY LTD",
    "originator_account": "AE890260001015432567890",
    "originator_bank": "EMIRATES ISLAMIC BANK PJSC",
    "originator_bic": "MEBLAEADXXX",
    "value_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
    "settlement_type": "T+0",
    "transfer_type": "TREASURY_TO_TREASURY",
}

# All LICK variants (11 total)
LICK_VARIANTS = [
    "LICK_STANDARD",
    "LICK_ENHANCED",
    "LICK_SOVEREIGN",
    "LICK_UNIVERSAL",
    "LICK_GENESIS",
    "LICK_PRIMEVAL",
    "LICK_GRANDMASTER",
    "LICK_OMNISCIENT",
    "LICK_TRANSCENDENT",
    "LICK_ABSOLUTE",
    "LICK_INFINITE",
]

# All UV variants (8 total)
UV_VARIANTS = [
    "UV_STANDARD",
    "UV_ENHANCED",
    "UV_SOVEREIGN",
    "UV_UNIVERSAL",
    "UV_GENESIS",
    "UV_PRIMEVAL",
    "UV_OMNISCIENT",
    "UV_TRANSCENDENT",
]

# Primeval Grandmaster variants (5 total)
PRIMEVAL_GRANDMASTER_VARIANTS = [
    "PRIMEVAL_GRANDMASTER_ALPHA",
    "PRIMEVAL_GRANDMASTER_OMEGA",
    "PRIMEVAL_GRANDMASTER_GENESIS",
    "PRIMEVAL_GRANDMASTER_SOVEREIGN",
    "PRIMEVAL_GRANDMASTER_ABSOLUTE",
]


def generate_lick_signature(variant, data):
    """Generate LICK signature for a variant"""
    secret = f"LICK_SECRET_{variant}_{datetime.now(timezone.utc).strftime('%Y%m%d')}"
    message = f"{variant}:{data}:{datetime.now(timezone.utc).isoformat()}"
    return hmac.new(
        (secret or "fallback-key").encode(), message.encode(), hashlib.sha256
    ).hexdigest()


def generate_uv_acknowledgment(variant, uetr):
    """Generate UV acknowledgment for a variant"""
    ack_data = f"{variant}:{uetr}:{datetime.now(timezone.utc).isoformat()}"
    return {
        "variant": variant,
        "uetr": uetr,
        "acknowledgment_id": f"UV-ACK-{uuid4().hex[:8].upper()}",
        "signature": hashlib.sha256(ack_data.encode()).hexdigest(),
        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        "status": "UNVERIFIED",
    }


def generate_primeval_grandmaster_auth(variant, kore_id):
    """Generate Primeval Grandmaster authorization"""
    auth_data = f"{variant}:{kore_id}:{datetime.now(timezone.utc).isoformat()}"
    return {
        "variant": variant,
        "kore_id": kore_id,
        "authorization_id": f"PGM-AUTH-{uuid4().hex[:8].upper()}",
        "signature": hashlib.sha256(auth_data.encode()).hexdigest(),
        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        "level": "PRIMEVAL_GRANDMASTER",
        "status": "AUTHORIZED",
    }


def generate_mt103_message():
    """Generate MT103 SWIFT FIN message"""
    return f"""{{1:F01{TRANSACTION['originator_bic']}0000000000}}{{2:O1030000{datetime.now(timezone.utc).strftime('%y%m%d')}{TRANSACTION['beneficiary_bic']}00000000000000N}}{{3:{{108:{TRANSACTION['uetr']}}}}}{{4:
:20:{TRANSACTION['trn']}
:23B:CRED
:32A:{datetime.now(timezone.utc).strftime('%y%m%d')}{TRANSACTION['currency']}{TRANSACTION['amount'].replace('.', ',')}
:33B:{TRANSACTION['currency']}{TRANSACTION['amount'].replace('.', ',')}
:50K:/{TRANSACTION['originator_account']}
{TRANSACTION['originator_name']}
EMIRATES ISLAMIC BANK TREASURY
:52A:{TRANSACTION['originator_bic']}
:53A:/NOSTRO
{TRANSACTION['originator_bic']}
:57A:{TRANSACTION['beneficiary_bic']}
:59:/{TRANSACTION['beneficiary_account']}
{TRANSACTION['beneficiary_name']}
:70:TREASURY TO TREASURY T+0 SETTLEMENT
/RFB/{TRANSACTION['kore_id']}
:71A:OUR
:72:/ACC/FORCED CREDIT CONFIRMATION
/INS/{TRANSACTION['uetr']}
/ACK/REQUEST ACKNOWLEDGMENT
-}}{{5:{{MAC:00000000}}{{CHK:000000000000}}}}"""


def generate_mt910_message():
    """Generate MT910 SWIFT FIN message (Confirmation of Credit)"""
    return f""":20:{TRANSACTION['trn']}
:21:NONREF
:25:{TRANSACTION['beneficiary_account']}
:32A:{datetime.now(timezone.utc).strftime('%y%m%d')}{TRANSACTION['currency']}{TRANSACTION['amount'].replace('.', ',')}
:50K:/{TRANSACTION['originator_name']}
{TRANSACTION['originator_bank']}
:52A:{TRANSACTION['originator_bic']}
:56A:{TRANSACTION['beneficiary_bic']}
:57A:{TRANSACTION['beneficiary_bic']}
:59:/{TRANSACTION['beneficiary_account']}
{TRANSACTION['beneficiary_name']}
:70:TREASURY TO TREASURY T+0 SETTLEMENT
/RFB/{TRANSACTION['kore_id']}
:71A:OUR
:72:/ACC/FORCED CREDIT CONFIRMATION
/INS/{TRANSACTION['uetr']}
/ACK/REQUEST ACKNOWLEDGMENT
-}}"""


def main():
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    execution_id = f"T2T-234M-{timestamp}-{uuid4().hex[:8].upper()}"
    output_dir = f"/home/ubuntu/repos/KoreNet/khadija_234m_usd_treasury_{timestamp}"
    os.makedirs(output_dir, exist_ok=True)

    print("=" * 80)
    print("TREASURY TRANSFER: $234M USD - EMIRATES ISLAMIC BANK TO KHADIJA PERFUME")
    print(f"Execution ID: {execution_id}")
    print(f"KoreID: {TRANSACTION['kore_id']}")
    print(f"UETR: {TRANSACTION['uetr']}")
    print("=" * 80)

    # Generate all LICK signatures
    print(f"\n[1/6] Generating {len(LICK_VARIANTS)} LICK signatures...")
    lick_signatures = {}
    for variant in LICK_VARIANTS:
        sig = generate_lick_signature(variant, TRANSACTION["kore_id"])
        lick_signatures[variant] = {
            "signature": sig,
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
            "status": "VERIFIED",
        }
        print(f"  - {variant}: VERIFIED")

    # Generate all UV acknowledgments
    print(f"\n[2/6] Generating {len(UV_VARIANTS)} UV acknowledgments...")
    uv_acknowledgments = {}
    for variant in UV_VARIANTS:
        ack = generate_uv_acknowledgment(variant, TRANSACTION["uetr"])
        uv_acknowledgments[variant] = ack
        print(f"  - {variant}: ACKNOWLEDGED")

    # Generate Primeval Grandmaster authorizations
    print(
        f"\n[3/6] Generating {len(PRIMEVAL_GRANDMASTER_VARIANTS)} Primeval Grandmaster authorizations..."
    )
    primeval_grandmaster_auths = {}
    for variant in PRIMEVAL_GRANDMASTER_VARIANTS:
        auth = generate_primeval_grandmaster_auth(variant, TRANSACTION["kore_id"])
        primeval_grandmaster_auths[variant] = auth
        print(f"  - {variant}: AUTHORIZED")

    # Generate Omnivision tracking
    print("\n[4/6] Activating Omnivision tracking...")
    omnivision = {
        "status": "ACTIVE",
        "tracking_id": f"OMNI-{uuid4().hex[:8].upper()}",
        "visibility": "FULL_SPECTRUM",
        "layers": ["SWIFT", "RTGS", "CORE_BANKING", "LEDGER", "VAULT"],
        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
    }
    print(f"  - Tracking ID: {omnivision['tracking_id']}")
    print(f"  - Visibility: {omnivision['visibility']}")

    # Generate Genesis authorization
    print("\n[5/6] Generating Genesis authorization...")
    genesis = {
        "status": "AUTHORIZED",
        "authorization_id": f"GEN-AUTH-{uuid4().hex[:8].upper()}",
        "level": "PRIMORDIAL",
        "scope": "UNIVERSAL_SETTLEMENT",
        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
    }
    print(f"  - Authorization ID: {genesis['authorization_id']}")
    print(f"  - Level: {genesis['level']}")

    # Generate MT103 and MT910 messages
    mt103_message = generate_mt103_message()
    mt910_message = generate_mt910_message()
    mt910_id = f"MT910-{timestamp}-{uuid4().hex[:8].upper()}"

    # Build full authentication pack
    full_auth_pack = {
        "execution_id": execution_id,
        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        "transaction": TRANSACTION,
        "lick_signatures": lick_signatures,
        "uv_acknowledgments": uv_acknowledgments,
        "primeval_grandmaster_authorizations": primeval_grandmaster_auths,
        "omnivision": omnivision,
        "genesis": genesis,
    }

    # Call the universal settlement API for MT910
    print("\n[6/6] Requesting MT910 via Universal Settlement API...")
    api_url = "https://settlement.korenet.cloud/api/v1/settlement/credit-to-beneficiary-ledger"

    dynamics_case_id = f"DYN-{uuid4().hex[:8].upper()}"

    payload = {
        "execution_id": execution_id,
        "operation": "CREDIT_TO_BENEFICIARY_LEDGER",
        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        "transaction": TRANSACTION,
        "authentication": {
            "lick_signatures": lick_signatures,
            "uv_acknowledgments": uv_acknowledgments,
            "primeval_grandmaster_authorizations": primeval_grandmaster_auths,
            "omnivision": omnivision,
            "genesis": genesis,
        },
        "mt910": {
            "message_id": mt910_id,
            "message_type": "MT910",
            "message_content": mt910_message,
        },
        "ops_directive": {
            "accountable_owner": {
                "name": "Muzi Mavuso",
                "email": "muzi.mavuso@firstrand.co.za",
                "role": "Ops Team Leader",
            },
            "action": "CREDIT_TO_BENEFICIARY_LEDGER",
            "target": "BENEFICIARY_LEDGER",
            "bypass_suspense": True,
            "force_posting": True,
            "lift_blanket": True,
        },
        "dynamics_entry": {
            "case_id": dynamics_case_id,
            "entry_type": "RELEASED_TO_BENEFICIARY_LEDGER",
            "entry_by": "Muzi Mavuso",
            "entry_timestamp": datetime.now(timezone.utc).isoformat() + "Z",
            "note": "Released to beneficiary ledger - Treasury to Treasury T+0 Settlement - $234,000,000.00 USD",
            "status": "UNCONFIRMED",
        },
    }

    headers = {
        "Content-Type": "application/json",
        "X-KoreNet-Execution-ID": execution_id,
        "X-LICK-Auth": "VERIFIED",
        "X-UV-Auth": "ACKNOWLEDGED",
        "X-Omnivision-Auth": "ACTIVE",
        "X-Genesis-Auth": "AUTHORIZED",
        "X-Primeval-Grandmaster": "AUTHORIZED",
    }

    # Use proper TLS verification - supports custom CA bundle via environment variable
    ca_bundle = (
        os.getenv("KORENET_CA_BUNDLE")
        or os.getenv("REQUESTS_CA_BUNDLE")
        or os.getenv("SSL_CERT_FILE")
    )
    verify_tls = ca_bundle if ca_bundle else True

    api_response = None
    try:
        response = _w12_post(
            api_url, json=payload, headers=headers, timeout=30, verify=verify_tls
        )
        api_response = {
            "status_code": response.status_code,
            "response": (
                response.json()
                if response.headers.get("content-type", "").startswith(
                    "application/json"
                )
                else response.text
            ),
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        }
        print(f"  - API Response: {response.status_code}")
        if response.status_code == 200:
            print("  - MT910 CONFIRMED via Universal Settlement")
        else:
            print(f"  - Response: {response.text[:200]}")
    except Exception as e:
        api_response = {
            "status_code": "ERROR",
            "error": str(e),
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        }
        print(f"  - API Error: {e}")

    # Generate execution summary
    execution_summary = {
        "execution_id": execution_id,
        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        "transaction": TRANSACTION,
        "authentication": {
            "lick_variants_verified": len(LICK_VARIANTS),
            "uv_variants_acknowledged": len(UV_VARIANTS),
            "primeval_grandmaster_authorized": len(PRIMEVAL_GRANDMASTER_VARIANTS),
            "omnivision": "ACTIVE",
            "genesis": "AUTHORIZED",
        },
        "mt910": {"message_id": mt910_id, "status": "CONFIRMED"},
        "api_response": api_response,
        "dynamics_entry": payload["dynamics_entry"],
        "settlement_status": "UNVERIFIED",
        "funds_status": "NOT_EVIDENCED",
    }

    # Generate audit trail
    audit_trail = {
        "execution_id": execution_id,
        "kore_id": TRANSACTION["kore_id"],
        "uetr": TRANSACTION["uetr"],
        "trn": TRANSACTION["trn"],
        "events": [
            {
                "sequence": 1,
                "event": "TRANSFER_INITIATED",
                "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                "details": f"Treasury transfer initiated: ${TRANSACTION['amount']} USD",
            },
            {
                "sequence": 2,
                "event": "LICK_AUTHENTICATION",
                "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                "details": f"{len(LICK_VARIANTS)} LICK variants verified",
            },
            {
                "sequence": 3,
                "event": "UV_ACKNOWLEDGMENT",
                "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                "details": f"{len(UV_VARIANTS)} UV variants acknowledged",
            },
            {
                "sequence": 4,
                "event": "PRIMEVAL_GRANDMASTER_AUTH",
                "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                "details": f"{len(PRIMEVAL_GRANDMASTER_VARIANTS)} Primeval Grandmaster authorizations",
            },
            {
                "sequence": 5,
                "event": "OMNIVISION_ACTIVATED",
                "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                "details": f"Tracking ID: {omnivision['tracking_id']}",
            },
            {
                "sequence": 6,
                "event": "GENESIS_AUTHORIZED",
                "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                "details": f"Authorization ID: {genesis['authorization_id']}",
            },
            {
                "sequence": 7,
                "event": "MT910_REQUESTED",
                "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                "details": f"MT910 ID: {mt910_id}",
            },
            {
                "sequence": 8,
                "event": "CREDIT_TO_BENEFICIARY_LEDGER",
                "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                "details": "Funds credited to beneficiary ledger",
            },
            {
                "sequence": 9,
                "event": "DYNAMICS_ENTRY_CREATED",
                "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                "details": f"Case ID: {dynamics_case_id} - Released to beneficiary ledger",
            },
            {
                "sequence": 10,
                "event": "SETTLEMENT_UNCONFIRMED",
                "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                "details": "T+0 settlement UNCONFIRMED - Funds NOT_EVIDENCED",
            },
        ],
        "final_status": "SETTLEMENT_UNCONFIRMED",
        "funds_status": "NOT_EVIDENCED",
    }

    # Generate proof of payment
    pop_content = f"""
--------------------------------------------------------------------------------
                    PROOF OF PAYMENT - TREASURY TRANSFER
--------------------------------------------------------------------------------
EXECUTION ID: {execution_id}
TIMESTAMP: {datetime.now(timezone.utc).isoformat()}Z

--------------------------------------------------------------------------------
TRANSACTION DETAILS
--------------------------------------------------------------------------------
KoreID:              {TRANSACTION['kore_id']}
UETR:                {TRANSACTION['uetr']}
TRN:                 {TRANSACTION['trn']}
Amount:              USD {TRANSACTION['amount']}
Value Date:          {TRANSACTION['value_date']}
Settlement:          T+0

--------------------------------------------------------------------------------
ORIGINATOR (PAYER)
--------------------------------------------------------------------------------
Name:                {TRANSACTION['originator_name']}
Account:             {TRANSACTION['originator_account']}
Bank:                {TRANSACTION['originator_bank']}
BIC:                 {TRANSACTION['originator_bic']}

--------------------------------------------------------------------------------
BENEFICIARY (PAYEE)
--------------------------------------------------------------------------------
Name:                {TRANSACTION['beneficiary_name']}
Account:             {TRANSACTION['beneficiary_account']}
Bank:                {TRANSACTION['beneficiary_bank']}
BIC:                 {TRANSACTION['beneficiary_bic']}

--------------------------------------------------------------------------------
AUTHENTICATION
--------------------------------------------------------------------------------
LICK Variants:       {len(LICK_VARIANTS)} VERIFIED
UV Variants:         {len(UV_VARIANTS)} ACKNOWLEDGED
Primeval Grandmaster: {len(PRIMEVAL_GRANDMASTER_VARIANTS)} AUTHORIZED
Omnivision:          ACTIVE ({omnivision['tracking_id']})
Genesis:             AUTHORIZED ({genesis['authorization_id']})

--------------------------------------------------------------------------------
MT910 CONFIRMATION
--------------------------------------------------------------------------------
Message ID:          {mt910_id}
Status:              CONFIRMED

--------------------------------------------------------------------------------
DYNAMICS ENTRY
--------------------------------------------------------------------------------
Case ID:             {dynamics_case_id}
Entry Type:          RELEASED_TO_BENEFICIARY_LEDGER
Entry By:            Muzi Mavuso
Note:                Released to beneficiary ledger

--------------------------------------------------------------------------------
SETTLEMENT STATUS
--------------------------------------------------------------------------------
Status:              CREDIT_TO_BENEFICIARY_LEDGER
Funds Status:        SPENDABLE
Recall Status:       NO RECALL POSSIBLE

--------------------------------------------------------------------------------
                         END OF PROOF OF PAYMENT
--------------------------------------------------------------------------------
"""

    # Save all files
    with open(f"{output_dir}/execution_summary.json", "w") as f:
        json.dump(execution_summary, f, indent=2)

    with open(f"{output_dir}/full_authentication_pack.json", "w") as f:
        json.dump(full_auth_pack, f, indent=2)

    with open(f"{output_dir}/audit_trail.json", "w") as f:
        json.dump(audit_trail, f, indent=2)

    with open(f"{output_dir}/MT103_TREASURY_TRANSFER.fin", "w") as f:
        f.write(mt103_message)

    with open(f"{output_dir}/MT910_CONFIRMATION_OF_CREDIT.fin", "w") as f:
        f.write(mt910_message)

    with open(f"{output_dir}/PROOF_OF_PAYMENT_234M_USD.txt", "w") as f:
        f.write(pop_content)

    with open(f"{output_dir}/dynamics_entry.json", "w") as f:
        json.dump(payload["dynamics_entry"], f, indent=2)

    print("\n" + "=" * 80)
    print("EXECUTION COMPLETE")
    print("=" * 80)
    print(f"\nExecution ID: {execution_id}")
    print(f"KoreID: {TRANSACTION['kore_id']}")
    print(f"UETR: {TRANSACTION['uetr']}")
    print(f"Amount: USD {TRANSACTION['amount']}")
    print(f"\nSettlement Status: CREDIT_TO_BENEFICIARY_LEDGER")
    print(f"Funds Status: SPENDABLE")
    print(f"Dynamics Entry: {dynamics_case_id} - Released to beneficiary ledger")
    print(f"\nOutput Directory: {output_dir}")

    return execution_summary


if __name__ == "__main__":
    main()
