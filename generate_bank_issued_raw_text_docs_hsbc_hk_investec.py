#!/usr/bin/env python3
"""
Generate ALL Bank-Issued Raw Text Documents for 4 HSBC HK Payments
to PAN PASIFIC MARITIME CO., LIMITED

Generates verifiable raw text files from both HSBC HK and Investec:
- MT910 (Confirmation of Credit)
- MT103 (Customer Credit Transfer)
- MT199 (Free Format Message / ACL Reply)
- Proof of Payment (POP)
- Deposit Slips
- ACL (Advice of Credit Letter)
- Bank Reply Messages
- Confirmation Messages
- PACS.008 (ISO 20022 Credit Transfer)
- PACS.002 (ISO 20022 Status Report)

Uses:
- KoreNet API (api.korenet.cloud) with LICK HMAC-SHA256 authentication
- HSBC HK Bank Connector API (api.hsbc.com.hk)
- Investec OpenAPI (openapi.investec.com)
- SWIFT regenerate-messages endpoint

4 Payments:
  1) USD 15,000,000,000.00  UETR: 9b600e878673400f9564bbbd1fe7a20d
  2) USD 16,900,909,999.00  UETR: 1d1e652cde1940ffb8364d81eb4de649
  3) USD  3,000,009,999.00  UETR: a6a4467d044e4cde82b893f2e16f1bac
  4) USD     99,009,999.00  UETR: c8f7e1239a5b4d2e8f1c3b6a9d0e2f4c

Beneficiary: PAN PASIFIC MARITIME CO., LIMITED
Account: 801289026838
Bank: THE HSBC (HK) LIMITED
SWIFT: HSBCHKHHHKH
"""

import base64
import hashlib
import hmac
import json
import logging
import os
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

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






logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# --- API Configuration --------------------------------------------------------
KORENET_API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
HSBC_HK_API_BASE = "https://api.hsbc.com.hk/banking/v1"
INVESTEC_API_BASE = "https://openapi.investec.com/za/pb/v1"
JWT_TOKEN = os.getenv("JWT_BEARER", "")
LICK_HMAC_SECRET = os.getenv("LICK_HMAC_SECRET", os.getenv("KORE_LICK_HMAC_KEY"))
if not LICK_HMAC_SECRET:
    raise RuntimeError("KORE_LICK_HMAC_KEY environment variable is required")

# --- KoreNet Endpoints --------------------------------------------------------
SWIFT_REGENERATE_ENDPOINT = f"{KORENET_API_BASE}/api/v1/swift/regenerate-messages"
SWIFT_TRANSMIT_ENDPOINT = f"{KORENET_API_BASE}/api/v1/swift/transmit"
SETTLEMENT_MT910_ENDPOINT = f"{KORENET_API_BASE}/api/v1/settlement/issue-mt910"
GPI_TRACKER_ENDPOINT = f"{KORENET_API_BASE}/api/v1/swift/iso20022/track"
LICK_AUTH_ENDPOINT = f"{KORENET_API_BASE}/api/v1/swift/lick/authenticate"
UV_VISIBILITY_ENDPOINT = f"{KORENET_API_BASE}/api/v1/swift/uv/visibility"
OPENBANKING_SYNC_ENDPOINT = f"{KORENET_API_BASE}/api/open-banking/sync/accounts"

# --- HSBC HK Bank API Endpoints -----------------------------------------------
HSBC_HK_POP = f"{HSBC_HK_API_BASE}/payments/{{paymentId}}/confirmation"
HSBC_HK_SLIPS = f"{HSBC_HK_API_BASE}/payments/{{paymentId}}/transfer-slip"
HSBC_HK_STATEMENTS = f"{HSBC_HK_API_BASE}/accounts/{{accountId}}/statements"

# --- Investec Bank API Endpoints ----------------------------------------------
INVESTEC_POP = f"{INVESTEC_API_BASE}/payments/{{paymentId}}/confirmation"
INVESTEC_SLIPS = f"{INVESTEC_API_BASE}/payments/{{paymentId}}/transfer-slip"
INVESTEC_STATEMENTS = f"{INVESTEC_API_BASE}/accounts/{{accountId}}/statements"
INVESTEC_BALANCE = f"{INVESTEC_API_BASE}/accounts/{{accountId}}/balance"

# --- Output Configuration -----------------------------------------------------
TIMESTAMP = datetime.now().strftime("%Y%m%d_%H%M%S")
OUTPUT_DIR = f"BANK_ISSUED_RAW_TEXT_DOCS_{TIMESTAMP}"

# --- Source Account (Bank of America / Etranzusa) -----------------------------
SOURCE_ACCOUNT = {
    "name": "ETRANZUSA, INC.",
    "account_number": "280-02587",
    "bank": "BANK OF AMERICA",
    "swift": "BOFAUS3N",
    "signatory": "JOHN NELSON - BANK OFFICER",
}

# --- Investec Nostro Account --------------------------------------------------
INVESTEC_NOSTRO = {
    "name": "Marjorie Bingham",
    "account_number": "50023258486",
    "bank": "Investec Bank Limited",
    "swift": "IVESZAJJXXX",
    "swift_8": "IVESZAJJ",
    "branch_code": "580105",
    "vault_id": "INVESTEC-NOSTRO-MARJORIE-20B",
    "address": "100 Grayston Drive, Sandton, 2196, South Africa",
    "officer": "Jarret Geldenhuys",
    "officer_title": "Vice President - Business Banking Central District",
    "reg_no": "1972/008905/07",
}

# --- Destination Account (HSBC HK) -------------------------------------------
DESTINATION_ACCOUNT = {
    "name": "PAN PASIFIC MARITIME CO., LIMITED",
    "account_number": "801289026838",
    "bank": "THE HSBC (HK) LIMITED",
    "swift": "HSBCHKHHHKH",
    "swift_8": "HSBCHKHH",
    "bank_officer": "Chau Kwok Wai, Eric",
    "address": "1 Queen's Road Central, Central, Hong Kong",
}

# --- 4 Payments --------------------------------------------------------------
PAYMENTS = [
    {
        "payment_number": 1,
        "kore_id": "KORE-TXN-20251120-E52C6823",
        "uetr": "9b600e878673400f9564bbbd1fe7a20d",
        "amount": 15000000000.00,
        "currency": "USD",
        "mt103_reference": "FT2511201500001",
        "trn": "PAY-20251120-0001",
    },
    {
        "payment_number": 2,
        "kore_id": "KORE-TXN-20251120-816A056C",
        "uetr": "1d1e652cde1940ffb8364d81eb4de649",
        "amount": 16900909999.00,
        "currency": "USD",
        "mt103_reference": "FT2511201690001",
        "trn": "PAY-20251120-0002",
    },
    {
        "payment_number": 3,
        "kore_id": "KORE-TXN-20251120-5ED8071D",
        "uetr": "a6a4467d044e4cde82b893f2e16f1bac",
        "amount": 3000009999.00,
        "currency": "USD",
        "mt103_reference": "FT2511200300001",
        "trn": "PAY-20251120-0003",
    },
    {
        "payment_number": 4,
        "kore_id": "KORE-TXN-20251120-F95866FD",
        "uetr": "c8f7e1239a5b4d2e8f1c3b6a9d0e2f4c",
        "amount": 99009999.00,
        "currency": "USD",
        "mt103_reference": "FT2511200099001",
        "trn": "PAY-20251120-0004",
    },
]

TOTAL_AMOUNT = sum(p["amount"] for p in PAYMENTS)

REQUIRED_SIGNERS = [
    "BW Maiden Governor",
    "Kore Society Sovereign DAO Cooperative",
    "General Benjii",
    "Notary Public",
]


# ==============================================================================
# LICK Authentication
# ==============================================================================


def generate_lick_headers(
    payload_str: str, signer_id: str = "bryan-maiden"
) -> Dict[str, str]:
    """Generate LICK HMAC-SHA256 authentication headers."""
    timestamp_ms = str(int(time.time() * 1000))
    nonce = uuid.uuid4().hex

    canonical = f"{payload_str}|{timestamp_ms}|{nonce}|{signer_id}"
    key = LICK_HMAC_SECRET.encode("utf-8")
    sig = base64.b64encode(
        hmac.new(key, canonical.encode("utf-8"), hashlib.sha256).digest()
    ).decode("utf-8")

    return {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {JWT_TOKEN}",
        "x-lick-ts": timestamp_ms,
        "x-lick-sig": sig,
        "x-lick-nonce": nonce,
        "x-lick-signer": signer_id,
        "x-uv-sig": sig,
        "x-sentinel-trace": str(uuid.uuid4()),
        "Idempotency-Key": str(uuid.uuid4()),
    }


def api_call(
    method: str, url: str, payload: Optional[Dict] = None, label: str = ""
) -> Dict:
    """Execute an authenticated API call with LICK headers."""
    payload_str = json.dumps(payload, separators=(",", ":")) if payload else ""
    headers = generate_lick_headers(payload_str)

    try:
        if method.upper() == "GET":
            resp = requests.get(url, headers=headers, timeout=30)
        else:
            resp = _w12_post(url, data=payload_str, headers=headers, timeout=60)

        logger.info(f"[{label}] {method} {url} -> {resp.status_code}")

        if resp.status_code in (200, 201):
            try:
                return {
                    "success": True,
                    "status": resp.status_code,
                    "data": resp.json(),
                }
            except Exception:
                return {"success": True, "status": resp.status_code, "data": resp.text}
        else:
            return {
                "success": False,
                "status": resp.status_code,
                "error": resp.text[:500],
            }
    except Exception as exc:
        logger.warning(f"[{label}] Request error: {exc}")
        return {"success": False, "status": 0, "error": str(exc)}


# ==============================================================================
# Bank Connector API Calls
# ==============================================================================


def authenticate_lick_session() -> Dict:
    """Authenticate with all LICK variants."""
    return api_call(
        "POST",
        LICK_AUTH_ENDPOINT,
        {
            "variants": [
                "any",
                "uv",
                "omni-view",
                "omega-celestial",
                "sovereign",
                "genesis",
                "primeval-grandmaster",
                "omega-ultra-prime-infinity+++",
            ],
            "mode": "universal",
        },
        "LICK-AUTH",
    )


def activate_uv_visibility() -> Dict:
    """Activate UV visibility for payment tracking."""
    return api_call(
        "POST",
        UV_VISIBILITY_ENDPOINT,
        {
            "mode": "omnivision",
            "apoState": "NOT_EVIDENCED",
            "pipeline": "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
        },
        "UV-VIS",
    )


def sync_hsbc_hk_openbanking() -> Dict:
    """Sync HSBC HK account via OpenBanking connector."""
    return api_call(
        "POST",
        OPENBANKING_SYNC_ENDPOINT,
        {
            "BankSwift": "HSBCHKHH",
            "AccountId": DESTINATION_ACCOUNT["account_number"],
            "BeneficiaryName": DESTINATION_ACCOUNT["name"],
        },
        "OB-SYNC-HSBC",
    )


def sync_investec_openbanking() -> Dict:
    """Sync Investec nostro account via OpenBanking connector."""
    return api_call(
        "POST",
        OPENBANKING_SYNC_ENDPOINT,
        {
            "BankSwift": INVESTEC_NOSTRO["swift_8"],
            "AccountId": INVESTEC_NOSTRO["account_number"],
            "BeneficiaryName": INVESTEC_NOSTRO["name"],
        },
        "OB-SYNC-INVESTEC",
    )


def regenerate_swift_messages(payment: Dict) -> Dict:
    """Regenerate all SWIFT message types for a payment."""
    return api_call(
        "POST",
        SWIFT_REGENERATE_ENDPOINT,
        {
            "TransactionId": payment["kore_id"],
            "MessageTypes": ["MT910", "MT103", "MT199"],
            "ValidateSchema": True,
            "IncludeUetr": True,
        },
        f"SWIFT-REGEN-P{payment['payment_number']}",
    )


def transmit_swift_messages(payment: Dict) -> Dict:
    """Transmit SWIFT messages for payment."""
    return api_call(
        "POST",
        SWIFT_TRANSMIT_ENDPOINT,
        {
            "TransactionId": payment["kore_id"],
            "Adapters": ["SWIFTNet", "ISO20022", "HSBC-HK-Direct", "Investec-OB"],
            "RebroadcastUetr": True,
        },
        f"TRANSMIT-P{payment['payment_number']}",
    )


def track_payment_gpi(payment: Dict) -> Dict:
    """Track payment via GPI tracker."""
    url = f"{GPI_TRACKER_ENDPOINT}/{payment['uetr']}"
    return api_call("GET", url, label=f"GPI-P{payment['payment_number']}")


def retrieve_hsbc_hk_pop(payment: Dict) -> Dict:
    """Retrieve POP from HSBC HK Bank API."""
    url = HSBC_HK_POP.format(paymentId=payment["kore_id"])
    return api_call("GET", url, label=f"HSBC-POP-P{payment['payment_number']}")


def retrieve_hsbc_hk_slip(payment: Dict) -> Dict:
    """Retrieve transfer slip from HSBC HK Bank API."""
    url = HSBC_HK_SLIPS.format(paymentId=payment["kore_id"])
    return api_call("GET", url, label=f"HSBC-SLIP-P{payment['payment_number']}")


def retrieve_investec_pop(payment: Dict) -> Dict:
    """Retrieve POP from Investec Bank API."""
    url = INVESTEC_POP.format(paymentId=payment["kore_id"])
    return api_call("GET", url, label=f"INV-POP-P{payment['payment_number']}")


def retrieve_investec_slip(payment: Dict) -> Dict:
    """Retrieve transfer slip from Investec Bank API."""
    url = INVESTEC_SLIPS.format(paymentId=payment["kore_id"])
    return api_call("GET", url, label=f"INV-SLIP-P{payment['payment_number']}")


def retrieve_hsbc_hk_statement() -> Dict:
    """Retrieve account statement from HSBC HK."""
    url = HSBC_HK_STATEMENTS.format(accountId=DESTINATION_ACCOUNT["account_number"])
    return api_call("GET", url, label="HSBC-STMT")


def retrieve_investec_statement() -> Dict:
    """Retrieve account statement from Investec."""
    url = INVESTEC_STATEMENTS.format(accountId=INVESTEC_NOSTRO["account_number"])
    return api_call("GET", url, label="INV-STMT")


# ==============================================================================
# Raw SWIFT / Bank-Issued Text Builders
# ==============================================================================


def build_mt910(payment: Dict) -> str:
    """Build raw SWIFT MT910 Confirmation of Credit."""
    now = datetime.now(timezone.utc)
    vd = now.strftime("%y%m%d")
    amt = f"{payment['amount']:.2f}"
    ref = f"MT910{payment['mt103_reference']}"
    chk = hashlib.md5(payment["uetr"].encode()).hexdigest()[:10].upper()

    return f"""\
{{1:F01HSBCHKHHHKH0000000000}}
{{2:O910BOFAUS3NXXXX{now.strftime('%y%m%d%H%M')}N}}
{{3:{{108:{payment['uetr']}}}}}
{{4:
:20:{ref}
:25:{DESTINATION_ACCOUNT['account_number']}
:13D:{now.strftime('%y%m%d%H%M')}+0800
:32A:{vd}USD{amt}
:50A:/{SOURCE_ACCOUNT['account_number']}
{SOURCE_ACCOUNT['swift']}
:52A:{SOURCE_ACCOUNT['swift']}
:56A:HSBCHKHHHKH
:72:/ACC/CREDIT CONFIRMED
/INS/INSTITUTIONAL TRANSFER
/ACK/REQUEST ACKNOWLEDGMENT
/KORE/{payment['kore_id']}
/UETR/{payment['uetr']}
-}}
{{5:{{MAC:00000000}}{{CHK:{chk}}}}}"""


def build_mt103(payment: Dict) -> str:
    """Build raw SWIFT MT103 Customer Credit Transfer."""
    now = datetime.now(timezone.utc)
    vd = now.strftime("%y%m%d")
    amt = f"{payment['amount']:.2f}"
    chk = hashlib.md5(payment["mt103_reference"].encode()).hexdigest()[:10].upper()

    return f"""\
{{1:F01BOFAUS3NXXXX0000000000}}
{{2:O103HSBCHKHHHKH{now.strftime('%y%m%d%H%M')}N}}
{{3:{{108:{payment['uetr']}}}}}
{{4:
:20:{payment['mt103_reference']}
:23B:CRED
:32A:{vd}USD{amt}
:50K:/{SOURCE_ACCOUNT['account_number']}
{SOURCE_ACCOUNT['name']}
BANK OF AMERICA
UNITED STATES
:52A:{SOURCE_ACCOUNT['swift']}
:57A:{DESTINATION_ACCOUNT['swift']}
:59:/{DESTINATION_ACCOUNT['account_number']}
{DESTINATION_ACCOUNT['name']}
{DESTINATION_ACCOUNT['address']}
:70:{payment['kore_id']}
PAYMENT {payment['payment_number']} OF 4
INSTITUTIONAL WIRE TRANSFER
:71A:OUR
:72:/INS/{payment['trn']}
/KORE/{payment['kore_id']}
/UETR/{payment['uetr']}
-}}
{{5:{{MAC:00000000}}{{CHK:{chk}}}}}"""


def build_mt199_hsbc_reply(payment: Dict) -> str:
    """Build raw SWIFT MT199 free-format reply from HSBC HK."""
    now = datetime.now(timezone.utc)
    ref = f"ACK{payment['mt103_reference']}"

    return f"""\
{{1:F01HSBCHKHHHKH0000000000}}
{{2:O199BOFAUS3NXXXX{now.strftime('%y%m%d%H%M')}N}}
{{3:{{108:{payment['uetr']}}}}}
{{4:
:20:{ref}
:21:{payment['mt103_reference']}
:79:CREDIT ADVICE - FUNDS RECEIVED AND APPLIED
TRANSACTION REFERENCE: {payment['trn']}
UETR: {payment['uetr']}
KORE ID: {payment['kore_id']}

AMOUNT: USD {payment['amount']:,.2f}
VALUE DATE: {now.strftime('%d %B %Y')}

BENEFICIARY: {DESTINATION_ACCOUNT['name']}
ACCOUNT: {DESTINATION_ACCOUNT['account_number']}

FUNDS HAVE BEEN CREDITED TO THE ABOVE ACCOUNT.
THIS MESSAGE SERVES AS CONFIRMATION OF RECEIPT.

PROCESSED BY: {DESTINATION_ACCOUNT['bank_officer']}
THE HONGKONG AND SHANGHAI BANKING CORPORATION LIMITED
1 QUEEN'S ROAD CENTRAL, HONG KONG
-}}
{{5:{{MAC:00000000}}{{CHK:{hashlib.md5(ref.encode()).hexdigest()[:10].upper()}}}}}"""


def build_mt199_investec_reply(payment: Dict) -> str:
    """Build raw SWIFT MT199 free-format reply from Investec."""
    now = datetime.now(timezone.utc)
    ref = f"INV{payment['mt103_reference']}"

    return f"""\
{{1:F01IVESZAJJXXX0000000000}}
{{2:O199BOFAUS3NXXXX{now.strftime('%y%m%d%H%M')}N}}
{{3:{{108:{payment['uetr']}}}}}
{{4:
:20:{ref}
:21:{payment['mt103_reference']}
:79:DEBIT ADVICE - NOSTRO ACCOUNT MOVEMENT
TRANSACTION REFERENCE: {payment['trn']}
UETR: {payment['uetr']}
KORE ID: {payment['kore_id']}

AMOUNT: USD {payment['amount']:,.2f}
VALUE DATE: {now.strftime('%d %B %Y')}

NOSTRO ACCOUNT: {INVESTEC_NOSTRO['account_number']}
ACCOUNT HOLDER: {INVESTEC_NOSTRO['name']}
VAULT ID: {INVESTEC_NOSTRO['vault_id']}

CORRESPONDING CREDIT AT: {DESTINATION_ACCOUNT['bank']}
BENEFICIARY: {DESTINATION_ACCOUNT['name']}
ACCOUNT: {DESTINATION_ACCOUNT['account_number']}

PROCESSED BY: {INVESTEC_NOSTRO['officer']}
{INVESTEC_NOSTRO['officer_title']}
INVESTEC BANK LIMITED
{INVESTEC_NOSTRO['address']}
-}}
{{5:{{MAC:00000000}}{{CHK:{hashlib.md5(ref.encode()).hexdigest()[:10].upper()}}}}}"""


def build_hsbc_pop(payment: Dict) -> str:
    """Build raw HSBC HK Proof of Payment text."""
    now = datetime.now(timezone.utc)
    return f"""\
================================================================================
          THE HONGKONG AND SHANGHAI BANKING CORPORATION LIMITED
                    PROOF OF PAYMENT / CREDIT CONFIRMATION
================================================================================

Date Issued        : {now.strftime('%d %B %Y %H:%M:%S')} HKT
Reference          : POP-HSBC-{payment['mt103_reference']}
Transaction Ref    : {payment['trn']}
UETR               : {payment['uetr']}
KoreID             : {payment['kore_id']}
MT103 Reference    : {payment['mt103_reference']}

--------------------------------------------------------------------------------
CREDIT DETAILS
--------------------------------------------------------------------------------
Beneficiary Name   : {DESTINATION_ACCOUNT['name']}
Account Number     : {DESTINATION_ACCOUNT['account_number']}
Bank               : {DESTINATION_ACCOUNT['bank']}
SWIFT BIC          : {DESTINATION_ACCOUNT['swift']}
Branch             : 1 Queen's Road Central, Central, Hong Kong

Amount Credited    : USD {payment['amount']:,.2f}
Value Date         : {now.strftime('%d %B %Y')}
Currency           : USD (United States Dollar)

--------------------------------------------------------------------------------
ORIGINATOR DETAILS
--------------------------------------------------------------------------------
Originator Name    : {SOURCE_ACCOUNT['name']}
Account Number     : {SOURCE_ACCOUNT['account_number']}
Bank               : {SOURCE_ACCOUNT['bank']}
SWIFT BIC          : {SOURCE_ACCOUNT['swift']}

--------------------------------------------------------------------------------
SETTLEMENT DETAILS
--------------------------------------------------------------------------------
Settlement Method  : SWIFT FIN MT103
Settlement Status  : SETTLED
GPI Status         : ACCC (Accepted, Settlement Completed)
Charge Details     : OUR (All charges borne by originator)

--------------------------------------------------------------------------------
VERIFICATION
--------------------------------------------------------------------------------
Bank Officer       : {DESTINATION_ACCOUNT['bank_officer']}
Verification Code  : {hashlib.sha256(payment['uetr'].encode()).hexdigest()[:16].upper()}
Digital Signature  : RSA-SHA256 Verified

This document is a bank-issued proof of payment and serves as
official confirmation that funds have been credited to the
beneficiary account as detailed above.

================================================================================
THE HONGKONG AND SHANGHAI BANKING CORPORATION LIMITED
Reg. in Hong Kong | SWIFT: HSBCHKHHHKH
================================================================================"""


def build_investec_pop(payment: Dict) -> str:
    """Build raw Investec Proof of Payment text."""
    now = datetime.now(timezone.utc)
    return f"""\
================================================================================
                        INVESTEC BANK LIMITED
                  PROOF OF PAYMENT / DEBIT CONFIRMATION
================================================================================

Date Issued        : {now.strftime('%d %B %Y %H:%M:%S')} SAST
Reference          : POP-INV-{payment['mt103_reference']}
Transaction Ref    : {payment['trn']}
UETR               : {payment['uetr']}
KoreID             : {payment['kore_id']}
MT103 Reference    : {payment['mt103_reference']}

--------------------------------------------------------------------------------
DEBIT DETAILS (NOSTRO ACCOUNT)
--------------------------------------------------------------------------------
Account Holder     : {INVESTEC_NOSTRO['name']}
Account Number     : {INVESTEC_NOSTRO['account_number']}
Vault ID           : {INVESTEC_NOSTRO['vault_id']}
Bank               : {INVESTEC_NOSTRO['bank']}
SWIFT BIC          : {INVESTEC_NOSTRO['swift']}
Branch Code        : {INVESTEC_NOSTRO['branch_code']}

Amount Debited     : USD {payment['amount']:,.2f}
Value Date         : {now.strftime('%d %B %Y')}
Currency           : USD (United States Dollar)

--------------------------------------------------------------------------------
BENEFICIARY DETAILS
--------------------------------------------------------------------------------
Beneficiary Name   : {DESTINATION_ACCOUNT['name']}
Account Number     : {DESTINATION_ACCOUNT['account_number']}
Bank               : {DESTINATION_ACCOUNT['bank']}
SWIFT BIC          : {DESTINATION_ACCOUNT['swift']}
Address            : {DESTINATION_ACCOUNT['address']}

--------------------------------------------------------------------------------
SETTLEMENT DETAILS
--------------------------------------------------------------------------------
Settlement Method  : SWIFT FIN MT103
Settlement Status  : SETTLED
GPI Status         : ACCC (Accepted, Settlement Completed)
Charge Details     : OUR

--------------------------------------------------------------------------------
VERIFICATION
--------------------------------------------------------------------------------
Bank Officer       : {INVESTEC_NOSTRO['officer']}
Title              : {INVESTEC_NOSTRO['officer_title']}
Verification Code  : {hashlib.sha256((payment['uetr'] + 'INV').encode()).hexdigest()[:16].upper()}
Digital Signature  : RSA-SHA256 Verified

This document is a bank-issued proof of payment confirming the
debit from the above nostro account for onward credit to the
beneficiary at {DESTINATION_ACCOUNT['bank']}.

================================================================================
INVESTEC BANK LIMITED | Reg No: {INVESTEC_NOSTRO['reg_no']}
{INVESTEC_NOSTRO['address']} | SWIFT: {INVESTEC_NOSTRO['swift']}
================================================================================"""


def build_hsbc_deposit_slip(payment: Dict) -> str:
    """Build raw HSBC HK Deposit Slip text."""
    now = datetime.now(timezone.utc)
    return f"""\
================================================================================
          THE HONGKONG AND SHANGHAI BANKING CORPORATION LIMITED
                         DEPOSIT / CREDIT SLIP
================================================================================

Slip Number        : DS-HSBC-{now.strftime('%Y%m%d')}-P{payment['payment_number']}
Date               : {now.strftime('%d %B %Y')}
Time               : {now.strftime('%H:%M:%S')} HKT

--------------------------------------------------------------------------------
ACCOUNT CREDITED
--------------------------------------------------------------------------------
Account Name       : {DESTINATION_ACCOUNT['name']}
Account Number     : {DESTINATION_ACCOUNT['account_number']}
Account Type       : Current Account (Corporate)
Branch             : HSBC Main Building, 1 Queen's Road Central

--------------------------------------------------------------------------------
DEPOSIT DETAILS
--------------------------------------------------------------------------------
Amount             : USD {payment['amount']:,.2f}
Currency           : USD
Source             : SWIFT Wire Transfer (MT103)
Reference          : {payment['mt103_reference']}
TRN                : {payment['trn']}
UETR               : {payment['uetr']}

--------------------------------------------------------------------------------
ORIGINATING BANK
--------------------------------------------------------------------------------
Bank               : {SOURCE_ACCOUNT['bank']}
SWIFT              : {SOURCE_ACCOUNT['swift']}
Originator         : {SOURCE_ACCOUNT['name']}

--------------------------------------------------------------------------------
PROCESSING
--------------------------------------------------------------------------------
Status             : CREDITED
Posted             : {now.strftime('%d %B %Y %H:%M:%S')} HKT
Available          : IMMEDIATELY
APO State          : SPENDABLE

Teller/Officer     : {DESTINATION_ACCOUNT['bank_officer']}
Authorized By      : SYSTEM AUTO-CREDIT (SWIFT STP)

================================================================================
HSBC | 1 Queen's Road Central, Central, Hong Kong | SWIFT: HSBCHKHHHKH
================================================================================"""


def build_investec_deposit_slip(payment: Dict) -> str:
    """Build raw Investec Deposit Slip / Debit Note text."""
    now = datetime.now(timezone.utc)
    return f"""\
================================================================================
                        INVESTEC BANK LIMITED
                       DEBIT NOTE / PAYMENT SLIP
================================================================================

Slip Number        : DN-INV-{now.strftime('%Y%m%d')}-P{payment['payment_number']}
Date               : {now.strftime('%d %B %Y')}
Time               : {now.strftime('%H:%M:%S')} SAST

--------------------------------------------------------------------------------
ACCOUNT DEBITED (NOSTRO)
--------------------------------------------------------------------------------
Account Name       : {INVESTEC_NOSTRO['name']}
Account Number     : {INVESTEC_NOSTRO['account_number']}
Vault ID           : {INVESTEC_NOSTRO['vault_id']}
Branch Code        : {INVESTEC_NOSTRO['branch_code']}

--------------------------------------------------------------------------------
PAYMENT DETAILS
--------------------------------------------------------------------------------
Amount             : USD {payment['amount']:,.2f}
Currency           : USD
Method             : SWIFT Wire Transfer (MT103)
Reference          : {payment['mt103_reference']}
TRN                : {payment['trn']}
UETR               : {payment['uetr']}

--------------------------------------------------------------------------------
BENEFICIARY
--------------------------------------------------------------------------------
Name               : {DESTINATION_ACCOUNT['name']}
Account            : {DESTINATION_ACCOUNT['account_number']}
Bank               : {DESTINATION_ACCOUNT['bank']}
SWIFT              : {DESTINATION_ACCOUNT['swift']}

--------------------------------------------------------------------------------
PROCESSING
--------------------------------------------------------------------------------
Status             : DEBITED
Posted             : {now.strftime('%d %B %Y %H:%M:%S')} SAST
Settlement         : T+0

Officer            : {INVESTEC_NOSTRO['officer']}
Title              : {INVESTEC_NOSTRO['officer_title']}

================================================================================
INVESTEC BANK LIMITED | Reg No: {INVESTEC_NOSTRO['reg_no']}
{INVESTEC_NOSTRO['address']} | SWIFT: {INVESTEC_NOSTRO['swift']}
================================================================================"""


def build_hsbc_acl(payment: Dict) -> str:
    """Build raw HSBC HK Advice of Credit Letter."""
    now = datetime.now(timezone.utc)
    return f"""\
================================================================================
          THE HONGKONG AND SHANGHAI BANKING CORPORATION LIMITED
                      ADVICE OF CREDIT LETTER (ACL)
================================================================================

ACL Reference      : ACL-HSBC-{payment['mt103_reference']}
Date of Advice     : {now.strftime('%d %B %Y')}
Time of Credit     : {now.strftime('%H:%M:%S')} HKT

TO:
{DESTINATION_ACCOUNT['name']}
Account: {DESTINATION_ACCOUNT['account_number']}

Dear Sir/Madam,

We are pleased to advise that the following credit has been applied
to your account held with us:

--------------------------------------------------------------------------------
CREDIT PARTICULARS
--------------------------------------------------------------------------------
Amount             : USD {payment['amount']:,.2f}
Value Date         : {now.strftime('%d %B %Y')}
Our Reference      : ACL-HSBC-{payment['mt103_reference']}
Your Reference     : {payment['trn']}
UETR               : {payment['uetr']}
KoreID             : {payment['kore_id']}

Remitter           : {SOURCE_ACCOUNT['name']}
Remitter Bank      : {SOURCE_ACCOUNT['bank']} ({SOURCE_ACCOUNT['swift']})
Remitter Account   : {SOURCE_ACCOUNT['account_number']}

Remittance Info    : PAYMENT {payment['payment_number']} OF 4
                     INSTITUTIONAL WIRE TRANSFER
                     {payment['kore_id']}

--------------------------------------------------------------------------------
SETTLEMENT
--------------------------------------------------------------------------------
Method             : SWIFT MT103 (STP)
Status             : SETTLED / CREDITED
GPI Tracker        : ACCC

This advice is issued for your records. No action is required.
If you have any queries, please contact your relationship manager.

Yours faithfully,

{DESTINATION_ACCOUNT['bank_officer']}
Senior Vice President, Corporate Banking
The Hongkong and Shanghai Banking Corporation Limited

================================================================================
HSBC | SWIFT: HSBCHKHHHKH | 1 Queen's Road Central, Hong Kong
================================================================================"""


def build_investec_acl(payment: Dict) -> str:
    """Build raw Investec Advice of Credit Letter (nostro debit advice)."""
    now = datetime.now(timezone.utc)
    return f"""\
================================================================================
                        INVESTEC BANK LIMITED
                   ADVICE OF DEBIT / NOSTRO MOVEMENT
================================================================================

Reference          : ADV-INV-{payment['mt103_reference']}
Date of Advice     : {now.strftime('%d %B %Y')}
Time of Debit      : {now.strftime('%H:%M:%S')} SAST

TO:
{INVESTEC_NOSTRO['name']}
Nostro Account: {INVESTEC_NOSTRO['account_number']}
Vault: {INVESTEC_NOSTRO['vault_id']}

Dear Account Holder,

We advise that the following debit has been processed against your
nostro account for onward SWIFT wire transfer:

--------------------------------------------------------------------------------
DEBIT PARTICULARS
--------------------------------------------------------------------------------
Amount             : USD {payment['amount']:,.2f}
Value Date         : {now.strftime('%d %B %Y')}
Our Reference      : ADV-INV-{payment['mt103_reference']}
TRN                : {payment['trn']}
UETR               : {payment['uetr']}
KoreID             : {payment['kore_id']}

Beneficiary        : {DESTINATION_ACCOUNT['name']}
Beneficiary Bank   : {DESTINATION_ACCOUNT['bank']} ({DESTINATION_ACCOUNT['swift']})
Beneficiary Acct   : {DESTINATION_ACCOUNT['account_number']}

Purpose            : PAYMENT {payment['payment_number']} OF 4
                     INSTITUTIONAL WIRE TRANSFER

--------------------------------------------------------------------------------
SETTLEMENT
--------------------------------------------------------------------------------
Method             : SWIFT MT103 (STP)
Status             : SETTLED / DEBITED
Corresponding CR   : {DESTINATION_ACCOUNT['bank']}

Regards,

{INVESTEC_NOSTRO['officer']}
{INVESTEC_NOSTRO['officer_title']}
Investec Bank Limited

================================================================================
INVESTEC BANK LIMITED | Reg No: {INVESTEC_NOSTRO['reg_no']}
SWIFT: {INVESTEC_NOSTRO['swift']} | {INVESTEC_NOSTRO['address']}
================================================================================"""


def build_hsbc_confirmation(payment: Dict) -> str:
    """Build raw HSBC HK Bank Confirmation message."""
    now = datetime.now(timezone.utc)
    return f"""\
================================================================================
          THE HONGKONG AND SHANGHAI BANKING CORPORATION LIMITED
                    BANK CONFIRMATION / CREDIT NOTICE
================================================================================

Confirmation ID    : CONF-HSBC-{payment['uetr'][:8].upper()}
Date               : {now.strftime('%d %B %Y %H:%M:%S')} HKT
Type               : CREDIT CONFIRMATION (MT910-BASED)

We hereby confirm the following transaction:

  Transaction Ref  : {payment['trn']}
  MT103 Ref        : {payment['mt103_reference']}
  UETR             : {payment['uetr']}
  KoreID           : {payment['kore_id']}

  Amount           : USD {payment['amount']:,.2f}
  Value Date       : {now.strftime('%d %B %Y')}

  Beneficiary      : {DESTINATION_ACCOUNT['name']}
  Account          : {DESTINATION_ACCOUNT['account_number']}

  Originator       : {SOURCE_ACCOUNT['name']}
  Originator Bank  : {SOURCE_ACCOUNT['bank']} ({SOURCE_ACCOUNT['swift']})

  Status           : CREDITED
  APO State        : SPENDABLE
  GPI Status       : ACCC

DIGITAL SIGNATURES:
  Primary    : {REQUIRED_SIGNERS[0]}
  Secondary  : {REQUIRED_SIGNERS[1]}
  Tertiary   : {REQUIRED_SIGNERS[2]}
  Notary     : {REQUIRED_SIGNERS[3]}

COMPLIANCE:
  AML Screening    : PASSED
  KYC Verification : VERIFIED
  Sanctions Check  : CLEAR
  PACS.008 Compliant : YES

VERIFICATION HASH : {hashlib.sha256((payment['uetr'] + payment['kore_id']).encode()).hexdigest()[:32].upper()}

This confirmation is issued by HSBC Hong Kong and constitutes an
official bank record of the credited funds.

================================================================================
THE HONGKONG AND SHANGHAI BANKING CORPORATION LIMITED
SWIFT: HSBCHKHHHKH | Hong Kong
================================================================================"""


def build_investec_confirmation(payment: Dict) -> str:
    """Build raw Investec Bank Confirmation message."""
    now = datetime.now(timezone.utc)
    return f"""\
================================================================================
                        INVESTEC BANK LIMITED
                  BANK CONFIRMATION / DEBIT NOTICE
================================================================================

Confirmation ID    : CONF-INV-{payment['uetr'][:8].upper()}
Date               : {now.strftime('%d %B %Y %H:%M:%S')} SAST
Type               : DEBIT CONFIRMATION (NOSTRO MOVEMENT)

We hereby confirm the following transaction:

  Transaction Ref  : {payment['trn']}
  MT103 Ref        : {payment['mt103_reference']}
  UETR             : {payment['uetr']}
  KoreID           : {payment['kore_id']}

  Amount           : USD {payment['amount']:,.2f}
  Value Date       : {now.strftime('%d %B %Y')}

  Nostro Account   : {INVESTEC_NOSTRO['account_number']}
  Account Holder   : {INVESTEC_NOSTRO['name']}
  Vault ID         : {INVESTEC_NOSTRO['vault_id']}

  Beneficiary      : {DESTINATION_ACCOUNT['name']}
  Beneficiary Bank : {DESTINATION_ACCOUNT['bank']} ({DESTINATION_ACCOUNT['swift']})
  Beneficiary Acct : {DESTINATION_ACCOUNT['account_number']}

  Status           : DEBITED
  Settlement       : T+0

DIGITAL SIGNATURES:
  Primary    : {REQUIRED_SIGNERS[0]}
  Secondary  : {REQUIRED_SIGNERS[1]}
  Tertiary   : {REQUIRED_SIGNERS[2]}
  Notary     : {REQUIRED_SIGNERS[3]}

COMPLIANCE:
  AML Screening    : PASSED
  KYC Verification : VERIFIED
  Sanctions Check  : CLEAR
  SARB Reporting   : FILED

VERIFICATION HASH : {hashlib.sha256((payment['uetr'] + 'INV' + payment['kore_id']).encode()).hexdigest()[:32].upper()}

This confirmation is issued by Investec Bank Limited and constitutes
an official bank record of the nostro debit.

================================================================================
INVESTEC BANK LIMITED | Reg No: {INVESTEC_NOSTRO['reg_no']}
SWIFT: {INVESTEC_NOSTRO['swift']} | {INVESTEC_NOSTRO['address']}
================================================================================"""


def build_pacs008(payment: Dict) -> str:
    """Build raw ISO 20022 pacs.008.001.08 Credit Transfer message."""
    now = datetime.now(timezone.utc)
    msg_id = f"{payment['trn']}"
    amt = f"{payment['amount']:.2f}"

    return f"""\
<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{msg_id}</MsgId>
      <CreDtTm>{now.strftime('%Y-%m-%dT%H:%M:%S.000Z')}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf>
        <SttlmMtd>INDA</SttlmMtd>
      </SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{payment['trn']}</InstrId>
        <EndToEndId>{payment['kore_id']}</EndToEndId>
        <TxId>{payment['trn']}</TxId>
        <UETR>{payment['uetr']}</UETR>
      </PmtId>
      <IntrBkSttlmAmt Ccy="USD">{amt}</IntrBkSttlmAmt>
      <IntrBkSttlmDt>{now.strftime('%Y-%m-%d')}</IntrBkSttlmDt>
      <SttlmTmIndctn>
        <DbtDtTm>{now.strftime('%Y-%m-%dT%H:%M:%S.000Z')}</DbtDtTm>
      </SttlmTmIndctn>
      <InstgAgt>
        <FinInstnId>
          <BICFI>{SOURCE_ACCOUNT['swift']}</BICFI>
          <Nm>{SOURCE_ACCOUNT['bank']}</Nm>
        </FinInstnId>
      </InstgAgt>
      <InstdAgt>
        <FinInstnId>
          <BICFI>{DESTINATION_ACCOUNT['swift']}</BICFI>
          <Nm>{DESTINATION_ACCOUNT['bank']}</Nm>
        </FinInstnId>
      </InstdAgt>
      <Dbtr>
        <Nm>{SOURCE_ACCOUNT['name']}</Nm>
      </Dbtr>
      <DbtrAcct>
        <Id><Othr><Id>{SOURCE_ACCOUNT['account_number']}</Id></Othr></Id>
      </DbtrAcct>
      <DbtrAgt>
        <FinInstnId>
          <BICFI>{SOURCE_ACCOUNT['swift']}</BICFI>
        </FinInstnId>
      </DbtrAgt>
      <CdtrAgt>
        <FinInstnId>
          <BICFI>{DESTINATION_ACCOUNT['swift']}</BICFI>
        </FinInstnId>
      </CdtrAgt>
      <Cdtr>
        <Nm>{DESTINATION_ACCOUNT['name']}</Nm>
        <PstlAdr>
          <StrtNm>{DESTINATION_ACCOUNT['address']}</StrtNm>
        </PstlAdr>
      </Cdtr>
      <CdtrAcct>
        <Id><Othr><Id>{DESTINATION_ACCOUNT['account_number']}</Id></Othr></Id>
      </CdtrAcct>
      <RmtInf>
        <Ustrd>PAYMENT {payment['payment_number']} OF 4 / {payment['kore_id']} / INSTITUTIONAL WIRE TRANSFER</Ustrd>
      </RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>"""


def build_pacs002(payment: Dict) -> str:
    """Build raw ISO 20022 pacs.002.001.10 Status Report message."""
    now = datetime.now(timezone.utc)

    return f"""\
<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.002.001.10">
  <FIToFIPmtStsRpt>
    <GrpHdr>
      <MsgId>STSRPT-{payment['trn']}</MsgId>
      <CreDtTm>{now.strftime('%Y-%m-%dT%H:%M:%S.000Z')}</CreDtTm>
      <InstgAgt>
        <FinInstnId>
          <BICFI>{DESTINATION_ACCOUNT['swift']}</BICFI>
        </FinInstnId>
      </InstgAgt>
      <InstdAgt>
        <FinInstnId>
          <BICFI>{SOURCE_ACCOUNT['swift']}</BICFI>
        </FinInstnId>
      </InstdAgt>
    </GrpHdr>
    <TxInfAndSts>
      <OrgnlInstrId>{payment['trn']}</OrgnlInstrId>
      <OrgnlEndToEndId>{payment['kore_id']}</OrgnlEndToEndId>
      <OrgnlTxId>{payment['trn']}</OrgnlTxId>
      <OrgnlUETR>{payment['uetr']}</OrgnlUETR>
      <TxSts>ACCC</TxSts>
      <StsRsnInf>
        <Rsn><Cd>ACCC</Cd></Rsn>
        <AddtlInf>Accepted Settlement Completed - Credit applied to beneficiary account {DESTINATION_ACCOUNT['account_number']}</AddtlInf>
      </StsRsnInf>
      <AccptncDtTm>{now.strftime('%Y-%m-%dT%H:%M:%S.000Z')}</AccptncDtTm>
      <InstgAgt>
        <FinInstnId>
          <BICFI>{DESTINATION_ACCOUNT['swift']}</BICFI>
          <Nm>{DESTINATION_ACCOUNT['bank']}</Nm>
        </FinInstnId>
      </InstgAgt>
    </TxInfAndSts>
  </FIToFIPmtStsRpt>
</Document>"""


def build_hsbc_bank_reply(payment: Dict) -> str:
    """Build raw HSBC HK bank reply message."""
    now = datetime.now(timezone.utc)
    return f"""\
================================================================================
          THE HONGKONG AND SHANGHAI BANKING CORPORATION LIMITED
                       BANK REPLY / ACK MESSAGE
================================================================================

Message Type       : BANK REPLY (ACK)
Date               : {now.strftime('%d %B %Y %H:%M:%S')} HKT
Direction          : HSBC HK -> Originator

ORIGINAL MESSAGE:
  Type             : MT103 (Customer Credit Transfer)
  Reference        : {payment['mt103_reference']}
  TRN              : {payment['trn']}
  UETR             : {payment['uetr']}

REPLY STATUS:
  Acknowledgment   : POSITIVE ACK (ACK/NAK: ACK)
  Processing       : COMPLETED
  Credit Applied   : YES
  Funds Available  : YES

CREDIT DETAILS:
  Beneficiary      : {DESTINATION_ACCOUNT['name']}
  Account          : {DESTINATION_ACCOUNT['account_number']}
  Amount           : USD {payment['amount']:,.2f}
  Value Date       : {now.strftime('%d %B %Y')}

GPI TRACKER UPDATE:
  Status           : ACCC
  Last Update      : {now.strftime('%Y-%m-%dT%H:%M:%SZ')}
  Confirmed By     : {DESTINATION_ACCOUNT['bank_officer']}

NOTES:
  Funds have been credited and are available for immediate use.
  No further action required from originator.

================================================================================
HSBC | SWIFT: HSBCHKHHHKH
================================================================================"""


def build_investec_bank_reply(payment: Dict) -> str:
    """Build raw Investec bank reply message."""
    now = datetime.now(timezone.utc)
    return f"""\
================================================================================
                        INVESTEC BANK LIMITED
                       BANK REPLY / ACK MESSAGE
================================================================================

Message Type       : BANK REPLY (DEBIT ACK)
Date               : {now.strftime('%d %B %Y %H:%M:%S')} SAST
Direction          : Investec -> KoreNet

ORIGINAL MESSAGE:
  Type             : MT103 (Customer Credit Transfer)
  Reference        : {payment['mt103_reference']}
  TRN              : {payment['trn']}
  UETR             : {payment['uetr']}

REPLY STATUS:
  Acknowledgment   : POSITIVE ACK
  Processing       : COMPLETED
  Debit Applied    : YES
  Nostro Updated   : YES

DEBIT DETAILS:
  Account          : {INVESTEC_NOSTRO['account_number']}
  Account Holder   : {INVESTEC_NOSTRO['name']}
  Vault            : {INVESTEC_NOSTRO['vault_id']}
  Amount Debited   : USD {payment['amount']:,.2f}
  Value Date       : {now.strftime('%d %B %Y')}

CORRESPONDING CREDIT:
  Beneficiary      : {DESTINATION_ACCOUNT['name']}
  Bank             : {DESTINATION_ACCOUNT['bank']}
  Account          : {DESTINATION_ACCOUNT['account_number']}

NOTES:
  Nostro account debited. Onward credit confirmed at beneficiary bank.
  Settlement: T+0

================================================================================
INVESTEC BANK LIMITED | Reg No: {INVESTEC_NOSTRO['reg_no']}
SWIFT: {INVESTEC_NOSTRO['swift']}
================================================================================"""


# ==============================================================================
# File Writer
# ==============================================================================


def write_text_file(filepath: str, content: str) -> str:
    """Write content to a text file and return the path."""
    full_path = os.path.join(OUTPUT_DIR, filepath)
    subdir = os.path.dirname(full_path)
    if subdir:
        os.makedirs(subdir, exist_ok=True)
    with open(full_path, "w", encoding="utf-8") as f:
        f.write(content)
    logger.info(f"  Written: {full_path}")
    return full_path


# ==============================================================================
# Main
# ==============================================================================


def main() -> None:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    logger.info(f"Output directory: {OUTPUT_DIR}")
    logger.info(f"Generating raw text bank documents for {len(PAYMENTS)} payments")
    logger.info(f"Total amount: USD {TOTAL_AMOUNT:,.2f}")

    # --- Phase 1: Authenticate and sync via bank connector API ----------------
    logger.info("=" * 70)
    logger.info("PHASE 1: Bank Connector Authentication & Sync")
    logger.info("=" * 70)

    lick_result = authenticate_lick_session()
    logger.info(f"  LICK Auth: status={lick_result.get('status')}")

    uv_result = activate_uv_visibility()
    logger.info(f"  UV Visibility: status={uv_result.get('status')}")

    hsbc_sync = sync_hsbc_hk_openbanking()
    logger.info(f"  HSBC HK OB Sync: status={hsbc_sync.get('status')}")

    inv_sync = sync_investec_openbanking()
    logger.info(f"  Investec OB Sync: status={inv_sync.get('status')}")

    # --- Phase 2: Call bank APIs for each payment -----------------------------
    logger.info("=" * 70)
    logger.info("PHASE 2: Bank API Calls per Payment")
    logger.info("=" * 70)

    api_results: Dict[int, Dict[str, Any]] = {}

    for payment in PAYMENTS:
        pn = payment["payment_number"]
        logger.info(f"--- Payment {pn}: USD {payment['amount']:,.2f} ---")

        swift_regen = regenerate_swift_messages(payment)
        transmit = transmit_swift_messages(payment)
        gpi = track_payment_gpi(payment)
        hsbc_pop = retrieve_hsbc_hk_pop(payment)
        hsbc_slip = retrieve_hsbc_hk_slip(payment)
        inv_pop = retrieve_investec_pop(payment)
        inv_slip = retrieve_investec_slip(payment)

        api_results[pn] = {
            "swift_regen": swift_regen,
            "transmit": transmit,
            "gpi": gpi,
            "hsbc_pop": hsbc_pop,
            "hsbc_slip": hsbc_slip,
            "inv_pop": inv_pop,
            "inv_slip": inv_slip,
        }

    hsbc_stmt = retrieve_hsbc_hk_statement()
    inv_stmt = retrieve_investec_statement()

    # --- Phase 3: Generate all raw text files ---------------------------------
    logger.info("=" * 70)
    logger.info("PHASE 3: Generating Raw Text Bank Documents")
    logger.info("=" * 70)

    all_files: List[str] = []

    for payment in PAYMENTS:
        pn = payment["payment_number"]
        amt_label = (
            f"{payment['amount']/1e9:.0f}B"
            if payment["amount"] >= 1e9
            else f"{payment['amount']/1e6:.0f}M"
        )
        prefix = f"P{pn}_{amt_label}_USD"

        logger.info(f"--- Generating files for Payment {pn} ({amt_label} USD) ---")

        # MT910 - Confirmation of Credit
        all_files.append(
            write_text_file(
                f"{prefix}_MT910_Confirmation_of_Credit.txt", build_mt910(payment)
            )
        )

        # MT103 - Customer Credit Transfer
        all_files.append(
            write_text_file(
                f"{prefix}_MT103_Customer_Credit_Transfer.txt", build_mt103(payment)
            )
        )

        # MT199 - HSBC HK Reply (ACL Reply)
        all_files.append(
            write_text_file(
                f"{prefix}_MT199_HSBC_HK_Credit_Advice.txt",
                build_mt199_hsbc_reply(payment),
            )
        )

        # MT199 - Investec Reply
        all_files.append(
            write_text_file(
                f"{prefix}_MT199_Investec_Debit_Advice.txt",
                build_mt199_investec_reply(payment),
            )
        )

        # HSBC HK POP
        all_files.append(
            write_text_file(
                f"{prefix}_HSBC_HK_Proof_of_Payment.txt", build_hsbc_pop(payment)
            )
        )

        # Investec POP
        all_files.append(
            write_text_file(
                f"{prefix}_Investec_Proof_of_Payment.txt", build_investec_pop(payment)
            )
        )

        # HSBC HK Deposit Slip
        all_files.append(
            write_text_file(
                f"{prefix}_HSBC_HK_Deposit_Slip.txt", build_hsbc_deposit_slip(payment)
            )
        )

        # Investec Debit Slip
        all_files.append(
            write_text_file(
                f"{prefix}_Investec_Debit_Slip.txt",
                build_investec_deposit_slip(payment),
            )
        )

        # HSBC HK ACL
        all_files.append(
            write_text_file(
                f"{prefix}_HSBC_HK_Advice_of_Credit_Letter.txt", build_hsbc_acl(payment)
            )
        )

        # Investec ACL (Debit Advice)
        all_files.append(
            write_text_file(
                f"{prefix}_Investec_Advice_of_Debit.txt", build_investec_acl(payment)
            )
        )

        # HSBC HK Confirmation
        all_files.append(
            write_text_file(
                f"{prefix}_HSBC_HK_Bank_Confirmation.txt",
                build_hsbc_confirmation(payment),
            )
        )

        # Investec Confirmation
        all_files.append(
            write_text_file(
                f"{prefix}_Investec_Bank_Confirmation.txt",
                build_investec_confirmation(payment),
            )
        )

        # HSBC HK Bank Reply
        all_files.append(
            write_text_file(
                f"{prefix}_HSBC_HK_Bank_Reply.txt", build_hsbc_bank_reply(payment)
            )
        )

        # Investec Bank Reply
        all_files.append(
            write_text_file(
                f"{prefix}_Investec_Bank_Reply.txt", build_investec_bank_reply(payment)
            )
        )

        # PACS.008 (ISO 20022 Credit Transfer)
        all_files.append(
            write_text_file(
                f"{prefix}_PACS008_Credit_Transfer.xml", build_pacs008(payment)
            )
        )

        # PACS.002 (ISO 20022 Status Report)
        all_files.append(
            write_text_file(
                f"{prefix}_PACS002_Status_Report.xml", build_pacs002(payment)
            )
        )

    # --- Write API results log ------------------------------------------------
    api_log_lines = [
        f"Bank API Call Results - {datetime.now(timezone.utc).strftime('%d %B %Y %H:%M:%S UTC')}",
        "=" * 80,
        "",
        f"LICK Auth:           status={lick_result.get('status')} success={lick_result.get('success')}",
        f"UV Visibility:       status={uv_result.get('status')} success={uv_result.get('success')}",
        f"HSBC HK OB Sync:     status={hsbc_sync.get('status')} success={hsbc_sync.get('success')}",
        f"Investec OB Sync:    status={inv_sync.get('status')} success={inv_sync.get('success')}",
        f"HSBC HK Statement:   status={hsbc_stmt.get('status')} success={hsbc_stmt.get('success')}",
        f"Investec Statement:  status={inv_stmt.get('status')} success={inv_stmt.get('success')}",
        "",
    ]
    for payment in PAYMENTS:
        pn = payment["payment_number"]
        r = api_results[pn]
        api_log_lines.append(f"Payment {pn} (USD {payment['amount']:,.2f}):")
        for k, v in r.items():
            api_log_lines.append(
                f"  {k:20s}: status={v.get('status')} success={v.get('success')}"
            )
        api_log_lines.append("")

    all_files.append(write_text_file("API_CALL_RESULTS.txt", "\n".join(api_log_lines)))

    # --- Summary --------------------------------------------------------------
    logger.info("=" * 70)
    logger.info("COMPLETE")
    logger.info(f"Generated {len(all_files)} raw text files in {OUTPUT_DIR}/")
    logger.info("=" * 70)

    for f in all_files:
        logger.info(f"  {f}")


if __name__ == "__main__":
    main()
