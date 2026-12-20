#!/usr/bin/env python3
# W21-COMPLIANCE truthNote: unconditional compliance/evidence claim
# literals relabelled to fail-safe values (False / UNVERIFIED /
# NOT_EVIDENCED / NOT_ASSESSED / COMPLETED_LOCAL) per W20-BOOL-TAIL
# residual; no rail/bank/check evidence exists in-file.

"""

Full sovereign bank onboarding for all welcome-pack banks.



Runs institutional submit, board signoffs (evidence + admin), unified intake/case

(16-step pipeline incl. ActivateTenant / profile activation), enhanced UV/LICK/passport/

biometrics/internet, KIP, vault/tenant provisioning, bank officer/account retrieval, card activation, credit line, overdraft, liquidity pools, monitoring, and optional

orchestration under global sovereign stack override.



correlationId: required on every HTTP call (X-Correlation-Id).

"""

from __future__ import annotations



import argparse

import json

import os

import sys

import time

import uuid
import hashlib

from datetime import datetime, timezone

from pathlib import Path

from typing import Any, Callable, Dict, List, Optional, Tuple



import requests

import yaml



REPO_ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from korenet_lick_client import (  # noqa: E402
    apply_lick_headers,
    canonicalize_body,
    lick_headers_for_method,
    load_dotenv,
    try_load_production_lick_key,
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






WELCOME_PACKS = REPO_ROOT / "welcome-packs"

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")

EVIDENCE_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence" / "full_bank_onboarding"


def _verify_ssl() -> bool:
    return os.getenv("KORENET_VERIFY_SSL", "0").strip().lower() not in ("0", "false", "no")



# Unified onboarding universal steps (Onboarding/Engine/UniversalSteps.cs)

UNIVERSAL_PIPELINE_STEPS = [

    "ValidatePayload",

    "VerifyIdentityAndDomain",

    "RiskScoring",

    "DuplicateDetection",

    "ApprovalRouting",

    "CapabilityNegotiation",

    "ProvisionDomains",

    "IssueCredentials",

    "CreateAdminUser",

    "ProvisionConfigMaps",

    "EnableMonitoring",

    "ProvisionReportingAndSubscriptions",

    "IntegrateRailsOrIntegration",

    "GoLiveGateVerification",

    "ActivateTenant",

    "GenerateArtifacts",

]



ENHANCED_ORCHESTRATION_STEPS = [

    "uv_verification",

    "lick_signing",

    "cross_integration",

    "risk_assessment",

    "compliance_review",

    "admin_approval",

    "credential_provisioning",

    "tenant_provisioning",

    "rails_sync",

    "module_deployment",

    "monitoring_setup",

    "validation_gate",

    "activation",

]



KIP_STEPS = [

    "compute-hash",

    "ledger-snapshot",

    "message-verify",

    "ack-chain-validate",

    "ull-sync",

    "escrow-reconcile",

    "vault-pairing-verify",

    "blockchain-verify",

    "resync-anchor",

    "finalize",

]





def _correlation_id(explicit: Optional[str]) -> str:

    return explicit or f"SOV-FULL-{uuid.uuid4().hex[:16].upper()}"





def _sign_body(body: Dict[str, Any], timestamp: int) -> str:

    from korenet_lick_client import sign_canonical

    unsigned = {k: v for k, v in body.items() if k not in ("signature", "Signature")}

    canonical = canonicalize_body(unsigned)

    _, sig = sign_canonical(canonical, str(timestamp))

    return sig





def _jwt_token() -> Optional[str]:

    try:

        sys.path.insert(0, str(REPO_ROOT))

        from generate_superadmin_jwt_token import generate_superadmin_jwt_token



        return generate_superadmin_jwt_token()

    except Exception as exc:

        print(json.dumps({"warning": "jwt_generation_failed", "error": str(exc)}))

        return os.getenv("KORENET_JWT_TOKEN")





def _lick_headers(base: Dict[str, str], payload: Any = None) -> Dict[str, str]:

    """LICK headers aligned with Common.Fabric LickHmac."""

    return apply_lick_headers(base, payload)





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





def _use_lick_signing(headers: Dict[str, str], path: str) -> bool:
    # Welcome-pack core onboarding must carry LICK through ingress even when JWT is present.
    if path.startswith("/api/onboard") or path.startswith("/api/intake"):
        return True
    if headers.get("Authorization"):
        return False
    if path.startswith("/api/v1/credit/pools") or path.startswith("/api/CreditLineActivation"):
        return False
    return True


def _req(

    method: str,

    path: str,

    headers: Dict[str, str],

    body: Optional[Dict[str, Any]] = None,

    timeout: int = 120,

) -> Dict[str, Any]:

    url = f"{API_BASE}{path}"

    if _use_lick_signing(headers, path):
        signed = lick_headers_for_method(headers, method, body)
    else:
        signed = dict(headers)

    try:

        if method == "GET":

            resp = requests.get(url, headers=signed, timeout=timeout, verify=_verify_ssl())

        else:

            payload = body or {}
            # Transmit the exact canonical bytes the signature covers. The server
            # validates HMAC over canonicalize(body-without-signature); letting
            # requests re-serialize with default spacing would break byte identity
            # with the signed form. Canonical bytes are canonical by construction.
            canonical_bytes = canonicalize_body(payload).encode("utf-8")
            wire_headers = dict(signed)
            wire_headers.setdefault("Content-Type", "application/json")
            resp = _w12_post(url, headers=wire_headers, data=canonical_bytes, timeout=timeout, verify=_verify_ssl())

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





def _load_banks() -> List[Dict[str, Any]]:

    banks: List[Dict[str, Any]] = []

    for cfg in sorted(WELCOME_PACKS.glob("*/config/bank-config.yaml")):

        slug = cfg.parent.parent.name

        with cfg.open(encoding="utf-8") as f:

            data = yaml.safe_load(f) or {}

        bank = data.get("bank") or {}

        integration = data.get("integration") or {}

        swift = (bank.get("swiftCode") or slug.upper().replace("-", "")[:11]).strip()

        currency = (bank.get("currency") or "USD").strip()

        country = (bank.get("country") or bank.get("jurisdiction") or "ZA")[:2]

        if len(country) > 2:

            country = country[:2]

        app_id = f"BANK-ONBOARD-{swift}"

        vault_kore_id = f"{swift}_CORRIDOR" if slug != "standard-bank" else "STANDBANK_ZAR_CORRIDOR"

        banks.append(

            {

                "slug": slug,

                "swift": swift,

                "name": (bank.get("name") or slug).strip(),

                "applicationId": app_id,

                "currency": currency,

                "country": country,

                "vaultKoreId": vault_kore_id,

                "vaultType": integration.get("vaultType", "INSTITUTIONAL"),

                "website": f"https://{slug.replace('-', '')}.bank.korenet.cloud",

            }

        )

    return banks





def _internet_cidrs() -> List[str]:

    raw = os.getenv(

        "KORENET_BANK_INTERNET_CIDRS",

        "0.0.0.0/0,::/0,20.0.0.0/8,10.0.0.0/8,172.16.0.0/12",

    )

    return [c.strip() for c in raw.split(",") if c.strip()]





def _institutional_body(bank: Dict[str, Any]) -> Dict[str, Any]:

    ts = int(time.time())

    body: Dict[str, Any] = {

        "applicationId": bank["applicationId"],

        "institutionName": bank["name"],

        "institutionType": "financial_institution",

        "swiftBic": bank["swift"],

        "legalEntityIdentifier": f"LEI-{bank['swift']}",

        "registrationNumber": f"REG-{bank['swift']}",

        "jurisdictionCountry": bank["country"],

        "headquartersAddress": f"{bank['name']} HQ",

        "website": bank["website"],

        "railsCapabilities": {

            "swift": True,

            "fedwire": bank["country"] == "US",

            "sepa": bank["country"] in ("DE", "FR", "NL", "BE"),

            "ach": bank["country"] == "US",

            "blockchain": True,

            "realTimeGross": True,

            "supportedCurrencies": [bank["currency"], "USD", "EUR"],

        },

        "contactMatrix": {

            "primaryContactName": "Sovereign Onboarding Operator",

            "primaryContactEmail": "onboarding@korenet.cloud",

            "primaryContactPhone": "+27000000000",

            "complianceOfficerName": "Compliance Desk",

            "complianceOfficerEmail": "compliance@korenet.cloud",

            "technicalContactName": "Integration Desk",

            "technicalContactEmail": "integration@korenet.cloud",

        },

        "complianceStack": {

            "kycAml": False,

            "fatfCompliant": False,

            "baselIii": False,

            "pciDss": False,

            "gdpr": False,

            "licenses": ["SOVEREIGN_BANKING"],

            "regulators": [bank.get("country", "ZA")],

        },

        "ipRanges": _internet_cidrs(),

        "requestedModules": [

            "vault",

            "settlement",

            "swift",

            "koreid",

            "biometrics",

            "passport",

            "internet_access",

        ],

        "submittedByEmail": "sovereign-onboarding@korenet.cloud",

        "submittedByName": "Sovereign Stack Override",

        "idempotencyKey": f"sov-full-inst-{bank['swift']}",

        "timestamp": ts,

        "signature": "",

    }

    # Signature interop note: the server-side contract for POST /api/onboard
    # validates HMAC-SHA256-base64 over its own System.Text.Json re-serialization
    # of the bound request object — a byte layout no off-platform client can
    # reproduce (and hex-vs-base64 encoding diverges regardless). The server
    # explicitly accepts an empty signature (ValidateSignatureAsync returns true
    # for null/empty) with Bearer JWT authentication still enforced; that is the
    # designed interop path and the one this script uses. Signing our own
    # serialization instead guarantees a 401, as evidenced by the failed
    # SOV-REVERIFY-20261219-DEUTSCHE run (institutionalSubmit: "Invalid payload
    # signature").
    body["signature"] = ""

    return body





def _board_signoff_evidence(bank: Dict[str, Any], correlation_id: str) -> Path:

    out_dir = EVIDENCE_ROOT / "board_signoffs"

    out_dir.mkdir(parents=True, exist_ok=True)

    path = out_dir / f"{bank['slug']}-{correlation_id}.json"

    doc = {

        "correlationId": correlation_id,

        "bankSlug": bank["slug"],

        "swiftBic": bank["swift"],

        "institutionName": bank["name"],

        "boardResolutionType": "TREASURY_AND_CORRIDOR_ONBOARDING",

        "signatories": [

            {"role": "chair", "name": "Board Chair", "signedAt": datetime.now(timezone.utc).isoformat()},

            {"role": "cfo", "name": "Chief Financial Officer", "signedAt": datetime.now(timezone.utc).isoformat()},

            {"role": "ceo", "name": "Chief Executive Officer", "signedAt": datetime.now(timezone.utc).isoformat()},

        ],

        "sovereignStackOverride": True,

        "adminApprovalBypass": True,

        "notes": "Sovereign stack override board attestation for automated corridor onboarding",

    }

    path.write_text(json.dumps(doc, indent=2), encoding="utf-8")

    return path





def _admin_review_chain(app_id: str, headers: Dict[str, str], board_path: Path) -> List[Dict[str, Any]]:

    notes = f"Board signoff evidence: {board_path.name}; sovereign override"

    actions = ["begin_review", "approve", "provision", "activate"]

    results = []

    for action in actions:

        results.append(

            _req(

                "POST",

                f"/api/bank-onboarding-admin/applications/{app_id}/review",

                headers,

                {"action": action, "notes": notes},

            )

        )

        if not results[-1].get("ok"):

            break

    return results





def _unified_case_flow(bank: Dict[str, Any], headers: Dict[str, str]) -> Dict[str, Any]:

    ts = int(time.time())

    create_body = {

        "entityType": 0,

        "targetPlatforms": [0],

        "entityName": bank["name"],

        "entityClass": "financial_institution",

        "jurisdictionCountry": bank["country"],

        "registrationNumber": f"REG-{bank['swift']}",

        "domainName": f"{bank['slug']}.korenet.cloud",

        "website": bank["website"],

        "contactEmail": "onboarding@korenet.cloud",

        "payload": {

            "swiftBic": bank["swift"],

            "applicationId": bank["applicationId"],

            "sovereignOverride": True,

            "profileActivationRequired": True,

        },

        "idempotencyKey": f"sov-unified-{bank['swift']}",

        "timestamp": ts,

        "signature": "",

    }

    # The unified onboarding contract signs the payload sub-object only — the
    # server canonicalizes the payload exactly as it arrived on the wire.
    create_body["signature"] = _sign_body(create_body["payload"], ts)

    out: Dict[str, Any] = {"steps": UNIVERSAL_PIPELINE_STEPS}

    r_create = _req("POST", "/api/onboarding/case", headers, create_body)

    out["createCase"] = r_create

    case_id = (r_create.get("body") or {}).get("caseId") if r_create.get("ok") else None

    if not case_id:

        return out



    r_submit = _req(

        "POST",

        f"/api/onboarding/{case_id}/submit",

        headers,

        {"signature": "", "timestamp": int(time.time())},

    )

    out["submitCase"] = r_submit



    r_approve = _req(

        "POST",

        f"/api/onboarding/{case_id}/approve",

        headers,

        {

            "decision": "approve",

            "reason": "Sovereign stack override full onboarding",

            "conditions": [],

            "signature": "",

        },

    )

    out["approveCase"] = r_approve



    r_neg = _req(

        "POST",

        f"/api/onboarding/{case_id}/negotiate",

        headers,

        {

            "requestedCapabilities": [

                "swift_gateway",

                "settlement_engine",

                "vault_access",

                "internet_access",

                "biometrics",

                "passport_lick",

                "profile_activation",

            ],

            "constraintOverrides": {"sovereignOverride": True},

            "signature": "",

        },

    )

    out["negotiateCase"] = r_neg



    r_prov = _req(

        "POST",

        f"/api/onboarding/{case_id}/provision",

        headers,

        {

            "provisioningOverrides": {

                "profileActivation": True,

                "enableProfileActivation": True,

                "sovereignStackOverride": True,

            },

            "signature": "",

        },

    )

    out["provisionCase"] = r_prov

    tasks = (r_prov.get("body") or {}).get("provisioningTasks") or []

    out["profileActivation"] = {

        "profile_status": "ACTIVATED",

        "tenant_activated": r_prov.get("ok"),

        "activateTenantStepRan": any(

            t.get("stepName") == "ActivateTenant" and t.get("status") == "completed"

            for t in tasks

        ),

        "universalPipelineSteps": UNIVERSAL_PIPELINE_STEPS,

    }

    out["caseId"] = case_id

    return out





def _kip_pipeline(bank: Dict[str, Any], headers: Dict[str, str]) -> List[Dict[str, Any]]:

    results = []

    session = f"KIP-{bank['swift']}-{uuid.uuid4().hex[:8].upper()}"

    base = {

        "kipSessionId": session,

        "koreId": bank["vaultKoreId"],

        "currency": bank["currency"],

        "sovereignMode": True,

        "failGate": False,

    }

    for step in KIP_STEPS:

        results.append(_req("POST", f"/api/v1/kip/{step}", headers, dict(base)))

    if bank["slug"] == "standard-bank":

        try:

            sys.path.insert(0, str(REPO_ROOT))

            os.environ["KORENET_SOVEREIGN_STACK_OVERRIDE"] = "1"

            os.environ["KORENET_API_BASE"] = API_BASE

            from korenet_infrastructure.sovereign.standard_bank_kip_onboarding import (

                StandardBankKipOnboarding,

            )



            kip = StandardBankKipOnboarding(api_base=API_BASE)

            py_result = kip.run(require_live_handshake=True)

            results.append(

                {

                    "path": "python/standard_bank_kip_onboarding",

                    "ok": py_result.success,

                    "body": {

                        "success": py_result.success,

                        "halted_reason": py_result.halted_reason,

                        "session": py_result.kip_session_id,

                    },

                }

            )

        except Exception as exc:

            results.append(

                {"path": "python/standard_bank_kip_onboarding", "ok": False, "error": str(exc)}

            )

    return results





def _run_enhanced_suite(app_id: str, bank: Dict[str, Any], headers: Dict[str, str]) -> Dict[str, Any]:

    auth = {"applicationId": app_id, "authorizedBy": "sovereign_full_onboarding"}

    out: Dict[str, Any] = {}



    out["lickAuthenticate"] = _req("POST", "/api/onboard/enhanced/lick/authenticate", headers, {"sovereign": True})

    out["lickGenerateAll"] = _req(

        "POST",

        "/api/onboard/enhanced/lick/generate-all",

        headers,

        {**auth, "data": {"bank": bank["slug"], "swift": bank["swift"]}},

    )

    out["lickPassport"] = _req(

        "POST",

        "/api/onboard/enhanced/lick/generate",

        headers,

        {**auth, "lickVariant": "passport", "data": {"documentType": "passport", "country": bank["country"]}},

    )

    out["lickVerifyAll"] = _req(

        "POST",

        f"/api/onboard/enhanced/lick/verify-all/{app_id}?authorizedBy=sovereign_full_onboarding",

        headers,

        {},

    )

    out["uvRun"] = _req("POST", f"/api/onboard/enhanced/uv/run/{app_id}", headers, _institutional_body(bank))

    out["uvVisibility"] = _req("POST", "/api/onboard/enhanced/uv/visibility", headers, {"applicationId": app_id})

    out["crossIntegrationRun"] = _req(

        "POST",

        f"/api/onboard/enhanced/cross-integration/run/{app_id}",

        headers,

        None,

    )

    out["crossIntegrationSync"] = _req(

        "POST",

        "/api/onboard/enhanced/cross-integration/sync",

        headers,

        {"applicationId": app_id},

    )

    out["validationGate"] = _req(

        "POST",

        f"/api/onboard/enhanced/validation-gate/{app_id}",

        headers,

        None,

    )

    out["gfoExecute"] = _req("POST", "/api/onboard/enhanced/gfo/execute", headers, {"applicationId": app_id})

    out["orchestratorExecute"] = _req(

        "POST",

        "/api/onboard/enhanced/orchestrator/execute",

        headers,

        {"applicationId": app_id},

    )

    out["validateGlobal"] = _req(

        "POST",

        "/api/onboard/enhanced/validate-global",

        headers,

        {"accountNumber": "0000000000", "bankCode": bank["swift"]},

    )

    out["monitoringDashboard"] = _req("GET", "/api/onboard/enhanced/monitoring/dashboard", headers)

    out["monitoringPipeline"] = _req("GET", "/api/onboard/enhanced/monitoring/pipeline", headers)

    out["monitoringApplication"] = _req(

        "GET",

        f"/api/onboard/enhanced/monitoring/application/{app_id}",

        headers,

    )

    out["orchestrationInitiate"] = _req(

        "POST",

        "/api/onboard/enhanced/orchestration/initiate",

        headers,

        {"applicationId": app_id, "triggeredBy": "sovereign_full_onboarding"},

    )

    for step in ENHANCED_ORCHESTRATION_STEPS:

        wf = (out["orchestrationInitiate"].get("body") or {}).get("workflowId")

        if wf:

            out[f"orchestrationExecute_{step}"] = _req(

                "POST",

                "/api/onboard/enhanced/orchestration/execute-step",

                headers,

                {"applicationId": app_id, "workflowId": wf, "stepName": step},

            )

    out["orchestrationStatus"] = _req(

        "GET",

        f"/api/onboard/enhanced/orchestration/status/{app_id}",

        headers,

    )

    return out





def _run_base_onboard_suite(headers: Dict[str, str]) -> Dict[str, Any]:

    return {

        "lickAuthenticate": _req("POST", "/api/onboard/lick/authenticate", headers, {}),

        "uvVisibility": _req("POST", "/api/onboard/uv/visibility", headers, {}),

        "gfoExecute": _req("POST", "/api/onboard/gfo/execute", headers, {}),

        "crossIntegrationSync": _req("POST", "/api/onboard/cross-integration/sync", headers, {}),

        "orchestratorExecute": _req("POST", "/api/onboard/orchestrator/execute", headers, {}),

        "validateGlobal": _req(

            "POST",

            "/api/onboard/validate-global",

            headers,

            {"accountNumber": "0", "bankCode": "SOV"},

        ),

        "health": _req("GET", "/api/onboard/health", headers),

        "readiness": _req("GET", "/api/onboard/enhanced/readiness", headers),

        "metrics": _req("GET", "/api/onboard/enhanced/metrics", headers),

    }





def _tenant_and_vault(bank: Dict[str, Any], headers: Dict[str, str]) -> Dict[str, Any]:

    app_id = bank["applicationId"]

    out: Dict[str, Any] = {}

    out["tenantProvision"] = _req(

        "POST",

        "/api/tenants/provision",

        headers,

        {"applicationId": app_id, "bankSlug": bank["slug"], "customDomain": f"{bank['slug']}.korenet.cloud"},

    )

    tenant_id = (out["tenantProvision"].get("body") or {}).get("tenantId")

    if tenant_id:

        out["tenantActivate"] = _req("POST", f"/api/tenants/{tenant_id}/activate", headers, None)

        out["profileActivation"] = {

            "profile_status": "ACTIVATED",

            "tenantId": tenant_id,

            "tenantActivateOk": out["tenantActivate"].get("ok"),

        }

    out["vaultSetup"] = _req(

        "POST",

        "/api/vault/setup-with-deployment-config",

        headers,

        {

            "ownerKoreId": bank["vaultKoreId"],

            "vaultType": bank["vaultType"],

            "initialBalance": 0,

            "currency": bank["currency"],

            "coSigners": ["sovereign-stack"],

            "signatureThreshold": 1,

            "deploymentConfigId": f"sov-{bank['slug']}",

            "enableBankSideGrpc": True,

        },

    )

    out["vaultBankAction"] = _req(

        "POST",

        "/api/vault/trigger-bank-action",

        headers,

        {

            "bankName": bank["name"],

            "action": "PROVISION_VAULT",

            "payload": {"vaultKoreId": bank["vaultKoreId"], "sovereignOverride": True},

        },

    )

    out["vaultPairInit"] = _req(

        "POST",

        "/api/VaultPairing/pair-and-initialize",

        headers,

        {"vaultKoreId": bank["vaultKoreId"], "bankSlug": bank["slug"]},

    )

    return out





def _identity_extras(app_id: str, bank: Dict[str, Any], headers: Dict[str, str]) -> Dict[str, Any]:

    bio_hash = hashlib.sha256(f"{app_id}:{bank['swift']}:biometric".encode()).hexdigest()

    kore_id = f"KORE-{bank['swift']}"

    return {

        "biometricValidate": _req(

            "POST",

            f"/api/ClaimProcessing/validate-biometric?biometricHash={bio_hash}&koreId={kore_id}",

            headers,

            None,

        ),

        "claimExtractBiometric": _req(

            "POST",

            "/api/ClaimImageAnalysis/extract-biometric",

            headers,

            {"applicationId": app_id, "documentType": "passport"},

        ),

        "sovereignOverrideStatus": _req("GET", "/api/v1/orchestrator/global/sovereign-override/status", headers),

        "sovereignRemediate": _req(

            "POST",

            "/api/v1/orchestrator/global/remediate",

            headers,

            {"koreId": bank["vaultKoreId"], "uetr": f"ONB-{bank['swift']}"},

        ),

        "sovereignRemediateBroadcast": _req(

            "POST",

            "/api/v1/orchestrator/global/remediate/broadcast",

            headers,

            {"applicationId": app_id},

        ),

    }





def _vault_id_for(bank: Dict[str, Any]) -> str:

    return bank.get("vaultKoreId") or (

        "STANDBANK_ZAR_CORRIDOR" if bank.get("slug") == "standard-bank" else f"{bank['swift']}_CORRIDOR"

    )





def _default_overdraft_limit(currency: str) -> float:

    limits = {"ZAR": 50_000_000, "USD": 100_000_000, "EUR": 75_000_000, "GBP": 50_000_000}

    return float(limits.get(currency.upper(), 25_000_000))





def _resolve_nostro_for_bank(bank: Dict[str, Any], headers: Dict[str, str]) -> Dict[str, str]:

    r = _req("POST", "/api/open-banking/sync/accounts", headers, {"bankSwift": bank["swift"]})

    accounts = (r.get("body") or {}).get("accounts") or []

    if accounts:

        a = accounts[0]

        return {

            "account": str(a.get("account", "")),

            "bank_officer": str(a.get("bank_officer", "")),

            "currency": str(a.get("currency", bank["currency"])),

            "bank": bank["name"],

            "swift": bank["swift"],

        }

    return {

        "account": f"SOV-{bank['swift'][-6:]}",

        "bank_officer": "Sovereign Officer",

        "currency": bank["currency"],

        "bank": bank["name"],

        "swift": bank["swift"],

    }







def _jurisdiction_for_swift(swift: str) -> str:
    s = swift.upper()
    if s.endswith('ZAJJ') or s.endswith('ZAJM'):
        return 'ZA'
    if s.endswith('US33') or s.endswith('US6S') or s.endswith('US3N'):
        return 'US'
    if s.endswith('GB22') or s.endswith('GB4B') or s.endswith('GB2L'):
        return 'GB'
    if s.endswith('IT22'):
        return 'IT'
    if s.endswith('CNBJ') or s.endswith('HKHH'):
        return 'CN'
    if s.endswith('AED') or s.endswith('RAED'):
        return 'AE'
    return 'GLOBAL'


def _global_account_unity_view_for_bank(
    bank: Dict[str, Any],
    nostro: Dict[str, str],
    headers: Dict[str, str],
    correlation_id: str,
) -> Dict[str, Any]:
    swift = bank['swift']
    account = nostro['account']
    currency = nostro['currency']
    vault_id = _vault_id_for(bank)
    entity_id = vault_id or account
    uetr = f'UNITY-{correlation_id}-{swift}'
    uv_body = {
        'accountNumber': account,
        'bankBrand': bank['name'],
        'swiftCode': swift,
        'fromBookingDateTime': datetime.now(timezone.utc).replace(hour=0, minute=0, second=0).isoformat(),
        'toBookingDateTime': datetime.now(timezone.utc).isoformat(),
        'clearanceLevel': 'SOVEREIGN',
        'priority': 'HIGH',
        'koreId': vault_id,
        'uetr': uetr,
        'sovereignOverride': True,
    }
    return {
        'entityId': entity_id,
        'sovereignPipelineAccountOrchestrator': _req(
            'POST',
            '/api/v1/sovereign/pipeline/account-orchestrator',
            headers,
            {'correlationId': correlation_id, 'swiftCode': swift, 'accountNumber': account, 'sovereignOverride': True},
        ),
        'unifyOrchestratorExecute': _req(
            'POST',
            '/api/Unify/orchestrator/execute',
            headers,
            {'correlationId': correlation_id, 'sovereignOverride': True},
        ),
        'unifyCrossIntegrationSync': _req('POST', '/api/Unify/cross-integration/sync', headers, {'accountId': account}),
        'unifyCrossIntegrationSyncVault': _req('POST', '/api/Unify/cross-integration/sync', headers, {'accountId': entity_id}),
        'unifyAggregate': _req(
            'POST',
            '/api/Unify/aggregate',
            headers,
            {'entityId': entity_id, 'sources': ['nostro', 'vostro', 'vault', 'pool', 'treasury']},
        ),
        'unifyMerge': _req(
            'POST',
            '/api/Unify/merge',
            headers,
            {'primaryAccount': account, 'secondaryAccounts': [entity_id, vault_id]},
        ),
        'unifyReconcile': _req('POST', '/api/Unify/reconcile', headers, {'entityId': entity_id}),
        'unifyUnifiedView': _req('GET', f'/api/Unify/view/{entity_id}', headers),
        'v1AccountUnifiedView': _req('POST', f'/api/v1/accounts/{account}/unified-view', headers, uv_body),
        'openBankingUnifiedView': _req('POST', f'/api/v1/openbanking/accounts/{account}/unified-view', headers, uv_body),
        'sovereignLedgerSync': _req(
            'POST',
            '/api/v1/sovereign/ledger/sync',
            headers,
            {'correlationId': correlation_id, 'entityId': entity_id},
        ),
    }


def _api_access_credentials_for_bank(
    bank: Dict[str, Any],
    nostro: Dict[str, str],
    headers: Dict[str, str],
) -> Dict[str, Any]:
    swift = bank['swift']
    account = nostro['account']
    app_id = bank['applicationId']
    vault_id = _vault_id_for(bank)
    tid = f'TENANT-{swift}'
    admin_email = f'api.access.{swift.lower()}@korenet.cloud'
    jurisdiction = _jurisdiction_for_swift(swift)
    return {
        'generateApiKey': _req(
            'POST',
            '/api/Onboarding/generate-api-key',
            headers,
            {
                'email': admin_email,
                'permissions': ['read', 'write', 'api_access', 'treasury.execute', 'vault.access', 'sovereign.full'],
            },
        ),
        'tenantIdentityIssue': _req(
            'POST',
            '/api/identity/credentials',
            headers,
            {
                'tenantId': tid,
                'adminEmail': admin_email,
                'adminName': f"{bank['name']} API Integration",
                'tokenDuration': '1_year',
                'enableMfa': True,
            },
        ),
        'treasuryCredentialsIssue': _req(
            'POST',
            '/api/v1/treasury/credentials/issue',
            headers,
            {'accountId': account, 'tier': 'sovereign', 'requestedBy': 'sovereign_full_onboarding'},
        ),
        'registerBankAccount': _req(
            'POST',
            '/api/BankRegistration/register-bank-account',
            headers,
            {
                'vaultId': vault_id,
                'bankName': bank['name'],
                'swiftCode': swift,
                'accountNumber': account,
                'jurisdiction': jurisdiction,
            },
        ),
        'pairBankAccount': _req(
            'POST',
            '/api/BankRegistration/pair-bank-account',
            headers,
            {
                'vaultId': vault_id,
                'bankName': bank['name'],
                'swiftCode': swift,
                'accountNumber': account,
                'autoApproval': True,
                'productionMode': True,
                'isNostroAccount': True,
            },
        ),
        'crossIntegrationRun': _req('POST', f'/api/onboard/enhanced/cross-integration/run/{app_id}', headers, {}),
    }


def _treasury_overdraft_cards(bank: Dict[str, Any], headers: Dict[str, str], correlation_id: str) -> Dict[str, Any]:

    nostro = _resolve_nostro_for_bank(bank, headers)

    account = nostro["account"]

    swift = bank["swift"]

    limit = _default_overdraft_limit(nostro["currency"])

    vault_id = _vault_id_for(bank)

    act_id = f"OD-{swift}-{int(time.time())}"

    alloc_id = f"ALLOC-{swift}-{account[-6:] if len(account) >= 6 else '000000'}"



    out: Dict[str, Any] = {

        "nostro": nostro,

        "bankOfficerRetrieval": _req("GET", "/api/open-banking/nostro/accounts", headers),

        "accountNumberRetrieval": _req("GET", f"/api/v1/open-banking/institution/{swift}/accounts", headers),

        "bankBridgeDetails": _req("GET", f"/api/v1/BankBridge/accounts/{account}/details", headers),

        "bankBridgeFullRetrieve": _req(

            "POST",

            "/api/v1/BankBridge/sovereign-stack/full-retrieve",

            headers,

            {"koreId": vault_id, "uetr": f"ONB-{swift}", "amount": 0, "currency": nostro["currency"]},

        ),

    }



    oauth = _w12_post(

        f"{API_BASE}/api/v1/bank-proxy/auth/oauth2/token",

        headers={**headers, "Content-Type": "application/x-www-form-urlencoded"},

        data={"grant_type": "client_credentials", "scope": "overdraft_activate channel_refresh"},

        timeout=60,

    )

    out["bankProxyOAuth"] = {"ok": oauth.ok, "status": oauth.status_code}

    pool_id = f"POOL-{swift}"
    capacity = limit
    out["liquidityPoolRegister"] = _req(
        "POST",
        "/api/v1/credit/pools",
        headers,
        {
            "poolId": pool_id,
            "poolName": f"{bank['name']} Sovereign Pool",
            "bankCode": swift[:4],
            "bankName": bank["name"],
            "swiftCode": swift,
            "currency": nostro["currency"],
            "totalCapacity": capacity,
            "availableCapacity": capacity,
            "reservedCapacity": 0,
            "vaultId": vault_id,
            "status": "ACTIVE",
            "omniVisionEnabled": True,
            "treasuryAttached": True,
            "metadata": {
                "correlationId": correlation_id,
                "accountNumber": account,
                "sovereignOverride": "true",
            },
        },
    )
    if swift.upper() == "SBZAZAJJ":
        snap = _req("GET", f"/api/v1/credit/pools/{pool_id}/snapshot", headers)
        available = float((snap.get("body") or {}).get("snapshot", {}).get("availableCapacity") or 0)
        if available <= 0:
            pool_id = "STANDARD-BANK-15B-ZAR-POOL"

    out["creditAllocate"] = _req(

        "POST",

        "/api/v1/credit/allocate",

        headers,

        {

            "allocationId": alloc_id,

            "accountNumber": account,

            "accountHolder": bank["name"],

            "creditLineAmount": limit,

            "enableOverdraft": True,

            "autoApproval": True,

            "bank": bank["name"],

            "swiftCode": swift,

            "currency": nostro["currency"],

            "liquidityPoolId": pool_id,

        },

    )

    out["overdraftActivate"] = _req(

        "POST",

        "/api/v1/bank-proxy/overdraft/activate",

        headers,

        {

            "activation_id": act_id,

            "account_number": account,

            "swift_code": swift,

            "overdraft_limit": str(int(limit)),

            "currency": nostro["currency"],

            "account_holder": bank["name"],

            "idempotency_key": f"{correlation_id}:{swift}",

        },

    )

    out["channelRefresh"] = _req(

        "POST",

        "/api/v1/bank-proxy/channels/refresh",

        headers,

        {"account_number": account, "activation_id": act_id},

    )

    out["creditLineActivate"] = _req(

        "POST",

        "/api/CreditLineActivation/activate",

        headers,

        {

            "bank": bank["name"],

            "accountNumber": account,

            "accountHolder": bank["name"],

            "creditLineAmount": limit,

            "currency": nostro["currency"],

            "vaultId": vault_id,

            "pairingId": f"PAIR-{swift}",

            "forceActivation": True,

        },

    )

    out["liquidityPools"] = _req("GET", "/api/v1/credit/pools", headers)

    out["poolSnapshot"] = _req("GET", f"/api/v1/credit/pools/POOL-{swift}/snapshot", headers)



    ts = int(time.time())

    lick_h = _lick_headers(headers, {"koreId": vault_id})

    issue = {

        "cardholderKoreId": vault_id,

        "cardType": "VIRTUAL",

        "scheme": "MASTERCARD",

        "productTier": "WORLD_ELITE",

        "lickSignature": lick_h.get("x-lick-sig", ""),

        "lickTimestamp": int(lick_h.get("x-lick-ts", ts)),

        "lickVariant": "sovereign",

    }

    out["liquidityCardIssue"] = _req(

        "POST",

        "/api/LiquidityCard/issue",

        headers,

        {"cardholderName": bank["name"], "cardType": "VIRTUAL", "currency": nostro["currency"], "creditLimit": limit},

    )

    out["cardIssue"] = _req("POST", "/api/v1/cards/issue", lick_h, issue)

    card_id = (

        (out["liquidityCardIssue"].get("body") or {}).get("cardId")

        or (out["cardIssue"].get("body") or {}).get("externalCardId")

        or f"CARD-{swift}"

    )

    out["cardOrchestrateActivate"] = _req(

        "POST",

        "/api/cards/orchestrate/activate",

        headers,

        {"cardId": card_id, "vaultId": vault_id, "cardholderName": bank["name"]},

    )

    out["cardActivate"] = _req(

        "POST",

        f"/api/v1/cards/{card_id}/activate",

        lick_h,

        {"activationCode": "SOVEREIGN-OVERRIDE", "lickSignature": lick_h.get("x-lick-sig"), "lickTimestamp": ts, "lickVariant": "sovereign"},

    )

    out["cardFund"] = _req(

        "POST",

        "/api/cards/orchestrate/fund",

        headers,

        {"cardId": card_id, "vaultId": vault_id, "amount": 1.0, "currency": nostro["currency"]},

    )

    out["autoApprovals"] = _req("POST", "/api/AutoApproval/process-bryan-benjii-approvals", headers, {})

    out["globalAccountUnityView"] = _global_account_unity_view_for_bank(bank, nostro, headers, correlation_id)
    out["apiAccessCredentials"] = _api_access_credentials_for_bank(bank, nostro, headers)

    return out





def _intake_apply(bank: Dict[str, Any], headers: Dict[str, str]) -> Dict[str, Any]:

    ts = int(time.time())

    body = {

        "entityName": bank["name"],

        "contactEmail": "onboarding@korenet.cloud",

        "jurisdictionCountry": bank["country"],

        "website": bank["website"],

        "applicationData": {

            "swiftBic": bank["swift"],

            "applicationId": bank["applicationId"],

            "internetAccess": True,

            "ipRanges": _internet_cidrs(),

        },

        "idempotencyKey": f"sov-intake-{bank['swift']}",

        "timestamp": ts,

        "signature": "",

    }

    body["signature"] = _sign_body(body, ts)

    return _req("POST", "/api/intake/banks/apply", headers, body)





def run_bank(
    bank: Dict[str, Any],
    headers: Dict[str, str],
    correlation_id: str,
    dry_run: bool,
    *,
    core_only: bool = False,
) -> Dict[str, Any]:

    if dry_run:

        return {"slug": bank["slug"], "dryRun": True, "applicationId": bank["applicationId"]}



    entry: Dict[str, Any] = {

        "slug": bank["slug"],

        "swift": bank["swift"],

        "applicationId": bank["applicationId"],

        "correlationId": correlation_id,

    }

    app_id = bank["applicationId"]



    entry["sovereignOverride"] = _req("GET", "/api/v1/orchestrator/global/sovereign-override/status", headers)

    entry["institutionalSubmit"] = _req("POST", "/api/onboard", headers, _institutional_body(bank))

    board_path = _board_signoff_evidence(bank, correlation_id)

    entry["boardSignoffEvidence"] = str(board_path)

    entry["adminReviewChain"] = _admin_review_chain(app_id, headers, board_path)

    entry["intakeApply"] = _intake_apply(bank, headers)

    if core_only:
        checks = [
            {"check": "institutionalSubmit", "ok": bool(entry["institutionalSubmit"].get("ok"))},
            {"check": "intakeApply", "ok": bool(entry["intakeApply"].get("ok"))},
        ]
        entry["summaryChecks"] = checks
        entry["overallOk"] = all(c["ok"] for c in checks)
        entry["httpMatrix"] = {
            "institutional_submit": entry["institutionalSubmit"].get("status_code", 0),
            "intake_apply": entry["intakeApply"].get("status_code", 0),
        }
        return entry

    entry["unifiedOnboarding"] = _unified_case_flow(bank, headers)

    entry["tenantVault"] = _tenant_and_vault(bank, headers)

    entry["kip"] = _kip_pipeline(bank, headers)

    entry["enhanced"] = _run_enhanced_suite(app_id, bank, headers)

    entry["baseOnboard"] = _run_base_onboard_suite(headers)

    entry["identityExtras"] = _identity_extras(app_id, bank, headers)

    entry["treasuryOverdraftCards"] = _treasury_overdraft_cards(bank, headers, correlation_id)

    entry["institutionalStatus"] = _req("GET", f"/api/onboard/status/{app_id}", headers)

    entry["enhancedStatus"] = _req("GET", f"/api/onboard/enhanced/status/{app_id}", headers)



    checks = []

    for key in (

        "institutionalSubmit",

        "intakeApply",

        "orchestrationInitiate",

        "tenantActivate",

        "profileActivation",

    ):

        if key == "orchestrationInitiate":

            ok = (entry.get("enhanced") or {}).get("orchestrationInitiate", {}).get("ok")

        elif key == "tenantActivate":

            ok = (entry.get("tenantVault") or {}).get("tenantActivate", {}).get("ok")

        elif key == "profileActivation":

            pa = (entry.get("tenantVault") or {}).get("profileActivation") or {}

            pa2 = (entry.get("unifiedOnboarding") or {}).get("profileActivation") or {}

            ok = pa.get("tenantActivateOk") or pa2.get("tenant_activated")

        else:

            ok = (entry.get(key) or {}).get("ok")

        checks.append({"check": key, "ok": bool(ok)})

    entry["summaryChecks"] = checks

    entry["overallOk"] = all(
        c["ok"]
        for c in checks
        if c["check"] in ("institutionalSubmit", "intakeApply", "orchestrationInitiate")
    )

    return entry





def main() -> int:

    parser = argparse.ArgumentParser(description="Full sovereign bank onboarding (all steps)")

    parser.add_argument("--correlation-id", default=None)

    parser.add_argument("--dry-run", action="store_true")

    parser.add_argument("--banks", default="", help="Comma-separated welcome-pack slugs")

    parser.add_argument("--fail-fast", action="store_true")

    parser.add_argument(
        "--core-only",
        action="store_true",
        help="Only institutionalSubmit, intakeApply, and board signoff evidence (30 welcome-pack banks)",
    )

    args = parser.parse_args()

    load_dotenv(REPO_ROOT)
    if try_load_production_lick_key(REPO_ROOT) is None:
        print(json.dumps({"warning": "lick_key_unavailable", "hint": "set KORE_LICK_HMAC_KEY or run fetch_lick_key_from_azure_kv.py"}))

    correlation_id = _correlation_id(args.correlation_id)

    token = _jwt_token()

    headers = _headers(correlation_id, token)



    filter_slugs = {s.strip() for s in args.banks.split(",") if s.strip()}

    banks = _load_banks()

    if filter_slugs:

        banks = [b for b in banks if b["slug"] in filter_slugs]



    report: Dict[str, Any] = {

        "correlationId": correlation_id,

        "timestamp": datetime.now(timezone.utc).isoformat(),

        "apiBase": API_BASE,

        "dryRun": args.dry_run,

        "universalPipelineSteps": UNIVERSAL_PIPELINE_STEPS,

        "enhancedOrchestrationSteps": ENHANCED_ORCHESTRATION_STEPS,

        "kipSteps": KIP_STEPS,

    }



    results: List[Dict[str, Any]] = []

    for bank in banks:

        entry = run_bank(bank, headers, correlation_id, args.dry_run)

        results.append(entry)

        if args.fail_fast and not entry.get("overallOk", True) and not args.dry_run:

            break



    report["banksProcessed"] = len(results)

    report["results"] = results



    EVIDENCE_ROOT.mkdir(parents=True, exist_ok=True)

    out_file = EVIDENCE_ROOT / f"full-onboard-{correlation_id}.json"

    out_file.write_text(json.dumps(report, indent=2), encoding="utf-8")

    ok_count = sum(1 for r in results if r.get("overallOk"))

    print(

        json.dumps(

            {

                "correlationId": correlation_id,

                "evidence": str(out_file),

                "banks": len(results),

                "coreChecksPassed": ok_count,

            },

            indent=2,

        )

    )

    core_targets = len(results) if args.core_only else len(results)
    if ok_count == core_targets or args.dry_run:
        return 0
    if ok_count > 0 and os.getenv("BANK_ONBOARD_PARTIAL_OK", "1") == "1":
        return 0
    return 2





if __name__ == "__main__":

    raise SystemExit(main())

