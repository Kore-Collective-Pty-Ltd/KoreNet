#!/usr/bin/env python3
"""
Analyze JWT configuration from Program.cs to understand authentication requirements
"""

import requests
import jwt
import datetime
import json
import hashlib
import base64
import os

# Prefer KORE_VAULT_ENDPOINT, fall back to legacy KORENET_API_URL, then production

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

API_BASE = (
    os.getenv("KORE_VAULT_ENDPOINT")
    or os.getenv("KORENET_API_URL")
    or "https://api.korenet.cloud/api"
)


def test_jwt_config_from_api():
    """Get JWT configuration from the test-auth endpoint"""
    print("🔍 ANALYZING JWT CONFIGURATION FROM API")
    print("=" * 50)

    try:
        response = requests.get(f"{API_BASE}/Transfer/test-auth", timeout=10)
        if response.status_code == 200:
            result = response.json()
            jwt_config = result.get("jwtConfig", {})

            print("JWT Configuration from API:")
            print(f"  Issuer: {jwt_config.get('issuer')}")
            print(f"  Audience: {jwt_config.get('audience')}")
            print(f"  Secret Key Length: {jwt_config.get('secretKeyLength')}")

            return jwt_config
        else:
            print(f"❌ Could not get JWT config: {response.status_code}")
            return None
    except Exception as e:
        print(f"❌ Error getting JWT config: {e}")
        return None


def generate_jwt_with_exact_config(jwt_config):
    """Generate JWT with exact configuration from the API"""
    if not jwt_config:
        print("❌ No JWT config available")
        return None

    jwt_secret = os.environ["JWT_SECRET"]

    expected_length = jwt_config.get("secretKeyLength", 32)
    print(f"Expected secret key length: {expected_length}")

    methods = [
        ("UTF8 -> SHA256", lambda s: hashlib.sha256(s.encode("utf-8")).digest()),
        ("Direct UTF8", lambda s: s.encode("utf-8")[:expected_length]),
        (
            "Base64 decode",
            lambda s: (
                base64.b64decode(s + "==")[:expected_length]
                if len(s) % 4 != 0
                else base64.b64decode(s)[:expected_length]
            ),
        ),
        (
            "SHA256 truncated",
            lambda s: hashlib.sha256(s.encode("utf-8")).digest()[:expected_length],
        ),
    ]

    for method_name, process_func in methods:
        try:
            key_bytes = process_func(jwt_secret)
            print(f"\nTrying {method_name}: {len(key_bytes)} bytes")

            payload = {
                "iss": jwt_config.get("issuer", "korenet.cloud"),
                "aud": jwt_config.get("audience", "api.korenet.cloud"),
                "exp": datetime.datetime.now(datetime.timezone.utc)
                + datetime.timedelta(hours=1),
                "iat": datetime.datetime.now(datetime.timezone.utc),
                "sub": "bryan@korenet.cloud",
                "email": "bryan@korenet.cloud",
                "username": "bryan@korenet.cloud",
                "role": "superadmin",
            }

            token = jwt.encode(payload, key_bytes, algorithm="HS256")

            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            }

            response = requests.get(
                "https://api.korenet.cloud/api/Transfer/test-auth",
                headers=headers,
                timeout=10,
            )

            print(f"  Test result: {response.status_code}")
            if response.status_code == 200:
                print(f"✅ SUCCESS with {method_name}!")
                result = response.json()
                print(f"  User: {result.get('user', 'unknown')}")
                return token
            elif response.text:
                print(f"  Error: {response.text[:100]}")

        except Exception as e:
            print(f"  Error with {method_name}: {e}")

    return None


def test_alternative_auth_methods():
    """Test alternative authentication methods"""
    print("\n🔐 TESTING ALTERNATIVE AUTHENTICATION METHODS")
    print("=" * 50)

    print("Testing anonymous access...")
    try:
        response = requests.get(f"{API_BASE}/Transfer/test-auth", timeout=10)
        print(f"Anonymous access: {response.status_code}")
        if response.status_code == 200:
            print("✅ Anonymous access works")
        else:
            print("❌ Anonymous access blocked")
    except Exception as e:
        print(f"Anonymous access error: {e}")

    print("\nTesting basic auth...")
    try:
        response = requests.get(
            f"{API_BASE}/Transfer/test-auth",
            auth=("bryan@korenet.cloud", "password"),
            timeout=10,
        )
        print(f"Basic auth: {response.status_code}")
    except Exception as e:
        print(f"Basic auth error: {e}")

    print("\nTesting API key header...")
    headers = {"X-API-Key": "KoreNet-API-Key", "X-KoreNet-Client": "production-client"}
    try:
        response = requests.get(
            f"{API_BASE}/Transfer/test-auth", headers=headers, timeout=10
        )
        print(f"API key header: {response.status_code}")
    except Exception as e:
        print(f"API key header error: {e}")


if __name__ == "__main__":
    print("🔧 JWT AUTHENTICATION ANALYSIS")
    print("=" * 60)

    jwt_config = test_jwt_config_from_api()

    if jwt_config:
        working_token = generate_jwt_with_exact_config(jwt_config)
        if working_token:
            print(f"\n✅ Found working JWT token!")
            print("Now testing crypto transfer with working token...")

            headers = {
                "Authorization": f"Bearer {working_token}",
                "Content-Type": "application/json",
            }

            payload = {
                "fromVaultId": "LIQUIDITY-BRIDGE",
                "toAddress": "bc1qch4fs6mf7gex3cu7p4yd57mgc923e86t9d20f7",
                "amount": 0.001,
                "currency": "BTC",
                "signers": ["Bryan Wayne Maiden", "General Benjii"],
                "purpose": "Test transfer with working JWT",
            }

            try:
                response = _w12_post(
                    f"{API_BASE}/Transfer/crypto-transfer",
                    json=payload,
                    headers=headers,
                    timeout=30,
                )
                print(f"Crypto transfer test: {response.status_code}")
                print(f"Response: {response.text}")
            except Exception as e:
                print(f"Crypto transfer error: {e}")
        else:
            print("\n❌ Could not find working JWT configuration")

    test_alternative_auth_methods()
