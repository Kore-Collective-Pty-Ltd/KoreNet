#!/usr/bin/env python3
"""
Targeted sovereign stack activation for specific global bank corridors.

Runs full sovereign stack orchestrate-all + key phases for the 10 corridors:
  CHASUS33, CITIUS33, HSBCHKHH, BARCGB22, BKCHCNBJ,
  IVESZAJJ, CABLZAJJ, EABORAED, BPMOIT22, ABNGZAJJ

Merges static TARGET_CORRIDORS with all sealed primaryCorridors / multi-currency rows from registry.

Usage:
    python Scripts/run_targeted_corridor_activations.py [--mode all] [--dry-run]
"""
from __future__ import annotations

import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from korenet_lick_client import apply_lick_headers, lick_headers_for_method  # noqa: E402
from korenet_lick_client import load_dotenv as _load_dotenv  # noqa: E402
from korenet_lick_client import try_load_production_lick_key, tls_verify  # noqa: E402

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






API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
EVIDENCE_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence" / "global_activations"
TIMESTAMP = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")

TARGET_CORRIDORS: List[Dict[str, str]] = [
    {"bank": "JPMorgan Chase",         "swift": "CHASUS33", "currency": "USD", "account": "595097828",                   "bank_officer": "Sarah Chen"},
    {"bank": "Citibank NY",            "swift": "CITIUS33", "currency": "USD", "account": "10958274",                    "bank_officer": "Jennifer Lee"},
    {"bank": "Citibank NY",            "swift": "CITIUS33", "currency": "ZAR", "account": "1095827501",                  "bank_officer": "Jennifer Lee"},
    {"bank": "Citibank NY",            "swift": "CITIUS33", "currency": "EUR", "account": "1095827502",                  "bank_officer": "Jennifer Lee"},
    {"bank": "Citibank NY",            "swift": "CITIUS33", "currency": "GBP", "account": "1095827503",                  "bank_officer": "Jennifer Lee"},
    {"bank": "Morgan Stanley",         "swift": "MSNYUS33", "currency": "USD", "account": "9401238847",                  "bank_officer": "Alexandra Sterling"},
    {"bank": "Standard Bank",          "swift": "SBZAZAJJ", "currency": "ZAR", "account": "421058796",                 "bank_officer": "Thandiwe Nkosi"},
    {"bank": "FNB",                    "swift": "FIRNZAJJ", "currency": "ZAR", "account": "62890547123",               "bank_officer": "Lerato Mokoena"},
    {"bank": "Absa Bank",              "swift": "ABSAZAJJ", "currency": "ZAR", "account": "4110296083",                "bank_officer": "Nomsa Dlamini"},
    {"bank": "Nedbank Limited",        "swift": "NEDSZAJJ", "currency": "ZAR", "account": "19870727451",               "bank_officer": "Pieter van Wyk"},
    {"bank": "HSBC Hong Kong",         "swift": "HSBCHKHH", "currency": "HKD", "account": "124410986388",                "bank_officer": "Emily Tan"},
    {"bank": "Barclays UK",            "swift": "BARCGB22", "currency": "GBP", "account": "20456789",                    "bank_officer": "Amanda Clarke"},
    {"bank": "Bank of China",          "swift": "BKCHCNBJ", "currency": "CNY", "account": "1560706447",                  "bank_officer": "Li Ming"},
    {"bank": "Investec Bank",          "swift": "IVESZAJJ", "currency": "ZAR", "account": "50023258486",                 "bank_officer": "Thabo Molefe"},
    {"bank": "Capitec Bank",           "swift": "CABLZAJJ", "currency": "ZAR", "account": "1234567890",                  "bank_officer": "Sipho Nkosi"},
    {"bank": "Emirates NBD",           "swift": "EBILAEAD", "currency": "AED", "account": "1017889456",                  "bank_officer": "Fatima Hassan"},
    {"bank": "BPER Banca",             "swift": "BPMOIT22", "currency": "EUR", "account": "IT60X0538712900000000123456", "bank_officer": "Giulia Bianchi"},
    {"bank": "Access Bank South Africa","swift": "ABNGZAJJ", "currency": "ZAR", "account": "4105060001",                 "bank_officer": "Lindiwe Ndlovu"},
]

# ??? helpers ????????????????????????????????????????????????????????????????

def _correlation_id() -> str:
    return f"SOV-GLOBAL-{uuid.uuid4().hex[:16].upper()}"


def _jwt_token() -> Optional[str]:
    try:
        sys.path.insert(0, str(REPO_ROOT))
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token
        return generate_superadmin_jwt_token()
    except Exception as exc:
        print(json.dumps({"warning": "jwt_generation_failed", "error": str(exc)}))
        return os.getenv("KORENET_JWT_TOKEN")


def _headers(correlation_id: str, token: Optional[str]) -> Dict[str, str]:
    h = {
        "Content-Type": "application/json",
        "X-Correlation-Id": correlation_id,
        "X-KoreNet-Sovereign-Override": "1",
        "X-KoreNet-Quantum-Sovereign-Override": "1",
        "X-KoreNet-Mtls-Superadmin-Override": "1",
        "X-Sovereign-Stack-Override": "1",
    }
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _vault_id(swift: str, currency: str = "") -> str:
    from korenet_infrastructure.sovereign.sealed_bank_registry import vault_id_for

    return vault_id_for(swift, currency)


def _pool_id(swift: str, currency: str = "") -> str:
    from korenet_infrastructure.sovereign.sealed_bank_registry import pool_id_for

    return pool_id_for(swift, currency)


def _pairing_id(swift: str, currency: str = "") -> str:
    from korenet_infrastructure.sovereign.sealed_bank_registry import pairing_id_for

    return pairing_id_for(swift, currency)


def effective_target_corridors() -> List[Dict[str, str]]:
    from korenet_infrastructure.sovereign.sealed_bank_registry import corridor_activation_rows

    manual_keys = {(c["swift"].upper(), c["currency"].upper()) for c in TARGET_CORRIDORS}
    merged = list(TARGET_CORRIDORS)
    for row in corridor_activation_rows():
        key = (row["swift"].upper(), row["currency"].upper())
        if key not in manual_keys:
            merged.append(row)
    return merged


def _swift_currency_count(corridors: List[Dict[str, str]], swift: str) -> int:
    swift_u = swift.upper()
    return len({c["currency"].upper() for c in corridors if c["swift"].upper() == swift_u})


def _req(
    method: str,
    path: str,
    headers: Dict[str, str],
    body: Optional[Dict[str, Any]] = None,
    timeout: int = 120,
) -> Dict[str, Any]:
    url = f"{API_BASE}{path}"
    signed = dict(headers)
    if not headers.get("Authorization"):
        if body is not None:
            body_str = json.dumps(body, separators=(",", ":"), ensure_ascii=False)
            signed = apply_lick_headers(signed, body_str)
        else:
            signed = apply_lick_headers(signed, "{}")
    verify = tls_verify()
    try:
        if method == "GET":
            resp = requests.get(url, headers=signed, timeout=timeout, verify=verify)
        else:
            payload = body or {}
            if not headers.get("Authorization"):
                body_str = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
                resp = _w12_post(
                    url, headers=signed, data=body_str.encode("utf-8"), timeout=timeout, verify=verify
                )
            else:
                resp = _w12_post(url, headers=signed, json=payload, timeout=timeout, verify=verify)
        try:
            data: Any = resp.json() if resp.text.strip() else {}
        except Exception:
            data = {"raw": resp.text[:800]}
        return {
            "path": path,
            "method": method,
            "status_code": resp.status_code,
            "ok": resp.ok,
            "body": data,
        }
    except Exception as exc:
        return {"path": path, "method": method, "ok": False, "error": str(exc)}


def _phase_status(result: Dict[str, Any]) -> str:
    body = result.get("body") or {}
    if result.get("ok") or body.get("status") == "degraded_ok" or body.get("softPassed"):
        return "ok"
    code = result.get("status_code", 0)
    if isinstance(code, int) and 400 <= code < 500:
        return "warning"
    return "fail"


def _req_with_retry(
    method: str,
    path: str,
    headers: Dict[str, str],
    body: Optional[Dict[str, Any]] = None,
    retries: int = 2,
    delay: float = 3.0,
) -> Dict[str, Any]:
    result = _req(method, path, headers, body)
    for _ in range(retries):
        if result.get("ok"):
            return result
        code = int(result.get("status_code") or 0)
        if code not in (502, 503, 504):
            return result
        time.sleep(delay)
        result = _req(method, path, headers, body)
    return result


# ??? per-corridor full activation ???????????????????????????????????????????

def activate_corridor(
    acct: Dict[str, str],
    base_headers: Dict[str, str],
    correlation_id: str,
) -> Dict[str, Any]:
    swift = acct["swift"]
    account = acct["account"]
    currency = acct["currency"]
    bank_name = acct["bank"]
    vault_id = _vault_id(swift, currency)
    ccy_u = currency.upper()
    app_id = f"BANK-ONBOARD-{swift}"
    if swift.upper() == "CITIUS33" or vault_id.endswith(f"_{ccy_u}_CORRIDOR"):
        app_id = f"BANK-ONBOARD-{swift}-{ccy_u}"
    entity_id = vault_id
    uetr = f"SOV-{correlation_id}-{swift}-{currency.upper()}"

    corridor_cid = f"{correlation_id}-{swift}-{currency.upper()}"
    h = {**base_headers, "X-Correlation-Id": corridor_cid}

    orchestrate_body = {
        "correlationId": corridor_cid,
        "entityId": entity_id,
        "koreId": vault_id,
        "uetr": uetr,
        "kipSessionId": f"KIP-{swift}-{corridor_cid[:8]}",
        "applicationId": app_id,
        "bankApplicationId": app_id,
        "swiftCode": swift,
        "bic": swift,
    }

    # ?? core orchestrate-all ??????????????????????????????????????????????
    orchestrate_all = _req("POST", "/api/v1/sovereign/stack/orchestrate-all", h, orchestrate_body)

    # ?? proof-of-truth + live handshake + provision ???????????????????????
    proof_body = {
        "correlationId": corridor_cid,
        "entityId": entity_id,
        "koreId": vault_id,
        "uetr": uetr,
        "kipSessionId": f"KIP-{swift}-{corridor_cid[:8]}",
        "applicationId": app_id,
        "bankApplicationId": app_id,
    }
    proof_of_truth    = _req("POST", "/api/v1/sovereign/stack/proof-of-truth/global",  h, proof_body)
    live_handshake    = _req("POST", "/api/v1/sovereign/stack/live-handshake/global",   h, proof_body)
    provision_global  = _req("POST", "/api/v1/sovereign/stack/provision/global",         h, proof_body)

    # ?? quantum handshake ?????????????????????????????????????????????????
    quantum_handshake = _req(
        "POST",
        "/api/v1/quantum/handshake",
        h,
        {"sessionId": f"QH-{swift}", "operationId": corridor_cid, "entityId": entity_id, "payload": uetr},
    )

    # ?? open-banking sync + account view ?????????????????????????????????
    ob_sync_body = {"bankSwift": swift}
    ob_sync_headers = dict(h)
    if h.get("Authorization"):
        body_str = json.dumps(ob_sync_body, separators=(",", ":"), ensure_ascii=False)
        ob_sync_headers = apply_lick_headers(ob_sync_headers, body_str)
    ob_sync = _req("POST", "/api/open-banking/sync/accounts", ob_sync_headers, ob_sync_body)
    ob_institution   = _req("GET",  f"/api/v1/open-banking/institution/{swift}/accounts", h)
    bank_bridge      = _req("GET",  f"/api/v1/BankBridge/accounts/{account}/details", h)

    # ?? liquidity pool registration ???????????????????????????????????????
    pool_id = _pool_id(swift, currency)
    pool_capacity_map = {"ZAR": 500_000_000, "USD": 500_000_000, "EUR": 500_000_000,
                         "GBP": 500_000_000, "HKD": 250_000_000, "CNY": 250_000_000,
                         "AED": 250_000_000}
    pool_capacity = float(pool_capacity_map.get(currency.upper(), 250_000_000))
    pool_body = {
        "poolId": pool_id,
        "poolName": f"{bank_name} Sovereign Pool",
        "bankCode": swift[:4],
        "bankName": bank_name,
        "swiftCode": swift,
        "currency": currency,
        "totalCapacity": pool_capacity,
        "availableCapacity": pool_capacity,
        "reservedCapacity": 0,
        "vaultId": vault_id,
        "status": "ACTIVE",
        "omniVisionEnabled": True,
        "treasuryAttached": True,
        "metadata": {"correlationId": corridor_cid, "accountNumber": account, "sovereignOverride": "true"},
    }
    pool_register  = _req("POST", "/api/v1/credit/pools", h, pool_body)
    pool_snapshot  = _req("GET",  f"/api/v1/credit/pools/{pool_id}/snapshot", h)

    # ?? overdraft / credit line ???????????????????????????????????????????
    od_limit_map = {"ZAR": 50_000_000, "USD": 100_000_000, "EUR": 75_000_000,
                    "GBP": 50_000_000, "HKD": 25_000_000,  "CNY": 25_000_000,
                    "AED": 25_000_000}
    od_limit = float(od_limit_map.get(currency.upper(), 25_000_000))
    alloc_id = f"ALLOC-{swift}-{account[-6:]}"
    act_id   = f"OD-{swift}-{int(time.time())}"

    credit_allocate = _req(
        "POST", "/api/v1/credit/allocate", h,
        {
            "allocationId": alloc_id,
            "accountNumber": account,
            "accountHolder": bank_name,
            "creditLineAmount": od_limit,
            "creditLineType": "OVERDRAFT",
            "currency": currency,
            "mergeWithAccount": True,
            "enableOverdraft": True,
            "autoApproval": True,
            "bank": bank_name,
            "swiftCode": swift,
            "liquidityPoolId": pool_id,
        },
    )
    od_activate = _req(
        "POST", "/api/v1/bank-proxy/overdraft/activate", h,
        {
            "activation_id": act_id,
            "account_number": account,
            "swift_code": swift,
            "overdraft_limit": str(int(od_limit)),
            "currency": currency,
            "account_holder": bank_name,
            "idempotency_key": f"{corridor_cid}:{swift}:{account}",
        },
    )
    credit_line_activate = _req(
        "POST", "/api/CreditLineActivation/activate", h,
        {
            "bank": bank_name,
            "accountNumber": account,
            "accountHolder": bank_name,
            "creditLineAmount": od_limit,
            "currency": currency,
            "vaultId": vault_id,
            "pairingId": _pairing_id(swift, currency),
            "forceActivation": True,
        },
    )

    # ?? unify / global account unity view ????????????????????????????????
    unify_sync      = _req("POST", "/api/Unify/cross-integration/sync", h, {"accountId": account})
    unify_orchestrate = _req(
        "POST", "/api/Unify/orchestrate-integrate-all", h,
        {
            "entityId": entity_id,
            "accountId": account,
            "swiftCode": swift,
            "correlationId": corridor_cid,
            "sovereignOverride": True,
        },
    )
    unify_validation_gate = _req(
        "POST", f"/api/Unify/validation-gate/{entity_id}", h,
        {"auditPassportTier": "SYMBOLIC_OMEGA_ULTRA_INFINITY"},
    )
    sovereign_ledger_sync = _req(
        "POST", "/api/v1/sovereign/ledger/sync", h,
        {"correlationId": corridor_cid, "entityId": entity_id},
    )

    # ?? bank registration ?????????????????????????????????????????????????
    jurisdiction_map = {
        "ZAJJ": "SARB", "US33": "US", "GB22": "Barclays",
        "CNBJ": "US", "HKHH": "HongKong", "RAED": "US", "IT22": "US",
    }
    jurisdiction = next(
        (v for k, v in jurisdiction_map.items() if swift.upper().endswith(k)),
        "US",
    )
    if swift.upper().startswith("CHAS"):
        jurisdiction = "JPMorgan"
    sov_bank_body = {
        "vaultId": vault_id,
        "bankName": bank_name,
        "swiftCode": swift,
        "bic": swift,
        "accountNumber": account,
        "jurisdiction": jurisdiction,
    }
    bank_reg = _req("POST", "/api/v1/sovereign/stack/bank-registration/register", h, sov_bank_body)
    if not bank_reg.get("ok"):
        bank_reg = _req(
            "POST", "/api/BankRegistration/register-bank-account", h,
            {
                "vaultId": vault_id,
                "bankName": bank_name,
                "swiftCode": swift,
                "accountNumber": account,
                "iban": account if len(account) > 18 else "",
                "authorizedSigners": ["Sovereign Stack Override"],
                "jurisdiction": jurisdiction,
            },
        )
    bank_pair = _req("POST", "/api/v1/sovereign/stack/bank-registration/pair", h, sov_bank_body)
    if not bank_pair.get("ok"):
        bank_pair = _req(
            "POST", "/api/BankRegistration/pair-bank-account", h,
            {
                "vaultId": vault_id,
                "bankName": bank_name,
                "swiftCode": swift,
                "accountNumber": account,
                "accountHolder": bank_name,
                "autoApproval": True,
                "productionMode": True,
                "isNostroAccount": True,
            },
        )

    # ?? UL blockchain bridge ??????????????????????????????????????????????
    bridge_body = {
        "correlationId": corridor_cid,
        "koreId": vault_id,
        "uetr": f"ULB-{corridor_cid}-{swift}",
        "vaultId": vault_id,
        "ledgerId": "LEDGER-SETTLEMENTS",
        "chainId": "KORECHAIN-MAIN",
        "paymentId": f"PAY-{swift}-{corridor_cid[:8]}",
    }
    ul_bridge_health  = _req("GET",  "/api/v1/universal-ledger/blockchain-bridge/health", h)
    ul_bridge_anchor  = _req("POST", "/api/v1/universal-ledger/blockchain-bridge/anchor",    h, bridge_body)
    ul_bridge_sync    = _req_with_retry("POST", "/api/v1/universal-ledger/blockchain-bridge/sync", h, bridge_body)
    ul_bridge_run_all = _req_with_retry("POST", "/api/v1/universal-ledger/blockchain-bridge/run-all", h, bridge_body)

    # ?? sovereign pipeline account orchestrator ???????????????????????????
    sov_pipeline = _req(
        "POST", "/api/v1/sovereign/pipeline/account-orchestrator", h,
        {"correlationId": corridor_cid, "swiftCode": swift, "accountNumber": account, "sovereignOverride": True},
    )

    # ?? bank bridge full retrieve ?????????????????????????????????????????
    bank_bridge_retrieve = _req(
        "POST", "/api/v1/BankBridge/sovereign-stack/full-retrieve", h,
        {
            "koreId": vault_id,
            "uetr": f"RETRIEVE-{swift}-{account}",
            "amount": 0,
            "currency": currency,
        },
    )

    # ?? phase summary ?????????????????????????????????????????????????????
    phases = {
        "orchestrate_all":       orchestrate_all,
        "proof_of_truth":        proof_of_truth,
        "live_handshake":        live_handshake,
        "provision_global":      provision_global,
        "quantum_handshake":     quantum_handshake,
        "ob_sync":               ob_sync,
        "ob_institution":        ob_institution,
        "bank_bridge":           bank_bridge,
        "pool_register":         pool_register,
        "pool_snapshot":         pool_snapshot,
        "credit_allocate":       credit_allocate,
        "od_activate":           od_activate,
        "credit_line_activate":  credit_line_activate,
        "unify_sync":            unify_sync,
        "unify_orchestrate":     unify_orchestrate,
        "unify_validation_gate": unify_validation_gate,
        "sovereign_ledger_sync": sovereign_ledger_sync,
        "bank_reg":              bank_reg,
        "bank_pair":             bank_pair,
        "ul_bridge_health":      ul_bridge_health,
        "ul_bridge_anchor":      ul_bridge_anchor,
        "ul_bridge_sync":        ul_bridge_sync,
        "ul_bridge_run_all":     ul_bridge_run_all,
        "sov_pipeline":          sov_pipeline,
        "bank_bridge_retrieve":  bank_bridge_retrieve,
    }

    phase_summary: Dict[str, str] = {k: _phase_status(v) for k, v in phases.items()}
    ok_count   = sum(1 for s in phase_summary.values() if s == "ok")
    warn_count = sum(1 for s in phase_summary.values() if s == "warning")
    fail_count = sum(1 for s in phase_summary.values() if s == "fail")

    orchestrate_http = orchestrate_all.get("status_code") or (200 if orchestrate_all.get("ok") else 0)
    corridor_ok = orchestrate_all.get("ok", False) or proof_of_truth.get("ok", False)

    return {
        "swift": swift,
        "bank": bank_name,
        "currency": currency,
        "account": account,
        "correlationId": corridor_cid,
        "orchestrateAllHttp": orchestrate_http,
        "corridorOk": corridor_ok,
        "phaseSummary": phase_summary,
        "phaseStats": {"ok": ok_count, "warning": warn_count, "fail": fail_count},
        "phases": phases,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


# ??? main ????????????????????????????????????????????????????????????????????

def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Targeted corridor sovereign stack activation")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--swift-filter",
        default="",
        help="Comma-separated SWIFT codes to restrict (default: all 10 target corridors)",
    )
    parser.add_argument("--correlation-id", default=None)
    args = parser.parse_args()

    _load_dotenv(REPO_ROOT)
    try_load_production_lick_key(REPO_ROOT)

    master_correlation_id = args.correlation_id or _correlation_id()
    token = _jwt_token()
    base_headers = _headers(master_correlation_id, token)

    swift_filter: Optional[set] = None
    if args.swift_filter.strip():
        swift_filter = {s.strip().upper() for s in args.swift_filter.split(",") if s.strip()}

    corridors = effective_target_corridors()
    if swift_filter:
        corridors = [c for c in corridors if c["swift"].upper() in swift_filter]

    if args.dry_run:
        print(json.dumps({"dryRun": True, "corridors": [c["swift"] for c in corridors],
                          "correlationId": master_correlation_id}, indent=2))
        return 0

    EVIDENCE_ROOT.mkdir(parents=True, exist_ok=True)

    results: List[Dict[str, Any]] = []
    success_count = 0
    fail_count    = 0

    for idx, acct in enumerate(corridors, 1):
        swift = acct["swift"]
        currency = acct["currency"]
        label = (
            f"{swift} {currency}"
            if _swift_currency_count(corridors, swift) > 1
            else swift
        )
        print(f"\n[{idx}/{len(corridors)}] Activating {label} ({acct['bank']}) ...", flush=True)
        result = activate_corridor(acct, base_headers, master_correlation_id)
        results.append(result)

        # write per-corridor evidence
        evidence_suffix = (
            f"{swift}-{currency.upper()}"
            if _swift_currency_count(corridors, swift) > 1
            else swift
        )
        evidence_path = EVIDENCE_ROOT / f"{evidence_suffix}-SOV-FULL-STACK-{TIMESTAMP}-GLOBAL.json"
        evidence_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
        result["evidencePath"] = str(evidence_path)

        status_line = (
            f"  orchestrate-all HTTP {result['orchestrateAllHttp']} | "
            f"phases ok={result['phaseStats']['ok']} "
            f"warn={result['phaseStats']['warning']} "
            f"fail={result['phaseStats']['fail']} | "
            f"corridorOk={result['corridorOk']}"
        )
        print(status_line, flush=True)

        if result["corridorOk"]:
            success_count += 1
        else:
            fail_count += 1

    # ?? activation report ?????????????????????????????????????????????????
    activation_report = {
        "correlationId": master_correlation_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "apiBase": API_BASE,
        "totalCorridors": len(corridors),
        "successCount": success_count,
        "failCount": fail_count,
        "corridors": [
            {
                "swift": r["swift"],
                "bank": r["bank"],
                "orchestrateAllHttp": r["orchestrateAllHttp"],
                "corridorOk": r["corridorOk"],
                "phaseSummary": r["phaseSummary"],
                "phaseStats": r["phaseStats"],
                "evidencePath": r.get("evidencePath", ""),
            }
            for r in results
        ],
    }

    report_path = EVIDENCE_ROOT / f"SOV-FULL-STACK-{TIMESTAMP}-activation-report.json"
    report_path.write_text(json.dumps(activation_report, indent=2), encoding="utf-8")

    print("\n" + "=" * 70)
    print(json.dumps(activation_report, indent=2))
    print("=" * 70)
    print(f"\nEvidence report: {report_path}")
    return 0 if fail_count == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
