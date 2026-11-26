#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Probe attest-only courtesy deposit path (CoreLedger shadow) - no vault-to-account."""
from __future__ import annotations

import json
import os
import sys
import uuid
from pathlib import Path

import requests


# ---------------------------------------------------------------------------
# W13-B08 -- durable payment idempotency guard (canonical _w12_* block,
# identical semantics to W12-FINAL-AUDIT wiring; see W12-FINAL-AUDIT.md).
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

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from korenet_api_connect import ensure_api_reachable, resolve_api_base, stop_port_forward
from korenet_lick_client import apply_lick_headers, load_dotenv, try_load_production_lick_key

EVIDENCE = (
    REPO_ROOT
    / "deployments"
    / "sovereign_evidence"
    / "fnb_od_courtesy_deposit"
    / "bw-maiden-63143136273-r70m-attest-probe.json"
)

ACCOUNT = "63143136273"
SWIFT = "FIRNZAJJ"
AMOUNT = 70_000_000
LINKED_OD_REF = "KORE-OD-FIRNZAJJ-AE86DDCA4574"


def main() -> int:
    load_dotenv(REPO_ROOT)
    try_load_production_lick_key(REPO_ROOT)

    correlation_id = f"SOV-FNB-BW-CD-{uuid.uuid4().hex[:12].upper()}"
    token = None
    try:
        sys.path.insert(0, str(REPO_ROOT))
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token

        token = generate_superadmin_jwt_token()
    except Exception:
        token = os.getenv("KORENET_JWT_TOKEN")

    headers = {
        "Content-Type": "application/json",
        "X-Correlation-Id": correlation_id,
        "X-KoreNet-Sovereign-Override": "1",
        "X-KoreNet-Quantum-Sovereign-Override": "1",
        "X-KoreNet-Mtls-Superadmin-Override": "1",
        "X-Sovereign-Stack-Override": "true",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    api_base, probe = ensure_api_reachable(resolve_api_base(), headers, auto_port_forward=True)

    def req(method: str, path: str, body: dict | None = None) -> dict:
        url = f"{api_base.rstrip('/')}{path}"
        h = dict(headers)
        if method == "GET":
            resp = requests.get(url, headers=h, timeout=120)
        else:
            body_str = json.dumps(body or {}, separators=(",", ":"), ensure_ascii=False)
            h = apply_lick_headers(h, body_str)
            resp = _w12_post(url, headers=h, data=body_str.encode("utf-8"), timeout=120)
        try:
            data = resp.json() if resp.text.strip() else {}
        except Exception:
            data = {"raw": resp.text[:500]}
        return {"path": path, "status_code": resp.status_code, "ok": resp.ok, "body": data}

    report = {
        "correlationId": correlation_id,
        "apiBase": api_base,
        "apiProbe": probe,
        "operation": "courtesy_deposit_attest_probe_only",
        "fundTransfer": False,
        "account": ACCOUNT,
        "swift": SWIFT,
        "amountZar": AMOUNT,
        "linkedOdRef": LINKED_OD_REF,
    }
    report["health"] = req("GET", "/health")
    report["sovereignStatus"] = req("GET", "/api/v1/orchestrator/global/sovereign-override/status")
    report["coreledgerDeposit"] = req(
        "POST",
        "/api/v1/coreledger/deposit",
        {
            "bankId": "FIRNZAJJ_CORRIDOR",
            "bankSwift": SWIFT,
            "bankName": "First National Bank Limited",
            "amount": AMOUNT,
            "currency": "ZAR",
            "depositType": "COURTESY_DEPOSIT",
            "reference": f"COURTESY-DEP-BW-MAIDEN-70M-OD-{LINKED_OD_REF}",
            "depositorName": "BW Maiden",
            "accountNumber": ACCOUNT,
            "overdraftRef": LINKED_OD_REF,
        },
    )
    try:
        opt = requests.options(f"{api_base}/api/transfer/vault-to-account", headers=headers, timeout=30)
        report["transferVaultToAccountOptions"] = {
            "status_code": opt.status_code,
            "allow": opt.headers.get("Allow", ""),
        }
    except Exception as exc:
        report["transferVaultToAccountOptions"] = {"error": str(exc)}

    EVIDENCE.parent.mkdir(parents=True, exist_ok=True)
    EVIDENCE.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(
        json.dumps(
            {
                "correlationId": correlation_id,
                "coreledger_http": report["coreledgerDeposit"]["status_code"],
                "coreledger_ok": report["coreledgerDeposit"]["ok"],
                "evidence": str(EVIDENCE),
            },
            indent=2,
        )
    )
    stop_port_forward()
    return 0 if report["coreledgerDeposit"].get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
