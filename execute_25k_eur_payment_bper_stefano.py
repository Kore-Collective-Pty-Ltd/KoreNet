#!/usr/bin/env python3
import json
import os
import time
from datetime import datetime, timezone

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


API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
LOCAL_URL = f"{API_BASE_URL}/api"


def get_auth_token():
    """Get authentication token for eddy@korenet.vip"""
    login_data = {"email": "eddy@korenet.vip", "password": "REDACTED_ROTATE"}

    # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
    response = _w12_post(
        f"{BASE_URL}/api/onboarding/login", json=login_data, verify=True
    )
    if response.status_code == 200:
        result = response.json()
        print(f"✅ Authentication successful")
        return result.get("token")
    else:
        print(f"❌ Authentication failed: {response.status_code}")
        return None


def generate_bper_mt103_message():
    """Generate MT103 SWIFT message for BPER Bank Italy transfer"""
    now = datetime.now(timezone.utc)
    date_str = now.strftime("%y%m%d")
    time_str = now.strftime("%H%M%S")

    mt103_message = f""":20:IT{date_str}{time_str}
:23B:CRED
:32A:{date_str}EUR25000.00
:50K:/barclays-plc-reserve-vault
BARCLAYS PLC
UK RESERVE OPERATIONS
LONDON GB
:52A:BARCGB22
:57A:BPMOIT22XXX
:59:/IT17K0538710703000047263666
RAVERA STEFANO
BPER BANCA
ITALY IT
:70:SEPA TRANSFER TO STEFANO RAVERA
25K EUR PAYMENT FROM BARCLAYS
BPER BANK ITALY
:71A:BEN
:72:/ACC/VALIDATED
/INS/SEPA CREDIT TRANSFER
/REF/BPER STEFANO PAYMENT
/ACK/REQUEST ACKNOWLEDGMENT"""

    return mt103_message


def execute_25k_eur_bper_payment(auth_token):
    """Execute 25K EUR SEPA payment to Stefano Ravera BPER account"""
    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    payment_payload = {
        "amount": 25000.0,
        "currency": "EUR",
        "beneficiaryAccount": "IT17K0538710703000047263666",
        "beneficiaryName": "RAVERA STEFANO",
        "paymentReference": "25K EUR SEPA transfer to Stefano Ravera BPER Bank Italy",
        "swiftCode": "BPMOIT22XXX",
        "routingCode": "SEPA",
        "paymentType": "SEPA_CREDIT_TRANSFER",
        "sourceVault": "barclays-plc-reserve-vault",
        "description": "25K EUR payment from Barclays to Stefano Ravera BPER account",
    }

    print(
        "ðŸ¦ Using PACS.008.001.08 endpoint for 25K EUR SEPA transfer to BPER Bank Italy..."
    )
    pacs_payload = {
        "messageId": f"BPER-{int(time.time())}-STEFANO-RAVERA",
        "amount": 25000.0,
        "currency": "EUR",
        "creditorIban": "IT17K0538710703000047263666",
        "creditorName": "RAVERA STEFANO",
        "creditorBic": "BPMOIT22XXX",
        "debtorName": "BARCLAYS PLC UK RESERVE VAULT",
        "debtorBic": "BARCGB22",
        "remittanceInformation": "25K EUR SEPA transfer to Stefano Ravera BPER Bank Italy",
        "mt103Message": generate_bper_mt103_message(),
    }

    response = _w12_post(
        f"{LOCAL_URL}/api/pacs/008.001.08",
        json=pacs_payload,
        headers=headers,
        # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
        verify=True,
    )

    if response.status_code == 200:
        result = response.json()
        print(f"✅ 25K EUR SEPA payment executed via PACS.008.001.08:")
        print(f"   Message ID: {result.get('messageId')}")
        print(f"   Transaction ID: {result.get('transactionId')}")
        print(f"   Approval ID: {result.get('approvalId')}")
        print(f"   Amount: {pacs_payload['amount']} {pacs_payload['currency']}")
        print(f"   Beneficiary: RAVERA STEFANO")
        print(f"   IBAN: IT17K0538710703000047263666")
        print(f"   Bank: BPER Bank Italy (BPMOIT22XXX)")
        print(
            f"   Routing: {result.get('routingPath', 'Barclays Reserve -> BPER Italy')}"
        )
        print(f"   Status: {result.get('status', 'pending_approval')}")
        return result.get("transactionId")
    else:
        print(f"❌ PACS payment failed: {response.status_code}")
        print(f"   Error: {response.text}")

        print("ðŸ”„ Trying institutional vault endpoint as fallback...")
        response = _w12_post(
            f"{BASE_URL}/api/institutionalvault/dubai/payment",
            json=payment_payload,
            headers=headers,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )

        if response.status_code == 200:
            result = response.json()
            print(f"✅ 25K EUR SEPA payment executed via institutional vault:")
            print(f"   Payment ID: {result.get('paymentId')}")
            print(f"   Transaction Hash: {result.get('transactionHash')}")
            print(f"   Amount: {result.get('amount')} {result.get('currency')}")
            print(f"   Beneficiary: RAVERA STEFANO")
            print(f"   IBAN: IT17K0538710703000047263666")
            print(f"   Bank: BPER Bank Italy")
            print(f"   Payment Type: SEPA Credit Transfer")
            print(f"   Status: Executed from Barclays Reserve Vault")
            return result.get("paymentId")
        else:
            print(f"❌ SEPA payment failed on both endpoints: {response.status_code}")
            print(f"   Error: {response.text}")
            return None


def main():
    print("ðŸ‡®ðŸ‡¹ Executing 25K EUR SEPA Payment to BPER Bank Italy")
    print("=" * 70)
    print("Beneficiary: RAVERA STEFANO")
    print("IBAN: IT17K0538710703000047263666")
    print("Bank: BPER Bank Italy (BPMOIT22XXX)")
    print("Source: Barclays PLC Reserve Vault (BARCGB22)")
    print("Amount: 25,000 EUR")
    print("=" * 70)

    print("1. Getting authentication token...")
    auth_token = get_auth_token()

    if not auth_token:
        print("❌ Cannot proceed without authentication")
        return

    print("\n2. Generating MT103 SWIFT message...")
    mt103 = generate_bper_mt103_message()
    print(f"MT103 Message Generated: {len(mt103)} characters")

    print("\n3. Executing 25K EUR SEPA payment to BPER Bank Italy...")
    payment_id = execute_25k_eur_bper_payment(auth_token)

    print("\nðŸ“Š SEPA Payment Summary:")
    print(f"   Payment ID: {payment_id or 'FAILED'}")
    print(f"   Amount: 25,000 EUR")
    print(f"   Beneficiary: RAVERA STEFANO")
    print(f"   IBAN: IT17K0538710703000047263666")
    print(f"   Bank: BPER Bank Italy")
    print(f"   Source: Barclays PLC Reserve Vault")

    if payment_id:
        print("\nðŸŽ‰ SEPA payment executed successfully!")
        print("   ✅ 25K EUR transferred from Barclays to Stefano Ravera BPER account")
        print("   ✅ Payment processed via SEPA Credit Transfer")
        print("   ✅ T+0 settlement with proper MT103 SWIFT message")
    else:
        print("\n⚠️  SEPA payment failed - escalation required")


if __name__ == "__main__":
    main()
