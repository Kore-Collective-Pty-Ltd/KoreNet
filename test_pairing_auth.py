#!/usr/bin/env python3

"""

Test script to verify Capitec pairing endpoints with proper JWT authentication

"""


import jwt

import requests

import json

from datetime import datetime, timedelta, timezone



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

def test_new_token():
    """Test the new production token provided by user"""

    token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3NTUzNzI0MjEsImlhdCI6MTc1NTI4NjAyMSwic3ViIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsIm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwidXNlcm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwicm9sZSI6InN1cGVyYWRtaW4iLCJwZXJtaXNzaW9ucyI6WyJ2YXVsdDpjcmVhdGUiLCJ2YXVsdDpyZWFkIiwidmF1bHQ6dXBkYXRlIiwidmF1bHQ6ZGVsZXRlIiwidHJhbnNmZXI6ZXhlY3V0ZSIsInRyYW5zZmVyOnJlYWQiLCJ0cmFuc2ZlcjphcHByb3ZlIiwiYmxvY2tjaGFpbjphY2Nlc3MiLCJibG9ja2NoYWluOm1haW5uZXQiLCJibG9ja2NoYWluOnByb2R1Y3Rpb24iLCJhZG1pbjphY2Nlc3MiLCJ2YXVsdF9hZG1pbjphY2Nlc3MiXSwidmF1bHRfYWNjZXNzIjpbIioiXSwiYmxvY2tjaGFpbl9tb2RlIjoiUFJPRFVDVElPTiJ9.jwwn76cTcQQbZk_SYvgUBMIneeip6w444NbYzQnZgfs"

    return token


def generate_test_jwt():
    """Generate a test JWT token using the server's expected configuration"""

    secret_key = "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"

    payload = {
        "sub": "bryan@korenet.cloud",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": datetime.now(timezone.utc) + timedelta(hours=1),
        "iat": datetime.now(timezone.utc),
        "name": "Bryan Maiden",
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
    }

    token = jwt.encode(payload, secret_key, algorithm="HS256")

    return token


def test_pairing_endpoints():
    """Test the Capitec pairing endpoints with proper authentication"""

    print("🔐 Testing new production JWT token...")

    token = test_new_token()

    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    api_base_url = "https://api.korenet.cloud/api"

    print(f"🧪 Testing pairing endpoints at {api_base_url}")

    print("\n🏦 Testing bank account pairing endpoint...")

    bank_pairing_payload = {
        "vaultId": "550e8400-e29b-41d4-a716-446655440000",
        "bankAccountId": "1053597150",
        "bankName": "Capitec Business",
        "swiftCode": "CABLZAJJ",
        "accountNumber": "1053597150",
        "branchCode": "470010",
        "accountHolder": "KORE COLLECTIVE (PTY)LTD",
        "accountType": "business",
    }

    try:

        response = _w12_post(
            f"{api_base_url}/api/transfer/pair-bank-account",
            json=bank_pairing_payload,
            headers=headers,
            timeout=30,
        )

        print(f"   Status: {response.status_code}")

        print(f"   Headers: {dict(response.headers)}")

        print(f"   Body: {response.text}")

        if response.status_code == 200:

            print("✅ Bank account pairing endpoint is working!")

        elif response.status_code == 401:

            print("❌ Authentication still failing")

        elif response.status_code == 404:

            print("❌ Endpoint not found")

        else:

            print(f"⚠️ Unexpected response: {response.status_code}")

    except Exception as e:

        print(f"❌ Request failed: {e}")

    print("\n💳 Testing card pairing endpoint...")

    card_pairing_payload = {
        "cardNumber": "4916000013075456",
        "expiryDate": "12/27",
        "cvv": "123",
        "cardholderName": "KORE COLLECTIVE (PTY)LTD",
        "cardType": "visa",
        "vaultLinked": True,
        "spendingEnabled": True,
    }

    try:

        response = _w12_post(
            f"{api_base_url}/api/vault/KV-MASTER-EUR-500B/pair-existing-card",
            json=card_pairing_payload,
            headers=headers,
            timeout=30,
        )

        print(f"   Status: {response.status_code}")

        print(f"   Headers: {dict(response.headers)}")

        print(f"   Body: {response.text}")

        if response.status_code == 200:

            print("✅ Card pairing endpoint is working!")

        elif response.status_code == 401:

            print("❌ Authentication still failing")

        elif response.status_code == 404:

            print("❌ Endpoint not found")

        else:

            print(f"⚠️ Unexpected response: {response.status_code}")

    except Exception as e:

        print(f"❌ Request failed: {e}")


if __name__ == "__main__":

    print("🚀 KoreNet Pairing Authentication Test")

    print("=" * 50)

    test_pairing_endpoints()
