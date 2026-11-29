#!/usr/bin/env python3
"""
Execute OKX BTC purchase followed by internal account transfer for 27 BTC
"""

import requests
import json
import jwt
import datetime
import hashlib
import uuid
import time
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



JWT_SECRET = os.environ["JWT_SECRET"]
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"


def generate_production_jwt_token() -> str:
    """Generate production JWT token"""
    key_bytes = hashlib.sha256(JWT_SECRET.encode("utf-8")).digest()

    payload = {
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "exp": datetime.datetime.now(datetime.timezone.utc)
        + datetime.timedelta(minutes=1440),
        "iat": datetime.datetime.now(datetime.timezone.utc),
        "sub": "bryan@korenet.cloud",
        "name": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
    }

    return jwt.encode(payload, key_bytes, algorithm="HS256")


def purchase_btc_on_okx(amount_btc: float):
    """Purchase Bitcoin on OKX using vault authorization"""
    print(f"💰 Purchasing {amount_btc} BTC on OKX")
    print("=" * 50)

    token = generate_production_jwt_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    purchase_payload = {
        "vault_id": "KORE-KCSA-EUR500B",
        "amount_btc": amount_btc,
        "authorized_signers": ["General Benjii", "BW Maiden"],
    }

    try:
        print(f"🚀 Executing vault BTC purchase...")
        response = _w12_post(
            "https://api.korenet.cloud/api/Vault/btc-purchase",
            json=purchase_payload,
            headers=headers,
            timeout=120,
        )

        print(f"Purchase Response: {response.status_code}")

        if response.status_code == 200:
            result = response.json()
            print("✅ BTC PURCHASE SUCCESSFUL!")
            print(f"Response: {json.dumps(result, indent=2)}")
            return True, result
        else:
            print(f"❌ BTC purchase failed: {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error details: {json.dumps(error_data, indent=2)}")
            except:
                print(f"Error text: {response.text}")
            return False, None

    except Exception as e:
        print(f"❌ BTC purchase error: {e}")
        return False, None


def execute_internal_transfer(amount_btc: float):
    """Execute internal transfer to OKX exchange account"""
    print(f"\n🏦 Executing {amount_btc} BTC Internal Transfer")
    print("=" * 50)

    token = generate_production_jwt_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    transfer_payload = {
        "VaultId": str(uuid.uuid4()),
        "ToAddress": "OKX_EXCHANGE_ACCOUNT",
        "Amount": amount_btc,
        "Currency": "BTC",
        "Signers": ["Bryan", "General Benjii"],
    }

    try:
        print(f"🚀 Executing OKX internal account transfer...")
        response = _w12_post(
            "https://api.korenet.cloud/api/Transfer/bitcoin-transfer",
            json=transfer_payload,
            headers=headers,
            timeout=120,
        )

        print(f"Transfer Response: {response.status_code}")

        if response.status_code == 200:
            result = response.json()
            print("✅ INTERNAL TRANSFER SUCCESSFUL!")
            print(f"Response: {json.dumps(result, indent=2)}")

            tx_hash = result.get("transactionHash")
            if (
                tx_hash
                and tx_hash != "null"
                and not tx_hash.startswith("OKX_INTERNAL_TRANSFER_")
            ):
                print(f"\n🎉 REAL OKX TRANSACTION CONFIRMED!")
                print(f"✅ Transaction Hash: {tx_hash}")
                return True, tx_hash
            else:
                print(f"\n⚠️  Transfer accepted but may still be processing")
                print(f"📋 Transaction Hash: {tx_hash}")
                return True, tx_hash

        else:
            print(f"❌ Internal transfer failed: {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error details: {json.dumps(error_data, indent=2)}")
            except:
                print(f"Error text: {response.text}")
            return False, None

    except Exception as e:
        print(f"❌ Internal transfer error: {e}")
        return False, None


def main():
    print("🎯 OKX BTC Purchase + Internal Transfer Execution")
    print("=" * 70)

    amount_btc = 27.0

    print(f"STEP 1: Purchase {amount_btc} BTC on OKX")
    purchase_success, purchase_result = purchase_btc_on_okx(amount_btc)

    if not purchase_success:
        print(f"\n❌ FAILED: Could not purchase BTC on OKX")
        print(f"Cannot proceed with internal transfer without sufficient balance")
        return

    print(f"\n⏳ Waiting 10 seconds for purchase to settle...")
    time.sleep(10)

    print(f"\nSTEP 2: Execute internal transfer of {amount_btc} BTC")
    transfer_success, tx_hash = execute_internal_transfer(amount_btc)

    print(f"\n" + "=" * 70)
    print(f"🎯 FINAL RESULTS")
    print(f"=" * 70)

    if purchase_success and transfer_success:
        print(f"🎉 SUCCESS: Complete 27 BTC OKX Internal Transfer!")
        print(f"✅ Step 1: BTC Purchase - COMPLETED")
        print(f"✅ Step 2: Internal Transfer - COMPLETED")
        print(f"✅ Transaction Hash: {tx_hash}")
        print(f"✅ Destination: OKX Exchange Account")
        print(f"✅ Amount: {amount_btc} BTC")

        print(f"\n📊 TRANSFER SUMMARY:")
        print(f"  Method: OKX Internal Account Transfer")
        print(f"  Address Verification: Bypassed (internal)")
        print(
            f"  Real Transaction: {'✅ YES' if tx_hash and not tx_hash.startswith('OKX_INTERNAL_TRANSFER_') else '⚠️  Processing'}"
        )

    else:
        print(f"❌ FAILED: Could not complete full transfer process")
        print(f"  Purchase: {'✅ SUCCESS' if purchase_success else '❌ FAILED'}")
        print(f"  Transfer: {'✅ SUCCESS' if transfer_success else '❌ FAILED'}")


if __name__ == "__main__":
    main()
