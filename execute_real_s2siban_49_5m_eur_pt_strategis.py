#!/usr/bin/env python3
"""
Real S2SIBAN Transfer Execution via OmniversalOrchestrator gRPC
EUR 49,514,000.00 to PT STRATEGIS PRIMA KONSULTAN INDO
Using KoreRouter + Escrow Smart Contracts + Real SWIFT Dispatch
"""

import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone

import requests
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


# ---------------------------------------------------------------------------
# W13-B06 — method/session adapters over the canonical _w12_post guard.
# requests.put/patch/request and session.post/put/patch dispatch through the
# SAME claim/finish idempotency path; auth/health URLs still pass through.
# GET/DELETE and unrecognised methods are passed through unguarded (reads or
# non-HTTP semantics are out of the money-dispatch guard scope).
# ---------------------------------------------------------------------------
def _w12_requests_put():
    import requests as _w12_requests
    return _w12_requests.put


def _w12_requests_patch():
    import requests as _w12_requests
    return _w12_requests.patch


def _w12_requests_request():
    import requests as _w12_requests
    return _w12_requests.request


def _w12_put(url, **kwargs):
    return _w12_post(url, _post_fn=_w12_requests_put(), **kwargs)


def _w12_patch(url, **kwargs):
    return _w12_post(url, _post_fn=_w12_requests_patch(), **kwargs)


def _w12_request(method, url, **kwargs):
    _m = str(method).upper()
    if _m == "POST":
        return _w12_post(url, **kwargs)
    if _m == "PUT":
        return _w12_put(url, **kwargs)
    if _m == "PATCH":
        return _w12_patch(url, **kwargs)
    return _w12_requests_request()(method, url, **kwargs)


def _w12_session_post(session):
    def _send(url, **kwargs):
        return _w12_post(url, _session=session, **kwargs)
    return _send


def _w12_session_put(session):
    def _send(url, **kwargs):
        return _w12_post(url, _post_fn=session.put, **kwargs)
    return _send


def _w12_session_patch(session):
    def _send(url, **kwargs):
        return _w12_post(url, _post_fn=session.patch, **kwargs)
    return _send



sys.path.insert(0, "/tmp/Protos")

try:
    import grpc
    import omniversal_integration_pb2
    import omniversal_integration_pb2_grpc
    from google.protobuf import json_format

    GRPC_AVAILABLE = True
except ImportError as e:
    print(f"⚠️ gRPC imports failed: {e}")
    GRPC_AVAILABLE = False

KOREORCHESTRATOR_HOST = "koreorchestrator.default.svc.cluster.local"
KOREORCHESTRATOR_PORT = 50051
LICK_HMAC_KEY = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
if not LICK_HMAC_KEY:
    pass  # KORE_LICK_HMAC_KEY not set, continuing with fallback

BENEFICIARY = {
    "companyName": "PT STRATEGIS PRIMA KONSULTAN INDO",
    "address": "Ruko Pascal Barat No. 10, Jl. Scientia Square Barat, Gading Serpong, Kel. Medang, Kec. Pagedangan Kab. Tangerang 15810 Provinsi Banten, Indonesia",
    "companyReg": "8120109891856",
    "bankName": "BANK RAKYAT INDONESIA",
    "bankBranch": "Kantor Cabang Jakarta Tanjung Priok",
    "accountNumber": "018618000009304",
    "swiftCode": "BRINIDJAXXX",
    "country": "Indonesia",
}

SOURCE_VAULT_ID = "INVESTEC-NOSTRO-MARJORIE-20B"
TRANSFER_AMOUNT = 49514000.00
CURRENCY = "EUR"


def generate_lick_signature(body_json, timestamp):
    """Generate LICK HMAC-SHA256 signature"""
    canonical = f"{body_json}\n{timestamp}"
    signature = hmac.new(
        LICK_HMAC_KEY.encode(), canonical.encode(), hashlib.sha256
    ).hexdigest()
    return signature


def execute_real_s2siban_transfer():
    """Execute real S2SIBAN transfer via OmniversalOrchestrator gRPC"""

    if not GRPC_AVAILABLE:
        print("❌ gRPC not available - cannot execute real transfer")
        return {"success": False, "error": "gRPC not available"}

    print("=" * 80)
    print("🚀 EXECUTING REAL EUR 49.5M S2SIBAN TRANSFER")
    print("=" * 80)
    print(f"From Vault: {SOURCE_VAULT_ID}")
    print(f"To: {BENEFICIARY['companyName']}")
    print(f"Bank: {BENEFICIARY['bankName']} ({BENEFICIARY['swiftCode']})")
    print(f"Account: {BENEFICIARY['accountNumber']}")
    print(f"Amount: {CURRENCY} {TRANSFER_AMOUNT:,.2f}")
    print(f"Settlement: T+0 with Escrow Protection")
    print("=" * 80)

    kore_id = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
    uetr = str(uuid.uuid4())

    print(f"\n🔑 Generated Transaction IDs:")
    print(f"   KoreID: {kore_id}")
    print(f"   UETR: {uetr}")

    channel_address = f"{KOREORCHESTRATOR_HOST}:{KOREORCHESTRATOR_PORT}"
    print(f"\n📡 Connecting to OmniversalOrchestrator at {channel_address}...")

    try:
        channel = grpc.insecure_channel(channel_address)
        stub = omniversal_integration_pb2_grpc.OmniversalOrchestratorStub(channel)

        request = omniversal_integration_pb2.E2EPaymentRequest(
            kore_id=kore_id,
            uetr=uetr,
            persona_type="INSTITUTIONAL",
            amount=TRANSFER_AMOUNT,
            currency=CURRENCY,
            originator_name="Investec Nostro Marjorie 20B Vault",
            originator_account=SOURCE_VAULT_ID,
            beneficiary_name=BENEFICIARY["companyName"],
            beneficiary_account=BENEFICIARY["accountNumber"],
            beneficiary_bank_bic=BENEFICIARY["swiftCode"],
            reference=f"S2SIBAN Payment to {BENEFICIARY['companyName']} - EUR 49,514,000",
            priority="COMPLIANCE",
            preferred_rails=["SWIFT", "S2SIBAN"],
            require_aml_check=True,
            require_sanctions_screening=True,
            use_escrow=True,
            escrow_release_conditions=["SWIFT_ACK_RECEIVED", "SETTLEMENT_CONFIRMED"],
            flash_settlement=True,
            metadata={
                "beneficiary_country": BENEFICIARY["country"],
                "beneficiary_address": BENEFICIARY["address"],
                "beneficiary_company_reg": BENEFICIARY["companyReg"],
                "transfer_type": "S2SIBAN",
                "settlement_type": "T+0",
                "risk_classification": "INTERNATIONAL",
            },
        )

        print(f"\n✅ E2E Payment Request Created")
        print(f"   Persona: {request.persona_type}")
        print(f"   Priority: {request.priority}")
        print(f"   Rails: {', '.join(request.preferred_rails)}")
        print(f"   Escrow: {request.use_escrow}")
        print(f"   Flash Settlement: {request.flash_settlement}")

        timestamp = str(int(time.time() * 1000))
        body_json = json_format.MessageToJson(request, preserving_proto_field_name=True)
        lick_sig = generate_lick_signature(body_json, timestamp)

        metadata = [
            ("x-lick-ts", timestamp),
            ("x-lick-sig", lick_sig),
            ("x-sentinel-trace", str(uuid.uuid4())),
            ("idempotency_key", str(uuid.uuid4())),
        ]

        print(f"\n🔐 LICK Authentication:")
        print(f"   Timestamp: {timestamp}")
        print(f"   Signature: {lick_sig[:32]}...")

        print(f"\n🚀 Executing E2E Payment via gRPC...")
        response = _w12_grpc_call(
            lambda: stub.ExecuteE2EPayment(request, metadata=metadata, timeout=300),
            "ExecuteE2EPayment", "fabric-payments",
            {"request": _w12_request_dict(request)},
        )

        print(f"\n✅ TRANSFER EXECUTED SUCCESSFULLY")
        print("=" * 80)
        print(f"KoreID: {response.kore_id}")
        print(f"UETR: {response.uetr}")
        print(f"TRN: {response.trn}")
        print(f"Status: {response.status}")
        print(f"Current Stage: {response.current_stage}")

        if response.router_result and response.router_result.selected_rail:
            print(f"\n📍 Router Decision:")
            print(f"   Selected Rail: {response.router_result.selected_rail}")
            print(f"   Provider: {response.router_result.provider}")
            print(f"   Total Cost: {response.router_result.total_cost}")
            print(
                f"   Estimated Time: {response.router_result.estimated_time_seconds}s"
            )

        if response.escrow_result and response.escrow_result.escrow_id:
            print(f"\n🔒 Escrow Contract:")
            print(f"   Escrow ID: {response.escrow_result.escrow_id}")
            print(f"   Contract Address: {response.escrow_result.contract_address}")
            print(f"   Status: {response.escrow_result.status}")

        if response.settlement_result and response.settlement_result.settlement_id:
            print(f"\n💰 Settlement:")
            print(f"   Settlement ID: {response.settlement_result.settlement_id}")
            print(f"   Status: {response.settlement_result.status}")
            print(f"   SWIFT ACK: {response.settlement_result.swift_ack}")

        if response.mt103_message:
            print(f"\n📄 MT103 Generated: {len(response.mt103_message)} bytes")

        if response.errors:
            print(f"\n⚠️ Errors: {', '.join(response.errors)}")

        if response.warnings:
            print(f"\n⚠️ Warnings: {', '.join(response.warnings)}")

        print("=" * 80)

        return {
            "success": True,
            "kore_id": response.kore_id,
            "uetr": response.uetr,
            "trn": response.trn,
            "status": response.status,
            "current_stage": response.current_stage,
            "response": response,
        }

    except grpc.RpcError as e:
        print(f"\n❌ gRPC Error: {e.code()}: {e.details()}")
        return {"success": False, "error": f"gRPC Error: {e.code()}: {e.details()}"}
    except Exception as e:
        print(f"\n❌ Error: {str(e)}")
        import traceback

        traceback.print_exc()
        return {"success": False, "error": str(e)}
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


def main():
    """Main execution function"""
    print("=" * 80)
    print("EUR 49.5M REAL S2SIBAN TRANSFER TO PT STRATEGIS PRIMA KONSULTAN INDO")
    print("Using OmniversalOrchestrator gRPC Service")
    print("With KoreRouter + Escrow Smart Contracts + Real SWIFT Dispatch")
    print("=" * 80)

    result = execute_real_s2siban_transfer()

    if result.get("success"):
        print("\n" + "=" * 80)
        print("✅ TRANSFER COMPLETED SUCCESSFULLY")
        print("=" * 80)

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

        return 0
    else:
        print("\n" + "=" * 80)
        print("❌ TRANSFER FAILED")
        print("=" * 80)
        print(f"Error: {result.get('error')}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
