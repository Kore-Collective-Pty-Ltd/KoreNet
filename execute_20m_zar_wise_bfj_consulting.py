#!/usr/bin/env python3
"""
Execute R20M ZAR FIToFI Customer Credit Transfer to BFJ CONSULTING via Wise
Real settlement with KoreID: KORE-TXN-ZAR-20250909222415
Using Wise as correspondent bank for ZAR settlement
"""

import datetime
import json
from decimal import Decimal

import requests


# ---------------------------------------------------------------------------
# W13-B08 -- durable payment idempotency guard (canonical _w12_* block,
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

KORENET_API_BASE = "https://api.korenet.cloud/api"
PACS_WEBHOOK_ENDPOINT = f"{KORENET_API_BASE}/api/pacs/webhook"

SETTLEMENT_DATA = {
    "messageId": "KORENET-INF01-ZAR20M-20250813",
    "instructionId": "INF01-ZAR20M-001",
    "endToEndId": "KORENET-PAYMENT-012",
    "transactionId": "KORENET-TX-ZAR20M-20250813",
    "amount": 20000000.00,  # R20M ZAR
    "currency": "ZAR",
    "debtorBIC": "KORENETVXXX",
    "creditorBIC": "TRWIGB2LXXX",
    "creationDateTime": "2025-08-13T14:50:00Z",
    "priority": "HIGH",
    "settlementRail": "SWIFT",
    "settlementMethod": "CLRG",
    "chargeBearer": "OUR",
}

DEBTOR_INFO = {
    "name": "KoreNet INF-01-SOV Vault Custody",
    "address": "KoreNet Primary Settlement Node",
    "country": "ZA",
}

CREDITOR_INFO = {
    "name": "BW MAIDEN",
    "address": "Wise Payments Limited, London",
    "city": "London",
    "state": "GB",
    "postalCode": "",
    "country": "GB",
    "accountId": "GB77TRWI23147050928568",
    "iban": "GB77TRWI23147050928568",
}

REQUIRED_SIGNERS = ["General Benjii", "BW Maiden", "settlement.executor@korenet.vip"]

KCSA_VAULT_ID = "550e8400-e29b-41d4-a716-446655440000"


def test_api_connectivity():
    """Test API connectivity"""
    try:
        print("Testing API connectivity...")
        response = requests.get(f"{KORENET_API_BASE}/health", timeout=10)
        print(f"Health endpoint response: {response.status_code}")
        if response.status_code == 200:
            result = response.json()
            print(f"API Health: {result}")
            return True
        return False
    except Exception as e:
        print(f"API connectivity test failed: {e}")
        return False


def execute_20m_zar_wise_settlement():
    """Execute R20M ZAR settlement to BFJ CONSULTING via Wise"""
    print("🚨 EXECUTING REAL R20M ZAR SETTLEMENT TO BFJ CONSULTING VIA WISE 🚨")
    print(f"From: {SETTLEMENT_DATA['debtorBIC']} ({DEBTOR_INFO['name']})")
    print(f"To: {SETTLEMENT_DATA['creditorBIC']} (Wise Payments Limited)")
    print(f"Amount: R{SETTLEMENT_DATA['amount']:,.2f} {SETTLEMENT_DATA['currency']}")
    print(f"Message ID: {SETTLEMENT_DATA['messageId']}")
    print(f"Instruction ID: {SETTLEMENT_DATA['instructionId']}")
    print(f"Transaction ID: {SETTLEMENT_DATA['transactionId']}")
    print(f"End-to-End ID: {SETTLEMENT_DATA['endToEndId']}")
    print(f"Beneficiary: {CREDITOR_INFO['name']}")
    print(f"Beneficiary Account: {CREDITOR_INFO['accountId']}")
    print(f"IBAN: {CREDITOR_INFO['iban']}")
    print(f"SWIFT: {SETTLEMENT_DATA['creditorBIC']}")
    print(f"Required Signers: {', '.join(REQUIRED_SIGNERS)}")
    print(f"Vault ID: {KCSA_VAULT_ID}")
    print(f"KoreID: KORE-TXN-ZAR-20250909222415")
    print("-" * 80)

    if not test_api_connectivity():
        print("❌ API connectivity test failed")
        return None

    settlement_request = {
        "vaultId": KCSA_VAULT_ID,
        "bankAccountId": CREDITOR_INFO["accountId"],
        "iban": CREDITOR_INFO["iban"],
        "amount": SETTLEMENT_DATA["amount"],
        "currency": SETTLEMENT_DATA["currency"],
        "reference": SETTLEMENT_DATA["instructionId"],
        "signers": REQUIRED_SIGNERS,
        "swiftCode": SETTLEMENT_DATA["creditorBIC"],
        "beneficiaryName": CREDITOR_INFO["name"],
        "beneficiaryAddress": CREDITOR_INFO["address"],
        "messageId": SETTLEMENT_DATA["messageId"],
        "priority": SETTLEMENT_DATA["priority"],
        "settlementRail": SETTLEMENT_DATA["settlementRail"],
        "paymentType": "SWIFT_MT103",
        "complianceReference": "REAL-SETTLEMENT-20M-ZAR-BFJ-CONSULTING-WISE",
        "debtorBIC": SETTLEMENT_DATA["debtorBIC"],
        "creditorBIC": SETTLEMENT_DATA["creditorBIC"],
        "creationDateTime": SETTLEMENT_DATA["creationDateTime"],
        "endToEndId": SETTLEMENT_DATA["endToEndId"],
        "transactionId": SETTLEMENT_DATA["transactionId"],
        "settlementMethod": SETTLEMENT_DATA["settlementMethod"],
        "chargeBearer": SETTLEMENT_DATA["chargeBearer"],
        "purpose": "BUSINESS",
        "remittanceInfo": "Corporate payment from KoreNet Vault INF-01-SOV to BFJ CONSULTING via Wise",
        "debtorInfo": DEBTOR_INFO,
        "creditorInfo": CREDITOR_INFO,
        "koreId": "KORE-TXN-ZAR-20250909222415",
    }

    try:
        print(f"Executing settlement via PACS webhook at: {PACS_WEBHOOK_ENDPOINT}")

        pacs_headers = {
            "Content-Type": "application/json",
            "X-PACS-Message-Type": "pacs.008.001.08",
            "X-Settlement-Amount": str(settlement_request["amount"]),
            "X-Settlement-Currency": settlement_request["currency"],
            "X-KoreNet-Client": "settlement-executor/v1.0",
            "X-Settlement-Type": "REAL",
            "X-Transaction-Priority": "HIGH",
            "X-Message-ID": SETTLEMENT_DATA["messageId"],
            "X-Instruction-ID": SETTLEMENT_DATA["instructionId"],
            "X-Transaction-ID": SETTLEMENT_DATA["transactionId"],
            "X-End-To-End-ID": SETTLEMENT_DATA["endToEndId"],
            "X-Debtor-BIC": SETTLEMENT_DATA["debtorBIC"],
            "X-Creditor-BIC": SETTLEMENT_DATA["creditorBIC"],
            "X-Settlement-Method": SETTLEMENT_DATA["settlementMethod"],
            "X-Charge-Bearer": SETTLEMENT_DATA["chargeBearer"],
            "X-Kore-ID": "KORE-TXN-ZAR-20250909222415",
        }

        response = _w12_post(
            PACS_WEBHOOK_ENDPOINT,
            json=settlement_request,
            headers=pacs_headers,
            timeout=60,
        )

        print(f"PACS Webhook Response Status: {response.status_code}")
        print(f"PACS Webhook Response Headers: {dict(response.headers)}")
        print(f"PACS Webhook Response: {response.text}")

        if response.status_code == 200:
            print(
                "✅ R20M ZAR SETTLEMENT TO BFJ CONSULTING VIA WISE EXECUTED SUCCESSFULLY"
            )
            return {"status": "success", "response": response.text}
        else:
            print(f"❌ Settlement failed with status {response.status_code}")
            return {"status": "failed", "response": response.text}

    except Exception as e:
        print(f"Settlement execution failed: {e}")
        return None


if __name__ == "__main__":
    result = execute_20m_zar_wise_settlement()
    if result and result.get("status", None) == "success":
        print("\n🎯 REAL R20M ZAR SETTLEMENT TO BFJ CONSULTING VIA WISE COMPLETE")
        print("Settlement processing through SWIFT network...")
        print("Monitor settlement status through KoreNet dashboard")
        print(f"SWIFT Message: {SETTLEMENT_DATA['messageId']}")
        print(f"MT103 Reference: {SETTLEMENT_DATA['instructionId']}")
        print(f"Transaction ID: {SETTLEMENT_DATA['transactionId']}")
        print(f"End-to-End ID: {SETTLEMENT_DATA['endToEndId']}")
        print(f"Beneficiary: {CREDITOR_INFO['name']}")
        print(f"Account: {CREDITOR_INFO['accountId']}")
        print(f"IBAN: {CREDITOR_INFO['iban']}")
        print(f"Bank: Wise Payments Limited (TRWIGB2LXXX)")
        print(f"KoreID: KORE-TXN-ZAR-20250909222415")
    else:
        print("\n💥 SETTLEMENT EXECUTION FAILED")
        print("Check KoreNet API configuration and try again")
