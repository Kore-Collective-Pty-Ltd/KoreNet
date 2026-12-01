#!/usr/bin/env python3
"""
Test crypto-transfer endpoints to investigate 401 authorization errors
"""
import json
import os
import sys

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

def test_crypto_transfer_endpoint(endpoint_path, use_auth=False):
    """Test a specific crypto-transfer endpoint"""

    print(f"\n=== Testing {endpoint_path} ===")

    test_data = {
        "fromVaultId": "test-vault-id",
        "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
        "amount": 100,
        "currency": "USDT",
        "signers": ["bryan-maiden", "general-benjii"],
        "approvedExecution": True,
        "overrideApproval": True,
    }

    headers = {"Content-Type": "application/json"}

    if use_auth:
        jwt_token = os.getenv("KORENET_PROD_TOKEN")
        if jwt_token:
            clean_token = (
                jwt_token.strip().split("\n")[-1]
                if "\n" in jwt_token
                else jwt_token.strip()
            )
            headers["Authorization"] = f"Bearer {clean_token}"
            print(f"Using JWT token: {clean_token[:50]}...")
        else:
            print("No JWT token found in environment")

    try:
        url = f"https://api.korenet.cloud/api/transfer/{endpoint_path}"
        print(f"URL: {url}")
        print(f"Headers: {headers}")
        print(f"Data: {json.dumps(test_data, indent=2)}")

        response = _w12_post(
            url,
            json=test_data,
            headers=headers,
            timeout=15,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )

        print(f"Status Code: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        print(f"Response Body: {response.text}")

        return response.status_code, response.text

    except Exception as e:
        print(f"Error: {e}")
        return None, str(e)


def main():
    """Test all crypto-transfer endpoints"""

    print("KoreNet Crypto-Transfer Endpoint Investigation")
    print("=" * 60)

    endpoints = [
        ("crypto-transfer-legacy", False),  # Should work without auth (AllowAnonymous)
        ("crypto-transfer", True),  # Requires auth
        ("liquidity-bridge-crypto-transfer", True),  # Requires auth
    ]

    results = []

    for endpoint, needs_auth in endpoints:
        status_code, response = test_crypto_transfer_endpoint(endpoint, needs_auth)
        results.append(
            {
                "endpoint": endpoint,
                "needs_auth": needs_auth,
                "status_code": status_code,
                "response": response,
            }
        )

    print(f"\n{'='*60}")
    print("ENDPOINT TEST RESULTS")
    print(f"{'='*60}")

    for result in results:
        endpoint = result["endpoint"]
        status = result["status_code"]
        auth_status = "WITH AUTH" if result["needs_auth"] else "NO AUTH"

        if status == 200:
            print(f"✅ {endpoint} ({auth_status}): SUCCESS")
        elif status == 401:
            print(f"❌ {endpoint} ({auth_status}): 401 UNAUTHORIZED")
        elif status is None:
            print(f"ðŸ’¥ {endpoint} ({auth_status}): CONNECTION ERROR")
        else:
            print(f"⚠️ {endpoint} ({auth_status}): {status}")

    print(f"\n{'='*60}")
    print("ALTERNATIVE ENDPOINT SUGGESTIONS")
    print(f"{'='*60}")

    working_endpoints = [r for r in results if r["status_code"] == 200]
    if working_endpoints:
        print("✅ Working endpoints found:")
        for endpoint in working_endpoints:
            print(f"  - {endpoint['endpoint']}")
    else:
        print("❌ No working endpoints found")
        print("Suggestions:")
        print("  1. Check JWT token validity")
        print("  2. Verify authorization policies")
        print("  3. Check middleware authentication")
        print("  4. Use liquidity bridge instead of direct crypto transfer")


if __name__ == "__main__":
    main()
