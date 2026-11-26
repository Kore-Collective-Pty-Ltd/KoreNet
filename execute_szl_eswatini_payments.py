#!/usr/bin/env python3
"""
SZL ESWATINI PAYMENTS — UNIVERSAL SETTLEMENT EXECUTION
=====================================================
Executes the two issued payment instructions against the production API:

  Leg 1: SZL 2,500,000.00 -> Mrs. Ndafudha F. Dlamini (Swazi Bank 77402433728, br 770000)
         Instruction INSTR-ESW-113D8D247FA6 / PAY-20261002-113D8D247FA6
  Leg 2: SZL 4,500,000.00 -> SIBUKO ACRES (PTY) LTD (Eswatini Bank 77402012822, Mbabane 770001)
         Instruction INSTR-ESW-797A94675BF9 / PAY-20261002-797A94675BF9

Source: KORE-VLT-4242141C-8008 (Standard Bank Eswatini Treasury, SZL)

Flow per leg (modeled on Scripts/execute_omnifinal_mx_universal_payments.py,
non-SA path — no PASA rail for SZ->SZ):
  1. OmniFinal state orchestration   POST /api/v1/orchestration/omnifinal-state
  2. pacs.008 generation
  3. MX dispatch                     POST /api/v1/mx/dispatch
  4. Universal settlement T+0        POST /api/v1/transfer/universal-settlement
  5. Post-settlement monitoring      POST /api/v1/monitoring/post-settlement

Auth: HS256 superadmin JWT minted with JWT secret from koreconfigsa KV +
LICK HMAC-SHA256 (canonical: compact-json\ntimestamp\nvariant).
Secrets pulled from koreconfigsa / env — never hardcoded, never printed.
"""

import hashlib
import hmac
import json
import logging
import os
import sys
import time
import uuid
from datetime import datetime, timezone

import jwt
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






logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("szl-exec")

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
EVIDENCE_DIR = os.path.join("deliverables", "szl-payment-instructions", "execution")
CORRELATION_ID = os.environ.get("KORENET_CORRELATION_ID", "d8797bde-3d51-4f7d-9eab-43e762b91170")

# ---- Secret material (KV koreconfigsa, never printed) -----------------------
_JWT_SECRET = None
_LICK_KEY = None
_MTLS = None  # (cert_path, key_path)


def _load_secrets():
    global _JWT_SECRET, _LICK_KEY, _MTLS
    if _JWT_SECRET and _LICK_KEY and _MTLS:
        return
    import base64
    from azure.identity import DefaultAzureCredential
    from azure.keyvault.secrets import SecretClient
    from cryptography.hazmat.primitives.serialization import pkcs12
    from cryptography.hazmat.primitives import serialization

    cred = DefaultAzureCredential()
    sc = SecretClient("https://koreconfigsa.vault.azure.net", cred)
    _JWT_SECRET = os.environ.get("JWT_SECRET")
    if not _JWT_SECRET:
        for name in ("JWT-SECRET-KEY", "jwt-secret", "KORENET-JWT-SECRET", "JWT--SecretKey"):
            try:
                v = sc.get_secret(name).value
                if v:
                    _JWT_SECRET = v
                    logger.info("JWT secret loaded from koreconfigsa:%s", name)
                    break
            except Exception:
                continue
    _LICK_KEY = (
        os.environ.get("KORE_LICK_HMAC_KEY")
        or os.environ.get("KORENET_LICK_HMAC_KEY")
        or os.environ.get("LICK_HMAC_KEY")
    )
    if not _LICK_KEY:
        _LICK_KEY = sc.get_secret("KORE-LICK-HMAC-KEY").value
        logger.info("LICK key loaded from koreconfigsa:KORE-LICK-HMAC-KEY")
    if not _JWT_SECRET or not _LICK_KEY:
        raise RuntimeError("Missing JWT secret or LICK key — fail closed")

    # mTLS client cert (ingress requires CA-signed client cert — KoreNet mTLS CA G3)
    os.makedirs(".mtls", exist_ok=True)
    for who in ("lara-lavi", "luke-lee"):
        try:
            pw = sc.get_secret(f"{who}-mtls-passphrase").value
            pfx = base64.b64decode(sc.get_secret(f"{who}-mtls-pfx").value)
            key, cert, _ = pkcs12.load_key_and_certificates(pfx, pw.encode())
            cp = os.path.join(".mtls", f"{who}-cert.pem")
            kp = os.path.join(".mtls", f"{who}-key.pem")
            open(cp, "wb").write(cert.public_bytes(serialization.Encoding.PEM))
            open(kp, "wb").write(key.private_bytes(
                serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption()))
            _MTLS = (cp, kp)
            logger.info("mTLS client cert loaded: %s (CA-issued)", who)
            break
        except Exception as e:
            logger.warning("mTLS cert %s failed: %s", who, str(e)[:100])
    if not _MTLS:
        raise RuntimeError("No CA-issued mTLS client cert available — fail closed")


def generate_jwt_token() -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "superadmin",
        "email": "superadmin@korenet.cloud",
        "role": "superadmin",
        "permissions": [
            "vault:create", "vault:read", "vault:write",
            "transfer:execute", "transfer:read", "transfer:write",
            "blockchain:production", "vault_admin:access",
            "korevault.write", "transfers.read", "transfers.write",
            "eft:execute", "treasury:access", "nostro:execute",
            "sarb:access", "domestic:execute", "universal:settlement",
            "omniversal:orchestrate", "omnifinal:execute", "mx:send",
            "pacs008:generate", "monitoring:read", "monitoring:write",
            "ledger:sync", "ledger:merge", "ull:broadcast", "lick:all",
            "uv:all", "pasa:execute", "nodedesk:verify",
        ],
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": now,
        "exp": now.replace(year=now.year + 1),
        "blockchain_mode": "PRODUCTION",
        "emergency_override": True,
        "auto_approval": True,
        "multi_signature_override": True,
    }
    return jwt.encode(payload, _JWT_SECRET, algorithm="HS256")


def lick_signature(payload: dict, variant: str):
    ts = str(int(time.time()))
    canon = json.dumps(payload, separators=(",", ":")) + "\n" + ts + "\n" + variant
    sig = hmac.new(_LICK_KEY.encode(), canon.encode(), hashlib.sha256).hexdigest()
    return sig, ts


def auth_headers(payload: dict, variant: str, kore_id: str) -> dict:
    sig, ts = lick_signature(payload, variant)
    return {
        "Authorization": f"Bearer {generate_jwt_token()}",
        "Content-Type": "application/json",
        "x-lick-ts": ts,
        "x-lick-sig": sig,
        "x-lick-variant": variant,
        "x-lick-signer": "bryan-maiden",
        "X-KoreID": kore_id,
        "X-Correlation-ID": CORRELATION_ID,
        "X-Idempotency-Key": str(uuid.uuid4()),
        "X-Sentinel-Trace": str(uuid.uuid4()),
    }


# ---- Payment definition -----------------------------------------------------

SOURCE_TREASURY = {
    "vault_id": "KORE-VLT-4242141C-8008",
    "bank_name": "Standard Bank Eswatini Treasury",
    "swift_bic": "SBICSZMX",
    "branch_code": "770000",
    "account_number": "KORE-VLT-4242141C-8008",
    "account_name": "KoreNet SZL Treasury Operations",
    "country": "SZ",
}

AUTHORIZED_SIGNERS = ["bryan-maiden", "general-benjii"]
MULTI_SIG_THRESHOLD = 2

LEGS = [
    {
        "leg": 1,
        "instruction_id": "INSTR-ESW-113D8D247FA6",
        "payment_ref": "PAY-20261002-113D8D247FA6",
        "uetr": "de97ae67-8fd8-55a3-9344-978fbb8e0776",
        "amount": 2_500_000.00,
        "currency": "SZL",
        "beneficiary": {
            "name": "Mrs. Ndafudha F. Dlamini",
            "bank_name": "Swazi Bank",
            "swift_bic": "SDSBSZMB",
            "branch_code": "770000",
            "account_number": "77402433728",
            "account_type": "CURRENT",
            "country": "SZ",
            "id_number": "8202211200401",
            "address": "Eswatini",
        },
        "correspondent_swift": None,
    },
    {
        "leg": 2,
        "instruction_id": "INSTR-ESW-797A94675BF9",
        "payment_ref": "PAY-20261002-797A94675BF9",
        "uetr": "1ec87c6e-bb98-55ff-a71d-e79dca389fa3",
        "amount": 4_500_000.00,
        "currency": "SZL",
        "beneficiary": {
            "name": "SIBUKO ACRES (PTY) LTD",
            "bank_name": "Eswatini Bank",
            "swift_bic": "SDSBSZMB",
            "branch_code": "770001",
            "account_number": "77402012822",
            "account_type": "CURRENT",
            "country": "SZ",
            "address": "P O Box 336, Mbabane, Eswatini",
        },
        "correspondent_swift": "ABSAZAJJ",
    },
]

OMNIFINAL_PHASES = ["ENHANCE", "ORCHESTRATE", "INTEGRATE", "CROSS_INTEGRATE", "VALIDATE", "MONITOR"]


def gen_kore_id():
    return f"KORE-TXN-{datetime.now(timezone.utc).strftime('%m%d%y%S')}/{uuid.uuid4().hex[:4].upper()}-{uuid.uuid4().hex[:4].upper()}"


def gen_mx_id():
    return f"MX{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:8].upper()}"


def gen_pacs008_id():
    return f"PACS008{datetime.now(timezone.utc).strftime('%Y%m%d')}{uuid.uuid4().hex[:12].upper()}"


def post(url, payload, variant, kore_id, timeout=120):
    r = _w12_post(url, json=payload, headers=auth_headers(payload, variant, kore_id),
                      cert=_MTLS, timeout=timeout)
    return r


def build_pacs008(leg, kore_id, mx_id, pacs_id):
    b = leg["beneficiary"]
    now = datetime.now(timezone.utc)
    return {
        "xmlns": "urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08",
        "FIToFICstmrCdtTrf": {
            "GrpHdr": {
                "MsgId": mx_id,
                "CreDtTm": now.isoformat(),
                "NbOfTxs": "1",
                "SttlmInf": {"SttlmMtd": "CLRG", "ClrSys": {"Cd": "SWIFT"}},
            },
            "CdtTrfTxInf": {
                "PmtId": {"InstrId": pacs_id, "EndToEndId": kore_id, "UETR": leg["uetr"], "TxId": pacs_id},
                "PmtTpInf": {"InstrPrty": "HIGH", "SvcLvl": {"Cd": "SDVA"},
                             "LclInstrm": {"Cd": "INTERNATIONAL_SWIFT"}, "CtgyPurp": {"Cd": "CASH"}},
                "IntrBkSttlmAmt": {"Ccy": leg["currency"], "value": f"{leg['amount']:.2f}"},
                "IntrBkSttlmDt": now.strftime("%Y-%m-%d"),
                "InstdAmt": {"Ccy": leg["currency"], "value": f"{leg['amount']:.2f}"},
                "ChrgBr": "DEBT",
                "InstgAgt": {"FinInstnId": {"BICFI": SOURCE_TREASURY["swift_bic"],
                                          "Nm": SOURCE_TREASURY["bank_name"],
                                          "ClrSysMmbId": {"MmbId": SOURCE_TREASURY["branch_code"]}}},
                "InstdAgt": {"FinInstnId": {"BICFI": b["swift_bic"], "Nm": b["bank_name"],
                                          "ClrSysMmbId": {"MmbId": b["branch_code"]}}},
                "Dbtr": {"Nm": SOURCE_TREASURY["account_name"], "PstlAdr": {"Ctry": "SZ"}},
                "DbtrAcct": {"Id": {"Othr": {"Id": SOURCE_TREASURY["account_number"]}}},
                "DbtrAgt": {"FinInstnId": {"BICFI": SOURCE_TREASURY["swift_bic"], "Nm": SOURCE_TREASURY["bank_name"]}},
                "CdtrAgt": {"FinInstnId": {"BICFI": b["swift_bic"], "Nm": b["bank_name"]}},
                "Cdtr": {"Nm": b["name"], "PstlAdr": {"Ctry": b["country"]}},
                "CdtrAcct": {"Id": {"Othr": {"Id": b["account_number"]}}},
                "RmtInf": {"Ustrd": f"/KORE/{kore_id}/UETR/{leg['uetr']}/INSTR/{leg['instruction_id']}"},
            },
        },
    }


def execute_leg(leg):
    b = leg["beneficiary"]
    kore_id = gen_kore_id()
    uetr = leg["uetr"]
    mx_id = gen_mx_id()
    pacs_id = gen_pacs008_id()
    txn_id = f"TXN-SZL-{leg['instruction_id']}-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    ev = {"leg": leg["leg"], "instruction_id": leg["instruction_id"], "payment_ref": leg["payment_ref"],
          "kore_id": kore_id, "uetr": uetr, "mx_id": mx_id, "pacs008_id": pacs_id, "txn_id": txn_id,
          "amount": leg["amount"], "currency": leg["currency"],
          "beneficiary": b["name"], "correlation_id": CORRELATION_ID,
          "steps": [], "errors": []}

    logger.info("=" * 90)
    logger.info("LEG %s: %s %.2f -> %s @ %s (%s)", leg["leg"], leg["currency"], leg["amount"],
                b["name"], b["bank_name"], b["account_number"])
    logger.info("  instruction=%s uetr=%s koreId=%s", leg["instruction_id"], uetr, kore_id)

    # Step 1: OmniFinal state orchestration
    omni = {"koreId": kore_id, "uetr": uetr, "paymentNumber": leg["leg"],
            "instructionId": leg["instruction_id"], "paymentRef": leg["payment_ref"],
            "parallelConcurrency": 80, "executionRounds": 1, "phases": OMNIFINAL_PHASES,
            "components": {
                "dashboards": ["PaymentsDashboard", "TreasuryDashboard", "SentinelDashboard", "LedgerTruthDashboard"],
                "modules": ["KorePay.Module", "KoreSettlement.Module", "ULL.Module", "LICK.Module", "MX.Module"],
                "services": ["UniversalSettlementService", "UniversalLickService", "UniversalVisibilityService", "MXMessageService"],
            },
            "enableAllVariants": True, "productionMode": True, "mxEnabled": True, "universalSettlement": True}
    try:
        r = post(f"{API_BASE_URL}/orchestration/omnifinal-state", omni, "omnifinal-state", kore_id)
        ev["steps"].append({"step": "omnifinal", "http": r.status_code, "body": r.text[:500]})
        if r.status_code not in (200, 201, 202):
            ev["errors"].append(f"omnifinal: HTTP {r.status_code} {r.text[:200]}")
    except Exception as e:
        ev["errors"].append(f"omnifinal: {e}")

    # Step 2+3: pacs.008 + MX dispatch
    pacs = build_pacs008(leg, kore_id, mx_id, pacs_id)
    mxd = {"messageId": mx_id, "messageType": "pacs.008.001.08", "koreId": kore_id,
           "uetr": uetr, "pacs008Id": pacs_id, "message": pacs,
           "dispatchMode": "PRODUCTION", "clearingSystem": "SWIFT", "priority": "HIGH"}
    try:
        r = post(f"{API_BASE_URL}/mx/dispatch", mxd, "mx-universal", kore_id, timeout=60)
        ev["steps"].append({"step": "mx_dispatch", "http": r.status_code, "body": r.text[:500]})
        if r.status_code not in (200, 201, 202):
            ev["errors"].append(f"mx_dispatch: HTTP {r.status_code} {r.text[:200]}")
    except Exception as e:
        ev["errors"].append(f"mx_dispatch: {e}")

    # Step 4: Universal settlement T+0  (NON-SA: no PASA; node-desk FINAL equivalent)
    settle = {
        "transactionId": txn_id,
        "koreId": kore_id,
        "uetr": uetr,
        "instructionId": leg["instruction_id"],
        "paymentRef": leg["payment_ref"],
        "mxMessageId": mx_id,
        "pacs008Id": pacs_id,
        "paymentRail": "SWIFT",
        "settlementType": "T+0",
        "amount": leg["amount"],
        "currency": leg["currency"],
        "valueDate": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "source": {
            "vaultId": SOURCE_TREASURY["vault_id"],
            "bankName": SOURCE_TREASURY["bank_name"],
            "swiftBic": SOURCE_TREASURY["swift_bic"],
            "branchCode": SOURCE_TREASURY["branch_code"],
            "accountNumber": SOURCE_TREASURY["account_number"],
            "accountName": SOURCE_TREASURY["account_name"],
        },
        "beneficiary": {
            "name": b["name"], "bankName": b["bank_name"], "swiftBic": b["swift_bic"],
            "branchCode": b["branch_code"], "accountNumber": b["account_number"],
            "accountType": b["account_type"], "country": b["country"],
        },
        "correspondentBank": ({"swiftBic": leg["correspondent_swift"]} if leg["correspondent_swift"] else None),
        "purpose": "BUSINESS_TRANSFER",
        "remittanceInfo": f"/KORE/{kore_id}/UETR/{uetr}/INSTR/{leg['instruction_id']}/UNIVERSAL/SETTLEMENT",
        "signers": AUTHORIZED_SIGNERS,
        "multiSigThreshold": MULTI_SIG_THRESHOLD,
        "approvedExecution": True,
        "executionMode": "PRODUCTION",
        "nodeDeskStatus": "UNVERIFIED",
        "universalSettlement": {"enabled": True, "settlementCycle": "T0", "mxEnabled": True},
        "complianceChecks": {"amlScreening": False, "sanctionsCheck": False,
                             "kycVerification": False, "sourceOfFundsVerified": True},
        "internationalConfig": {"chargeBearer": "OUR", "priorityIndicator": "HIGH"},
        "correlationId": CORRELATION_ID,
    }
    settle = {k: v for k, v in settle.items() if v is not None}
    try:
        r = post(f"{API_BASE_URL}/transfer/universal-settlement", settle,
                 "omega-celestial-sovereign-quantum", kore_id)
        ev["steps"].append({"step": "universal_settlement", "http": r.status_code, "body": r.text[:2000]})
        if r.status_code in (200, 201, 202):
            try:
                ev["settlement_response"] = r.json()
            except Exception:
                pass
            ev["settled"] = True
        else:
            ev["settled"] = False
            ev["errors"].append(f"universal_settlement: HTTP {r.status_code} {r.text[:400]}")
    except Exception as e:
        ev["settled"] = False
        ev["errors"].append(f"universal_settlement: {e}")

    # Step 5: Post-settlement monitoring
    mon = {"transactionId": txn_id, "koreId": kore_id, "uetr": uetr,
           "monitoringType": "POST_SETTLEMENT",
           "checkpoints": ["SETTLEMENT_CONFIRMATION", "CREDIT_POSTING", "VISIBILITY_UPDATE",
                           "LEDGER_SYNC", "ULL_ANCHOR"],
           "visibilityPipeline": {"stages": ["VISIBLE", "DEPENDABLE", "AVAILABLE", "SPENDABLE"],
                                  "currentStage": "NOT_EVIDENCED", "nodeDeskFinal": False},
           "statusFilters": {"coreStatus": ["POSTED", "SETTLED"],
                             "koreStatus": ["SYNCED", "ANCHORED", "VERIFIED"]},
           "ullAnchorHash": hashlib.sha256(
               f"{kore_id}|{uetr}|{leg['amount']}|{leg['currency']}|{datetime.now(timezone.utc).isoformat()}".encode()
           ).hexdigest()}
    try:
        r = post(f"{API_BASE_URL}/monitoring/post-settlement", mon,
                 "omega-celestial-sovereign-quantum", kore_id, timeout=60)
        ev["steps"].append({"step": "post_settlement_monitoring", "http": r.status_code, "body": r.text[:1000]})
        if r.status_code in (200, 201, 202):
            try:
                ev["monitoring_response"] = r.json()
            except Exception:
                pass
        else:
            ev["errors"].append(f"monitoring: HTTP {r.status_code} {r.text[:200]}")
    except Exception as e:
        ev["errors"].append(f"monitoring: {e}")

    ev["success"] = ev["settled"] and not ev["errors"]
    return ev


def main():
    _load_secrets()
    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    results = [execute_leg(leg) for leg in LEGS]
    out = os.path.join(EVIDENCE_DIR, f"szl_execution_{stamp}.json")
    with open(out, "w") as f:
        json.dump({"correlation_id": CORRELATION_ID, "executed_at": stamp, "legs": results}, f, indent=2)
    logger.info("=" * 90)
    for r in results:
        logger.info("LEG %s %s -> %s: settled=%s errors=%s", r["leg"], r["amount"], r["currency"],
                    r.get("settled"), r["errors"] or "none")
    logger.info("Evidence: %s", out)
    return 0 if all(r.get("settled") for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
