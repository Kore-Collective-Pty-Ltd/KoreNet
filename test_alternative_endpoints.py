#!/usr/bin/env python3
"""Test alternative KoreNet endpoints for card resync operations"""

import json
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import requests
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient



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

def fetch_jwt_token_from_azure():
    """Fetch JWT token from koreconfigsa Azure Key Vault"""
    try:
        vault_name = "koreconfigsa"
        secret_name = "JWT-API-KEY"
        kv_url = f"https://{vault_name}.vault.azure.net"
        client = SecretClient(vault_url=kv_url, credential=DefaultAzureCredential())
        secret_value = client.get_secret(secret_name).value
        print("✅ Successfully retrieved JWT token from koreconfigsa Azure Key Vault")
        return secret_value
    except Exception as e:
        print(f"⚠️ Failed to fetch JWT token from Azure Key Vault: {e}")
        return None


def test_nostro_transfer():
    """Test nostro transfer endpoint"""
    print("ðŸ”„ Testing nostro transfer endpoint")

    token = fetch_jwt_token_from_azure()
    if not token:
        return False

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "x-sentinel-trace": str(uuid.uuid4()),
        "idempotency_key": str(uuid.uuid4()),
    }

    payload = {
        "sourceVaultId": "KV-MASTER-ZAR-500B",
        "destinationVaultId": "KV-CAPITEC-ZAR-1M",
        "amount": 1000000,
        "currency": "ZAR",
        "reference": "Card resync nostro transfer",
        "signers": ["bryan-maiden"],
    }

    print(f"ðŸ“¦ Nostro payload: {json.dumps(payload, indent=2)}")

    try:
        response = _w12_post(
            "https://api.korenet.cloud/api/transfer/nostro-transfer",
            headers=headers,
            json=payload,
            timeout=30,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )

        print(f"ðŸ“Š Status: {response.status_code}")
        if response.text:
            try:
                response_json = response.json()
                print(f"ðŸ“„ Response: {json.dumps(response_json, indent=2)}")
            except:
                print(f"ðŸ“„ Response: {response.text}")

        return response.status_code == 200

    except Exception as e:
        print(f"❌ Nostro transfer failed: {e}")
        return False


def test_vault_to_vault():
    """Test vault-to-vault transfer endpoint"""
    print("\nðŸ”„ Testing vault-to-vault transfer endpoint")

    token = fetch_jwt_token_from_azure()
    if not token:
        return False

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "x-sentinel-trace": str(uuid.uuid4()),
        "idempotency_key": str(uuid.uuid4()),
    }

    payload = {
        "fromVaultId": "KV-MASTER-ZAR-500B",
        "toVaultId": "KV-CAPITEC-ZAR-1M",
        "amount": 1000000,
        "currency": "ZAR",
        "signers": ["bryan-maiden"],
    }

    print(f"ðŸ“¦ Vault-to-vault payload: {json.dumps(payload, indent=2)}")

    try:
        response = _w12_post(
            "https://api.korenet.cloud/api/transfer/vault-to-vault",
            headers=headers,
            json=payload,
            timeout=30,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )

        print(f"ðŸ“Š Status: {response.status_code}")
        if response.text:
            try:
                response_json = response.json()
                print(f"ðŸ“„ Response: {json.dumps(response_json, indent=2)}")
            except:
                print(f"ðŸ“„ Response: {response.text}")

        return response.status_code == 200

    except Exception as e:
        print(f"❌ Vault-to-vault transfer failed: {e}")
        return False


def test_pair_bank_account():
    """Test pair bank account endpoint"""
    print("\nðŸ”„ Testing pair bank account endpoint")

    token = fetch_jwt_token_from_azure()
    if not token:
        return False

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "x-sentinel-trace": str(uuid.uuid4()),
        "idempotency_key": str(uuid.uuid4()),
    }

    payload = {
        "vaultId": "KV-CAPITEC-ZAR-1M",
        "bankAccountId": "1053597150",
        "bankName": "Capitec Bank",
        "accountNumber": "1053597150",
        "accountHolder": "KoreNet Vault Custody",
        "swiftCode": "CABLZAJJ",
    }

    print(f"ðŸ“¦ Bank pairing payload: {json.dumps(payload, indent=2)}")

    try:
        response = _w12_post(
            "https://api.korenet.cloud/api/transfer/pair-bank-account",
            headers=headers,
            json=payload,
            timeout=30,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )

        print(f"ðŸ“Š Status: {response.status_code}")
        if response.text:
            try:
                response_json = response.json()
                print(f"ðŸ“„ Response: {json.dumps(response_json, indent=2)}")
            except:
                print(f"ðŸ“„ Response: {response.text}")

        return response.status_code == 200

    except Exception as e:
        print(f"❌ Bank pairing failed: {e}")
        return False


if __name__ == "__main__":
    print("ðŸ§ª Testing Alternative KoreNet Endpoints")
    print("=" * 60)

    results = []

    success1 = test_nostro_transfer()
    results.append(("nostro-transfer", success1))

    success2 = test_vault_to_vault()
    results.append(("vault-to-vault", success2))

    success3 = test_pair_bank_account()
    results.append(("pair-bank-account", success3))

    print("\n" + "=" * 60)
    print("ðŸ“Š ALTERNATIVE ENDPOINT TEST RESULTS")
    print("=" * 60)

    for endpoint, success in results:
        status = "✅ SUCCESS" if success else "❌ FAILED"
        print(f"{endpoint}: {status}")

    successful_tests = sum(1 for _, success in results if success)
    total_tests = len(results)

    print(f"\nðŸŽ¯ Overall Result: {successful_tests}/{total_tests} endpoints working")

    if successful_tests > 0:
        print("✅ Found working alternative endpoints for card resync operations")
    else:
        print("❌ All alternative endpoints failed - may need server-side execution")
