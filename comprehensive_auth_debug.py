#!/usr/bin/env python3
"""
Comprehensive Authentication Debug for Vale-Wise Bridge
Test JWT token validation against specific authorization policies
"""

import requests
import json
import jwt
import datetime
from requests.exceptions import RequestException

import os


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

_jwt_secret = os.getenv("JWT_SECRET")
if not _jwt_secret:
    raise RuntimeError(
        "Production enforcement: JWT_SECRET environment variable is required. "
        "No hardcoded secrets allowed in production."
    )
JWT_SECRET = _jwt_secret
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"


def generate_comprehensive_jwt_token():
    """Generate JWT token with all possible claims for debugging"""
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


def test_authorization_policies():
    """Test JWT token against specific authorization policies"""
    print("🔍 Comprehensive Authentication Debug")
    print("=" * 60)

    token = generate_comprehensive_jwt_token()
    print(f"Generated JWT token: {token[:50]}...")

    try:
        decoded = jwt.decode(token, options={"verify_signature": False})
        print(f"\n📋 Token Claims:")
        print(f"  Issuer: {decoded.get('iss')}")
        print(f"  Audience: {decoded.get('aud')}")
        print(f"  Subject: {decoded.get('sub')}")
        print(f"  Role: {decoded.get('role')}")
        print(f"  Roles: {decoded.get('roles')}")
        print(f"  Permissions: {decoded.get('permissions')}")
    except Exception as e:
        print(f"❌ Token decode error: {e}")
        return False

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "auth-debug/v1.0",
    }

    test_endpoints = [
        ("Health Check", "GET", "https://api.korenet.cloud/health", "No auth required"),
        ("API Info", "GET", "https://api.korenet.cloud/api/info", "No auth required"),
        (
            "Transfer Status",
            "GET",
            "https://api.korenet.cloud/api/transfer/status/test",
            "TransfersRead policy",
        ),
        (
            "Wise GBP Transfer",
            "POST",
            "https://api.korenet.cloud/api/transfer/wise-gbp",
            "Default [Authorize]",
        ),
    ]

    for name, method, url, policy in test_endpoints:
        try:
            print(f"\n🔄 Testing {name} ({policy})")
            print(f"   {method} {url}")

            if method == "GET":
                response = requests.get(url, headers=headers, timeout=15)
            else:
                payload = {
                    "accountHolder": "Auth Debug Test",
                    "currency": "GBP",
                    "amount": 1.00,
                    "reference": "Auth Debug",
                    "sourceBridge": "vale",
                    "payoutRoute": "boc->wise-gbp",
                    "sortCode": "040075",
                    "accountNumber": "12345678",
                    "dryRun": False,
                    "approvedExecution": True,
                    "signers": [
                        "General Benjii",
                        "BW Maiden",
                        "settlement.executor@korenet.vip",
                    ],
                }
                response = _w12_post(url, json=payload, headers=headers, timeout=15)

            print(f"   📡 Status: {response.status_code}")

            if response.status_code == 200:
                print(f"   ✅ SUCCESS - Authorization working")
            elif response.status_code == 401:
                print(f"   ❌ AUTHENTICATION FAILED")
                print(f"   Response: {response.text[:200]}...")

                if "signature key was not found" in response.text:
                    print(f"   🔍 JWT signature validation failed")
                elif "invalid_token" in response.text:
                    print(f"   🔍 Token format or claims invalid")
                elif "insufficient_scope" in response.text:
                    print(f"   🔍 Missing required roles/permissions")

            elif response.status_code == 403:
                print(
                    f"   ❌ AUTHORIZATION FAILED - Token valid but insufficient permissions"
                )
            else:
                print(f"   ⚠️  Unexpected status: {response.text[:100]}...")

        except RequestException as e:
            print(f"   ⚠️  Connection error: {str(e)[:100]}...")

    return True


def test_jwt_signature_validation():
    """Test JWT signature validation specifically"""
    print(f"\n🔐 JWT Signature Validation Test")
    print("=" * 50)

    secrets_to_test = [
        ("Raw Secret", JWT_SECRET),
        ("SHA256 Hash", None),  # Will compute SHA256
        ("Base64 Encoded", None),  # Will encode to base64
    ]

    for secret_name, secret_value in secrets_to_test:
        try:
            print(f"\n🔄 Testing {secret_name}")

            if secret_name == "SHA256 Hash":
                import hashlib

                secret_bytes = hashlib.sha256(JWT_SECRET.encode("utf-8")).digest()
                test_secret = secret_bytes
            elif secret_name == "Base64 Encoded":
                import base64

                test_secret = base64.b64encode(JWT_SECRET.encode("utf-8")).decode(
                    "utf-8"
                )
            else:
                test_secret = secret_value

            payload = {
                "iss": JWT_ISSUER,
                "aud": JWT_AUDIENCE,
                "exp": datetime.datetime.now(datetime.timezone.utc)
                + datetime.timedelta(minutes=60),
                "iat": datetime.datetime.now(datetime.timezone.utc),
                "sub": "bryan@korenet.cloud",
                "role": "superadmin",
                "roles": ["transfers.read", "transfers.write"],
            }

            if secret_name == "SHA256 Hash":
                test_token = jwt.encode(payload, test_secret, algorithm="HS256")
            else:
                test_token = jwt.encode(payload, test_secret, algorithm="HS256")

            print(f"   Generated token: {test_token[:50]}...")

            headers = {
                "Authorization": f"Bearer {test_token}",
                "Content-Type": "application/json",
            }

            response = requests.get(
                "https://api.korenet.cloud/api/info", headers=headers, timeout=10
            )

            print(f"   📡 Status: {response.status_code}")

            if response.status_code == 200:
                print(f"   ✅ {secret_name} signature validation successful")
            else:
                print(f"   ❌ {secret_name} signature validation failed")

        except Exception as e:
            print(f"   ❌ Error testing {secret_name}: {str(e)[:100]}...")


def main():
    """Main debug function"""
    print("🚀 Comprehensive Vale-Wise Bridge Authentication Debug")
    print("🎯 Testing JWT Token Validation and Authorization Policies")
    print()

    auth_ok = test_authorization_policies()

    sig_ok = test_jwt_signature_validation()

    print(f"\n🏁 Debug Results:")
    print(f"Authorization Policies: {'✅ TESTED' if auth_ok else '❌ FAILED'}")
    print(f"JWT Signature Validation: {'✅ TESTED' if sig_ok else '❌ FAILED'}")

    print(f"\n💡 Next Steps:")
    print(f"1. Check JWT secret configuration in Program.cs")
    print(f"2. Verify authorization policy requirements")
    print(f"3. Test with different token claim structures")
    print(f"4. Check for middleware authentication issues")


if __name__ == "__main__":
    main()
