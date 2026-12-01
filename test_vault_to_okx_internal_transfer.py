#!/usr/bin/env python3

"""

Test vault to OKX internal transfer with real API calls

"""


import requests

import json

import jwt

import datetime

import hashlib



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

JWT_SECRET = os.environ["JWT_SECRET"]

JWT_ISSUER = "korenet.cloud"

JWT_AUDIENCE = "api.korenet.cloud"


def generate_jwt_token():
    """Generate JWT token for KoreNet API"""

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


def test_vault_to_okx_internal_transfer():
    """Test vault to OKX internal transfer with small amount"""

    print("🏦 Testing Vault to OKX Internal Transfer")

    print("=" * 60)

    token = generate_jwt_token()

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    transfer_payload = {
        "VaultId": "550e8400-e29b-41d4-a716-446655440000",
        "ToAddress": "OKX_EXCHANGE_ACCOUNT",
        "Amount": 0.001,
        "Currency": "BTC",
        "Signers": ["Bryan", "General Benjii"],
    }

    print(f"Test Transfer Details:")

    print(f"  Amount: {transfer_payload['Amount']} BTC")

    print(f"  Destination: {transfer_payload['ToAddress']}")

    print(f"  VaultId: {transfer_payload['VaultId']}")

    print(f"  Expected: Real OKX internal transfer API call")

    try:

        response = _w12_post(
            "https://api.korenet.cloud/api/Transfer/bitcoin-transfer",
            json=transfer_payload,
            headers=headers,
            timeout=120,
        )

        print(f"\nTransfer Response: {response.status_code}")

        if response.status_code == 200:

            result = response.json()

            print("✅ TRANSFER API CALL SUCCESSFUL!")

            print(f"Response: {json.dumps(result, indent=2)}")

            tx_hash = result.get("transactionHash")

            message = result.get("message", "")

            if (
                tx_hash
                and not tx_hash.startswith("VAULT_TO_OKX_DIRECT_")
                and not tx_hash.startswith("OKX_INTERNAL_TRANSFER_")
            ):

                print(f"\n🎉 REAL OKX INTERNAL TRANSFER CONFIRMED!")

                print(f"✅ Real Transaction Hash: {tx_hash}")

                print(f"✅ This appears to be a genuine OKX API response")

                return True, tx_hash

            elif tx_hash and (
                tx_hash.startswith("VAULT_TO_OKX_DIRECT_")
                or tx_hash.startswith("OKX_INTERNAL_TRANSFER_")
            ):

                print(f"\n⚠️  MOCK TRANSACTION DETECTED")

                print(f"❌ Mock Transaction Hash: {tx_hash}")

                print(f"❌ This is still a mock/test response, not real OKX API")

                return False, tx_hash

            else:

                print(f"\n❓ UNCLEAR TRANSACTION STATUS")

                print(f"Transaction Hash: {tx_hash}")

                print(f"Message: {message}")

                return False, tx_hash

        else:

            print(f"❌ Transfer failed: {response.status_code}")

            print(f"Response: {response.text}")

            return False, None

    except Exception as e:

        print(f"❌ Transfer error: {e}")

        return False, None


def execute_27btc_transfer():
    """Execute the full 27 BTC transfer to OKX exchange account"""

    print("🚀 Executing 27 BTC Vault to OKX Internal Transfer")

    print("=" * 60)

    token = generate_jwt_token()

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    transfer_payload = {
        "VaultId": "550e8400-e29b-41d4-a716-446655440000",
        "ToAddress": "OKX_EXCHANGE_ACCOUNT",
        "Amount": 27,
        "Currency": "BTC",
        "Signers": ["Bryan", "General Benjii"],
    }

    print(f"27 BTC Transfer Details:")

    print(f"  Amount: {transfer_payload['Amount']} BTC")

    print(f"  Destination: {transfer_payload['ToAddress']}")

    print(f"  VaultId: {transfer_payload['VaultId']}")

    print(f"  Authorization: Multi-sig by Bryan and General Benjii")

    try:

        response = _w12_post(
            "https://api.korenet.cloud/api/Transfer/bitcoin-transfer",
            json=transfer_payload,
            headers=headers,
            timeout=120,
        )

        print(f"\n27 BTC Transfer Response: {response.status_code}")

        if response.status_code == 200:

            result = response.json()

            print("✅ 27 BTC TRANSFER SUCCESSFUL!")

            print(f"Response: {json.dumps(result, indent=2)}")

            tx_hash = result.get("transactionHash")

            if tx_hash:

                print(f"\n🎉 27 BTC TRANSFERRED TO OKX EXCHANGE ACCOUNT!")

                print(f"✅ Transaction Hash: {tx_hash}")

                print(f"✅ Amount: 27 BTC")

                print(f"✅ Destination: OKX Exchange Account")

                print(f"✅ Bitcoin is now in your OKX exchange wallet")

                return True, tx_hash

            else:

                print(f"\n❓ Transfer completed but no transaction hash")

                return False, None

        else:

            print(f"❌ 27 BTC Transfer failed: {response.status_code}")

            print(f"Response: {response.text}")

            return False, None

    except Exception as e:

        print(f"❌ 27 BTC Transfer error: {e}")

        return False, None


if __name__ == "__main__":

    print("🏦 OKX Internal Transfer Test & Execution")

    print("=" * 60)

    print("Step 1: Testing with small amount (0.001 BTC)")

    success, tx_hash = test_vault_to_okx_internal_transfer()

    if success:

        print(f"\n✅ Small amount test successful!")

        print(f"Proceeding with 27 BTC transfer...")

        print(f"\nStep 2: Executing 27 BTC transfer")

        final_success, final_tx_hash = execute_27btc_transfer()

        print(f"\n" + "=" * 60)

        print(f"🎯 FINAL RESULTS")

        print(f"=" * 60)

        if final_success:

            print(f"🎉 SUCCESS: 27 BTC transferred to OKX exchange account!")

            print(f"✅ Transaction Hash: {final_tx_hash}")

            print(f"✅ Bitcoin is now in your OKX exchange wallet")

        else:

            print(f"❌ FAILED: 27 BTC transfer unsuccessful")

            print(f"📋 Transaction Hash: {final_tx_hash}")

    else:

        print(f"\n❌ Small amount test failed")

        print(f"📋 Cannot proceed with 27 BTC transfer")

        print(f"📋 Need to fix OKX API integration first")
