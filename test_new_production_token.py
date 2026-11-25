#!/usr/bin/env python3
"""
Test New Production Token for KoreNet API
Verify authentication and retry cryptocurrency transfers
"""

import requests
import json
import os
from datetime import datetime, timezone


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

KORENET_PROD_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3NTY4MDU5NTcsImlhdCI6MTc1NjcxOTU1Nywic3ViIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsIm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwidXNlcm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwicm9sZSI6InN1cGVyYWRtaW4iLCJyb2xlcyI6ImtvcmV2YXVsdC53cml0ZSx0cmFuc2ZlcnMucmVhZCx0cmFuc2ZlcnMud3JpdGUiLCJwZXJtaXNzaW9ucyI6InZhdWx0OmNyZWF0ZSx2YXVsdDpyZWFkLHZhdWx0OnVwZGF0ZSx2YXVsdDpkZWxldGUsdHJhbnNmZXI6ZXhlY3V0ZSx0cmFuc2ZlcjpyZWFkLHRyYW5zZmVyOmFwcHJvdmUsYmxvY2tjaGFpbjphY2Nlc3MsYmxvY2tjaGFpbjptYWlubmV0LGJsb2NrY2hhaW46cHJvZHVjdGlvbixhZG1pbjphY2Nlc3MsdmF1bHRfYWRtaW46YWNjZXNzIiwidmF1bHRfYWNjZXNzIjpbIioiXSwiYmxvY2tjaGFpbl9tb2RlIjoiUFJPRFVDVElPTiIsImh0dHA6Ly9zY2hlbWFzLnhtbHNvYXAub3JnL3dzLzIwMDUvMDUvaWRlbnRpdHkvY2xhaW1zL25hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiaHR0cDovL3NjaGVtYXMueG1sc29hcC5vcmcvd3MvMjAwNS8wNS9pZGVudGl0eS9jbGFpbXMvbmFtZWlkZW50aWZpZXIiOiJicnlhbkBrb3JlbmV0LmNsb3VkIn0.dJDC1F2k2mpNQdEqpTADoe5YjOeQs7LbanSE9kRF8F0"


def test_api_authentication():
    """Test KoreNet API authentication with new token"""
    print("🔐 TESTING NEW PRODUCTION TOKEN AUTHENTICATION")
    print("=" * 70)

    headers = {
        "Authorization": f"Bearer {KORENET_PROD_TOKEN}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    endpoints = [
        "/api/vault/list",
        "/api/transfer/status",
        "/api/Transfer/bitcoin-transfer",
        "/api/Transfer/crypto-transfer",
        "/api/transfer/vault-to-vault",
    ]

    base_url = "https://api.korenet.cloud"

    for endpoint in endpoints:
        try:
            print(f"\n🔄 Testing {endpoint}")

            if endpoint == "/api/transfer/vault-to-vault":
                test_payload = {
                    "fromVaultId": "test",
                    "toVaultId": "test",
                    "amount": 100,
                    "signers": ["bryan-maiden"],
                }
                response = _w12_post(
                    f"{base_url}{endpoint}",
                    json=test_payload,
                    headers=headers,
                    timeout=30,
                )
            else:
                response = requests.get(
                    f"{base_url}{endpoint}", headers=headers, timeout=30
                )

            print(f"   Status: {response.status_code}")

            if response.status_code == 200:
                print(f"   ✅ Authentication successful")
                try:
                    data = response.json()
                    print(f"   Response: {json.dumps(data, indent=2)[:200]}...")
                except:
                    print(f"   Response: {response.text[:200]}...")
            elif response.status_code == 401:
                print(f"   ❌ Authentication failed")
            elif response.status_code == 404:
                print(f"   ⚠️ Endpoint not found")
            else:
                print(f"   ⚠️ Status {response.status_code}: {response.text[:100]}...")

        except Exception as e:
            print(f"   ❌ Error: {e}")

    return True


def retry_cryptocurrency_transfers():
    """Retry the 30 BTC and 1B USDT transfers with new token"""
    print(f"\n🎯 RETRYING CRYPTOCURRENCY TRANSFERS WITH NEW TOKEN")
    print("=" * 70)

    headers = {
        "Authorization": f"Bearer {KORENET_PROD_TOKEN}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    btc_payload = {
        "fromVaultId": "LIQUIDITY-BRIDGE",
        "toAddress": "bc1qch4fs6mf7gex3cu7p4yd57mgc923e86t9d20f7",
        "amount": 30.0,
        "currency": "BTC",
        "signers": ["Bryan", "General Benjii"],
        "purpose": "Production Bitcoin Transfer with New Token",
        "priority": "High",
    }

    usdt_payload = {
        "fromVaultId": "LIQUIDITY-BRIDGE",
        "toAddress": "0xEaf8A7F6B854Afd5399a2c7dfe1458EAa3EEed3c",
        "amount": 1000000000.0,
        "currency": "USDT",
        "signers": ["Bryan", "General Benjii"],
        "purpose": "Production USDT Transfer with New Token",
        "priority": "High",
    }

    base_url = "https://api.korenet.cloud"

    print(f"\n₿ ATTEMPTING 30 BTC TRANSFER")
    print(f"   From: LIQUIDITY-BRIDGE")
    print(f"   To: bc1qch4fs6mf7gex3cu7p4yd57mgc923e86t9d20f7")
    print(f"   Amount: 30 BTC")
    print(f"   Signers: Bryan + General Benjii")

    btc_success = False
    btc_txid = None

    for endpoint in ["/api/Transfer/bitcoin-transfer", "/api/Transfer/crypto-transfer"]:
        try:
            print(f"\n🔄 Trying {endpoint}")
            response = _w12_post(
                f"{base_url}{endpoint}", json=btc_payload, headers=headers, timeout=120
            )

            print(f"   Status: {response.status_code}")
            print(f"   Response: {response.text[:300]}...")

            if response.status_code in [200, 201]:
                try:
                    result = response.json()
                    if result.get("success") and (
                        "transactionHash" in result or "transferId" in result
                    ):
                        btc_txid = result.get("transactionHash") or result.get(
                            "transferId"
                        )
                        print(f"   ✅ Bitcoin transfer successful!")
                        print(f"   Transaction Hash: {btc_txid}")
                        btc_success = True
                        break
                except json.JSONDecodeError:
                    if "success" in response.text.lower():
                        print(f"   ✅ Bitcoin transfer appears successful")
                        btc_success = True
                        break

        except Exception as e:
            print(f"   ❌ Error: {e}")

    print(f"\n💰 ATTEMPTING 1B USDT TRANSFER")
    print(f"   From: LIQUIDITY-BRIDGE")
    print(f"   To: 0xEaf8A7F6B854Afd5399a2c7dfe1458EAa3EEed3c")
    print(f"   Amount: 1,000,000,000 USDT")
    print(f"   Signers: Bryan + General Benjii")

    usdt_success = False
    usdt_txid = None

    for endpoint in ["/api/Transfer/crypto-transfer", "/api/transfer/usdt-transfer"]:
        try:
            print(f"\n🔄 Trying {endpoint}")
            response = _w12_post(
                f"{base_url}{endpoint}", json=usdt_payload, headers=headers, timeout=120
            )

            print(f"   Status: {response.status_code}")
            print(f"   Response: {response.text[:300]}...")

            if response.status_code in [200, 201]:
                try:
                    result = response.json()
                    if result.get("success") and (
                        "transactionHash" in result or "transferId" in result
                    ):
                        usdt_txid = result.get("transactionHash") or result.get(
                            "transferId"
                        )
                        print(f"   ✅ USDT transfer successful!")
                        print(f"   Transaction Hash: {usdt_txid}")
                        usdt_success = True
                        break
                except json.JSONDecodeError:
                    if "success" in response.text.lower():
                        print(f"   ✅ USDT transfer appears successful")
                        usdt_success = True
                        break

        except Exception as e:
            print(f"   ❌ Error: {e}")

    return btc_success, btc_txid, usdt_success, usdt_txid


if __name__ == "__main__":
    print("🎯 TESTING NEW KORENET PRODUCTION TOKEN")
    print("=" * 80)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print("Token includes enhanced permissions:")
    print("  • korevault.write")
    print("  • transfers.read")
    print("  • transfers.write")
    print("  • blockchain:production mode")
    print("=" * 80)

    test_api_authentication()

    btc_success, btc_txid, usdt_success, usdt_txid = retry_cryptocurrency_transfers()

    print(f"\n📋 FINAL STATUS WITH NEW TOKEN")
    print("=" * 50)

    if btc_success and usdt_success:
        print("🎉 BOTH TRANSFERS SUCCESSFUL WITH NEW TOKEN!")
        print(f"   ₿ Bitcoin TX: {btc_txid}")
        print(f"   💰 USDT TX: {usdt_txid}")
        print("✅ Authentication issues resolved")
        print("✅ Production transfers executed")
    elif btc_success or usdt_success:
        print("⚠️ PARTIAL SUCCESS WITH NEW TOKEN")
        if btc_success:
            print(f"   ✅ Bitcoin transfer successful: {btc_txid}")
        if usdt_success:
            print(f"   ✅ USDT transfer successful: {usdt_txid}")
    else:
        print("❌ TRANSFERS STILL FAILING")
        print("New token authentication may be working but transfers blocked")

    print(f"\n🕐 Test completed: {datetime.now(timezone.utc).isoformat()}Z")
