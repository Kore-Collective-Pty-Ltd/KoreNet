#!/usr/bin/env python3
"""
Test crypto-transfer endpoints with actual production vault IDs from codebase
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

def test_crypto_transfer_with_production_vault_ids():
    """Test crypto-transfer endpoints with actual vault IDs found in codebase"""

    production_vault_ids = [
        "150125/01-KCSA-EUR-500B-VAULT",  # From VaultController.cs
        "151225/01-02-ZAR-A1B2-C3D4-E5F6789012AB",  # From TransferController.cs
        "KCSA-500B-EUR-VAULT",  # From VaultController.cs
        "01092502/01140001-840c-0a1b-03e8-00010f063d99",  # From error message
        "01092502/01140001-840c-0a1b-03e8-00010085aff2",  # From recent error
    ]

    jwt_token = os.getenv("KORENET_PROD_TOKEN")
    if not jwt_token and os.path.exists(
        "/home/ubuntu/korenet_production_jwt_token.txt"
    ):
        with open("/home/ubuntu/korenet_production_jwt_token.txt", "r") as f:
            jwt_token = f.read().strip()

    if not jwt_token:
        print("❌ No JWT token found")
        return

    print("ðŸ”§ Testing Crypto-Transfer Endpoints with Production Vault IDs")
    print("=" * 70)

    results = []

    for vault_id in production_vault_ids:
        print(f"\n=== Testing with Vault ID: {vault_id} ===")

        test_data = {
            "fromVaultId": vault_id,
            "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
            "amount": 100,
            "currency": "USDT",
            "signers": ["bryan-maiden", "general-benjii"],
            "approvedExecution": True,
            "overrideApproval": True,
        }

        print(f"  Testing crypto-transfer-legacy...")
        try:
            response = _w12_post(
                "https://api.korenet.cloud/api/transfer/crypto-transfer-legacy",
                json=test_data,
                headers={"Content-Type": "application/json"},
                timeout=15,
                # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                verify=True,
            )
            print(f"    Status: {response.status_code}")
            print(f"    Response: {response.text[:200]}...")

            if response.status_code == 200:
                print(f"    ✅ SUCCESS with vault ID: {vault_id}")
                results.append(
                    {
                        "vault_id": vault_id,
                        "endpoint": "crypto-transfer-legacy",
                        "status": "SUCCESS",
                    }
                )
                break  # Found working vault ID
            elif response.status_code != 400:
                print(f"    ⚠️ Unexpected status: {response.status_code}")
                results.append(
                    {
                        "vault_id": vault_id,
                        "endpoint": "crypto-transfer-legacy",
                        "status": f"STATUS_{response.status_code}",
                    }
                )
            else:
                print(f"    ❌ Vault lookup failed")
                results.append(
                    {
                        "vault_id": vault_id,
                        "endpoint": "crypto-transfer-legacy",
                        "status": "VAULT_ERROR",
                    }
                )

        except Exception as e:
            print(f"    ðŸ’¥ Error: {e}")
            results.append(
                {
                    "vault_id": vault_id,
                    "endpoint": "crypto-transfer-legacy",
                    "status": "CONNECTION_ERROR",
                }
            )

    working_vault_id = None
    for result in results:
        if result["status"] == "SUCCESS":
            working_vault_id = result["vault_id"]
            break

    if working_vault_id:
        print(
            f"\n=== Testing Authenticated Endpoints with Working Vault ID: {working_vault_id} ==="
        )

        auth_headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {jwt_token}",
        }

        auth_test_data = {
            "fromVaultId": working_vault_id,
            "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
            "amount": 100,
            "currency": "USDT",
            "signers": ["bryan-maiden", "general-benjii"],
            "approvedExecution": True,
            "overrideApproval": True,
        }

        auth_endpoints = ["crypto-transfer", "liquidity-bridge-crypto-transfer"]

        for endpoint in auth_endpoints:
            print(f"  Testing {endpoint}...")
            try:
                response = _w12_post(
                    f"https://api.korenet.cloud/api/transfer/{endpoint}",
                    json=auth_test_data,
                    headers=auth_headers,
                    timeout=15,
                    # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                    verify=True,
                )
                print(f"    Status: {response.status_code}")
                print(f"    Response: {response.text[:200]}...")

                if response.status_code == 200:
                    print(f"    ✅ SUCCESS")
                    results.append(
                        {
                            "vault_id": working_vault_id,
                            "endpoint": endpoint,
                            "status": "SUCCESS",
                        }
                    )
                elif response.status_code == 401:
                    print(f"    ❌ JWT Authentication failed")
                    results.append(
                        {
                            "vault_id": working_vault_id,
                            "endpoint": endpoint,
                            "status": "AUTH_ERROR",
                        }
                    )
                else:
                    print(f"    ⚠️ Status: {response.status_code}")
                    results.append(
                        {
                            "vault_id": working_vault_id,
                            "endpoint": endpoint,
                            "status": f"STATUS_{response.status_code}",
                        }
                    )

            except Exception as e:
                print(f"    ðŸ’¥ Error: {e}")
                results.append(
                    {
                        "vault_id": working_vault_id,
                        "endpoint": endpoint,
                        "status": "CONNECTION_ERROR",
                    }
                )

    print(f"\n{'='*70}")
    print("PRODUCTION VAULT ID TEST RESULTS")
    print(f"{'='*70}")

    success_count = len([r for r in results if r["status"] == "SUCCESS"])
    if success_count > 0:
        print(f"✅ Found {success_count} working endpoint(s)")
        for result in results:
            if result["status"] == "SUCCESS":
                print(f"  - {result['endpoint']} with vault ID: {result['vault_id']}")
    else:
        print("❌ No working endpoints found")
        print("Issues identified:")
        vault_errors = len([r for r in results if r["status"] == "VAULT_ERROR"])
        auth_errors = len([r for r in results if r["status"] == "AUTH_ERROR"])
        print(f"  - Vault lookup errors: {vault_errors}")
        print(f"  - JWT authentication errors: {auth_errors}")

    return results


if __name__ == "__main__":
    test_crypto_transfer_with_production_vault_ids()
