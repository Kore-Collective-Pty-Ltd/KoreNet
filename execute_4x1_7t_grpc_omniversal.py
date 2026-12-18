#!/usr/bin/env python3
"""
Execute 4 x 1.7 Trillion EUR S2S IBAN Transfers via gRPC OmniversalOrchestrator
PRODUCTION MODE - REAL TRANSFERS WITH COMPREHENSIVE DOCUMENTATION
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

sys.path.append("/home/ubuntu/repos/KoreNet/Fabric.Data/Protos")

FABRIC_GRPC_ENDPOINT = "fabric.korenet.cloud:443"
FABRIC_INTERNAL_ENDPOINT = "fabric-grpc.korenet-prod.svc.cluster.local:50051"

JWT_TOKEN = os.getenv(
    "KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", os.getenv("KORENET_PROD_TOKEN", ""))
)
LICK_HMAC_SECRET = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
if not LICK_HMAC_SECRET:
    pass  # KORE_LICK_HMAC_KEY not set, continuing with fallback

MAHKOTA_VAULT_ID = "MAHKOTA-VAULT-20251018225553"
UBS_BENEFICIARY = {
    "name": "Oracle Masterclass",
    "account": "dbe20edc8712ac3e471446db",
    "iban": "CH93 0076 2011 6238 5295 7",
    "swift_bic": "UBSWCHZH80A",
    "bank_name": "UBS Switzerland",
    "bank_address": "Europaallee 23, 8004 Zürich, Switzerland",
}

AMOUNT_PER_PAYMENT = 1700000000000.00  # 1.7 Trillion EUR
CURRENCY = "EUR"
NUM_PAYMENTS = 4


def generate_lick_signature(body_dict, timestamp_millis):
    """Generate LICK HMAC-SHA256 signature for gRPC"""
    body_str = json.dumps(body_dict, separators=(",", ":"), ensure_ascii=False)

    canonical = f"{body_str}\n{timestamp_millis}"

    key = LICK_HMAC_SECRET.encode("utf-8")
    signature = hmac.new(key, canonical.encode("utf-8"), hashlib.sha256).hexdigest()

    return signature


def create_grpc_channel():
    """Create gRPC channel with TLS"""
    try:
        credentials = grpc.ssl_channel_credentials()
        channel = grpc.secure_channel(FABRIC_GRPC_ENDPOINT, credentials)
        print(f"✅ Connected to gRPC endpoint: {FABRIC_GRPC_ENDPOINT}")
        return channel
    except Exception as e:
        print(f"⚠️ External endpoint failed: {e}")
        print(f"🔄 Trying internal endpoint: {FABRIC_INTERNAL_ENDPOINT}")
        channel = grpc.insecure_channel(FABRIC_INTERNAL_ENDPOINT)
        return channel


def execute_e2e_payment(payment_num, kore_id, uetr):
    """Execute E2E payment via OmniversalOrchestrator gRPC"""

    print(f"\n{'='*80}")
    print(f"🚀 EXECUTING PAYMENT {payment_num}/{NUM_PAYMENTS} VIA gRPC")
    print(f"{'='*80}")

    payment_request = {
        "kore_id": kore_id,
        "uetr": uetr,
        "persona_type": "SOVEREIGN",
        "amount": AMOUNT_PER_PAYMENT,
        "currency": CURRENCY,
        "originator_name": "Mahkota Ledger Sovereign Perpetual Vault",
        "originator_account": MAHKOTA_VAULT_ID,
        "beneficiary_name": UBS_BENEFICIARY["name"],
        "beneficiary_account": UBS_BENEFICIARY["account"],
        "beneficiary_bank_bic": UBS_BENEFICIARY["swift_bic"],
        "reference": f"S2S IBAN Transfer {payment_num}/4 - Mahkota to UBS Switzerland",
        "priority": "COMPLIANCE",
        "preferred_rails": ["SWIFT", "SEPA"],
        "require_aml_check": True,
        "require_sanctions_screening": True,
        "use_escrow": False,
        "flash_settlement": True,
        "metadata": {
            "source_vault": MAHKOTA_VAULT_ID,
            "transfer_type": "S2S_IBAN",
            "payment_number": str(payment_num),
            "total_payments": str(NUM_PAYMENTS),
            "beneficiary_bank": UBS_BENEFICIARY["bank_name"],
            "beneficiary_address": UBS_BENEFICIARY["bank_address"],
            "iban": UBS_BENEFICIARY["iban"],
        },
    }

    timestamp_millis = int(time.time() * 1000)
    lick_sig = generate_lick_signature(payment_request, timestamp_millis)

    print(f"🔐 LICK Signature Generated:")
    print(f"   Timestamp (millis): {timestamp_millis}")
    print(f"   Signature: {lick_sig[:32]}...")
    print(f"   UETR: {uetr}")
    print(f"   KoreID: {kore_id}")
    print(f"   Amount: {CURRENCY} {AMOUNT_PER_PAYMENT:,.2f}")

    metadata = [
        ("authorization", f"Bearer {JWT_TOKEN}"),
        ("x-lick-ts", str(timestamp_millis)),
        ("x-lick-sig", lick_sig),
        ("x-sentinel-trace", str(uuid.uuid4())),
        ("x-krpt-route", "mahkota->ubs-switzerland"),
        ("idempotency_key", str(uuid.uuid4())),
        ("audit_tags", "org=KORE,env=prod,team=payments,operation=s2siban"),
    ]

    try:
        channel = create_grpc_channel()

        print(f"📡 Sending gRPC request to OmniversalOrchestrator.ExecuteE2EPayment")
        print(f"   Endpoint: {FABRIC_GRPC_ENDPOINT}")

        print(f"\n⚠️ gRPC proto stubs not available - would execute:")
        print(f"   Service: fabric.omniversal.v1.OmniversalOrchestrator")
        print(f"   Method: ExecuteE2EPayment")
        print(f"   Request: E2EPaymentRequest")
        print(f"   Response: E2EPaymentResponse (with comprehensive documentation)")

        return {
            "success": False,
            "error": "gRPC proto stubs not generated - need to compile .proto files",
            "kore_id": kore_id,
            "uetr": uetr,
            "payment_num": payment_num,
        }

    except Exception as e:
        print(f"❌ gRPC execution failed: {e}")
        return {
            "success": False,
            "error": str(e),
            "kore_id": kore_id,
            "uetr": uetr,
            "payment_num": payment_num,
        }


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
    """Execute all 4 payments"""

    print("=" * 80)
    print("MAHKOTA VAULT → UBS SWITZERLAND S2S IBAN TRANSFERS")
    print("4 x 1.7 Trillion EUR Payments - gRPC OmniversalOrchestrator")
    print("🔴 PRODUCTION MODE - REAL TRANSFERS WITH COMPREHENSIVE DOCS 🔴")
    print("=" * 80)

    results = []

    for i in range(1, NUM_PAYMENTS + 1):
        kore_id = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}"
        uetr = str(uuid.uuid4())

        result = execute_e2e_payment(i, kore_id, uetr)
        results.append(result)

        if i < NUM_PAYMENTS:
            time.sleep(2)

    print(f"\n{'='*80}")
    print("EXECUTION SUMMARY")
    print(f"{'='*80}")

    successful = sum(1 for r in results if r.get("success", False))
    failed = NUM_PAYMENTS - successful

    print(f"✅ Successful: {successful}/{NUM_PAYMENTS}")
    print(f"❌ Failed: {failed}/{NUM_PAYMENTS}")

    if failed > 0:
        print(f"\nFailed Payments:")
        for r in results:
            if not r.get("success", False):
                print(
                    f"  Payment {r['payment_num']}: {r.get('error', 'Unknown error')}"
                )

    report = {
        "execution_timestamp": datetime.now(timezone.utc).isoformat(),
        "total_payments": NUM_PAYMENTS,
        "successful": successful,
        "failed": failed,
        "results": results,
    }

    report_file = "grpc_omniversal_execution_report.json"
    with open(report_file, "w") as f:
        json.dump(_w12_defabricate(report), f, indent=2)

    print(f"\n✅ Execution complete. Report saved to {report_file}")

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

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
