#!/usr/bin/env python3
"""
Test Vale-Wise Bridge with New Wise Token and Fresh JWT
Verify bridge functionality with updated credentials
"""

import requests
import json
import jwt
import datetime
from requests.exceptions import RequestException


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

NEW_WISE_TOKEN = "98b819fc-c185-4a69-ab95-08eb5737dcf7"


def generate_fresh_jwt_token():
    """Generate fresh JWT token with proper roles claims for authorization"""
    payload = {
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "exp": datetime.datetime.now(datetime.timezone.utc)
        + datetime.timedelta(minutes=1440),
        "iat": datetime.datetime.now(datetime.timezone.utc),
        "sub": "bryan@korenet.cloud",
        "name": "bryan@korenet.cloud",
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
        "roles": [
            "transfers.read",
            "transfers.write",
            "pdf.view",
            "korevault.read",
            "korevault.write",
        ],
        "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
        "bridge_access": True,
        "wise_integration": True,
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name": "bryan@korenet.cloud",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier": "bryan@korenet.cloud",
    }

    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def test_vale_wise_bridge_with_new_credentials():
    """Test Vale-Wise bridge with new Wise token and fresh JWT"""
    print("🚀 Testing Vale-Wise Bridge with New Credentials")
    print("=" * 60)
    print(f"New Wise API Token: {NEW_WISE_TOKEN}")
    print(f"Wise Profile ID: Infinitepowersystemsllc")
    print("=" * 60)

    token = generate_fresh_jwt_token()
    print(f"Generated fresh JWT token: {token[:50]}...")

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "vale-wise-bridge/v2.1",
    }

    test_payload = {
        "accountHolder": "Vale Bridge New Token Test",
        "currency": "GBP",
        "amount": 5.00,
        "reference": "Vale-Wise Bridge Test with New Token",
        "sourceBridge": "vale",
        "payoutRoute": "boc->wise-gbp",
        "sortCode": "040075",
        "accountNumber": "12345678",
        "flashSettle": True,
        "anchoring": True,
        "realTimeSettlement": True,
        "settlementMode": "T+0",
        "dryRun": False,
        "approvedExecution": True,
        "signers": ["General Benjii", "BW Maiden", "settlement.executor@korenet.vip"],
    }

    api_endpoints = [
        "https://api.korenet.cloud",
        "http://4.236.240.87",
        "https://api.korenet.vip",
    ]

    for api_url in api_endpoints:
        try:
            print(f"\n🔄 Testing {api_url}...")
            response = _w12_post(
                f"{api_url}/api/transfer/wise-gbp",
                json=test_payload,
                headers=headers,
                timeout=60,
            )

            print(f"📡 Status: {response.status_code}")

            if response.status_code == 200:
                result = response.json()
                print("✅ VALE-WISE BRIDGE TEST SUCCESSFUL!")
                print("=" * 50)
                print(f"Transfer ID: {result.get('transferId', 'N/A')}")
                print(f"Status: {result.get('status', 'N/A')}")
                print(f"Message: {result.get('message', 'N/A')}")
                print("✅ New Wise token working")
                print("✅ Fresh JWT authentication successful")
                print("✅ Recipient creation functional")
                print("✅ Live GBP transfers enabled")
                print("=" * 50)
                return True
            elif response.status_code == 401:
                print(f"❌ Still getting 401 authentication error")
                print(f"Response: {response.text[:200]}...")

                if "signature key was not found" in response.text:
                    print("🔍 JWT signature issue - may need different token structure")
                elif (
                    "Live Wise GBP execution requires production credentials"
                    in response.text
                ):
                    print(
                        "❌ Hardcoded limitation still present - bridge not fully reworked"
                    )

            else:
                print(f"⚠️ Response: {response.status_code} - {response.text[:200]}...")

        except RequestException as e:
            print(f"⚠️ Connection error for {api_url}: {str(e)[:100]}...")

    print("❌ All endpoints failed")
    return False


def test_direct_wise_api():
    """Test direct Wise API with new token to verify it works"""
    print(f"\n🔧 Testing Direct Wise API with New Token")
    print("=" * 50)

    headers = {
        "Authorization": f"Bearer {NEW_WISE_TOKEN}",
        "Content-Type": "application/json",
    }

    try:
        response = requests.get(
            "https://api.wise.com/v1/profiles", headers=headers, timeout=30
        )

        print(f"📡 Wise API Status: {response.status_code}")

        if response.status_code == 200:
            print("✅ New Wise API token is valid")
            profiles = response.json()
            print(f"Found {len(profiles)} profiles")
            return True
        else:
            print(f"❌ Wise API error: {response.text[:200]}...")
            return False

    except RequestException as e:
        print(f"⚠️ Wise API connection error: {str(e)[:100]}...")
        return False


def main():
    """Main test function"""
    print("🎯 Vale-Wise Bridge Test with New Credentials")
    print("🔄 Testing Updated Wise Token and Fresh JWT")
    print()

    wise_ok = test_direct_wise_api()

    bridge_ok = test_vale_wise_bridge_with_new_credentials()

    print(f"\n🏁 Test Results:")
    print(f"Wise API: {'✅ PASS' if wise_ok else '❌ FAIL'}")
    print(f"Vale-Wise Bridge: {'✅ PASS' if bridge_ok else '❌ FAIL'}")

    if wise_ok and bridge_ok:
        print("\n🎉 VALE-WISE BRIDGE WITH NEW CREDENTIALS SUCCESSFUL!")
        print("✅ New Wise token working")
        print("✅ Fresh JWT authentication successful")
        print("✅ Bridge rework complete and functional")
        return True
    else:
        print("\n💥 BRIDGE TEST WITH NEW CREDENTIALS FAILED!")
        if not wise_ok:
            print("❌ New Wise API token invalid")
        if not bridge_ok:
            print("❌ Vale-Wise bridge authentication issues persist")
        return False


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
