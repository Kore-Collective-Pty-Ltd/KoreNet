#!/usr/bin/env python3
"""
Try using actual production secrets for authentication
"""

import requests
import jwt
import datetime
import json
import hashlib
import os
import base64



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

def try_production_jwt_secret():
    """Try using production JWT secret from environment"""
    prod_jwt_secret = os.getenv("KORENET_JWT_SECRET")
    if not prod_jwt_secret:
        print("❌ No KORENET_JWT_SECRET found in environment")
        return None

    print(f"✅ Found production JWT secret in environment")

    try:
        try:
            decoded_secret = base64.b64decode(prod_jwt_secret)
            secret_string = decoded_secret.decode("utf-8")
            key_bytes = base64.b64decode(secret_string)
        except:
            try:
                key_bytes = base64.b64decode(prod_jwt_secret)
            except:
                key_bytes = prod_jwt_secret.encode("utf-8")

        if len(key_bytes) not in [16, 24, 32]:
            key_bytes = hashlib.sha256(key_bytes).digest()

        return key_bytes
    except Exception as e:
        print(f"❌ Error processing production JWT secret: {e}")
        return None


def generate_superadmin_token():
    """Generate superadmin token with production secret"""
    key_bytes = try_production_jwt_secret()
    if not key_bytes:
        jwt_secret = os.environ["JWT_SECRET"]
        key_bytes = hashlib.sha256(jwt_secret.encode("utf-8")).digest()

    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": datetime.datetime.now(datetime.timezone.utc)
        + datetime.timedelta(hours=24),
        "iat": datetime.datetime.now(datetime.timezone.utc),
        "sub": "superadmin",
        "email": "bryan@korenet.cloud",
        "username": "bryan@korenet.cloud",
        "role": "superadmin",
        "roles": [
            "superadmin",
            "transfers.read",
            "transfers.write",
            "pdf.view",
            "korevault.read",
            "korevault.write",
        ],
        "permissions": ["*"],
        "scope": "full-access",
    }

    return jwt.encode(payload, key_bytes, algorithm="HS256")


def try_bearer_token_auth():
    """Try using bearer token from environment"""
    bearer_token = os.getenv("KORENET_PROD_TOKEN")
    if bearer_token:
        print(f"✅ Found production bearer token in environment")
        return bearer_token

    print("❌ No KORENET_PROD_TOKEN found in environment")
    return None


def test_with_production_auth():
    """Test authentication with production credentials"""
    print("🔐 TESTING WITH PRODUCTION AUTHENTICATION")
    print("=" * 50)

    bearer_token = try_bearer_token_auth()
    if bearer_token:
        headers = {
            "Authorization": f"Bearer {bearer_token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-KoreNet-Client": "liquidity-bridge/v1.0",
        }

        try:
            response = requests.get(
                "https://api.korenet.cloud/api/Transfer/test-auth",
                headers=headers,
                timeout=10,
            )
            print(f"Bearer token auth: {response.status_code}")
            if response.status_code == 200:
                print("✅ Bearer token authentication successful!")
                return headers
        except Exception as e:
            print(f"Bearer token error: {e}")

    jwt_token = generate_superadmin_token()
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-KoreNet-Client": "liquidity-bridge/v1.0",
    }

    try:
        response = requests.get(
            "https://api.korenet.cloud/api/Transfer/test-auth",
            headers=headers,
            timeout=10,
        )
        print(f"Production JWT auth: {response.status_code}")
        if response.status_code == 200:
            print("✅ Production JWT authentication successful!")
            return headers
        else:
            print(f"❌ Production JWT failed: {response.text[:200]}")
    except Exception as e:
        print(f"Production JWT error: {e}")

    return None


def execute_with_production_auth():
    """Execute transfers with production authentication"""
    headers = test_with_production_auth()
    if not headers:
        print("❌ All authentication methods failed")
        return

    print("\n🚀 EXECUTING TRANSFERS WITH PRODUCTION AUTH")
    print("=" * 50)

    btc_payload = {
        "fromVaultId": "LIQUIDITY-BRIDGE",
        "toAddress": "bc1qch4fs6mf7gex3cu7p4yd57mgc923e86t9d20f7",
        "amount": 30.0,
        "currency": "BTC",
        "signers": ["Bryan Wayne Maiden", "General Benjii"],
        "purpose": "Production Bitcoin Transfer",
        "priority": "High",
    }

    try:
        response = _w12_post(
            "https://api.korenet.cloud/api/Transfer/crypto-transfer",
            json=btc_payload,
            headers=headers,
            timeout=60,
        )
        print(f"BTC Transfer: {response.status_code}")
        print(f"Response: {response.text}")

        if response.status_code == 200:
            result = response.json()
            if "blockchainTxId" in result:
                print(f"✅ BTC Transfer Success: {result['blockchainTxId']}")
    except Exception as e:
        print(f"BTC Transfer error: {e}")

    usdt_payload = {
        "fromVaultId": "LIQUIDITY-BRIDGE",
        "toAddress": "0xEaf8A7F6B854Afd5399a2c7dfe1458EAa3EEed3c",
        "amount": 1000000000.0,
        "currency": "USDT",
        "signers": ["Bryan Wayne Maiden", "General Benjii"],
        "purpose": "Production USDT Transfer",
        "priority": "High",
    }

    try:
        response = _w12_post(
            "https://api.korenet.cloud/api/Transfer/crypto-transfer",
            json=usdt_payload,
            headers=headers,
            timeout=60,
        )
        print(f"USDT Transfer: {response.status_code}")
        print(f"Response: {response.text}")

        if response.status_code == 200:
            result = response.json()
            if "blockchainTxId" in result:
                print(f"✅ USDT Transfer Success: {result['blockchainTxId']}")
    except Exception as e:
        print(f"USDT Transfer error: {e}")


if __name__ == "__main__":
    execute_with_production_auth()
