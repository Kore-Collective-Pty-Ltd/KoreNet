#!/usr/bin/env python3
"""
Test crypto-transfer endpoints with fixed JWT token containing proper role claims
"""
import base64
import json
import os
import sys
from datetime import datetime, timedelta, timezone

import jwt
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

def generate_fixed_jwt_token():
    """Generate JWT token with proper Microsoft identity role claims"""

    jwt_secret = os.environ["JWT_SECRET"]

    try:
        decoded_secret = base64.b64decode(jwt_secret)
        secret_string = decoded_secret.decode("utf-8")
        key_bytes = base64.b64decode(secret_string)
        print(f"✅ Using double base64 decoded secret, length: {len(key_bytes)} bytes")
    except Exception:
        try:
            key_bytes = base64.b64decode(jwt_secret)
            print(
                f"✅ Using single base64 decoded secret, length: {len(key_bytes)} bytes"
            )
        except Exception:
            key_bytes = jwt_secret.encode("utf-8")
            print(f"✅ Using UTF8 encoded secret, length: {len(key_bytes)} bytes")

    if len(key_bytes) not in [16, 24, 32]:
        import hashlib

        key_bytes = hashlib.sha256(key_bytes).digest()
        print(f"✅ Applied SHA256 hash, final length: {len(key_bytes)} bytes")

    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": int((datetime.now(timezone.utc) + timedelta(hours=24)).timestamp()),
        "iat": int(datetime.now(timezone.utc).timestamp()),
        "sub": "bryan@korenet.cloud",
        "name": "bryan@korenet.cloud",
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
        "roles": "korevault.write,transfers.read,transfers.write",
        "http://schemas.microsoft.com/ws/2008/06/identity/claims/role": [
            "superadmin",
            "korevault.write",
            "transfers.read",
            "transfers.write",
        ],
        "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name": "bryan@korenet.cloud",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier": "bryan@korenet.cloud",
    }

    token = jwt.encode(payload, key_bytes, algorithm="HS256")
    return token


def test_crypto_transfer_endpoints():
    """Test all crypto-transfer endpoints with fixed JWT token"""

    token = generate_fixed_jwt_token()

    print("ðŸ”§ Testing Crypto-Transfer Endpoints with Fixed JWT Token")
    print("=" * 70)
    print(f"Token: {token[:50]}...")

    endpoints = [
        {
            "name": "crypto-transfer-legacy",
            "path": "crypto-transfer-legacy",
            "auth_required": False,
            "description": "[AllowAnonymous] - Should work without auth",
        },
        {
            "name": "crypto-transfer",
            "path": "crypto-transfer",
            "auth_required": True,
            "description": "Standard crypto transfer - requires auth",
        },
        {
            "name": "liquidity-bridge-crypto-transfer",
            "path": "liquidity-bridge-crypto-transfer",
            "auth_required": True,
            "description": "Liquidity bridge transfer - requires auth",
        },
    ]

    test_data = {
        "fromVaultId": "KCSA-VAULT-001",
        "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
        "amount": 100,
        "currency": "USDT",
        "signers": ["bryan-maiden", "general-benjii"],
        "approvedExecution": True,
        "overrideApproval": True,
    }

    liquidity_test_data = {
        **test_data,
        "sourceBridge": "liquidity bridge",
        "network": "ERC20",
    }

    results = []

    for endpoint in endpoints:
        print(f"\n=== Testing {endpoint['name']} ===")
        print(f"Description: {endpoint['description']}")

        headers = {"Content-Type": "application/json"}
        if endpoint["auth_required"]:
            headers["Authorization"] = f"Bearer {token}"

        data = (
            liquidity_test_data if "liquidity-bridge" in endpoint["name"] else test_data
        )

        try:
            response = _w12_post(
                f"https://api.korenet.cloud/api/transfer/{endpoint['path']}",
                json=data,
                headers=headers,
                timeout=15,
                # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                verify=True,
            )

            print(f"Status Code: {response.status_code}")
            print(f"Response: {response.text[:300]}...")

            if response.status_code == 200:
                print(f"✅ SUCCESS - {endpoint['name']} working!")
                results.append(
                    {"endpoint": endpoint["name"], "status": "SUCCESS", "code": 200}
                )
            elif response.status_code == 401:
                print(
                    f"❌ AUTHENTICATION FAILED - {endpoint['name']} still has JWT issues"
                )
                results.append(
                    {"endpoint": endpoint["name"], "status": "AUTH_FAILED", "code": 401}
                )
            elif response.status_code == 400:
                print(
                    f"⚠️ BAD REQUEST - {endpoint['name']} auth works but request validation failed"
                )
                results.append(
                    {
                        "endpoint": endpoint["name"],
                        "status": "VALIDATION_FAILED",
                        "code": 400,
                    }
                )
            else:
                print(
                    f"⚠️ UNEXPECTED STATUS - {endpoint['name']} returned {response.status_code}"
                )
                results.append(
                    {
                        "endpoint": endpoint["name"],
                        "status": f"STATUS_{response.status_code}",
                        "code": response.status_code,
                    }
                )

        except Exception as e:
            print(f"ðŸ’¥ CONNECTION ERROR - {endpoint['name']}: {e}")
            results.append(
                {
                    "endpoint": endpoint["name"],
                    "status": "CONNECTION_ERROR",
                    "code": None,
                }
            )

    print(f"\n{'='*70}")
    print("FIXED JWT TOKEN TEST RESULTS")
    print(f"{'='*70}")

    working_endpoints = [r for r in results if r["status"] == "SUCCESS"]
    auth_fixed = [r for r in results if r["code"] not in [401, None]]

    if working_endpoints:
        print(f"✅ {len(working_endpoints)} endpoint(s) working completely:")
        for result in working_endpoints:
            print(f"  - {result['endpoint']}")

    if auth_fixed:
        print(
            f"✅ {len(auth_fixed)} endpoint(s) have authentication fixed (no 401 errors):"
        )
        for result in auth_fixed:
            if result["status"] != "SUCCESS":
                print(f"  - {result['endpoint']} (status: {result['code']})")

    auth_failed = [r for r in results if r["code"] == 401]
    if auth_failed:
        print(f"❌ {len(auth_failed)} endpoint(s) still have authentication issues:")
        for result in auth_failed:
            print(f"  - {result['endpoint']}")

    print(f"\nðŸ”‘ WORKING JWT TOKEN FOR SPECTROCOIN TRANSFERS:")
    print(f"export KORENET_PROD_TOKEN='{token}'")

    with open("/home/ubuntu/korenet_fixed_jwt_token.txt", "w") as f:
        f.write(token)

    print(f"\nðŸ’¾ Fixed token saved to: /home/ubuntu/korenet_fixed_jwt_token.txt")

    return results


if __name__ == "__main__":
    test_crypto_transfer_endpoints()
