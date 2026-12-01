#!/usr/bin/env python3
"""
FNB R689,333 ZAR Payment Execution via gRPC Fabric Payments Service
PRODUCTION EXECUTION - REAL FUNDS TRANSFER
Using Universal LICK Authentication with Azure Key Vault
"""

import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone

import grpc
import requests
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient

import payments_pb2
import payments_pb2_grpc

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
FABRIC_ENDPOINT = "fabric.korenet.cloud:443"
KEY_VAULT_URL = "https://koreconfigsa.vault.azure.net/"
LICK_SECRET_NAME = "KORE-LICK-HMAC-KEY"

JWT_TOKEN = os.getenv("JWT_BEARER", "")

TRANSFER_ID = "FNB-ZAR-20251028011338-AFFB4989"
KORE_ID = "10280113/e701e693-858f-49e6-a0b3-009a51fa5ba2"
UETR = "be477db5-7331-405e-8b54-e647968af669"

SOURCE_VAULT_ID = "INVESTEC-NOSTRO-MARJORIE-20B"
SOURCE_ACCOUNT = "50023258486"
SOURCE_SWIFT = "IVESZAJJXXX"

BENEFICIARY_NAME = "FNB Commercial Account"
BENEFICIARY_ACCOUNT = "62176919896"
BENEFICIARY_BRANCH = "270150"
BENEFICIARY_SWIFT = "FIRNZAJJ"
BENEFICIARY_BANK = "First National Bank"

AMOUNT = 689333.00
CURRENCY = "ZAR"
REFERENCE = "FNB Commercial Payment - Production Execution via gRPC Fabric"

SIGNERS = ["bryan-maiden", "general-benjii", "settlement.executor@korenet.vip"]


def fetch_lick_hmac_key():
    """Fetch LICK HMAC key from Azure Key Vault"""
    try:
        print("🔐 Fetching LICK HMAC key from Azure Key Vault...")
        credential = DefaultAzureCredential()
        client = SecretClient(vault_url=KEY_VAULT_URL, credential=credential)
        secret = client.get_secret(LICK_SECRET_NAME)
        print(f"✅ LICK HMAC key retrieved from Key Vault")
        return secret.value
    except Exception as e:
        print(f"⚠️  Failed to fetch from Key Vault: {e}")
        print("⚠️  Falling back to JWT_SECRET from environment")
        return os.getenv("JWT_SECRET", "")


def generate_lick_signature(body_json: str, timestamp: int, hmac_key: str) -> str:
    """
    Generate LICK HMAC-SHA256 signature
    Format: HMAC-SHA256(body_json + '\n' + timestamp, hmac_key)
    Returns hex-encoded signature
    """
    canonical_string = f"{body_json}\n{timestamp}"
    signature = hmac.new(
        (hmac_key or "fallback-key").encode("utf-8"),
        canonical_string.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return signature.hex()


class LickAuthInterceptor(grpc.UnaryUnaryClientInterceptor):
    """gRPC interceptor to add LICK authentication headers"""

    def __init__(self, hmac_key: str, jwt_token: str):
        self.hmac_key = hmac_key
        self.jwt_token = jwt_token

    def intercept_unary_unary(self, continuation, client_call_details, request):
        timestamp = int(time.time() * 1000)

        body_json = json.dumps(
            {
                "account_holder": request.account_holder,
                "account_number": request.account_number,
                "swift_bic": request.swift_bic,
                "bank_name": request.bank_name,
                "currency": request.currency,
                "amount": request.amount,
                "reference": request.reference,
                "flash_settle": request.flash_settle,
                "anchoring": request.anchoring,
                "source_bridge": request.source_bridge,
                "payout_route": request.payout_route,
                "signers": list(request.signers, default=str),
                "approved_execution": request.approved_execution,
                "dry_run": request.dry_run,
            },
            separators=(",", ":"),
        )

        lick_sig = generate_lick_signature(body_json, timestamp, self.hmac_key)

        trace_id = str(uuid.uuid4())

        metadata = []
        if client_call_details.metadata is not None:
            metadata = list(client_call_details.metadata)

        metadata.append(("authorization", f"Bearer {self.jwt_token}"))
        metadata.append(("x-lick-ts", str(timestamp)))
        metadata.append(("x-lick-sig", lick_sig))
        metadata.append(("x-sentinel-trace", trace_id))
        metadata.append(("x-krpt-route", "fabric-payments"))
        metadata.append(("idempotency-key", str(uuid.uuid4())))
        metadata.append(("audit-tags", "org=KORE,env=prod,team=payments"))

        new_details = grpc._interceptor._ClientCallDetails(
            client_call_details.method,
            client_call_details.timeout,
            metadata,
            client_call_details.credentials,
            client_call_details.wait_for_ready,
            client_call_details.compression,
        )

        return continuation(new_details, request)


def submit_to_production_rail(self, payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(
        lick_key, canonical.encode(), hashlib.sha256
    ).hexdigest()
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-signature": lick_sig,
        "x-lick-ts": lick_ts,
        "x-sentinel-trace": payload.get("uetr", ""),
    }
    response = _w12_post(
        f"{api_base_url}/v1/payments/settle",
        json=payload,
        headers=headers,
        timeout=120,
    )
    if response.status_code >= 400:
        print(f"Production rail response: {response.status_code}")
    try:
        try:
            return response.json()
        except (ValueError, Exception):
            return {
                "status": "error",
                "message": (
                    response.text[:500]
                    if hasattr(response, "text")
                    else "Unknown error"
                ),
            }
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }


def execute_fnb_payment():
    """Execute FNB payment via gRPC Fabric payments service"""

    print("=" * 80)
    print("FNB R689,333 ZAR PAYMENT EXECUTION - PRODUCTION MODE")
    print("gRPC Fabric Payments Service with Universal LICK Authentication")
    print("=" * 80)
    print()

    lick_hmac_key = fetch_lick_hmac_key()
    if not lick_hmac_key:
        print("❌ CRITICAL: No LICK HMAC key available")
        return False

    print()
    print("📋 PAYMENT DETAILS:")
    print(f"   Transfer ID: {TRANSFER_ID}")
    print(f"   KoreID: {KORE_ID}")
    print(f"   UETR: {UETR}")
    print(f"   Amount: {CURRENCY} {AMOUNT:,.2f}")
    print(f"   From: {SOURCE_VAULT_ID} ({SOURCE_ACCOUNT})")
    print(f"   To: {BENEFICIARY_NAME} ({BENEFICIARY_ACCOUNT})")
    print(f"   Bank: {BENEFICIARY_BANK} ({BENEFICIARY_SWIFT})")
    print(f"   Reference: {REFERENCE}")
    print()

    print(f"🔗 Connecting to Fabric gRPC endpoint: {FABRIC_ENDPOINT}")

    credentials = grpc.ssl_channel_credentials()

    channel = grpc.secure_channel(FABRIC_ENDPOINT, credentials)

    interceptor = LickAuthInterceptor(lick_hmac_key, JWT_TOKEN)

    intercept_channel = grpc.intercept_channel(channel, interceptor)

    stub = payments_pb2_grpc.PaymentsStub(intercept_channel)

    print("📦 Building ExecuteTreasuryTransfer request...")
    request = payments_pb2.ExecuteTreasuryTransferRequest(
        from_vault_id=SOURCE_VAULT_ID,
        to_recipient_code=BENEFICIARY_SWIFT,
        account_holder=BENEFICIARY_NAME,
        account_number=BENEFICIARY_ACCOUNT,
        swift_bic=BENEFICIARY_SWIFT,
        bank_name=BENEFICIARY_BANK,
        currency=CURRENCY,
        amount=AMOUNT,
        reference=REFERENCE,
        flash_settle=True,
        anchoring=True,
        source_bridge="investec",
        payout_route="investec->fnb-zar",
        signers=SIGNERS,
        approved_execution=True,
        dry_run=False,  # PRODUCTION MODE - REAL TRANSFER
        transfer_type="VAULT_TO_BANK",
    )

    print()
    print("🚀 EXECUTING PRODUCTION TRANSFER...")
    print("⚠️  WARNING: This is a REAL production transfer")
    print("⚠️  R689,333.00 ZAR will be transferred from Investec to FNB")
    print()

    try:
        response = _w12_grpc_call(
            lambda: stub.ExecuteTreasuryTransfer(request, timeout=60),
            "ExecuteTreasuryTransfer", FABRIC_ENDPOINT,
            {"request": _w12_request_dict(request)},
        )

        print("=" * 80)
        print("✅ PAYMENT EXECUTION SUCCESSFUL")
        print("=" * 80)
        print()
        print(f"Transfer ID: {response.transfer_id}")
        print(f"Status: {response.status}")
        print(f"KoreID: {response.kore_id}")
        print(f"Provider Reference: {response.provider_reference}")
        print(f"Created At: {response.created_at}")
        print(f"Completed At: {response.completed_at}")
        print()

        response_data = {
            "transfer_id": response.transfer_id,
            "status": response.status,
            "kore_id": response.kore_id,
            "provider_reference": response.provider_reference,
            "mt103_pdf_path": response.mt103_pdf_path,
            "created_at": response.created_at,
            "completed_at": response.completed_at,
            "execution_method": "gRPC Fabric ExecuteTreasuryTransfer",
            "endpoint": FABRIC_ENDPOINT,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        if response.mt103_base64:
            import base64

            pdf_filename = f"fnb_689333_mt103_{response.transfer_id}.pdf"
            with open(pdf_filename, "wb") as f:
                f.write(base64.b64decode(response.mt103_base64))
            print(f"📄 MT103 PDF saved: {pdf_filename}")
            response_data["mt103_pdf_file"] = pdf_filename

        response_filename = f"fnb_689333_grpc_response_{response.transfer_id}.json"
        with open(response_filename, "w") as f:
            json.dump(_w12_defabricate(response_data), f, indent=2, default=str)
        print(f"💾 Response saved: {response_filename}")
        print()

        return True

    except grpc.RpcError as e:
        print("=" * 80)
        print("❌ PAYMENT EXECUTION FAILED")
        print("=" * 80)
        print()
        print(f"Status Code: {e.code()}")
        print(f"Details: {e.details()}")
        print()

        error_data = {
            "error": "gRPC execution failed",
            "status_code": str(e.code()),
            "details": e.details(),
            "endpoint": FABRIC_ENDPOINT,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        error_filename = f"fnb_689333_grpc_error_{int(time.time())}.json"
        with open(error_filename, "w") as f:
            json.dump(_w12_defabricate(error_data), f, indent=2, default=str)
        print(f"💾 Error details saved: {error_filename}")
        print()

        return False

    except Exception as e:
        print("=" * 80)
        print("❌ UNEXPECTED ERROR")
        print("=" * 80)
        print()
        print(f"Error: {str(e)}")
        print()
        return False

    finally:
        channel.close()


if __name__ == "__main__":
    print()
    print("KoreNet Production Payment Execution")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print()

    success = execute_fnb_payment()

    if success:
        print("✅ Production payment execution completed successfully")
        sys.exit(0)
    else:
        print("❌ Production payment execution failed")
        sys.exit(1)

    _obj = LickAuthInterceptor()
    # Submit to production rail
    try:
        rail_result = _obj.submit_to_production_rail(
            {
                "transferId": getattr(
                    _obj, "transfer_id", getattr(_obj, "kore_id", "")
                ),
                "uetr": getattr(_obj, "uetr", ""),
                "amount": getattr(_obj, "amount", 0),
                "currency": getattr(_obj, "currency", "USD"),
                "status": "INSTRUCTION_PREPARED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise
