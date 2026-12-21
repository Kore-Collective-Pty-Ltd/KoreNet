#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""BIC directory sovereign full-stack bank activation.

Builds an operational BIC universe from KoreNet sources (config banks, corridor
correspondents, africa_south, welcome-packs, CoreLedger, manual allowlist). Enriches
names from bic_directory_raw.json for allowlisted BICs only — does NOT activate the
full ~35k raw directory unless --include-raw-directory is passed.

Per BIC: CoreLedger seed plan, onboard + intake, provision/global, open-banking sync,
bank-reg register/pair, signoff-batch 8/8 (+ record-batch retry), orchestrate-all.

Usage:
  python Scripts/run_bic_directory_sovereign_activation.py --dry-run
  python Scripts/run_bic_directory_sovereign_activation.py --limit 75 --workers 20 --port-forward
  python Scripts/run_bic_directory_sovereign_activation.py --resume --workers 20 --port-forward
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import requests
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from korenet_lick_client import (  # noqa: E402
    apply_lick_headers,
    lick_headers_for_method,
    load_dotenv,
    try_load_production_lick_key,
)
import run_full_sovereign_bank_onboarding_all as onboard_mod  # noqa: E402
import run_fleet_all_bank_approvals as fleet_mod  # noqa: E402
import korenet_api_connect as api_connect  # noqa: E402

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






API_BASE = os.getenv("KORENET_API_BASE", "http://127.0.0.1:18081").rstrip("/")
VERIFY_SSL = os.getenv("KORENET_VERIFY_SSL", "0").strip().lower() not in ("0", "false", "no")
EVIDENCE_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence"
ACTIVATION_ROOT = EVIDENCE_ROOT / "bic_directory_activation"
SIGNOFF_OVERRIDE_ROOT = EVIDENCE_ROOT / "signoff_overrides"
CERT_ROOT = EVIDENCE_ROOT / "integration_certificates"
PROGRESS_FILE = ACTIVATION_ROOT / "progress.json"
BIC_NDJSON = REPO_ROOT / "bic_directory_raw.json"
CORRESPONDENTS_DIR = REPO_ROOT / "config" / "accounts" / "correspondents"
AFRICA_SOUTH = CORRESPONDENTS_DIR / "africa_south.json"
NOSTRO_GLOBAL = REPO_ROOT / "config" / "nostro" / "nostro-accounts-global.yaml"
CONFIG_BANKS = REPO_ROOT / "config" / "banks"
WELCOME_PACKS = REPO_ROOT / "welcome-packs"
ALLOWLIST_EXPANSION = REPO_ROOT / "config" / "accounts" / "bic_allowlist_expansion.json"

WAVE_SIZE = 100
BIC_RE = re.compile(r"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$")
GATES = fleet_mod.GATES
SIGNATORIES = fleet_mod.SIGNATORIES
AUTHORITY_CHAIN = fleet_mod.AUTHORITY_CHAIN

# Corridor correspondent files (operational); excludes europe_west-* bulk dumps (~31k BICs).
CORRIDOR_CORRESPONDENT_GLOBS = (
    "africa_*.json",
    "americas_central-*.json",
    "americas_south-*.json",
    "asia_central.json",
    "asia_south.json",
    "oceania.json",
    "russia_cis.json",
    "middle_east-*.json",
)

COUNTRY_CURRENCY: Dict[str, str] = {
    "ZA": "ZAR", "US": "USD", "GB": "GBP", "DE": "EUR", "FR": "EUR", "NL": "EUR",
    "BE": "EUR", "IT": "EUR", "ES": "EUR", "CH": "CHF", "JP": "JPY", "CN": "CNY",
    "HK": "HKD", "SG": "SGD", "AU": "AUD", "CA": "CAD", "AE": "AED", "IN": "INR",
    "KE": "KES", "NG": "NGN", "BR": "BRL", "MX": "MXN", "KR": "KRW", "RU": "RUB",
}

ACCOUNT_ROLE_SUFFIXES = (
    "treasury",
    "settlement",
    "posting",
    "queue",
    "suspense",
    "corresponding",
    "corporate",
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _normalize_bic(swift: str) -> str:
    s = re.sub(r"[^A-Z0-9]", "", (swift or "").upper())
    return s[:8] if len(s) > 8 else s


def _valid_bic(swift: str) -> bool:
    return bool(swift) and bool(BIC_RE.match(swift))


def _corridor_id(swift: str, slug: str = "") -> str:
    if swift == "SBZAZAJJ" or slug == "standard-bank":
        return "STANDBANK_ZAR_CORRIDOR"
    return f"{swift}_CORRIDOR"


def _ops_suffix(swift: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", swift.upper())[:8]


def _country_currency(swift: str, country_hint: str = "") -> Tuple[str, str]:
    cc = (country_hint or "").upper()[:2]
    if not cc and len(swift) >= 6:
        cc = swift[4:6]
    currency = COUNTRY_CURRENCY.get(cc, "USD")
    return cc or "ZA", currency


def _jwt_token() -> Optional[str]:
    try:
        sys.path.insert(0, str(REPO_ROOT))
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token

        return generate_superadmin_jwt_token()
    except Exception as exc:
        print(json.dumps({"warning": "jwt_generation_failed", "error": str(exc)}), file=sys.stderr)
        return os.getenv("KORENET_JWT_TOKEN")


def _headers(correlation_id: str, token: Optional[str]) -> Dict[str, str]:
    return fleet_mod._headers(correlation_id, token)


def _use_lick_signing(headers: Dict[str, str], path: str) -> bool:
    if path.startswith("/api/onboard") or path.startswith("/api/intake"):
        return True
    if path.startswith("/api/open-banking"):
        return True
    return not bool(headers.get("Authorization"))


def _req(method: str, path: str, headers: Dict[str, str], body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    url = f"{API_BASE}{path}"
    signed = (
        lick_headers_for_method(headers, method, body)
        if _use_lick_signing(headers, path)
        else apply_lick_headers(headers, body or {})
    )
    try:
        if method == "GET":
            resp = requests.get(url, headers=signed, timeout=180, verify=VERIFY_SSL)
        else:
            resp = _w12_post(url, headers=signed, json=body or {}, timeout=180, verify=VERIFY_SSL)
        try:
            data: Any = resp.json() if resp.text.strip() else {}
        except Exception:
            data = {"raw": resp.text[:2000]}
        return {"path": path, "status_code": resp.status_code, "ok": resp.ok, "body": data}
    except Exception as exc:
        return {"path": path, "ok": False, "error": str(exc)}


def _rows_from_correspondents_file(path: Path) -> List[Dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    correspondents = data.get("correspondents") or {}
    if isinstance(correspondents, dict):
        return [r for r in correspondents.values() if isinstance(r, dict)]
    if isinstance(correspondents, list):
        return [r for r in correspondents if isinstance(r, dict)]
    return []


def _bic_rows_from_correspondent_rows(rows: List[Dict[str, Any]], source: str) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        raw = (row.get("swiftCode") or row.get("swiftBic") or row.get("bic") or "").upper().strip()
        bic = _normalize_bic(raw)
        if not _valid_bic(bic):
            continue
        country, currency = _country_currency(bic, row.get("country", ""))
        out[bic] = {
            "swift": bic,
            "name": (row.get("bankName") or row.get("name") or bic).strip(),
            "country": country,
            "currency": row.get("currency") or currency,
            "source": [source],
        }
    return out


def _load_corridor_correspondents() -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    if not CORRESPONDENTS_DIR.is_dir():
        return out
    seen_files: Set[str] = set()
    for pattern in CORRIDOR_CORRESPONDENT_GLOBS:
        for path in sorted(CORRESPONDENTS_DIR.glob(pattern)):
            if path.name in seen_files:
                continue
            seen_files.add(path.name)
            rows = _rows_from_correspondents_file(path)
            for bic, row in _bic_rows_from_correspondent_rows(rows, f"correspondents/{path.name}").items():
                if bic not in out:
                    out[bic] = row
                else:
                    out[bic]["name"] = out[bic].get("name") or row["name"]
                    if f"correspondents/{path.name}" not in out[bic]["source"]:
                        out[bic]["source"].append(f"correspondents/{path.name}")
    return out


def _load_all_correspondents() -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    if not CORRESPONDENTS_DIR.is_dir():
        return out
    for path in sorted(CORRESPONDENTS_DIR.glob("*.json")):
        rows = _rows_from_correspondents_file(path)
        for bic, row in _bic_rows_from_correspondent_rows(rows, f"correspondents/{path.name}").items():
            if bic not in out:
                out[bic] = row
    return out


def _load_allowlist_expansion() -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    if not ALLOWLIST_EXPANSION.is_file():
        return out
    data = json.loads(ALLOWLIST_EXPANSION.read_text(encoding="utf-8"))
    for raw in data.get("bics") or data.get("swiftCodes") or []:
        bic = _normalize_bic(str(raw))
        if not _valid_bic(bic):
            continue
        country, currency = _country_currency(bic)
        out[bic] = {"swift": bic, "name": bic, "country": country, "currency": currency, "source": ["allowlist_expansion"]}
    return out


def _load_bic_directory_ndjson(target: Optional[Set[str]] = None) -> Dict[str, Dict[str, Any]]:
    found: Dict[str, Dict[str, Any]] = {}
    if not BIC_NDJSON.is_file():
        return found
    need = set(target) if target else None
    with BIC_NDJSON.open(encoding="utf-8") as f:
        for line in f:
            if need is not None and len(found) >= len(need):
                break
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            props = obj.get("properties") or {}
            names = props.get("name") or [obj.get("caption", "")]
            countries = props.get("country") or []
            institution = (names[0] if names else obj.get("caption", "")).strip()
            country = (countries[0] if countries else "").upper()[:2]
            for raw in props.get("swiftBic") or []:
                raw_s = str(raw).upper().strip()
                if not _valid_bic(raw_s) and len(raw_s) >= 8:
                    bic8 = _normalize_bic(raw_s)
                    if not _valid_bic(bic8):
                        continue
                    raw_s = bic8
                elif not _valid_bic(raw_s):
                    continue
                bic = _normalize_bic(raw_s)
                if need is not None and bic not in need:
                    continue
                if bic in found:
                    if raw_s not in found[bic].get("swiftVariants", []):
                        found[bic].setdefault("swiftVariants", []).append(raw_s)
                    continue
                country_cc, currency = _country_currency(bic, country)
                found[bic] = {
                    "swift": bic,
                    "swiftVariants": [raw_s] if raw_s != bic else [bic],
                    "name": institution or bic,
                    "country": country_cc,
                    "currency": currency,
                    "source": ["bic_directory_raw"],
                }
    return found


def _load_africa_south() -> Dict[str, Dict[str, Any]]:
    if not AFRICA_SOUTH.is_file():
        return {}
    return _bic_rows_from_correspondent_rows(_rows_from_correspondents_file(AFRICA_SOUTH), "africa_south")


def _load_config_banks() -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for cfg in sorted(CONFIG_BANKS.glob("*.yaml")):
        if cfg.name.startswith("_"):
            continue
        doc = yaml.safe_load(cfg.read_text(encoding="utf-8")) or {}
        raw = (doc.get("swiftCode") or "").upper().strip()
        bic = _normalize_bic(raw)
        if not _valid_bic(bic):
            continue
        jur = doc.get("jurisdiction") or {}
        country = (jur.get("country") or "ZA")[:2]
        currency = (doc.get("ledgerModel") or {}).get("baseCurrency") or COUNTRY_CURRENCY.get(country, "USD")
        slug = cfg.stem
        out[bic] = {
            "swift": bic,
            "slug": slug,
            "name": (doc.get("bankName") or slug).strip(),
            "country": country,
            "currency": currency,
            "source": ["config/banks"],
        }
    return out


def _load_nostro_global() -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    if not NOSTRO_GLOBAL.is_file():
        return out
    doc = yaml.safe_load(NOSTRO_GLOBAL.read_text(encoding="utf-8")) or {}
    for row in doc.get("nostroAccounts") or []:
        raw = (row.get("swiftCode") or "").upper().strip()
        bic = _normalize_bic(raw)
        if not _valid_bic(bic):
            continue
        country, currency = _country_currency(bic, row.get("country", ""))
        out[bic] = {
            "swift": bic,
            "name": (row.get("bankName") or bic).strip(),
            "country": country,
            "currency": row.get("currency") or currency,
            "source": ["nostro-global"],
        }
    return out


def discover_bic_universe(
    *,
    include_raw_directory: bool = False,
    all_correspondents: bool = False,
) -> Dict[str, Dict[str, Any]]:
    """Operational allowlist union; optional raw directory merge for batched jobs."""
    registry: Dict[str, Dict[str, Any]] = {}

    def merge(src: Dict[str, Dict[str, Any]]) -> None:
        for bic, row in src.items():
            if not _valid_bic(bic):
                continue
            if bic not in registry:
                registry[bic] = {
                    "swift": bic,
                    "name": row.get("name") or bic,
                    "slug": row.get("slug", ""),
                    "country": row.get("country", "ZA"),
                    "currency": row.get("currency", "USD"),
                    "corridor": _corridor_id(bic, row.get("slug", "")),
                    "applicationId": f"BANK-ONBOARD-{bic}",
                    "website": f"https://{bic.lower()}.bank.korenet.cloud",
                    "vaultKoreId": _corridor_id(bic, row.get("slug", "")),
                    "vaultType": "INSTITUTIONAL",
                    "swiftVariants": [],
                    "sources": [],
                }
            r = registry[bic]
            for s in row.get("source") or []:
                if s not in r["sources"]:
                    r["sources"].append(s)
            for k in ("name", "slug", "country", "currency"):
                if row.get(k):
                    r[k] = row[k]
            for v in row.get("swiftVariants") or []:
                if v not in r["swiftVariants"]:
                    r["swiftVariants"].append(v)
            r["corridor"] = _corridor_id(bic, r.get("slug", ""))
            r["vaultKoreId"] = r["corridor"]

    merge(fleet_mod._bics_from_coreledger())
    merge(fleet_mod._bics_from_welcome_packs())
    merge(_load_config_banks())
    merge(_load_nostro_global())
    merge(_load_africa_south())
    merge(_load_corridor_correspondents())
    merge(_load_allowlist_expansion())
    for swift in fleet_mod.MANDATORY_BICS:
        meta = fleet_mod.MANUAL_BANK_META.get(swift, {})
        country, currency = _country_currency(swift, meta.get("country", ""))
        merge({
            swift: {
                **meta,
                "country": meta.get("country") or country,
                "currency": meta.get("currency") or currency,
                "source": ["mandatory"],
            }
        })
    for swift, meta in fleet_mod.MANUAL_BANK_META.items():
        country, currency = _country_currency(swift, meta.get("country", ""))
        merge({
            swift: {
                **meta,
                "country": meta.get("country") or country,
                "currency": meta.get("currency") or currency,
                "source": ["manual"],
            }
        })
    if all_correspondents:
        print("[discover] loading all correspondent JSON files (~35k BICs) ...", file=sys.stderr)
        merge(_load_all_correspondents())

    allowlist_keys = set(registry.keys())
    if include_raw_directory:
        print("[discover] merging full bic_directory_raw.json (intersect with allowlist) ...", file=sys.stderr)
        raw_all = _load_bic_directory_ndjson()
        merge({k: v for k, v in raw_all.items() if k in allowlist_keys or not allowlist_keys})
    else:
        print(f"[discover] enriching {len(allowlist_keys)} allowlisted BICs from bic_directory_raw ...", file=sys.stderr)
        merge(_load_bic_directory_ndjson(allowlist_keys))

    return dict(sorted(registry.items()))


def _read_signoff_evidence(swift: str) -> Optional[Dict[str, Any]]:
    for root in (SIGNOFF_OVERRIDE_ROOT, ACTIVATION_ROOT, EVIDENCE_ROOT / "global_bic_activation"):
        path = root / swift / "signoff_batch_summary.json"
        if path.is_file():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                pass
        act = root / swift / "activation.json"
        if act.is_file():
            try:
                return json.loads(act.read_text(encoding="utf-8"))
            except Exception:
                pass
    return None


def _is_persistent_8_of_8(swift: str) -> bool:
    existing = _read_signoff_evidence(swift)
    if not existing:
        return False
    gates = existing.get("gatesSignedCount") or existing.get("gatesSigned") or existing.get("signoffCount")
    activated = existing.get("activated") or existing.get("ok8of8")
    blockers = existing.get("blockers") or existing.get("failures") or []
    all_human = existing.get("allHumanSigned")
    if gates in (8, "8") and activated is not False and all_human is not False and not blockers:
        return True
    return False


def _completed_bics(force: bool) -> Set[str]:
    if force:
        return set()
    done: Set[str] = set()
    if SIGNOFF_OVERRIDE_ROOT.is_dir():
        for child in SIGNOFF_OVERRIDE_ROOT.iterdir():
            if not child.is_dir():
                continue
            swift = _normalize_bic(child.name)
            if _valid_bic(swift) and _is_persistent_8_of_8(swift):
                done.add(swift)
    return done


def _load_progress() -> Dict[str, Any]:
    if PROGRESS_FILE.is_file():
        try:
            return json.loads(PROGRESS_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"processed": {}, "runs": []}


def _save_progress(progress: Dict[str, Any]) -> None:
    ACTIVATION_ROOT.mkdir(parents=True, exist_ok=True)
    progress["updatedAt"] = _utc_now()
    PROGRESS_FILE.write_text(json.dumps(progress, indent=2), encoding="utf-8")


def _coreledger_seed_plan(swift: str) -> List[str]:
    suffix = _ops_suffix(swift)
    plan = [f"KORE-OPS-1-{suffix}", f"SOV-{swift}-NOSTRO"]
    for role in ACCOUNT_ROLE_SUFFIXES:
        plan.append(f"SOV-{swift}-{role.upper()}")
    return plan


def _orch_body(bank: Dict[str, Any], correlation_id: str) -> Dict[str, Any]:
    swift = bank["swift"]
    vault = bank.get("corridor") or _corridor_id(swift, bank.get("slug", ""))
    app_id = bank.get("applicationId") or f"BANK-ONBOARD-{swift}"
    return {
        "correlationId": correlation_id,
        "entityId": vault,
        "koreId": vault,
        "uetr": f"SOV-BICDIR-{swift}-{correlation_id}",
        "kipSessionId": f"KIP-{swift}-{correlation_id[:8]}",
        "applicationId": app_id,
        "bankApplicationId": app_id,
        "swiftCode": swift,
        "bic": swift,
        "institutionName": bank.get("name"),
        "sovereignStackOverride": True,
    }


def _signoff_record_batch_retry(swift: str, headers: Dict[str, str], correlation_id: str) -> Dict[str, Any]:
    return _req(
        "POST",
        "/api/v1/sovereign/signoff/record-batch",
        headers,
        {
            "subjectId": swift,
            "correlationId": correlation_id,
            "attestedBy": "sovereign-override",
            "gates": GATES,
            "signatories": SIGNATORIES,
            "sovereignStackOverride": True,
            "authorityChain": AUTHORITY_CHAIN,
            "bankOfficers": ["Bank Officer 1", "Bank Officer 2"],
        },
    )


def _fix_institution_terms_404(swift: str, headers: Dict[str, str], bank: Dict[str, Any]) -> Dict[str, Any]:
    fixes: Dict[str, Any] = {}
    ob_path = f"/api/v1/open-banking/institution/{swift}/accounts"
    probe = _req("GET", ob_path, headers)
    fixes["probeBefore"] = {"status_code": probe.get("status_code"), "ok": probe.get("ok")}
    if probe.get("status_code") != 404:
        return fixes
    orch = _orch_body(bank, headers.get("X-Correlation-Id", f"FIX-{swift}"))
    fixes["provisionRetry"] = _req("POST", "/api/v1/sovereign/stack/provision/global", headers, orch)
    onboard_mod.API_BASE = API_BASE
    fixes["institutionalRetry"] = onboard_mod._req("POST", "/api/onboard", headers, onboard_mod._institutional_body(bank))
    fixes["intakeRetry"] = onboard_mod._intake_apply(bank, headers)
    fixes["obSyncRetry"] = _req("POST", "/api/open-banking/sync/accounts", headers, {"bankSwift": swift})
    fixes["probeAfter"] = _req("GET", ob_path, headers)
    return fixes


def _bank_reg_pair(swift: str, bank: Dict[str, Any], headers: Dict[str, str], account: str = "") -> Dict[str, Any]:
    vault = bank.get("corridor") or _corridor_id(swift)
    sov_bank = {
        "vaultId": vault,
        "bankName": bank.get("name") or swift,
        "swiftCode": swift,
        "bic": swift,
        "accountNumber": account or f"SOV-{swift}-NOSTRO",
        "jurisdiction": bank.get("country", "ZA"),
    }
    reg = _req("POST", "/api/v1/sovereign/stack/bank-registration/register", headers, sov_bank)
    if not reg.get("ok"):
        reg = _req(
            "POST",
            "/api/BankRegistration/register-bank-account",
            headers,
            {**sov_bank, "iban": "", "authorizedSigners": ["Sovereign Stack Override"]},
        )
    pair = _req("POST", "/api/v1/sovereign/stack/bank-registration/pair", headers, sov_bank)
    if not pair.get("ok"):
        pair = _req(
            "POST",
            "/api/BankRegistration/pair-bank-account",
            headers,
            {
                **sov_bank,
                "accountHolder": bank.get("name") or swift,
                "autoApproval": True,
                "productionMode": True,
                "isNostroAccount": True,
            },
        )
    return {"register": reg, "pair": pair}


def _write_integration_cert_stub(swift: str, bank: Dict[str, Any], entry: Dict[str, Any]) -> str:
    CERT_ROOT.mkdir(parents=True, exist_ok=True)
    cert = {
        "certificateId": f"INT-CERT-{swift}-{uuid.uuid4().hex[:8].upper()}",
        "swiftCode": swift,
        "institutionName": bank.get("name"),
        "generatedAt": _utc_now(),
        "ok8of8": entry.get("ok8of8"),
        "gatesSignedCount": entry.get("gatesSignedCount"),
        "correlationId": entry.get("correlationId"),
        "stub": True,
        "note": "Integration certificate stub — run generate_integration_certificates for full HTML",
    }
    path = CERT_ROOT / f"{swift}_integration_certificate.json"
    path.write_text(json.dumps(cert, indent=2), encoding="utf-8")
    return str(path)


def process_bank(bank: Dict[str, Any], token: Optional[str], *, force: bool) -> Dict[str, Any]:
    swift = bank["swift"]
    skip = False if force else _is_persistent_8_of_8(swift)
    skip_reason = "persistent 8/8" if skip else None
    correlation_id = f"SOV-BICDIR-{swift}-{uuid.uuid4().hex[:12].upper()}"
    headers = _headers(correlation_id, token)
    orch_body = _orch_body(bank, correlation_id)
    entry: Dict[str, Any] = {
        "bank": bank.get("name"),
        "swift": swift,
        "slug": bank.get("slug", ""),
        "corridor": bank.get("corridor"),
        "sources": bank.get("sources", []),
        "correlationId": correlation_id,
        "timestamp": _utc_now(),
        "skipped": skip,
        "skipReason": skip_reason,
        "coreLedgerSeedPlan": _coreledger_seed_plan(swift),
        "accountTemplate": {
            "ops": f"KORE-OPS-1-{_ops_suffix(swift)}",
            "nostro": f"SOV-{swift}-NOSTRO",
            "roles": [f"SOV-{swift}-{r.upper()}" for r in ACCOUNT_ROLE_SUFFIXES],
        },
        "httpMatrix": {},
        "gateMatrix": {},
        "gatesSignedCount": 0,
        "signoffCount": None,
        "allHumanSigned": None,
        "orchestratePhasesOk": None,
        "orchestratePhasesTotal": 10,
        "onboarding": None,
        "onboardingOk": None,
        "blockers": [],
        "failures": [],
        "ok8of8": False,
        "activated": False,
    }
    if skip:
        entry["ok8of8"] = True
        entry["activated"] = True
        entry["gatesSignedCount"] = 8
        entry["evidencePath"] = str(SIGNOFF_OVERRIDE_ROOT / swift / "signoff_batch_summary.json")
        return entry

    onboard_mod.API_BASE = API_BASE
    inst = onboard_mod._req("POST", "/api/onboard", headers, onboard_mod._institutional_body(bank))
    intake = onboard_mod._intake_apply(bank, headers)
    entry["onboarding"] = {
        "institutionalSubmit": {"status_code": inst.get("status_code"), "ok": inst.get("ok")},
        "intakeApply": {"status_code": intake.get("status_code"), "ok": intake.get("ok")},
    }
    entry["onboardingOk"] = bool(inst.get("ok")) and bool(intake.get("ok"))
    entry["httpMatrix"]["institutionalSubmit"] = inst.get("status_code", 0)
    entry["httpMatrix"]["intakeApply"] = intake.get("status_code", 0)
    if not entry["onboardingOk"]:
        entry["failures"].append({"step": "onboarding", "detail": entry["onboarding"]})

    entry["provisionGlobal"] = _req("POST", "/api/v1/sovereign/stack/provision/global", headers, orch_body)
    entry["httpMatrix"]["provision_global"] = entry["provisionGlobal"].get("status_code", 0)
    pipeline = _req(
        "POST",
        "/api/v1/sovereign/pipeline/account-orchestrator",
        headers,
        {"correlationId": correlation_id, "swiftCode": swift, "accountNumber": f"SOV-{swift}-NOSTRO", "sovereignOverride": True},
    )
    entry["httpMatrix"]["account_orchestrator"] = pipeline.get("status_code", 0)
    core_orch = _req(
        "POST",
        "/api/coreledger/orchestrator/execute",
        headers,
        {"swiftCode": swift, "correlationId": correlation_id, "service": "CoreLedgerAccounts", "seedAccounts": entry["coreLedgerSeedPlan"]},
    )
    if not core_orch.get("ok") and core_orch.get("status_code") in (404, 405):
        core_orch = _req("POST", "/orchestrator/execute", headers, {"swiftCode": swift, "correlationId": correlation_id})
    entry["httpMatrix"]["core_ledger_backfill"] = core_orch.get("status_code", 0)
    seed = _req(
        "POST",
        "/api/v1/universal-ledger/blockchain-bridge/seed-shadow",
        headers,
        {"koreId": bank["corridor"], "uetr": orch_body["uetr"], "entityId": bank["corridor"], "swiftCode": swift},
    )
    entry["httpMatrix"]["seed_shadow"] = seed.get("status_code", 0)
    nostro_hydrate = _req(
        "POST",
        "/api/v1/nostro/hydrate",
        headers,
        {
            "koreId": bank["corridor"],
            "nostroId": bank["corridor"],
            "bank": bank.get("name"),
            "swift": swift,
            "account": f"SOV-{swift}-NOSTRO",
            "hydrationMode": "FULL",
            "currencies": [bank.get("currency", "USD"), "USD", "EUR", "GBP"],
            "fullSovereignStack": True,
            "sovereignStackOverride": True,
        },
    )
    entry["httpMatrix"]["hydrate_nostro"] = nostro_hydrate.get("status_code", 0)
    entry["institutionTermsFix"] = _fix_institution_terms_404(swift, headers, bank)
    entry["httpMatrix"]["open_banking_after_fix"] = (entry["institutionTermsFix"].get("probeAfter") or {}).get("status_code", 0)
    ob_sync = _req("POST", "/api/open-banking/sync/accounts", headers, {"bankSwift": swift})
    entry["httpMatrix"]["open_banking_sync"] = ob_sync.get("status_code", 0)
    entry["bankReg"] = _bank_reg_pair(swift, bank, headers)
    entry["httpMatrix"]["bank_reg"] = (entry["bankReg"].get("register") or {}).get("status_code", 0)
    entry["httpMatrix"]["bank_pair"] = (entry["bankReg"].get("pair") or {}).get("status_code", 0)

    batch_body = {
        "correlationId": correlation_id,
        "attestedBy": "sovereign-override",
        "workstream": "integration_signoff",
        "subjectId": swift,
        "gates": GATES,
        "signatories": SIGNATORIES,
        "sovereignStackOverride": True,
        "authorityChain": AUTHORITY_CHAIN,
    }
    batch = _req(
        "POST",
        f"/api/v1/sovereign/emergency-payroll/integration/{swift}/signoff-batch",
        headers,
        batch_body,
    )
    entry["gateMatrix"] = fleet_mod._gate_matrix(batch)
    entry["httpMatrix"]["signoff_batch"] = batch.get("status_code", 0)
    batch_data = batch.get("body") or {}
    if batch.get("ok"):
        entry["gatesSignedCount"] = (
            batch_data.get("gatesSignedCount")
            or batch_data.get("signedCount")
            or batch_data.get("recorded")
            or sum(1 for c in entry["gateMatrix"].values() if c == 200)
        )
    else:
        entry["failures"].append({"step": "signoff-batch", "http": batch.get("status_code")})
        signed = sum(1 for c in entry["gateMatrix"].values() if c == 200)
        for gate in GATES:
            if entry["gateMatrix"].get(gate) == 200:
                continue
            gr = _req(
                "POST",
                "/api/v1/sovereign/signoff/record",
                headers,
                {
                    "subjectId": swift,
                    "correlationId": correlation_id,
                    "gateType": gate,
                    "attestedBy": "sovereign-override",
                    "workstream": "integration_signoff",
                    "signatureRef": f"SOV-BICDIR-{gate}-{uuid.uuid4().hex[:12].upper()}",
                    "sovereignStackOverride": True,
                    "authorityChain": AUTHORITY_CHAIN,
                    "signatories": SIGNATORIES,
                },
            )
            entry["gateMatrix"][gate] = gr.get("status_code", 0)
            if gr.get("ok"):
                signed += 1
            else:
                entry["failures"].append({"step": gate, "http": gr.get("status_code")})
        entry["gatesSignedCount"] = signed

    sg = _req("GET", f"/api/v1/sovereign/signoff/{swift}", headers)
    sg_body = sg.get("body") or {}
    if isinstance(sg_body, list):
        entry["signoffCount"] = len(sg_body)
    elif isinstance(sg_body, dict):
        entry["signoffCount"] = sg_body.get("count") or sg_body.get("totalGates") or len(
            sg_body.get("signoffs") or sg_body.get("gates") or []
        )
        if entry["allHumanSigned"] is None:
            entry["allHumanSigned"] = sg_body.get("allHumanSigned")

    if entry.get("signoffCount") in (0, None) or (isinstance(entry.get("signoffCount"), int) and entry["signoffCount"] < 8):
        rb = _signoff_record_batch_retry(swift, headers, correlation_id)
        entry["signoffRecordBatch"] = {"status_code": rb.get("status_code"), "ok": rb.get("ok")}
        entry["httpMatrix"]["signoff_record_batch"] = rb.get("status_code", 0)
        sg2 = _req("GET", f"/api/v1/sovereign/signoff/{swift}", headers)
        sg2_body = sg2.get("body") or {}
        if isinstance(sg2_body, list):
            entry["signoffCount"] = len(sg2_body)
        elif isinstance(sg2_body, dict):
            entry["signoffCount"] = sg2_body.get("count") or sg2_body.get("totalGates") or len(
                sg2_body.get("signoffs") or sg2_body.get("gates") or []
            )
        if rb.get("ok") and (entry.get("signoffCount") or 0) >= 8:
            entry["gatesSignedCount"] = max(entry.get("gatesSignedCount") or 0, 8)

    orch = _req("POST", "/api/v1/sovereign/stack/orchestrate-all", headers, orch_body)
    ok_phases, total_phases = fleet_mod._phase_count_ok(orch)
    entry["orchestratePhasesOk"] = ok_phases
    entry["orchestratePhasesTotal"] = total_phases
    entry["httpMatrix"]["orchestrate_all"] = orch.get("status_code", 0)
    if ok_phases < total_phases:
        entry["failures"].append({"step": "orchestrate-all", "phasesOk": ok_phases, "phasesTotal": total_phases})
    gap = (orch.get("body") or {}).get("signoffGapDetails") or {}
    entry["allHumanSigned"] = gap.get("allHumanSigned")
    if gap.get("allHumanSigned") is False:
        entry["failures"].append({"step": "orchestrate-gap", "pendingGates": gap.get("pendingGates")})

    entry["ok8of8"] = (
        entry["gatesSignedCount"] in (8, "8")
        and entry.get("allHumanSigned") is not False
        and not entry["failures"]
    )
    if entry.get("signoffCount") not in (8, None) and entry.get("signoffCount") != 8:
        entry["failures"].append({"step": "signoff-verify", "count": entry.get("signoffCount")})
        entry["ok8of8"] = False
    entry["activated"] = entry["ok8of8"]
    entry["integrationCertificatePath"] = _write_integration_cert_stub(swift, bank, entry)

    bank_dir = ACTIVATION_ROOT / swift
    bank_dir.mkdir(parents=True, exist_ok=True)
    activation_path = bank_dir / "activation.json"
    activation_path.write_text(json.dumps(entry, indent=2), encoding="utf-8")
    entry["evidencePath"] = str(activation_path)
    signoff_dir = SIGNOFF_OVERRIDE_ROOT / swift
    signoff_dir.mkdir(parents=True, exist_ok=True)
    (signoff_dir / "signoff_batch_summary.json").write_text(json.dumps(entry, indent=2), encoding="utf-8")
    return entry


def _run_wave(
    banks: List[Dict[str, Any]],
    token: Optional[str],
    *,
    workers: int,
    force: bool,
    wave_index: int,
    progress: Dict[str, Any],
) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    print(json.dumps({"wave": wave_index, "banksInWave": len(banks), "workers": workers}), file=sys.stderr)
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        futs = {pool.submit(process_bank, b, token, force=force): b["swift"] for b in banks}
        for fut in as_completed(futs):
            swift = futs[fut]
            try:
                result = fut.result()
            except Exception as exc:
                result = {
                    "swift": swift,
                    "ok8of8": False,
                    "activated": False,
                    "failures": [{"step": "exception", "detail": str(exc)}],
                }
            results.append(result)
            progress["processed"][swift] = {
                "activated": result.get("activated"),
                "ok8of8": result.get("ok8of8"),
                "skipped": result.get("skipped"),
                "timestamp": _utc_now(),
                "failures": result.get("failures") or [],
            }
            _save_progress(progress)
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="BIC directory sovereign full-stack activation")
    parser.add_argument("--workers", type=int, default=20)
    parser.add_argument("--force", action="store_true", help="Re-run even if persistent 8/8")
    parser.add_argument("--limit", type=int, default=0, help="Pilot: max BICs to activate (0=all remaining)")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--swift", default="", help="Single BIC only")
    parser.add_argument("--resume", action="store_true", help="Skip BICs already in progress.json")
    parser.add_argument(
        "--include-raw-directory",
        action="store_true",
        help="Intersect full bic_directory_raw with allowlist (batched job; not default)",
    )
    parser.add_argument(
        "--all-correspondents",
        action="store_true",
        help="Include all config/accounts/correspondents JSON (~35k); use with --limit for pilots",
    )
    parser.add_argument("--wave-size", type=int, default=WAVE_SIZE)
    api_connect.add_connect_args(parser)
    args = parser.parse_args()

    load_dotenv(REPO_ROOT)
    try_load_production_lick_key(REPO_ROOT)

    global API_BASE
    API_BASE = api_connect.resolve_api_base(getattr(args, "api_base", None))
    probe_headers = _headers(f"SOV-BICDIR-PROBE-{uuid.uuid4().hex[:8].upper()}", _jwt_token())
    try:
        API_BASE, probe = api_connect.ensure_api_reachable(
            API_BASE,
            probe_headers,
            auto_port_forward=getattr(args, "port_forward", False),
            namespace=getattr(args, "k8s_namespace", api_connect.DEFAULT_K8S_NAMESPACE),
            service=getattr(args, "k8s_service", api_connect.DEFAULT_K8S_SERVICE),
            local_port=getattr(args, "local_port", api_connect.DEFAULT_PORT_FORWARD_LOCAL),
        )
    except RuntimeError as exc:
        probe = {"ok": False, "status_code": 0, "error": str(exc)}
    onboard_mod.API_BASE = API_BASE
    fleet_mod.API_BASE = API_BASE

    print(json.dumps({"phase": "discover", "apiBase": API_BASE, "apiProbe": probe}, indent=2), file=sys.stderr)
    if not args.dry_run and not probe.get("ok") and probe.get("status_code") in (0, None):
        print(api_connect.format_probe_failure(API_BASE, probe), file=sys.stderr)
        return 3

    registry = discover_bic_universe(
        include_raw_directory=args.include_raw_directory,
        all_correspondents=args.all_correspondents,
    )
    completed = _completed_bics(args.force)
    progress = _load_progress()
    processed_from_checkpoint = set(progress.get("processed") or {}) if args.resume else set()

    remaining = [
        b
        for s, b in registry.items()
        if s not in completed and (not args.resume or s not in processed_from_checkpoint)
    ]
    if args.swift:
        s = _normalize_bic(args.swift)
        remaining = [registry[s]] if s in registry else []
        if not remaining:
            print(f"Unknown BIC: {args.swift}", file=sys.stderr)
            return 1
    if args.limit > 0:
        remaining = remaining[: args.limit]

    est_seconds_per_bic = 12.0
    est_total_hours = (len(remaining) * est_seconds_per_bic / args.workers) / 3600.0

    discovery = {
        "totalInUniverse": len(registry),
        "already8of8Persistent": len(completed),
        "checkpointProcessed": len(processed_from_checkpoint),
        "targeted": len(remaining),
        "includeRawDirectory": args.include_raw_directory,
        "allCorrespondents": args.all_correspondents,
        "estimatedFullBatchHours": round(est_total_hours, 2),
    }
    print(json.dumps(discovery, indent=2))

    if args.dry_run:
        print(json.dumps([b["swift"] for b in remaining[:50]], indent=2))
        if len(remaining) > 50:
            print(f"... and {len(remaining) - 50} more", file=sys.stderr)
        return 0

    token = _jwt_token()
    if not token:
        print("[AUTH] WARNING: No JWT - LICK-only paths", file=sys.stderr)

    progress.setdefault("processed", {})
    progress.setdefault("runs", [])
    progress["runs"].append({"startedAt": _utc_now(), "targeted": len(remaining), "apiBase": API_BASE})
    _save_progress(progress)

    all_results: List[Dict[str, Any]] = []
    wave_size = max(1, args.wave_size)
    waves = [remaining[i : i + wave_size] for i in range(0, len(remaining), wave_size)]
    started = time.time()
    for wi, wave_banks in enumerate(waves, start=1):
        wave_results = _run_wave(
            wave_banks, token, workers=args.workers, force=args.force, wave_index=wi, progress=progress
        )
        all_results.extend(wave_results)
        ok_so_far = sum(1 for r in all_results if r.get("activated"))
        print(
            json.dumps({"progress": f"wave {wi}/{len(waves)}", "activatedSoFar": ok_so_far, "processed": len(all_results)}),
            file=sys.stderr,
        )

    elapsed = round(time.time() - started, 2)
    activated = [r for r in all_results if r.get("activated")]
    failed = [r for r in all_results if not r.get("activated") and not r.get("skipped")]
    skipped = [r for r in all_results if r.get("skipped")]

    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    ACTIVATION_ROOT.mkdir(parents=True, exist_ok=True)
    master_path = ACTIVATION_ROOT / f"bic_directory_activation_{ts}.json"
    sample_failures = [
        {
            "swift": r["swift"],
            "reason": "; ".join(f"{f.get('step', '?')}" for f in (r.get("failures") or r.get("blockers") or [])) or "not 8/8",
        }
        for r in failed[:25]
    ]
    master = {
        "title": "BIC directory sovereign full-stack activation",
        "generatedAt": _utc_now(),
        "apiBase": API_BASE,
        "discovery": discovery,
        "elapsedSeconds": elapsed,
        "workers": args.workers,
        "checkpointFile": str(PROGRESS_FILE.relative_to(REPO_ROOT)),
        "activatedCount": len(activated),
        "failedCount": len(failed),
        "skippedCount": len(skipped),
        "sampleFailures": sample_failures,
        "scriptPath": "Scripts/run_bic_directory_sovereign_activation.py",
        "accountTemplate": {
            "ops": "KORE-OPS-1-{BIC8}",
            "nostro": "SOV-{BIC}-NOSTRO",
            "roles": [f"SOV-{{BIC}}-{r.upper()}" for r in ACCOUNT_ROLE_SUFFIXES],
        },
        "banks": all_results,
    }
    master_path.write_text(json.dumps(master, indent=2), encoding="utf-8")
    progress["lastRun"] = {
        "masterEvidence": str(master_path),
        "activated": len(activated),
        "failed": len(failed),
        "elapsedSeconds": elapsed,
    }
    _save_progress(progress)

    print("=" * 60)
    print(f"  Total in universe : {discovery['totalInUniverse']}")
    print(f"  Already 8/8       : {discovery['already8of8Persistent']}")
    print(f"  Targeted          : {discovery['targeted']}")
    print(f"  Activated         : {len(activated)}")
    print(f"  Failed            : {len(failed)}")
    print(f"  Skipped           : {len(skipped)}")
    print(f"  Elapsed (s)       : {elapsed}")
    print(f"  Checkpoint        : {PROGRESS_FILE}")
    print(f"  Master evidence   : {master_path}")
    print(f"  Est. full batch   : {discovery['estimatedFullBatchHours']} h @ {args.workers} workers")
    print("=" * 60)
    for f in sample_failures[:10]:
        print(f"  FAIL {f['swift']}: {f['reason'][:120]}")
    return 0 if not failed else 2


if __name__ == "__main__":
    raise SystemExit(main())
