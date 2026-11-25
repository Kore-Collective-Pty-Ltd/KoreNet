#!/usr/bin/env python3
"""Execute $2B USD Wire to JPMorgan Chase via Production Fabric gRPC + Logic Apps"""
import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime

import grpc


# ---------------------------------------------------------------------------
# W13-B02 -- durable payment idempotency guard (canonical _w12_* block,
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
    # Ambiguous status, unparseable RpcError, or non-GRPC exception:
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

sys.path.insert(0, "/home/ubuntu/repos/KoreNet/Fabric.Data/Protos")
import requests

import payments_pb2
import payments_pb2_grpc


def get_lick_signature(body_json, timestamp, secret):
    canonical = f"{body_json}\n{timestamp}"
    return hmac.new(
        (secret or "fallback-key").encode() if isinstance(secret, str) else secret,
        canonical.encode(),
        hashlib.sha256,
    ).hexdigest()


def execute_treasury_transfer():
    print("=" * 80)
    print("PRODUCTION SWIFT DISPATCH: $2B USD Wire to JPMorgan Chase")
    print("=" * 80)
    print()
    FABRIC_GRPC_ENDPOINT, LICK_HMAC_KEY, BEARER_TOKEN = (
        "fabric.korenet.cloud:443",
        __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure(),
        os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER"),
    )
    if not LICK_HMAC_KEY or not BEARER_TOKEN:
        print("ERROR: Missing KORE_LICK_HMAC_KEY or KORENET_PROD_TOKEN")
        return False

    transfer_request = {
        "from_vault_id": "KORENET-TREASURY-PRIMARY",
        "to_recipient_code": "JPMORGAN-CHASE-US",
        "account_holder": "JPMorgan Chase Bank N.A.",
        "account_number": "JPMORGAN-TREASURY-ACCOUNT",
        "swift_bic": "CHASUS33",
        "bank_name": "JPMorgan Chase Bank",
        "currency": "USD",
        "amount": 2000000000.00,
        "reference": "$2B USD Treasury Transfer to JPMorgan Chase - Production Execution",
        "flash_settle": True,
        "anchoring": True,
        "source_bridge": "korenet-treasury",
        "payout_route": "treasury->jpmorgan-swift",
        "signers": ["bryan-maiden", "general-benjii"],
        "approved_execution": True,
        "dry_run": False,
        "transfer_type": "SWIFT_MT103",
    }

    print(
        f"Transfer: {transfer_request['from_vault_id']} → {transfer_request['account_holder']} ({transfer_request['swift_bic']})"
    )
    print(f"Amount: {transfer_request['currency']} {transfer_request['amount']:,.2f}")
    print(f"Mode: {'DRY RUN' if transfer_request['dry_run'] else 'PRODUCTION'}")
    print()

    timestamp_millis = int(time.time() * 1000)
    body_json = json.dumps(transfer_request, separators=(",", ":"))
    lick_signature = get_lick_signature(body_json, str(timestamp_millis), LICK_HMAC_KEY)
    metadata = [
        ("authorization", f"Bearer {BEARER_TOKEN}"),
        ("x-lick-ts", str(timestamp_millis)),
        ("x-lick-sig", lick_signature),
        ("x-sentinel-trace", str(uuid.uuid4())),
        ("idempotency_key", str(uuid.uuid4())),
    ]

    print(f"Connecting to Fabric gRPC: {FABRIC_GRPC_ENDPOINT}")
    print()
    try:
        credentials = grpc.ssl_channel_credentials()
        channel = grpc.secure_channel(FABRIC_GRPC_ENDPOINT, credentials)
        stub = payments_pb2_grpc.PaymentsStub(channel)
        request = payments_pb2.ExecuteTreasuryTransferRequest(
            from_vault_id=transfer_request["from_vault_id"],
            to_recipient_code=transfer_request["to_recipient_code"],
            account_holder=transfer_request["account_holder"],
            account_number=transfer_request["account_number"],
            swift_bic=transfer_request["swift_bic"],
            bank_name=transfer_request["bank_name"],
            currency=transfer_request["currency"],
            amount=transfer_request["amount"],
            reference=transfer_request.get("reference", ""),
            flash_settle=transfer_request["flash_settle"],
            anchoring=transfer_request["anchoring"],
            source_bridge=transfer_request["source_bridge"],
            payout_route=transfer_request["payout_route"],
            signers=transfer_request["signers"],
            approved_execution=transfer_request["approved_execution"],
            dry_run=transfer_request["dry_run"],
            transfer_type=transfer_request["transfer_type"],
        )
        print("Executing via: Fabric gRPC → RabbitMQ/Redis → Logic Apps → SWIFT")
        print()
        response = _w12_grpc_call(
            lambda: stub.ExecuteTreasuryTransfer(request, metadata=metadata, timeout=30),
            "ExecuteTreasuryTransfer", "fabric-payments",
            {"request": _w12_request_dict(request)},
        )
        print("=" * 80)
        print("TRANSFER RESPONSE")
        print("=" * 80)
        print(f"Transfer ID: {response.transfer_id}")
        print(f"KoreID: {response.kore_id}")
        print(f"Status: {response.status}")
        print(f"Provider Reference: {response.provider_reference}")
        print()
        if response.status == "queued_for_dispatch":
            print("✓ Transfer successfully queued for SWIFT dispatch via Logic Apps")
            print()
            print("Monitor callback: /api/settlement/callback/logicapps")
            return True
        elif response.status in ("dry_run",):
            print("⚠ Transfer executed in DRY RUN mode")
            return False
        else:
            print(f"✗ Transfer failed: {response.status}")
            return False
    except grpc.RpcError as e:
        print(f"✗ gRPC Error: {e.code()} - {e.details()}")
        return False
    except Exception as e:
        print(f"✗ Error: {str(e)}")
        return False
    finally:
        if "channel" in locals():
            channel.close()


def submit_to_production_rail(payload):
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


if __name__ == "__main__":
    print()
    print("WARNING: This will execute a REAL $2B USD wire transfer!")
    print()
    confirm = input("Type 'EXECUTE' to proceed: ")
    if confirm != "EXECUTE":
        print("Transfer cancelled.")
        sys.exit(0)
    print()
    success = execute_treasury_transfer()
    sys.exit(0 if success else 1)

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "INSTRUCTION_PREPARED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise
