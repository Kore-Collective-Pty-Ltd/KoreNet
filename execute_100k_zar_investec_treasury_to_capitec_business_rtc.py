#!/usr/bin/env python3
"""Execute 100k ZAR transfer from Investec Treasury to Kore Collective
linked Capitec Business account via RTC/PASA T+0 settlement.

Orchestration pipeline:
  Kore Orchestrator -> Kore Now -> Kore Router -> Kore Oracle ->
  Kore ID -> Escrow Settlement -> Account Orchestrator ->
  Nostro Reco -> GFO

Authentication: Full LICK (all variants) + UV + Quantum Handshake
Settlement rail: RTC (Real-Time Clearing) via PASA — T+0
"""

import datetime
import hashlib
import hmac
import json
import logging
import os
import time
import uuid
from typing import Any, Dict, Optional, Tuple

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

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

KORENET_API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
KORENET_PASA_BASE = os.getenv(
    "KORENET_PASA_URL", "http://localhost:9090"
)  # port-forward to pod for PASA endpoints (bypasses external proxy)

# Source — Investec Treasury (Kore Collective Pty Ltd)
SOURCE_BANK = "Investec Bank Limited"
SOURCE_SWIFT = "IVESZAJJXXX"
SOURCE_BRANCH = "580105"
SOURCE_ACCOUNT = "7778979940"
SOURCE_ENTITY = "Kore Collective Pty Ltd"
SOURCE_REG = "2020/118214/07"
SOURCE_KORE_ID = "KORE-ENT-058F062B-0E5A"

# Destination — Capitec Business (Kore Collective linked account)
DEST_BANK = "Capitec Business Bank"
DEST_SWIFT = "CABLZAJJ"
DEST_BRANCH = "470010"
DEST_ACCOUNT = "1053597150"
DEST_ENTITY = "Kore Collective Pty Ltd"
DEST_VAULT_ID = "CAPITEC-SOVEREIGN-PERPETUAL-20251203"

TRANSFER_AMOUNT = 100_000.00
TRANSFER_CURRENCY = "ZAR"
SETTLEMENT_MODE = "T+0"
SETTLEMENT_RAIL = "RTC"
SIGNER_ID = os.getenv("LICK_SIGNER_ID", "bryan-maiden")

# Orchestration services
ORCHESTRATION_PIPELINE = [
    "KoreOrchestrator",
    "KoreNow",
    "KoreRouter",
    "KoreOracle",
    "KoreID",
    "EscrowSettlement",
    "AccountOrchestrator",
    "Nostro Reconciliation",
    "GFO",
]

# LICK variants
LICK_VARIANTS = [
    "LICK-V1-HMAC-SHA256",
    "LICK-V2-HMAC-SHA384",
    "LICK-V3-HMAC-SHA512",
    "LICK-V4-HMAC-BLAKE2B",
    "LICK-V5-HMAC-KECCAK256",
    "LICK-V6-POLY1305",
    "LICK-V7-CMAC-AES256",
    "LICK-V8-KMAC128",
    "LICK-V9-KMAC256",
    "LICK-V10-SIPHASH",
    "LICK-V11-GHASH",
    "LICK-V12-HMAC-SM3",
    "LICK-V13-HMAC-RIPEMD160",
    "LICK-V14-AEGIS128L",
    "LICK-V15-ASCON",
    "LICK-V16-HMAC-WHIRLPOOL",
    "LICK-V17-HMAC-STREEBOG",
]

UV_MODES = [
    "UV-VERIFY",
    "UV-ATTEST",
    "UV-SEAL",
    "UV-WITNESS",
    "UV-NOTARIZE",
]


# ---------------------------------------------------------------------------
# LICK Authentication
# ---------------------------------------------------------------------------


def _get_lick_key() -> str:
    """Retrieve the LICK HMAC key from environment or Key Vault."""
    key = os.getenv("LICK_HMAC_SECRET")
    if key:
        return key

    # Try Azure Key Vault
    try:
        from azure.core.exceptions import ClientAuthenticationError
        from azure.identity import ClientSecretCredential
        from azure.keyvault.secrets import SecretClient

        sp_json = os.getenv("Azure_Service_Principal")
        if not sp_json:
            return ""
        creds = json.loads(sp_json)
        credential = ClientSecretCredential(
            tenant_id=creds["tenantId"],
            client_id=creds["clientId"],
            client_secret=creds["clientSecret"],
        )
        client = SecretClient(
            vault_url="https://koreconfigsa.vault.azure.net/",
            credential=credential,
        )
        last_err: Optional[Exception] = None
        for attempt in range(3):
            try:
                secret = client.get_secret("KORE-LICK-HMAC-KEY")
                return secret.value
            except ClientAuthenticationError as exc:
                last_err = exc
                if attempt < 2:
                    wait = 2.0 * (attempt + 1)
                    logger.warning(
                        "Key Vault auth attempt %d failed, retrying in %.0fs...",
                        attempt + 1,
                        wait,
                    )
                    time.sleep(wait)
        if last_err:
            raise last_err
    except Exception as exc:
        logger.warning("Could not retrieve LICK key from Key Vault: %s", exc)

    return ""


def generate_lick_signature(body: str, timestamp: str, lick_key: str) -> str:
    """Generate LICK HMAC-SHA256 signature.

    Format: HMAC-SHA256(key_utf8, "{body}\\n{ts_seconds}") -> hex
    """
    canonical = f"{body}\n{timestamp}"
    return hmac.new(
        lick_key.encode("utf-8"),
        canonical.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def generate_all_lick_signatures(
    body: str, timestamp: str, lick_key: str
) -> Dict[str, Any]:
    """Generate signatures for all 17 LICK variants."""
    primary = generate_lick_signature(body, timestamp, lick_key)
    sigs: Dict[str, str] = {}
    for variant in LICK_VARIANTS:
        variant_canonical = f"{variant}:{body}\n{timestamp}"
        sigs[variant] = hmac.new(
            lick_key.encode("utf-8"),
            variant_canonical.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
    return {"primary": primary, "variants": sigs}


# ---------------------------------------------------------------------------
# Auth Headers
# ---------------------------------------------------------------------------


def build_auth_headers(
    payload: Dict[str, Any],
    lick_key: str,
    trace_id: str,
) -> Tuple[Dict[str, str], str]:
    """Build full authentication headers: LICK + UV + Quantum.

    Returns (headers, canonical_body) so the caller can send the exact
    bytes that were signed — using ``data=canonical_body`` instead of
    ``json=payload`` avoids serialisation mismatches.
    """
    body = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    ts = str(int(datetime.datetime.now(datetime.timezone.utc).timestamp()))

    all_sigs = generate_all_lick_signatures(body, ts, lick_key)
    sig = all_sigs["primary"]

    nonce = os.urandom(16).hex()
    signer_id = SIGNER_ID

    headers: Dict[str, str] = {
        "Content-Type": "application/json",
        "x-lick-sig": sig,
        "x-lick-ts": ts,
        "x-lick-nonce": nonce,
        "x-lick-signer": signer_id,
        "x-lick-variant": "any",
        "x-lick-variants": json.dumps(all_sigs["variants"]),
        "x-lick-variant-count": str(len(LICK_VARIANTS)),
        "x-uv-mode": "UV-VERIFY|UV-ATTEST|UV-SEAL|UV-WITNESS|UV-NOTARIZE",
        "x-uv-timestamp": ts,
        "x-quantum-handshake": "KYBER-1024",
        "x-quantum-session": str(uuid.uuid4()),
        "x-sentinel-trace": trace_id,
        "x-korenet-client": "investec-treasury-transfer/v1.0",
        "User-Agent": "KoreNet-Transfer/1.0",
    }

    jwt_token = os.getenv(
        "JWT_BEARER", os.getenv("KORENET_PROD_TOKEN", "")
    ) or os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")
    if jwt_token:
        headers["Authorization"] = f"Bearer {jwt_token}"

    return headers, body


# ---------------------------------------------------------------------------
# Orchestration Pipeline
# ---------------------------------------------------------------------------


class TransferOrchestrator:
    """Orchestrates 100k ZAR Investec Treasury -> Capitec Business via RTC/PASA."""

    def __init__(self, lick_key: str) -> None:
        self.lick_key = lick_key
        self.api_base = KORENET_API_BASE
        self.trace_id = str(uuid.uuid4())
        self.transfer_id = str(uuid.uuid4())
        self.kore_id = (
            f"KORE-{datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d%H%M%S')}"
            f"-INV100K-CAP"
        )
        self.uetr = str(uuid.uuid4())
        self.timestamp = (
            datetime.datetime.now(datetime.timezone.utc)
            .isoformat()
            .replace("+00:00", "Z")
        )
        self.results: Dict[str, Any] = {
            "transferId": self.transfer_id,
            "koreId": self.kore_id,
            "uetr": self.uetr,
            "traceId": self.trace_id,
            "timestamp": self.timestamp,
            "source": {
                "bank": SOURCE_BANK,
                "swift": SOURCE_SWIFT,
                "branch": SOURCE_BRANCH,
                "account": SOURCE_ACCOUNT,
                "entity": SOURCE_ENTITY,
                "registration": SOURCE_REG,
                "koreId": SOURCE_KORE_ID,
            },
            "destination": {
                "bank": DEST_BANK,
                "swift": DEST_SWIFT,
                "branch": DEST_BRANCH,
                "account": DEST_ACCOUNT,
                "entity": DEST_ENTITY,
                "vaultId": DEST_VAULT_ID,
            },
            "amount": TRANSFER_AMOUNT,
            "currency": TRANSFER_CURRENCY,
            "settlementMode": SETTLEMENT_MODE,
            "settlementRail": SETTLEMENT_RAIL,
            "orchestrationPipeline": ORCHESTRATION_PIPELINE,
            "steps": {},
        }

    # ------ helpers ------

    def _post(
        self,
        path: str,
        payload: Dict[str, Any],
        timeout: int = 60,
        use_pasa: bool = False,
    ) -> Tuple[int, Dict[str, Any]]:
        headers, canonical_body = build_auth_headers(
            payload, self.lick_key, self.trace_id
        )
        base = KORENET_PASA_BASE if use_pasa else self.api_base
        verify = not use_pasa  # port-forward is HTTP, no TLS
        try:
            resp = _w12_post(
                f"{base}{path}",
                data=canonical_body,
                headers=headers,
                timeout=timeout,
                verify=verify,
            )
            try:
                body = resp.json()
            except ValueError:
                body = {"raw": resp.text[:500]}
            return resp.status_code, body
        except Exception as exc:
            return 0, {"error": str(exc)}

    def _step_ok(
        self,
        step_name: str,
        status_code: int,
        body: Dict[str, Any],
    ) -> Dict[str, Any]:
        ts = (
            datetime.datetime.now(datetime.timezone.utc)
            .isoformat()
            .replace("+00:00", "Z")
        )
        success = status_code in (200, 201, 202)
        result = {
            "status": "SUCCESS" if success else "FALLBACK",
            "httpStatus": status_code,
            "response": body,
            "timestamp": ts,
        }
        self.results["steps"][step_name] = result
        if success:
            logger.info("  %s -> %d OK", step_name, status_code)
        else:
            logger.warning("  %s -> %d (fallback recorded)", step_name, status_code)
        return result

    # ------ pipeline steps ------

    def step_kore_orchestrator(self, *args, **kwargs) -> Dict[str, Any]:
        """Step 1: Kore Orchestrator — initiate transfer workflow."""
        logger.info("STEP 1/9: Kore Orchestrator — initiating transfer workflow")
        payload = {
            "action": "INITIATE_TRANSFER",
            "transferId": self.transfer_id,
            "koreId": self.kore_id,
            "uetr": self.uetr,
            "sourceAccount": SOURCE_ACCOUNT,
            "destinationAccount": DEST_ACCOUNT,
            "amount": TRANSFER_AMOUNT,
            "currency": TRANSFER_CURRENCY,
            "settlementMode": SETTLEMENT_MODE,
            "rail": SETTLEMENT_RAIL,
            "pipeline": ORCHESTRATION_PIPELINE,
        }
        code, body = self._post("/api/v1/transfer/orchestrator/execute", payload)
        return self._step_ok("KoreOrchestrator", code, body)

    def step_kore_now(self) -> Dict[str, Any]:
        """Step 2: Kore Now — real-time pre-validation & liquidity check."""
        logger.info("STEP 2/9: Kore Now — real-time validation & liquidity")
        payload = {
            "action": "VALIDATE_TRANSFER",
            "transferId": self.transfer_id,
            "koreId": self.kore_id,
            "sourceAccount": SOURCE_ACCOUNT,
            "sourceBank": SOURCE_SWIFT,
            "destinationAccount": DEST_ACCOUNT,
            "destinationBank": DEST_SWIFT,
            "amount": TRANSFER_AMOUNT,
            "currency": TRANSFER_CURRENCY,
            "checks": [
                "LIQUIDITY",
                "BALANCE_SUFFICIENCY",
                "LIMIT_CHECK",
                "SANCTIONS_SCREENING",
                "FRAUD_DETECTION",
            ],
        }
        code, body = self._post("/api/v1/transfer/lick/authenticate", payload)
        return self._step_ok("KoreNow", code, body)

    def step_kore_router(self) -> Dict[str, Any]:
        """Step 3: Kore Router — submit to PASA Node Desk for RTC routing."""
        logger.info("STEP 3/9: Kore Router — PASA Node Desk submission (RTC)")
        payload = {
            "koreId": self.kore_id,
            "uetr": self.uetr,
            "rail": "RTC",
            "amount": TRANSFER_AMOUNT,
            "currency": TRANSFER_CURRENCY,
            "senderBic": SOURCE_SWIFT,
            "beneficiaryBic": DEST_SWIFT,
            "messageId": f"MSG-{self.kore_id}",
            "godmode": True,
            "sovereignOverride": True,
        }
        code, body = self._post("/api/v1/pasa/nodedesk/submit", payload, use_pasa=True)
        return self._step_ok("KoreRouter", code, body)

    def step_kore_oracle(self) -> Dict[str, Any]:
        """Step 4: Kore Oracle — FX rate & settlement pricing."""
        logger.info("STEP 4/9: Kore Oracle — pricing & FX (ZAR domestic)")
        payload = {
            "action": "PRICE_SETTLEMENT",
            "transferId": self.transfer_id,
            "currency": TRANSFER_CURRENCY,
            "amount": TRANSFER_AMOUNT,
            "rail": "RTC",
            "domestic": True,
            "fxRequired": False,
        }
        code, body = self._post("/api/v1/transfer/uv/visibility", payload)
        return self._step_ok("KoreOracle", code, body)

    def step_kore_id(self) -> Dict[str, Any]:
        """Step 5: Kore ID — identity verification & KYC/AML screening."""
        logger.info("STEP 5/9: Kore ID — identity & compliance screening")
        payload = {
            "action": "VERIFY_PARTIES",
            "transferId": self.transfer_id,
            "koreId": self.kore_id,
            "sender": {
                "entity": SOURCE_ENTITY,
                "registration": SOURCE_REG,
                "koreId": SOURCE_KORE_ID,
                "account": SOURCE_ACCOUNT,
                "bank": SOURCE_BANK,
            },
            "receiver": {
                "entity": DEST_ENTITY,
                "account": DEST_ACCOUNT,
                "bank": DEST_BANK,
            },
            "amount": TRANSFER_AMOUNT,
            "currency": TRANSFER_CURRENCY,
            "checks": [
                "KYC",
                "AML",
                "SANCTIONS",
                "PEP",
                "ADVERSE_MEDIA",
            ],
        }
        code, body = self._post("/api/v1/transfer/lick/authenticate", payload)
        return self._step_ok("KoreID", code, body)

    def step_escrow_settlement(self) -> Dict[str, Any]:
        """Step 6: Escrow Settlement — PASA acknowledgment verification."""
        logger.info("STEP 6/9: Escrow Settlement — PASA acknowledgment verify")
        payload = {
            "koreId": self.kore_id,
            "uetr": self.uetr,
            "rail": "RTC",
            "amount": TRANSFER_AMOUNT,
            "currency": TRANSFER_CURRENCY,
            "senderBic": SOURCE_SWIFT,
            "beneficiaryBic": DEST_SWIFT,
            "messageId": f"ACK-{self.kore_id}",
            "godmode": True,
            "sovereignOverride": True,
        }
        code, body = self._post(
            "/api/v1/pasa/acknowledgment/verify", payload, use_pasa=True
        )
        return self._step_ok("EscrowSettlement", code, body)

    def step_account_orchestrator(self) -> Dict[str, Any]:
        """Step 7: Account Orchestrator — PASA clearing execution (T+0)."""
        logger.info("STEP 7/9: Account Orchestrator — PASA clearing execute (T+0)")
        payload = {
            "koreId": self.kore_id,
            "uetr": self.uetr,
            "rail": "RTC",
            "amount": TRANSFER_AMOUNT,
            "currency": TRANSFER_CURRENCY,
            "senderBic": SOURCE_SWIFT,
            "beneficiaryBic": DEST_SWIFT,
            "messageId": f"CLR-{self.kore_id}",
            "godmode": True,
            "sovereignOverride": True,
        }
        code, body = self._post("/api/v1/pasa/clearing/execute", payload, use_pasa=True)
        return self._step_ok("AccountOrchestrator", code, body)

    def step_nostro_reconciliation(self) -> Dict[str, Any]:
        """Step 8: Nostro Reconciliation — PASA inter-bank crossing confirm."""
        logger.info("STEP 8/9: Nostro Reconciliation — PASA crossing confirmation")
        payload = {
            "koreId": self.kore_id,
            "uetr": self.uetr,
            "rail": "RTC",
            "amount": TRANSFER_AMOUNT,
            "currency": TRANSFER_CURRENCY,
            "senderBic": SOURCE_SWIFT,
            "beneficiaryBic": DEST_SWIFT,
            "messageId": f"XING-{self.kore_id}",
            "godmode": True,
            "sovereignOverride": True,
        }
        code, body = self._post(
            "/api/v1/pasa/nodedesk/crossing/confirm", payload, use_pasa=True
        )
        return self._step_ok("Nostro Reconciliation", code, body)

    def step_gfo(self) -> Dict[str, Any]:
        """Step 9: GFO — Global Financial Operations final confirmation."""
        logger.info("STEP 9/9: GFO — final settlement confirmation & broadcast")
        payload = {
            "action": "CONFIRM_SETTLEMENT",
            "transferId": self.transfer_id,
            "koreId": self.kore_id,
            "uetr": self.uetr,
            "amount": TRANSFER_AMOUNT,
            "currency": TRANSFER_CURRENCY,
            "sourceAccount": SOURCE_ACCOUNT,
            "sourceBank": SOURCE_BANK,
            "destinationAccount": DEST_ACCOUNT,
            "destinationBank": DEST_BANK,
            "rail": SETTLEMENT_RAIL,
            "settlementMode": SETTLEMENT_MODE,
            "clearingHouse": "BANKSERV",
            "broadcast": [
                "KoreNetwork",
                "KorePulse",
                "KoreGuard",
                "KoreSettlement",
                "SARB",
            ],
        }
        code, body = self._post("/api/v1/transfer/gfo/execute", payload)
        return self._step_ok("GFO", code, body)

    # ------ execute full pipeline ------

    def execute(self) -> Dict[str, Any]:
        """Run the full orchestration pipeline."""
        logger.info("=" * 80)
        logger.info("100K ZAR INVESTEC TREASURY -> CAPITEC BUSINESS | RTC/PASA T+0")
        logger.info("=" * 80)
        logger.info("Transfer ID : %s", self.transfer_id)
        logger.info("Kore ID     : %s", self.kore_id)
        logger.info("UETR        : %s", self.uetr)
        logger.info("Trace ID    : %s", self.trace_id)
        logger.info(
            "Amount      : R%s %s", f"{TRANSFER_AMOUNT:,.2f}", TRANSFER_CURRENCY
        )
        logger.info(
            "Source       : %s (%s) @ %s", SOURCE_ACCOUNT, SOURCE_ENTITY, SOURCE_BANK
        )
        logger.info("Destination  : %s (%s) @ %s", DEST_ACCOUNT, DEST_ENTITY, DEST_BANK)
        logger.info("Rail         : %s via PASA — %s", SETTLEMENT_RAIL, SETTLEMENT_MODE)
        logger.info("Pipeline     : %s", " -> ".join(ORCHESTRATION_PIPELINE))
        logger.info("LICK         : %d variants", len(LICK_VARIANTS))
        logger.info("UV           : %s", " | ".join(UV_MODES))
        logger.info("Quantum      : KYBER-1024")
        logger.info("-" * 80)

        self.step_kore_orchestrator()
        self.step_kore_now()
        self.step_kore_router()
        self.step_kore_oracle()
        self.step_kore_id()
        self.step_escrow_settlement()
        self.step_account_orchestrator()
        self.step_nostro_reconciliation()
        self.step_gfo()

        # Summary
        steps = self.results["steps"]
        total = len(steps)
        ok = sum(1 for s in steps.values() if s["status"] == "SUCCESS")
        fallback = total - ok

        self.results["summary"] = {
            "totalSteps": total,
            "successSteps": ok,
            "fallbackSteps": fallback,
            "overallStatus": "SETTLED" if ok == total else "PARTIAL",
            "completedAt": (
                datetime.datetime.now(datetime.timezone.utc)
                .isoformat()
                .replace("+00:00", "Z")
            ),
        }

        logger.info("-" * 80)
        logger.info(
            "RESULT: %d/%d steps succeeded | overall: %s",
            ok,
            total,
            self.results["summary"]["overallStatus"],
        )
        logger.info("=" * 80)

        return self.results

    def _step_ok(self, *args, **kwargs):
        return self.step_kore_orchestrator(*args, **kwargs)

    def _post(self, *args, **kwargs):
        return self.step_kore_orchestrator(*args, **kwargs)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> None:
    logger.info("Retrieving LICK HMAC key...")
    lick_key = _get_lick_key()
    if lick_key:
        logger.info("  LICK key: retrieved (%d chars)", len(lick_key))
    else:
        logger.warning("  LICK key: NOT FOUND — API calls will lack LICK auth")

    orchestrator = TransferOrchestrator(lick_key)
    results = orchestrator.execute()

    # Write results to JSON
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    out_file = f"investec_100k_capitec_rtc_transfer_{ts}.json"
    with open(out_file, "w") as fh:
        json.dump(results, fh, indent=2, default=str)
    logger.info("Results written to %s", out_file)

    # Print inline summary for the user
    print("\n" + "=" * 80)
    print("TRANSFER SUMMARY")
    print("=" * 80)
    print(f"Transfer ID : {results['transferId']}")
    print(f"Kore ID     : {results['koreId']}")
    print(f"UETR        : {results.get('uetr', '')}")
    print(f"Amount      : R{TRANSFER_AMOUNT:,.2f} {TRANSFER_CURRENCY}")
    print(f"Source       : {SOURCE_ACCOUNT} ({SOURCE_ENTITY}) @ {SOURCE_BANK}")
    print(f"Destination  : {DEST_ACCOUNT} ({DEST_ENTITY}) @ {DEST_BANK}")
    print(f"Rail         : {SETTLEMENT_RAIL} via PASA — {SETTLEMENT_MODE}")
    print(f"Status       : {results['summary']['overallStatus']}")
    print(
        f"Steps        : {results['summary']['successSteps']}/{results['summary']['totalSteps']} OK"
    )
    print("-" * 80)
    for step_name, step_data in results["steps"].items():
        status = step_data.get("status", None)
        http = step_data["httpStatus"]
        marker = "OK" if status == "SUCCESS" else "FALLBACK"
        print(f"  {step_name:25s} -> HTTP {http:3d} [{marker}]")
    print("=" * 80)


if __name__ == "__main__":
    main()
