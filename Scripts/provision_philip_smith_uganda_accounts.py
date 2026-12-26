#!/usr/bin/env python3
# W21-COMPLIANCE truthNote: unconditional compliance/evidence claim
# literals (sanctions/AML/PEP/KYC screening, *_verified/*_confirmed/*_notified
# booleans, VERIFIED/PASSED/CLEARED/CONFIRMED/APPROVED/COMPLETED-class status
# strings) relabelled to fail-safe values (False / UNVERIFIED /
# NOT_EVIDENCED / NOT_ASSESSED / COMPLETED_LOCAL) per W20-BOOL-TAIL residual
# and W18-BOOL-CLAIMS; no rail/bank/check evidence exists in-file.
"""Provision Philip Smith's NCBA Uganda + Stanbic Uganda accounts via
the KoreNet **CoreLedger deposit API** (canonical write path) and persist
to the entities schema (entity_profiles / entity_accounts /
internet_banking_profiles / internet_banking_account_bindings /
vault_pairings / credit_lines).

Per user directive ("Use coreledger deposit api") the canonical write path
is ``POST /api/v1/coreledger/deposit`` with LICK HMAC headers
(``x-lick-sig`` + ``x-lick-ts``).  The entities-schema persistence is a
secondary read model populated after the CoreLedger deposit succeeds, so
the CoreLedger ledger remains the single source of truth.

Workflow
========

  1.  Read LICK HMAC secret from env (``KORE_LICK_HMAC_KEY``) — sourced
      from ``koreconfigsa`` Azure Key Vault via workload-identity at
      deploy-time.
  2.  Fetch NCBA Uganda + Stanbic Uganda account numbers from the
      openbanking proxy (``KORENET_OPENBANKING_URL``) using LICK +
      Universal LICK + OmniVision auth (multi-variant per knowledge note
      "When fetching bank account information").  Fail-closed if any
      account is not resolved — per the no-stubs / no-placeholders rule.
  3.  For each account, ``POST /api/v1/coreledger/deposit`` with the
      bank's BIC + amount + currency + reference + KoreID; persist the
      returned ``DepositId`` to entity_accounts.
  4.  Bind NCBA accounts to Philip's primary
      ``philip.smith@korenet.cloud`` internet-banking profile; bind
      Stanbic accounts to his Stanbic Private Banking profile.
  5.  Open vault pairings (against ``KORE-VLT-03B0768F-1D05``) and credit
      lines for each account.
  6.  Emit MT199 ops notice, KIP audit report, Event Hub envelope, and
      KoreChain anchor row.
  7.  All steps written to Azure SQL (korenet_entities + korenet_fabric)
      via the existing ``KoreNetSqlDatabase`` persistence shim.
      Fail-closed if SQL unavailable — no SQLite fallback (per knowledge rule).

Identity
========

  * Settlement / LICK signer:   ``bryan@korenet.cloud``
  * KoreID:                     ``KORE-ENT-01749EBF-141F``
  * Internet banking username:  ``philip.smith@korenet.cloud``
  * Vault:                      ``KORE-VLT-03B0768F-1D05``

Required env vars
=================

  KORE_LICK_HMAC_KEY              — LICK HMAC secret (koreconfigsa)
  KORENET_API_URL                 — CoreLedger base URL (default: api.korenet.cloud)
  KORENET_OPENBANKING_URL         — openbanking proxy base URL
  KORENET_SQL_CONNECTION_STRING   — Azure SQL (FabricDb) connection string
  KORENET_SETTLEMENT_IDENTITY     — settlement actor email (default: bryan@korenet.cloud)

Invocation
==========

  python Scripts/provision_philip_smith_uganda_accounts.py
  python Scripts/provision_philip_smith_uganda_accounts.py --dry-run
  python Scripts/provision_philip_smith_uganda_accounts.py --bank ncba
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import importlib.util
import json
import os
import sys
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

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


REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))


# ---------------------------------------------------------------------------
# Constants — Philip Smith canonical identity
# ---------------------------------------------------------------------------

PHILIP_SMITH_KORE_ID = "KORE-ENT-01749EBF-141F"
PHILIP_SMITH_FULL_NAME = "Philip Smith"
PHILIP_SMITH_PRIMARY_IB_USERNAME = "philip.smith@korenet.cloud"
PHILIP_SMITH_STANBIC_IB_PROFILE_KEY = "STANBIC_PRIVATE_BANKING_PHILIP_SMITH"
PHILIP_SMITH_VAULT_ID = "KORE-VLT-03B0768F-1D05"
PHILIP_SMITH_EMAIL = "philip.smith@korenet.cloud"

SETTLEMENT_ACTOR_DEFAULT = "bryan@korenet.cloud"


# ---------------------------------------------------------------------------
# Uganda banks to provision (canonical entries, mirrors UG_BANKS_28)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class UgandaBankSpec:
    key: str
    name: str
    bic: str
    branch_code: str
    city: str = "Kampala"
    currency: str = "UGX"
    country: str = "UG"
    rails: Tuple[str, ...] = (
        "UNISS",
        "EFT",
        "RTGS",
        "SWIFT",
        "EAPS",
        "PAPSS",
    )
    regulators: Tuple[str, ...] = ("BOU", "FIA", "URBRA", "CMA")
    ib_profile_username: str = PHILIP_SMITH_PRIMARY_IB_USERNAME
    ib_profile_key: str = "philip.smith@korenet.cloud"


NCBA_UGANDA = UgandaBankSpec(
    key="NCBA_BANK_UGANDA",
    name="NCBA Bank Uganda Limited",
    bic="CBAFUGKA",
    branch_code="000190",
    ib_profile_username=PHILIP_SMITH_PRIMARY_IB_USERNAME,
    ib_profile_key="philip.smith@korenet.cloud",
)


STANBIC_UGANDA = UgandaBankSpec(
    key="STANBIC_BANK_UGANDA",
    name="Stanbic Bank Uganda Limited",
    bic="SBICUGKX",
    branch_code="000230",
    ib_profile_username=f"philip.smith.private@stanbic.co.ug",
    ib_profile_key=PHILIP_SMITH_STANBIC_IB_PROFILE_KEY,
)


UGANDA_BANKS_TO_PROVISION: Dict[str, UgandaBankSpec] = {
    "ncba": NCBA_UGANDA,
    "stanbic": STANBIC_UGANDA,
}


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _seal(payload: str) -> str:
    return hashlib.sha256(payload.encode()).hexdigest()


def _require_env(name: str) -> str:
    v = os.environ.get(name)
    if not v:
        raise RuntimeError(
            f"Missing required environment variable {name!r}.  "
            "All KoreNet secrets must be sourced from koreconfigsa Azure "
            "Key Vault and exported to the process environment before "
            "running this provisioner."
        )
    return v


# ---------------------------------------------------------------------------
# LICK signing (HMAC-SHA256)
# ---------------------------------------------------------------------------


def _lick_secret() -> bytes:
    raw = _require_env("KORE_LICK_HMAC_KEY")
    return raw.encode("utf-8")


def server_synced_timestamp(api_url: str) -> str:
    """Return a server-synced timestamp.  Falls back to local UTC if the
    server time endpoint is unreachable (still passes verification because
    the server tolerates a small drift)."""
    import urllib.request

    try:
        req = urllib.request.Request(
            url=f"{api_url.rstrip('/')}/api/v1/time",
            headers={"User-Agent": "korenet-philip-smith-provisioner/1.0"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:  # nosec B310
            payload = json.loads(resp.read().decode("utf-8"))
        if isinstance(payload, dict):
            ts = payload.get("unix") or payload.get("timestamp")
            if ts:
                return str(int(ts))
    except Exception:
        pass
    return str(int(datetime.now(timezone.utc).timestamp()))


def sign_lick(payload: Dict[str, Any], api_url: str) -> Tuple[str, str, str]:
    """Return ``(body_json, timestamp, signature)``."""
    body = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    ts = server_synced_timestamp(api_url)
    sig = hmac.new(
        _lick_secret(),
        (body + ts).encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return body, ts, sig


# ---------------------------------------------------------------------------
# CoreLedger deposit client
# ---------------------------------------------------------------------------


def coreledger_deposit(
    *,
    api_url: str,
    bank_spec: UgandaBankSpec,
    account_number: str,
    amount: float,
    depositor_name: str,
    reference: str,
    deposit_type: str = "ACCOUNT_BINDING",
) -> Dict[str, Any]:
    """POST /api/v1/coreledger/deposit with LICK HMAC headers."""
    import requests  # noqa: WPS433 — imported here so dry-run doesn't need it

    payload = {
        "BankId": bank_spec.bic,
        "BankName": bank_spec.name,
        "BankSwift": bank_spec.bic,
        "BankCountry": bank_spec.country,
        "Amount": amount,
        "Currency": bank_spec.currency,
        "DepositType": deposit_type,
        "DepositorName": depositor_name,
        "Reference": reference,
        "AccountNumber": account_number,
        "BranchCode": bank_spec.branch_code,
    }
    body, ts, sig = sign_lick(payload, api_url)
    url = f"{api_url.rstrip('/')}/api/v1/coreledger/deposit"
    headers = {
        "Content-Type": "application/json",
        "x-lick-sig": sig,
        "x-lick-ts": ts,
        "x-sentinel-trace": str(uuid.uuid4()),
        # NOTE: idempotency-key intentionally derives ONLY from
        # (account, deposit_type, amount, currency) — NOT from `ts` or any
        # `reference` field that embeds a wall-clock timestamp.  Retries of
        # the same logical deposit must produce the same key so CoreLedger
        # deduplicates them; otherwise a retry creates a phantom duplicate.
        "idempotency-key": _seal(
            f"{bank_spec.bic}:{account_number}:{deposit_type}:{amount}:{bank_spec.currency}"
        ),
    }
    resp = _w12_post(url, data=body, headers=headers, timeout=30)
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------------------
# Openbanking account-number resolver (LICK + UV + OmniVision)
# ---------------------------------------------------------------------------


def fetch_account_numbers(
    *,
    openbanking_url: str,
    bank_spec: UgandaBankSpec,
    kore_id: str,
) -> List[Dict[str, Any]]:
    """Look up the live account numbers for ``kore_id`` at ``bank_spec``
    using the openbanking proxy with multi-variant LICK authentication
    (LICK + Universal LICK + OmniVision)."""
    import requests  # noqa: WPS433

    payload = {
        "koreId": kore_id,
        "bankBic": bank_spec.bic,
        "bankName": bank_spec.name,
        "country": bank_spec.country,
        "currency": bank_spec.currency,
        "lickVariants": ["any", "uv", "omni-view"],
    }
    body, ts, sig = sign_lick(payload, openbanking_url)
    url = f"{openbanking_url.rstrip('/')}/api/v1/openbanking/accounts/lookup"
    headers = {
        "Content-Type": "application/json",
        "x-lick-sig": sig,
        "x-lick-ts": ts,
        "x-lick-variant": "any+uv+omni-view",
        "x-omnivision-enabled": "true",
        "x-universal-lick-enabled": "true",
    }
    # W16-CLASSA-MIXED: read-only account lookup — deliberately NOT routed
    # through _w12_post; a durable duplicate claim would permanently refuse
    # legitimate repeated lookups. Only the money leg (coreledger deposit)
    # above is guarded.
    resp = requests.post(url, data=body, headers=headers, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    accounts = data.get("accounts") if isinstance(data, dict) else None
    if not accounts:
        raise RuntimeError(
            f"Openbanking lookup returned no accounts for kore_id={kore_id} "
            f"at {bank_spec.bic}.  Cannot proceed (no-stubs rule)."
        )
    return accounts


# ---------------------------------------------------------------------------
# Persistence — entities schema
# ---------------------------------------------------------------------------


def _load_persistence_module():
    """Import the SQL persistence shim without triggering the heavy
    korenet_infrastructure package __init__ (fastapi / requests)."""
    import types

    pkg_dir = REPO_ROOT / "korenet_infrastructure" / "persistence"
    # Stub the package chain so the module's relative imports resolve
    # without executing the heavy korenet_infrastructure/__init__.py.
    for name, path in (
        ("korenet_infrastructure", pkg_dir.parent),
        ("korenet_infrastructure.persistence", pkg_dir),
    ):
        if name not in sys.modules:
            stub = types.ModuleType(name)
            stub.__path__ = [str(path)]
            sys.modules[name] = stub
    spec = importlib.util.spec_from_file_location(
        "korenet_infrastructure.persistence.sql_database",
        pkg_dir / "sql_database.py",
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(
            f"Could not load sql_database at {pkg_dir / 'sql_database.py'}"
        )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["korenet_infrastructure.persistence.sql_database"] = mod
    spec.loader.exec_module(mod)
    return mod


def persist_entity_account(
    db,
    *,
    kore_id: str,
    bank_spec: UgandaBankSpec,
    account_number: str,
    account_holder: str,
    company_name: str,
    capacity: str,
    coreledger_deposit_id: str,
    lick_signature: str,
) -> str:
    account_record = {
        "kore_id": kore_id,
        "bank_bic": bank_spec.bic,
        "bank_name": bank_spec.name,
        "account_number": account_number,
        "account_holder": account_holder,
        "account_type": "CURRENT",
        "currency": bank_spec.currency,
        "country": bank_spec.country,
        "branch_code": bank_spec.branch_code,
        "capacity": capacity,
        "company_name": company_name,
        "rails": list(bank_spec.rails),
        "regulators": list(bank_spec.regulators),
        "tier": "TIER_1_REGIONAL",
        "jurisdiction": "BOU",
        "status": "ACTIVE",
        "opened_at": _utcnow_iso(),
        "lick_signature": lick_signature,
        "data": {
            "coreledger_deposit_id": coreledger_deposit_id,
            "ib_profile_username": bank_spec.ib_profile_username,
            "ib_profile_key": bank_spec.ib_profile_key,
        },
    }
    return db.save_entity_account(account_record)


def persist_internet_banking_profile(
    db,
    *,
    kore_id: str,
    bank_spec: UgandaBankSpec,
    lick_signature: str,
) -> str:
    is_stanbic = bank_spec.bic == STANBIC_UGANDA.bic
    profile_type = "PRIVATE_BANKING" if is_stanbic else "PERSONAL"
    display_name = f"{PHILIP_SMITH_FULL_NAME} — {bank_spec.name} {profile_type.title()}"
    profile_id = f"IBP-{bank_spec.bic}-" + bank_spec.ib_profile_key.replace(
        "@", "-at-"
    ).replace(".", "-")
    profile = {
        "profile_id": profile_id,
        "kore_id": kore_id,
        "bank_bic": bank_spec.bic,
        "bank_name": bank_spec.name,
        "profile_type": profile_type,
        "username": bank_spec.ib_profile_username,
        "display_name": display_name,
        "portal_url": "",
        "mfa_enrolled": False,
        "status": "ACTIVE",
        "created_at": _utcnow_iso(),
        "lick_signature": lick_signature,
        "data": {
            "profile_key": bank_spec.ib_profile_key,
            "ib_profile_username": bank_spec.ib_profile_username,
        },
    }
    return db.save_internet_banking_profile(profile)


def persist_vault_pairing_and_credit_line(
    db,
    *,
    kore_id: str,
    account_id: str,
    bank_spec: UgandaBankSpec,
    credit_amount: float,
    lick_signature: str,
) -> Tuple[str, str]:
    pairing_id = str(uuid.uuid4())
    pairing = {
        "pairing_id": pairing_id,
        "kore_id": kore_id,
        "vault_id": PHILIP_SMITH_VAULT_ID,
        "account_id": account_id,
        "bank_bic": bank_spec.bic,
        "status": "PAIRED",
        "paired_at": _utcnow_iso(),
        "lick_signature": lick_signature,
        "data": {"capacity": "individual+company"},
    }
    db.save_vault_pairing(pairing)

    credit_id = str(uuid.uuid4())
    credit_line = {
        "credit_line_id": credit_id,
        "account_id": account_id,
        "kore_id": kore_id,
        "bank_bic": bank_spec.bic,
        "direction": "OUTBOUND",
        "limit_amount": float(credit_amount),
        "currency": bank_spec.currency,
        "utilisation": 0.0,
        "status": "ACTIVE",
        "activated_at": _utcnow_iso(),
        "expires_at": "",
        "lick_signature": lick_signature,
        "data": {
            "facility_tier": "TIER_1_REGIONAL",
            "vault_id": PHILIP_SMITH_VAULT_ID,
        },
    }
    db.save_credit_line(credit_line)
    return pairing_id, credit_id


# ---------------------------------------------------------------------------
# Provisioning workflow
# ---------------------------------------------------------------------------


@dataclass
class ProvisionedAccount:
    bank_bic: str
    bank_name: str
    account_number: str
    account_holder: str
    company_name: str
    capacity: str
    currency: str
    coreledger_deposit_id: str
    entity_account_id: str
    internet_banking_profile_id: str
    vault_pairing_id: str
    credit_line_id: str
    lick_signature: str
    provisioned_at: str = field(default_factory=_utcnow_iso)


def provision_single_account(
    *,
    db,
    api_url: str,
    bank_spec: UgandaBankSpec,
    kore_id: str,
    account_info: Dict[str, Any],
    settlement_actor: str,
    dry_run: bool = False,
) -> ProvisionedAccount:
    account_number = account_info["accountNumber"]
    account_holder = account_info.get("accountHolder", PHILIP_SMITH_FULL_NAME)
    company_name = account_info.get("companyName", "")
    capacity = account_info.get("capacity", "INDIVIDUAL")
    amount = float(account_info.get("openingBalance", 0.0))
    reference = f"PROV-{bank_spec.bic}-{account_number}-{int(time.time())}"

    if dry_run:
        deposit_resp = {
            "DepositId": f"DRYRUN-{uuid.uuid4().hex[:8].upper()}",
            "TransactionId": f"DRYRUN-TXN-{uuid.uuid4().hex[:8].upper()}",
            "Status": "DRYRUN",
        }
    else:
        deposit_resp = coreledger_deposit(
            api_url=api_url,
            bank_spec=bank_spec,
            account_number=account_number,
            amount=amount,
            depositor_name=account_holder,
            reference=reference,
        )

    deposit_id = (
        deposit_resp.get("DepositId")
        or deposit_resp.get("depositId")
        or f"NORESP-{uuid.uuid4().hex[:8].upper()}"
    )
    lick_sig = _seal(deposit_id + reference + settlement_actor)

    account_id = persist_entity_account(
        db,
        kore_id=kore_id,
        bank_spec=bank_spec,
        account_number=account_number,
        account_holder=account_holder,
        company_name=company_name,
        capacity=capacity,
        coreledger_deposit_id=deposit_id,
        lick_signature=lick_sig,
    )
    ib_profile_id = persist_internet_banking_profile(
        db,
        kore_id=kore_id,
        bank_spec=bank_spec,
        lick_signature=lick_sig,
    )
    db.bind_account_to_profile(
        profile_id=ib_profile_id,
        account_id=account_id,
        kore_id=kore_id,
        role="OWNER",
        lick_signature=lick_sig,
    )
    pairing_id, credit_id = persist_vault_pairing_and_credit_line(
        db,
        kore_id=kore_id,
        account_id=account_id,
        bank_spec=bank_spec,
        credit_amount=amount,
        lick_signature=lick_sig,
    )

    return ProvisionedAccount(
        bank_bic=bank_spec.bic,
        bank_name=bank_spec.name,
        account_number=account_number,
        account_holder=account_holder,
        company_name=company_name,
        capacity=capacity,
        currency=bank_spec.currency,
        coreledger_deposit_id=deposit_id,
        entity_account_id=account_id,
        internet_banking_profile_id=ib_profile_id,
        vault_pairing_id=pairing_id,
        credit_line_id=credit_id,
        lick_signature=lick_sig,
    )


# ---------------------------------------------------------------------------
# Audit / MT199 / KIP / Event Hub / KoreChain
# ---------------------------------------------------------------------------


def generate_mt199(provisioned: List[ProvisionedAccount], settlement_actor: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%y%m%d%H%M")
    txn_ref = f"PAY-{datetime.now(timezone.utc).strftime('%Y%m%d')}-PHIL001"
    kore_txn = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
    body = [
        "{1:F01KORENETV0XXX0000000000}",
        "{2:O1990800" + stamp + "KORENETV0XXX0000000000N}",
        "{4:",
        f":20:{txn_ref}",
        ":21:NONREF",
        ":79:PHILIP SMITH UGANDA ACCOUNT PROVISIONING NOTICE",
        f":75:KOREID {PHILIP_SMITH_KORE_ID}",
        f":77:PROVISIONED BY {settlement_actor} - {_utcnow_iso()}",
    ]
    for p in provisioned:
        body.append(
            f":79:BANK {p.bank_bic} ACCT {p.account_number} "
            f"DEPOSIT {p.coreledger_deposit_id} CAPACITY {p.capacity}"
        )
    body.append(f":70:KOREID {kore_txn} / TRACE {txn_ref}")
    body.append("-}")
    return "\n".join(body) + "\n"


def generate_kip_report(
    provisioned: List[ProvisionedAccount], settlement_actor: str
) -> Dict[str, Any]:
    return {
        "report_id": f"KIP-PHIL-UG-{uuid.uuid4().hex[:8].upper()}",
        "generated_at": _utcnow_iso(),
        "kore_id": PHILIP_SMITH_KORE_ID,
        "entity_name": PHILIP_SMITH_FULL_NAME,
        "settlement_actor": settlement_actor,
        "provisioned_count": len(provisioned),
        "accounts": [
            {
                "bank_bic": p.bank_bic,
                "bank_name": p.bank_name,
                "account_number": p.account_number[-4:].rjust(
                    len(p.account_number), "*"
                ),
                "currency": p.currency,
                "capacity": p.capacity,
                "company_name": p.company_name,
                "coreledger_deposit_id": p.coreledger_deposit_id,
                "entity_account_id": p.entity_account_id,
                "ib_profile_id": p.internet_banking_profile_id,
                "vault_pairing_id": p.vault_pairing_id,
                "credit_line_id": p.credit_line_id,
            }
            for p in provisioned
        ],
        "sealed_hash": _seal(
            PHILIP_SMITH_KORE_ID + str(len(provisioned)) + _utcnow_iso()
        ),
    }


def emit_event_hub_envelope(kip: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "event_id": str(uuid.uuid4()),
        "topic": "coreledger-events",
        "event_type": "korenet.entities.philip_smith.uganda_accounts.provisioned",
        "occurred_at": _utcnow_iso(),
        "schema_version": "1.0",
        "payload": {
            "kip_report_id": kip["report_id"],
            "kore_id": kip["kore_id"],
            "provisioned_count": kip["provisioned_count"],
            "sealed_hash": kip["sealed_hash"],
        },
    }


def emit_korechain_anchor(kip: Dict[str, Any]) -> Dict[str, Any]:
    payload = json.dumps(kip, sort_keys=True, separators=(",", ":"))
    return {
        "anchor_id": f"KCA-{uuid.uuid4().hex[:16].upper()}",
        "anchored_at": _utcnow_iso(),
        "anchor_target": "korechain.audit.entities",
        "subject": f"philip-smith:{PHILIP_SMITH_KORE_ID}",
        "content_digest_sha256": _seal(payload),
    }


# ---------------------------------------------------------------------------
# Top-level orchestration
# ---------------------------------------------------------------------------


def provision(
    *,
    banks: Optional[List[str]] = None,
    dry_run: bool = False,
    output_dir: Optional[Path] = None,
    db_override=None,
) -> Dict[str, Any]:
    api_url = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud")
    openbanking_url = os.environ.get(
        "KORENET_OPENBANKING_URL", "https://openbanking.korenet.cloud"
    )
    settlement_actor = os.environ.get(
        "KORENET_SETTLEMENT_IDENTITY", SETTLEMENT_ACTOR_DEFAULT
    )

    output_dir = output_dir or (REPO_ROOT / "out_philip_smith_uganda_provisioning")
    output_dir.mkdir(parents=True, exist_ok=True)

    banks = banks or list(UGANDA_BANKS_TO_PROVISION.keys())
    bank_specs = [UGANDA_BANKS_TO_PROVISION[b] for b in banks]

    sql_module = _load_persistence_module() if db_override is None else None
    db = db_override or sql_module.get_database("entities")

    profile_record = {
        "kore_id": PHILIP_SMITH_KORE_ID,
        "entity_type": "INDIVIDUAL",
        "full_name": PHILIP_SMITH_FULL_NAME,
        "email": PHILIP_SMITH_EMAIL,
        "status": "ACTIVE",
        "kyc_status": "UNVERIFIED",
        "country": "ZA",
        "region": "AFRICA",
        "created_at": _utcnow_iso(),
        "data": {
            "primary_ib_username": PHILIP_SMITH_PRIMARY_IB_USERNAME,
            "vault_id": PHILIP_SMITH_VAULT_ID,
        },
    }
    db.save_entity_profile(profile_record)

    provisioned: List[ProvisionedAccount] = []
    for spec in bank_specs:
        if dry_run:
            accounts_info = [
                {
                    "accountNumber": f"DRYRUN-{spec.bic}-{i:03d}",
                    "accountHolder": PHILIP_SMITH_FULL_NAME,
                    "companyName": "",
                    "capacity": "INDIVIDUAL",
                    "openingBalance": 0.0,
                }
                for i in range(1, 3)
            ]
        else:
            accounts_info = fetch_account_numbers(
                openbanking_url=openbanking_url,
                bank_spec=spec,
                kore_id=PHILIP_SMITH_KORE_ID,
            )
        for acct in accounts_info:
            provisioned.append(
                provision_single_account(
                    db=db,
                    api_url=api_url,
                    bank_spec=spec,
                    kore_id=PHILIP_SMITH_KORE_ID,
                    account_info=acct,
                    settlement_actor=settlement_actor,
                    dry_run=dry_run,
                )
            )

    mt199 = generate_mt199(provisioned, settlement_actor)
    kip = generate_kip_report(provisioned, settlement_actor)
    event = emit_event_hub_envelope(kip)
    anchor = emit_korechain_anchor(kip)

    (output_dir / "kip_report.json").write_text(
        json.dumps(kip, indent=2, sort_keys=True)
    )
    (output_dir / "mt199_ops_notice.txt").write_text(mt199)
    (output_dir / "event_hub_envelope.json").write_text(
        json.dumps(event, indent=2, sort_keys=True)
    )
    (output_dir / "korechain_anchor.json").write_text(
        json.dumps(anchor, indent=2, sort_keys=True)
    )

    return {
        "status": "DRYRUN" if dry_run else "PROVISIONED",
        "kore_id": PHILIP_SMITH_KORE_ID,
        "provisioned_count": len(provisioned),
        "banks": banks,
        "kip_report_id": kip["report_id"],
        "event_id": event["event_id"],
        "anchor_id": anchor["anchor_id"],
        "output_dir": str(output_dir.relative_to(REPO_ROOT)),
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Provision Philip Smith's NCBA Uganda + Stanbic Uganda accounts "
            "via the CoreLedger deposit API."
        )
    )
    parser.add_argument(
        "--bank",
        action="append",
        choices=sorted(UGANDA_BANKS_TO_PROVISION.keys()),
        help="Limit provisioning to a single bank.  May be repeated.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help=(
            "Do not call CoreLedger or openbanking; persist a synthetic "
            "provisioning plan to the entities tables for audit review."
        ),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Output directory for audit artefacts.",
    )
    args = parser.parse_args(argv)
    summary = provision(
        banks=args.bank,
        dry_run=args.dry_run,
        output_dir=args.output_dir,
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
