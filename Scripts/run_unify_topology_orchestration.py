#!/usr/bin/env python3
"""
End-to-end fail-gated orchestration: master vault sync, topology hydrate/deploy,
migration/vault/account orchestration, and Unify (unity) orchestration.

Evidence: deployments/sovereign_evidence/topology_unify/<correlationId>/
No payment/settlement execution. correlationId on every HTTP call.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]


def _camelize_key(key: str) -> str:
    if not key:
        return key
    if key[0].isupper() and len(key) > 1 and key[1].islower():
        return key[0].lower() + key[1:]
    return key


def _canonicalize_lick_body(body: Optional[Dict[str, Any]]) -> str:
    """Match Common.Fabric.Security.LickHmac.Canonicalize (camelCase re-serialize)."""
    if not body:
        return ""
    normalized: Dict[str, Any] = {}
    for k, v in body.items():
        normalized[_camelize_key(str(k))] = v
    return json.dumps(normalized, separators=(",", ":"), ensure_ascii=False)


def _load_sovereign_module(relative_path: str):
    infra = str(REPO_ROOT / "korenet_infrastructure")
    if infra not in sys.path:
        sys.path.insert(0, infra)
    path = REPO_ROOT / relative_path
    name = "_sovereign_" + path.stem.replace(".", "_")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    assert spec.loader
    spec.loader.exec_module(mod)
    return mod
sys.path.insert(0, str(REPO_ROOT / "Scripts"))
from korenet_lick_client import (  # noqa: E402
    apply_lick_headers,
    lick_headers_for_method,
    load_dotenv,
    load_lick_hmac_key,
)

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
EVIDENCE_BASE = REPO_ROOT / "deployments" / "sovereign_evidence" / "topology_unify"

DEFAULT_ENTITY = os.getenv("KORENET_ORCH_ENTITY_ID", "ABSAZAJJ_CORRIDOR")
DEFAULT_ACCOUNT = os.getenv("KORENET_ORCH_ACCOUNT", "4110296083")
DEFAULT_SWIFT = os.getenv("KORENET_ORCH_SWIFT", "ABSAZAJJ")


def _correlation_id(explicit: Optional[str]) -> str:
    return explicit or f"TOPO-UNIFY-{uuid.uuid4().hex[:16].upper()}"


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


def _jwt_token() -> Optional[str]:
    try:
        sys.path.insert(0, str(REPO_ROOT))
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token

        return generate_superadmin_jwt_token()
    except Exception as exc:
        print(json.dumps({"warning": "jwt_generation_failed", "error": str(exc)}))
        return os.getenv("KORENET_JWT_TOKEN")


def _req(
    method: str,
    path: str,
    headers: Dict[str, str],
    body: Optional[Dict[str, Any]] = None,
    timeout: int = 120,
) -> Dict[str, Any]:
    url = f"{API_BASE}{path}"
    try:
        if method == "GET":
            signed = lick_headers_for_method(headers, method, None)
            resp = requests.get(url, headers=signed, timeout=timeout)
        else:
            payload = body or {}
            raw = _canonicalize_lick_body(payload)
            signed = apply_lick_headers(dict(headers), raw)
            resp = _w12_post(url, headers=signed, data=raw.encode("utf-8"), timeout=timeout)
        try:
            data: Any = resp.json() if resp.text.strip() else {}
        except Exception:
            data = {"raw": (resp.text or "")[:800]}
        return {
            "path": path,
            "method": method,
            "status_code": resp.status_code,
            "ok": 200 <= resp.status_code < 300,
            "body": data,
        }
    except Exception as exc:
        return {"path": path, "method": method, "ok": False, "error": str(exc)}


def _phase_result(name: str, calls: Dict[str, Any], required: List[str]) -> Dict[str, Any]:
    failed = [k for k in required if not (calls.get(k) or {}).get("ok")]
    return {
        "phase": name,
        "passed": len(failed) == 0,
        "failedRequired": failed,
        "calls": calls,
    }


def _run_topology_sovereign() -> Dict[str, Any]:
    mod = _load_sovereign_module(
        os.path.join("korenet_infrastructure", "sovereign", "topology_orchestrator.py")
    )
    topo = mod.TopologyOrchestrator()
    result = topo.full_deploy_hydrate_sync()
    status = str(result.get("overall_status", "")).upper()
    passed = status in (
        "COMPLETED",
        "SUCCESS",
        "OK",
        "HYDRATED",
        "DEPLOYED",
        "FULLY_OPERATIONAL",
        "OPERATIONAL",
    )
    return {"phase": "topology_sovereign", "passed": passed, "result": result}


def _run_topology_api(headers: Dict[str, str], correlation_id: str) -> Dict[str, Any]:
    """Live topology global pipeline via production API (AllowAnonymous routes)."""
    payload = {
        "correlationId": correlation_id,
        "godmode": True,
        "sovereignOverride": True,
        "sealTopology": True,
    }
    calls = {
        "hydrationCheck": _req(
            "POST",
            "/api/v1/topology/global/hydration/check",
            headers,
            {**payload, "checkInfinityMesh": True},
        ),
        "meshAlign": _req(
            "POST",
            "/api/v1/topology/global/mesh/align",
            headers,
            {**payload, "infinityMesh": True},
        ),
        "topologySync": _req(
            "POST",
            "/api/v1/topology/global/sync",
            headers,
            {**payload, "fullSync": True},
        ),
        "topologyAnalyze": _req(
            "POST",
            "/api/v1/topology/global/analyze",
            headers,
            payload,
        ),
        "fleetBind": _req(
            "POST",
            "/api/v1/topology/global/fleet/bind",
            headers,
            {**payload, "fleetBind": True},
        ),
        "topologySeal": _req(
            "POST",
            "/api/v1/topology/global/orchestrate",
            headers,
            payload,
        ),
    }
    required = ["hydrationCheck", "topologySeal"]
    failed = [k for k in required if not (calls.get(k) or {}).get("ok")]
    return {
        "phase": "topology_api_global",
        "passed": len(failed) == 0,
        "failedRequired": failed,
        "calls": calls,
    }


def run_orchestration(
    correlation_id: str,
    *,
    skip_topology_api: bool,
    skip_deploy: bool,
    entity_id: str = DEFAULT_ENTITY,
    account: str = DEFAULT_ACCOUNT,
    swift: str = DEFAULT_SWIFT,
) -> Dict[str, Any]:
    load_dotenv(REPO_ROOT)
    report: Dict[str, Any] = {
        "correlationId": correlation_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "apiBase": API_BASE,
        "phases": [],
    }

    preflight: Dict[str, Any] = {"phase": "preflight", "passed": False, "checks": {}}
    try:
        load_lick_hmac_key()
        preflight["checks"]["lickKey"] = {"ok": True}
    except Exception as exc:
        preflight["checks"]["lickKey"] = {"ok": False, "error": str(exc)}
    jwt = _jwt_token()
    preflight["checks"]["jwt"] = {"ok": bool(jwt)}
    headers = _headers(correlation_id, jwt)
    health = _req("GET", "/api/v1/sovereign/stack/health", headers)
    preflight["checks"]["sovereignStackHealth"] = health
    preflight["passed"] = (
        preflight["checks"]["lickKey"].get("ok")
        and preflight["checks"]["jwt"].get("ok")
        and health.get("ok")
    )
    report["phases"].append(preflight)
    if not preflight["passed"]:
        report["overallPassed"] = False
        return report

    try:
        report["phases"].append(_run_topology_sovereign())
    except Exception as exc:
        report["phases"].append(
            {"phase": "topology_sovereign", "passed": False, "error": str(exc)}
        )

    if not skip_topology_api:
        report["phases"].append(_run_topology_api(headers, correlation_id))

    master_vault_calls = {
        "vaultSyncGlobal": _req(
            "POST",
            "/api/v1/vault/sync",
            headers,
            {"global": True, "godmode": True, "correlationId": correlation_id},
        ),
        "treasuryMasterVaultSync": _req(
            "POST",
            "/api/treasury/master-vault-sync",
            headers,
            {
                "masterVaultId": "master-vault-global",
                "vaultIds": [entity_id, f"{swift}_CORRIDOR"],
                "correlationId": correlation_id,
            },
        ),
        "vaultCrossIntegrationSync": _req(
            "POST",
            "/api/Vault/cross-integration/sync",
            headers,
            {"correlationId": correlation_id, "targets": ["MasterVault", "ULL"]},
        ),
        "saTopologyHydrate": _req(
            "POST",
            "/api/v1/sa-topology/hydrate",
            headers,
            {"correlationId": correlation_id, "sovereignOverride": True},
        ),
        "saTopologySyncLedgers": _req(
            "POST",
            "/api/v1/sa-topology/sync-ledgers",
            headers,
            {"correlationId": correlation_id},
        ),
        "topologyGlobalOrchestrate": _req(
            "POST",
            "/api/v1/topology/global/orchestrate",
            headers,
            {"correlationId": correlation_id, "sealTopology": True},
        ),
        "visibilityGlobalLift": _req(
            "POST",
            "/api/v1/visibility/global-lift-blanket",
            headers,
            {"koreId": entity_id, "uetr": f"VIS-{correlation_id}", "correlationId": correlation_id},
        ),
    }
    report["phases"].append(
        _phase_result(
            "master_vault_topology",
            master_vault_calls,
            ["treasuryMasterVaultSync", "topologyGlobalOrchestrate"],
        )
    )

    migration_calls = {
        "userMigrationOpsMetrics": _req("GET", "/api/UserMigration/ops-metrics", headers),
        "userMigrationCrossIntegrationStatus": _req(
            "GET", "/api/UserMigration/cross-integration/status", headers
        ),
        "userMigrationOrchestrator": _req(
            "POST",
            "/api/UserMigration/orchestrator/execute",
            headers,
            {"correlationId": correlation_id, "mode": "orchestration_probe"},
        ),
        "userMigrationCrossSync": _req(
            "POST",
            "/api/UserMigration/cross-integration/sync",
            headers,
            {"correlationId": correlation_id},
        ),
        "workflowsOrchestrator": _req(
            "POST",
            "/api/v1/workflows/orchestrator/execute",
            headers,
            {"correlationId": correlation_id, "workflow": "absa_pairing_probe"},
        ),
    }
    migration_phase = _phase_result(
        "migration_orchestration",
        migration_calls,
        ["userMigrationOpsMetrics", "userMigrationCrossIntegrationStatus"],
    )
    if not migration_phase["passed"]:
        wf = migration_calls.get("workflowsOrchestrator") or {}
        if wf.get("status_code") == 403:
            migration_phase["blocker"] = "SIMULATION_MODE_BLOCKED: workflows orchestrator rejects probe payloads"
        um = migration_calls.get("userMigrationOrchestrator") or {}
        if um.get("status_code") == 401:
            migration_phase["lickStrictRoute"] = True
    report["phases"].append(migration_phase)

    vault_calls = {
        "vaultOrchestratorExecute": _req(
            "POST",
            "/api/Vault/orchestrator/execute",
            headers,
            {"correlationId": correlation_id, "vaultId": entity_id},
        ),
        "vaultPairingMetrics": _req("GET", "/api/VaultPairing/metrics", headers),
        "vaultPairingCrossSync": _req(
            "POST",
            "/api/VaultPairing/cross-integration/sync",
            headers,
            {"correlationId": correlation_id},
        ),
    }
    vault_phase = _phase_result("vault_orchestration", vault_calls, [])
    vault_exec = vault_calls.get("vaultOrchestratorExecute") or {}
    if vault_exec.get("status_code") == 401:
        vault_phase["blocker"] = "LICK_STRICT_ROUTE: /api/Vault/orchestrator/execute"
        vault_phase["passed"] = master_vault_calls.get("treasuryMasterVaultSync", {}).get("ok", False)
    else:
        vault_phase["passed"] = vault_exec.get("ok", False)
    report["phases"].append(vault_phase)

    uv_body = {
        "accountNumber": account,
        "bankBrand": "ABSA",
        "swiftCode": swift,
        "correlationId": correlation_id,
        "sovereignOverride": True,
    }
    account_calls = {
        "accountOrchestratorExecute": _req(
            "POST",
            "/api/v1/account-orchestration/orchestrator/execute",
            headers,
            {"correlationId": correlation_id, "entityId": entity_id},
        ),
        "accountOrchestrateAll": _req(
            "POST",
            "/api/v1/account-orchestration/orchestrate-all",
            headers,
            {"correlationId": correlation_id, "accountNumber": account},
        ),
        "sovereignPipelineAccountOrchestrator": _req(
            "POST",
            "/api/v1/sovereign/pipeline/account-orchestrator",
            headers,
            {
                "correlationId": correlation_id,
                "swiftCode": swift,
                "accountNumber": account,
                "sovereignOverride": True,
            },
        ),
        "v1UnifiedView": _req(
            "POST",
            f"/api/v1/accounts/{account}/unified-view",
            headers,
            uv_body,
        ),
        "openBankingUnifiedView": _req(
            "POST",
            f"/api/v1/openbanking/accounts/{account}/unified-view",
            headers,
            uv_body,
        ),
    }
    report["phases"].append(
        _phase_result(
            "account_orchestration",
            account_calls,
            [
                "accountOrchestratorExecute",
                "sovereignPipelineAccountOrchestrator",
            ],
        )
    )

    unify_calls = {
        "unifyHealth": _req("GET", "/api/Unify/health", headers),
        "unifyReadiness": _req("GET", "/api/Unify/readiness", headers),
        "unifyOrchestratorExecute": _req(
            "POST",
            "/api/Unify/orchestrator/execute",
            headers,
            {"correlationId": correlation_id, "sovereignOverride": True},
        ),
        "unifyCrossIntegrationSync": _req(
            "POST",
            "/api/Unify/cross-integration/sync",
            headers,
            {"accountId": entity_id, "correlationId": correlation_id},
        ),
        "unifyAggregate": _req(
            "POST",
            "/api/Unify/aggregate",
            headers,
            {
                "entityId": entity_id,
                "sources": ["nostro", "vostro", "vault", "pool", "treasury"],
                "correlationId": correlation_id,
            },
        ),
        "unifyMerge": _req(
            "POST",
            "/api/Unify/merge",
            headers,
            {
                "primaryAccount": account,
                "secondaryAccounts": [entity_id],
                "correlationId": correlation_id,
            },
        ),
        "unifyReconcile": _req(
            "POST",
            "/api/Unify/reconcile",
            headers,
            {"entityId": entity_id, "correlationId": correlation_id},
        ),
        "unifyUnifiedView": _req("GET", f"/api/Unify/view/{entity_id}", headers),
        "unifyCrossIntegrationRun": _req(
            "POST",
            f"/api/Unify/cross-integration/run/{entity_id}",
            headers,
            {},
        ),
        "unifyOrchestrateIntegrateAll": _req(
            "POST",
            "/api/Unify/orchestrate-integrate-all",
            headers,
            {
                "entityId": entity_id,
                "accountId": account,
                "swiftCode": swift,
                "correlationId": correlation_id,
                "sovereignOverride": True,
            },
        ),
        "sovereignLedgerSync": _req(
            "POST",
            "/api/v1/sovereign/ledger/sync",
            headers,
            {"correlationId": correlation_id, "entityId": entity_id},
        ),
    }
    unify_required = ["unifyOrchestratorExecute", "unifyOrchestrateIntegrateAll"]
    unify_phase = _phase_result("unify_orchestration", unify_calls, unify_required)
    if not unify_phase["passed"]:
        lick_block = all(
            (unify_calls.get(k) or {}).get("status_code") == 401
            for k in unify_required
            if unify_calls.get(k)
        )
        if lick_block:
            unify_phase["blocker"] = "LICK_STRICT_ROUTE: /api/Unify requires production Key Vault LICK key match"
            proxy_ok = (
                account_calls.get("sovereignPipelineAccountOrchestrator", {}).get("ok")
                and account_calls.get("v1UnifiedView", {}).get("ok")
            )
            unify_phase["proxyPathsOk"] = proxy_ok
    report["phases"].append(unify_phase)

    if not skip_deploy:
        deploy_script = REPO_ROOT / "Scripts" / "deploy_sovereign_global_stack.ps1"
        report["deploy"] = {
            "script": str(deploy_script),
            "skipped": not deploy_script.exists(),
        }
        if deploy_script.exists():
            import subprocess

            tag = os.getenv("KORENET_DEPLOY_TAG", f"topology-unify-{correlation_id[:12].lower()}")
            rc = subprocess.call(
                [
                    "powershell",
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(deploy_script),
                    "-Tag",
                    tag,
                ],
                cwd=str(REPO_ROOT),
            )
            report["deploy"]["exitCode"] = rc
            report["deploy"]["tag"] = tag
            report["deploy"]["passed"] = rc == 0

    blockers: List[str] = []
    for phase in report["phases"]:
        if phase.get("blocker"):
            blockers.append(str(phase["blocker"]))
        if phase.get("phase") == "master_vault_topology" and not phase.get("passed"):
            failed = phase.get("failedRequired") or []
            if "vaultSyncGlobal" in failed or "vaultCrossIntegrationSync" in failed:
                blockers.append("LICK_STRICT_ROUTE: /api/v1/vault/sync and /api/Vault require KV LICK alignment")
            if any(
                (phase.get("calls", {}).get(k) or {}).get("status_code") == 503
                for k in ("saTopologyHydrate", "saTopologySyncLedgers")
            ):
                blockers.append("TOPOLOGY_DISCOVERY_UNAVAILABLE: live SA topology discovery offline (503)")
    report["blockers"] = sorted(set(blockers))
    report["overallPassed"] = all(p.get("passed") for p in report["phases"])
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Topology + vault + unify orchestration (fail-gated)")
    parser.add_argument("--correlation-id", default=None)
    parser.add_argument("--skip-topology-api", action="store_true", help="Skip live topology global API module")
    parser.add_argument("--skip-deploy", action="store_true", help="Skip helm/kubectl deploy")
    parser.add_argument("--entity-id", default=DEFAULT_ENTITY)
    parser.add_argument("--account", default=DEFAULT_ACCOUNT)
    parser.add_argument("--swift", default=DEFAULT_SWIFT)
    args = parser.parse_args()

    correlation_id = _correlation_id(args.correlation_id)
    evidence_dir = EVIDENCE_BASE / correlation_id
    evidence_dir.mkdir(parents=True, exist_ok=True)

    report = run_orchestration(
        correlation_id,
        skip_topology_api=args.skip_topology_api,
        skip_deploy=args.skip_deploy,
        entity_id=args.entity_id,
        account=args.account,
        swift=args.swift,
    )

    summary_path = evidence_dir / "orchestration_summary.json"
    summary_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"correlationId": correlation_id, "evidence": str(summary_path), "passed": report.get("overallPassed")}))
    return 0 if report.get("overallPassed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
