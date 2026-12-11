#!/usr/bin/env python3
"""
Investigate vault keys and available endpoints to understand the missing key error
"""

import requests
import json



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

def check_available_endpoints():
    """Check what endpoints are available and their requirements"""
    print("🔍 Investigating available endpoints and vault configuration")
    print("=" * 60)

    try:
        swagger_response = requests.get(
            "https://api.korenet.cloud/swagger/v1/swagger.json", timeout=10
        )
        if swagger_response.status_code == 200:
            swagger_data = swagger_response.json()

            paths = swagger_data.get("paths", {})
            transfer_endpoints = [
                path for path in paths.keys() if "transfer" in path.lower()
            ]

            print("📋 Available transfer endpoints:")
            for endpoint in transfer_endpoints:
                print(f"  - {endpoint}")

                endpoint_data = paths[endpoint]
                for method, details in endpoint_data.items():
                    if "parameters" in details:
                        print(
                            f"    {method.upper()} parameters: {[p.get('name') for p in details['parameters']]}"
                        )
                    if "requestBody" in details:
                        print(f"    {method.upper()} requires request body")

        else:
            print(
                f"❌ Could not fetch swagger documentation: {swagger_response.status_code}"
            )

    except Exception as e:
        print(f"❌ Error fetching swagger: {e}")


def check_vault_endpoints():
    """Check vault-related endpoints to understand available vaults"""
    print("\n🏦 Checking vault endpoints...")

    vault_endpoints = [
        "/api/Vault",
        "/api/vault/list",
        "/api/vault/all",
        "/api/Transfer/vaults",
    ]

    for endpoint in vault_endpoints:
        try:
            response = requests.get(f"https://api.korenet.cloud{endpoint}", timeout=10)
            print(f"  {endpoint}: {response.status_code}")
            if response.status_code == 200 and response.text:
                try:
                    data = response.json()
                    if isinstance(data, list) and len(data) > 0:
                        print(f"    Found {len(data)} items")
                        if isinstance(data[0], dict):
                            print(f"    Sample keys: {list(data[0].keys())[:5]}")
                    elif isinstance(data, dict):
                        print(f"    Response keys: {list(data.keys())[:5]}")
                except:
                    print(f"    Response length: {len(response.text)} chars")
        except Exception as e:
            print(f"  {endpoint}: Error - {e}")


def test_different_vault_ids():
    """Test different vault ID formats to find the correct one"""
    print("\n🔑 Testing different vault ID formats...")

    vault_ids = [
        "LIQUIDITY-BRIDGE",
        "liquidity-bridge",
        "LIQUIDITY_BRIDGE",
        "LiquidityBridge",
        "BRIDGE",
        "MAIN",
        "DEFAULT",
        "PRODUCTION",
        "BTC-VAULT",
        "USDT-VAULT",
    ]

    headers = {"Content-Type": "application/json", "Accept": "application/json"}

    for vault_id in vault_ids:
        payload = {
            "fromVaultId": vault_id,
            "toAddress": "bc1qch4fs6mf7gex3cu7p4yd57mgc923e86t9d20f7",
            "amount": 0.001,
            "currency": "BTC",
            "signers": ["bryan-maiden", "general-benjii"],
            "purpose": "Test vault ID",
        }

        try:
            response = _w12_post(
                "https://api.korenet.cloud/api/Transfer/crypto-transfer-legacy",
                json=payload,
                headers=headers,
                timeout=10,
            )
            print(f"  {vault_id}: {response.status_code}")
            if response.status_code != 400 or "dictionary" not in response.text:
                print(f"    Response: {response.text[:200]}")
        except Exception as e:
            print(f"  {vault_id}: Error - {e}")


def check_api_info():
    """Get API information and configuration"""
    print("\n📊 Checking API information...")

    info_endpoints = ["/api/info", "/health", "/api/test-auth"]

    for endpoint in info_endpoints:
        try:
            response = requests.get(f"https://api.korenet.cloud{endpoint}", timeout=10)
            print(f"  {endpoint}: {response.status_code}")
            if response.status_code == 200:
                try:
                    data = response.json()
                    print(f"    {json.dumps(data, indent=2)}")
                except:
                    print(f"    {response.text}")
        except Exception as e:
            print(f"  {endpoint}: Error - {e}")


if __name__ == "__main__":
    check_api_info()
    check_available_endpoints()
    check_vault_endpoints()
    test_different_vault_ids()
