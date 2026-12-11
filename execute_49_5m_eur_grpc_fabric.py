#!/usr/bin/env python3
"""
EUR 49,514,000 Payment to PT STRATEGIS PRIMA KONSULTAN INDO
Execution via gRPC Fabric with LICK Authentication
Using KoreOrchestrator + KoreRouter + Escrow Smart Contracts
"""

import os
import sys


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

sys.path.insert(0, "/tmp")

import base64
import hashlib
import hmac
import json
import time
import uuid
from datetime import datetime, timezone

import grpc
import requests

import payments_pb2
import payments_pb2_grpc

PAYMENT_DETAILS = {
    "sourceVaultId": "1560706447",  # Capitec vault
    "amount": 49514000.00,
    "currency": "EUR",
    "beneficiaryName": "PT STRATEGIS PRIMA KONSULTAN INDO",
    "beneficiaryAccount": "018618000009304",
    "beneficiaryBank": "BANK RAKYAT INDONESIA Kantor Cabang Jakarta Tanjung Priok",
    "beneficiarySwiftCode": "BRINIDJAXXX",
    "beneficiaryAddress": "Ruko Pascal Barat No. 10, Jl. Scientia Square Barat, Gading Serpong, Kel. Medang, Kec. Pagedangan Kab. Tangerang 15810 Provinsi Banten, Indonesia",
    "beneficiaryCountry": "Indonesia",
    "reference": "Payment to PT STRATEGIS PRIMA KONSULTAN INDO - 8120109891856",
    "settlementType": "T+0",
    "chargeBearer": "OUR",
    "transferType": "SWIFT",
    "classification": "international",
}

FABRIC_DATA_ENDPOINT = "fabric-data.default.svc.cluster.local:50051"

LICK_HMAC_KEY = (
    os.getenv("LICK_HMAC_SECRET")
    or __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
)
if not LICK_HMAC_KEY:
    raise RuntimeError(
        "Production enforcement: LICK_HMAC_KEY is required. "
        "No fallback or silent skip allowed in production."
    )


def generate_lick_signature(body_json, timestamp):
    """Generate LICK HMAC-SHA256 signature"""
    canonical = body_json + "\n" + str(timestamp)
    hmac_key_bytes = base64.b64decode(LICK_HMAC_KEY)
    signature = hmac.new(
        hmac_key_bytes, canonical.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return signature


def create_grpc_metadata():
    """Create gRPC metadata with LICK authentication"""
    timestamp = int(time.time() * 1000)

    body_dict = {
        "sourceVaultId": PAYMENT_DETAILS["sourceVaultId"],
        "amount": PAYMENT_DETAILS["amount"],
        "currency": PAYMENT_DETAILS["currency"],
        "beneficiaryName": PAYMENT_DETAILS["beneficiaryName"],
        "beneficiaryAccount": PAYMENT_DETAILS["beneficiaryAccount"],
        "beneficiarySwiftCode": PAYMENT_DETAILS["beneficiarySwiftCode"],
        "reference": PAYMENT_DETAILS.get("reference", ""),
    }

    body_json = json.dumps(body_dict, separators=(",", ":"))
    signature = generate_lick_signature(body_json, timestamp)

    metadata = [
        ("x-lick-ts", str(timestamp)),
        ("x-lick-sig", signature),
        ("x-sentinel-trace", str(uuid.uuid4())),
        ("x-krpt-route", "capitec->swift->bri"),
        ("idempotency_key", str(uuid.uuid4())),
        ("audit_tags", "org=KORE,env=prod,team=payments"),
    ]

    return metadata


def execute_payment_via_grpc():
    """Execute EUR 49.5M payment via gRPC Fabric"""

    print("=" * 80)
    print("EUR 49,514,000 Payment Execution via gRPC Fabric")
    print("=" * 80)
    print(f"Beneficiary: {PAYMENT_DETAILS['beneficiaryName']}")
    print(f"Bank: {PAYMENT_DETAILS['beneficiaryBank']}")
    print(f"Account: {PAYMENT_DETAILS['beneficiaryAccount']}")
    print(f"SWIFT: {PAYMENT_DETAILS['beneficiarySwiftCode']}")
    print(f"Amount: EUR {PAYMENT_DETAILS['amount']:,.2f}")
    print(f"Settlement: {PAYMENT_DETAILS['settlementType']}")
    print("=" * 80)

    try:
        print("\n[1/3] Connecting to Fabric.Data gRPC service...")
        channel_options = [
            ("grpc.max_receive_message_length", 50 * 1024 * 1024),
            ("grpc.max_send_message_length", 50 * 1024 * 1024),
            ("grpc.keepalive_time_ms", 30000),
            ("grpc.keepalive_timeout_ms", 10000),
            ("grpc.http2.max_pings_without_data", 0),
            ("grpc.keepalive_permit_without_calls", 1),
        ]

        channel = grpc.insecure_channel(FABRIC_DATA_ENDPOINT, options=channel_options)

        try:
            grpc.channel_ready_future(channel).result(timeout=10)
            print("✓ Connected to Fabric.Data")
        except grpc.FutureTimeoutError:
            print("✗ Fabric.Data connection timeout")
            return None

        print("\n[2/3] Generating LICK authentication...")
        metadata = create_grpc_metadata()
        print("✓ LICK HMAC signature generated")

        print("\n[3/3] Executing Treasury Transfer...")

        stub = payments_pb2_grpc.PaymentsStub(channel)

        request = payments_pb2.ExecuteTreasuryTransferRequest(
            from_vault_id=PAYMENT_DETAILS["sourceVaultId"],
            to_recipient_code=PAYMENT_DETAILS["beneficiarySwiftCode"],
            account_holder=PAYMENT_DETAILS["beneficiaryName"],
            account_number=PAYMENT_DETAILS["beneficiaryAccount"],
            swift_bic=PAYMENT_DETAILS["beneficiarySwiftCode"],
            bank_name=PAYMENT_DETAILS["beneficiaryBank"],
            currency=PAYMENT_DETAILS["currency"],
            amount=PAYMENT_DETAILS["amount"],
            reference=PAYMENT_DETAILS.get("reference", ""),
            flash_settle=True,  # T+0 settlement
            anchoring=True,  # Blockchain anchoring
            source_bridge="capitec",
            payout_route="swift->bri",
            signers=["bryan-maiden", "general-benjii"],
            approved_execution=True,
            dry_run=False,  # PRODUCTION MODE
            transfer_type="NOSTRO",
        )

        print(f"✓ Executing transfer request...")
        print(f"  - From Vault: {request.from_vault_id}")
        print(f"  - To: {request.account_holder}")
        print(f"  - Amount: {request.currency} {request.amount:,.2f}")
        print(f"  - Route: {request.payout_route}")
        print(f"  - Settlement: T+0 (flash_settle=True)")
        print(f"  - Production Mode: dry_run=False")

        response = _w12_grpc_call(
            lambda: stub.ExecuteTreasuryTransfer(request, metadata=metadata, timeout=120),
            "ExecuteTreasuryTransfer", "fabric-data",
            {"request": _w12_request_dict(request)},
        )

        print("\n✓ Transfer executed successfully!")
        print(f"  - Transfer ID: {response.transfer_id}")
        print(f"  - Status: {response.status}")
        print(f"  - KoreID: {response.kore_id}")
        print(f"  - Provider Reference: {response.provider_reference}")
        print(f"  - Created: {response.created_at}")
        print(f"  - Completed: {response.completed_at}")

        result = {
            "status": "NOT_EVIDENCED",
            "transfer_id": response.transfer_id,
            "kore_id": response.kore_id,
            "provider_reference": response.provider_reference,
            "mt103_pdf_path": response.mt103_pdf_path,
            "created_at": response.created_at,
            "completed_at": response.completed_at,
            "payment_details": PAYMENT_DETAILS,
            "metadata": {
                "execution_method": "gRPC Fabric with LICK Authentication",
                "orchestration": "KoreOrchestrator + KoreRouter + Escrow",
                "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                "lick_authenticated": True,
            },
        }

        if response.mt103_base64:
            print(f"  - MT103 PDF: Available (base64 encoded)")
            result["mt103_available"] = True
            result["mt103_base64_length"] = len(response.mt103_base64)

        channel.close()
        return result

    except grpc.RpcError as e:
        print(f"\n✗ gRPC Error: {e.code()}")
        print(f"  Details: {e.details()}")
        return None
    except Exception as e:
        print(f"\n✗ Error: {str(e)}")
        import traceback

        traceback.print_exc()
        return None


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
        raise RuntimeError(
            "LICK HMAC key unavailable from sovereign shim. Refusing to sign."
        )
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(lick_key, canonical.encode(), hashlib.sha256).hexdigest()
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
    result = execute_payment_via_grpc()

    if result:
        print("\n" + "=" * 80)
        print("EXECUTION SUMMARY")
        print("=" * 80)
        print(json.dumps(result, indent=2))

        output_file = f"eur_49_5m_pt_strategis_grpc_execution_{int(time.time())}.json"
        with open(output_file, "w") as f:
            json.dump(_w12_defabricate(result), f, indent=2)
        print(f"\n✓ Result saved to: {output_file}")
        print("=" * 80)
    else:
        print("\n✗ Execution failed")
        sys.exit(1)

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
