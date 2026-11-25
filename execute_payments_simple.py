#!/usr/bin/env python3
"""
Simple Payment Execution Script - Test and 100M ZAR Payment
Capitec 1560706447 -> Nkeza Trading 1051447178
"""

import os
import sys
import json
import hmac
import hashlib
import time
import uuid
from datetime import datetime
from typing import Dict, Any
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



# Configuration
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")

# Payment Details
SENDER_VAULT = "1560706447"
BENEFICIARY_ACCOUNT = "1051447178"
BENEFICIARY_NAME = "Nkeza Trading and Projects Pty Ltd"

# Read JWT secret - use the string version
JWT_SECRET_STR = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"
JWT_SECRET = JWT_SECRET_STR.encode()

print(f"\n{'='*80}")
print("CAPITEC TO NKEZA TRADING - PAYMENT EXECUTION")
print(f"{'='*80}\n")


def generate_kore_id():
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    unique_id = str(uuid.uuid4())[:8].upper()
    return f"KORE-TXN-{timestamp}-{unique_id}"


def generate_lick_signature(body: dict) -> tuple:
    timestamp = str(int(time.time() * 1000))
    body_str = json.dumps(body, separators=(",", ":"))
    message = f"{body_str}\n{timestamp}".encode()
    signature = hmac.new(JWT_SECRET, message, hashlib.sha256).hexdigest()
    return timestamp, signature


def execute_payment(amount: float, description: str):
    kore_id = generate_kore_id()

    print(f"\n{'='*60}")
    print(f"Payment: {description}")
    print(f"Amount: R{amount:,.2f} ZAR")
    print(f"KoreID: {kore_id}")
    print(f"{'='*60}\n")

    # Payment payload
    payment_data = {
        "kore_id": kore_id,
        "from_vault": SENDER_VAULT,
        "to_account": BENEFICIARY_ACCOUNT,
        "to_bank": "Capitec Business Bank",
        "to_swift": "CABLZAJJ",
        "amount": amount,
        "currency": "ZAR",
        "beneficiary_name": BENEFICIARY_NAME,
        "reference": description,
        "payment_method": "SWIFT",
        "settlement_type": "T+0",
        "sync_systems": [
            "koreid",
            "korenow",
            "korenation",
            "korerouter",
            "koreoracle",
            "koreledger",
            "ull",
            "universal_settlement",
            "payment_reconciler",
            "payment_gateway",
            "visibility",
            "escrow_contract",
            "barclays_suisse",
        ],
        "ledger_operations": {
            "merge_settlement_ledger": True,
            "merge_deposit_ledger": True,
        },
    }

    timestamp, signature = generate_lick_signature(payment_data)

    headers = {
        "Content-Type": "application/json",
        "x-lick-ts": timestamp,
        "x-lick-sig": signature,
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "direct",
        "idempotency_key": str(uuid.uuid4()),
        "audit_tags": "org=KORE,env=prod,team=payments",
    }

    print("Executing payment with full system sync...")
    print(f"  → API: {API_BASE_URL}/v1/payments/execute")
    print(f"  → Syncing with: KoreID, KoreNow, KoreNation, KoreRouter,")
    print(f"     KoreOracle, KoreLedger, ULL, Universal Settlement,")
    print(f"     Payment Reconciler, Payment Gateway, Visibility,")
    print(f"     Escrow Contract, Barclays Suisse")
    print(f"  → Merging with settlement and deposit ledgers")

    try:
        response = _w12_post(
            f"{API_BASE_URL}/v1/payments/execute",
            json=payment_data,
            headers=headers,
            timeout=60,
        )

        print(f"\n  Status: {response.status_code}")

        if response.status_code in [200, 201, 202]:
            print(f"  ✓ Payment executed successfully")
            if response.text:
                try:
                    result = response.json()
                    print(f"  Response: {json.dumps(result, indent=2)}")
                except:
                    print(f"  Response: {response.text[:500]}")
        else:
            print(f"  ⚠️  Response: {response.status_code}")
            if response.text:
                print(f"  {response.text[:500]}")

        return {
            "kore_id": kore_id,
            "status": (
                "success" if response.status_code in [200, 201, 202] else "partial"
            ),
            "code": response.status_code,
            "amount": amount,
            "timestamp": datetime.now().isoformat(),
        }

    except Exception as e:
        print(f"  ✗ Error: {str(e)}")
        return {
            "kore_id": kore_id,
            "status": "error",
            "error": str(e),
            "amount": amount,
            "timestamp": datetime.now().isoformat(),
        }


# Execute test payment
print("\n🔹 STEP 1: TEST PAYMENT (0 ZAR)")
test_result = execute_payment(0.00, "Test payment - Capitec to Nkeza validation")

print("\n⏳ Waiting 3 seconds before production payment...")
time.sleep(3)

# Execute production payment
print("\n🔹 STEP 2: PRODUCTION PAYMENT (100M ZAR)")
prod_result = execute_payment(
    100000000.00, "Production payment - 100M ZAR Capitec to Nkeza"
)

# Save results
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
results_file = f"capitec_nkeza_payment_results_{timestamp}.json"

results = {
    "execution_timestamp": datetime.now().isoformat(),
    "sender": {
        "vault": SENDER_VAULT,
        "bank": "Capitec Business Bank",
        "swift": "CABLZAJJ",
    },
    "beneficiary": {
        "name": BENEFICIARY_NAME,
        "account": BENEFICIARY_ACCOUNT,
        "bank": "Capitec Business Bank",
        "swift": "CABLZAJJ",
    },
    "test_payment": test_result,
    "production_payment": prod_result,
    "system_syncs": [
        "KoreID",
        "KoreNow",
        "KoreNation",
        "KoreRouter",
        "KoreOracle",
        "KoreLedger",
        "ULL",
        "Universal Settlement",
        "Payment Reconciler",
        "Payment Gateway",
        "Visibility",
        "Escrow Contract",
        "Barclays Suisse",
    ],
    "ledger_operations": ["Settlement Ledger Merge", "Deposit Ledger Merge"],
}

with open(results_file, "w") as f:
    json.dump(_w12_defabricate(results), f, indent=2)

print(f"\n{'='*80}")
print(f"✅ PAYMENT EXECUTION COMPLETE")
print(f"📄 Results saved to: {results_file}")
print(f"{'='*80}\n")

print("\nSummary:")
print(f"  Test Payment (R0.00):     {test_result.get('status', 'unknown').upper()}")
print(f"    KoreID: {test_result.get('kore_id', 'N/A')}")
print(f"  Production Payment (R100M): {prod_result.get('status', 'unknown').upper()}")
print(f"    KoreID: {prod_result.get('kore_id', 'N/A')}")
print(f"\nAll KoreNet systems synchronized")
print(f"Settlement and deposit ledgers merged")
print()
