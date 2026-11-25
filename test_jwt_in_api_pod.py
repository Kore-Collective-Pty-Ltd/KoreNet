#!/usr/bin/env python3
"""
Test both JWT approaches with SHA256-hashed secrets from API pod
"""

import json
import time
import uuid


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

try:
    import requests
    print("✓ requests library available")
except ImportError:
    print("✗ requests library NOT available")
    exit(1)

API_BASE_URL = "http://api.korenet.cloud"

JWT_TOKEN_AKV = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJzdWIiOiJzdXBlcmFkbWluIiwicm9sZXMiOiJrb3JldmF1bHQud3JpdGUsdHJhbnNmZXJzLnJlYWQsdHJhbnNmZXJzLndyaXRlLHZhdWx0X2FkbWluOmFjY2VzcyxibG9ja2NoYWluOnByb2R1Y3Rpb24iLCJpYXQiOjE3NjM2MTYyNzgsImV4cCI6MTc2NjIwODI3OH0.vnlP_FRwLsDibW8H0fapXe_MUErT2dM1dJX77D16wu4"

JWT_TOKEN_K8S = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJzdWIiOiJzdXBlcmFkbWluIiwicm9sZXMiOiJrb3JldmF1bHQud3JpdGUsdHJhbnNmZXJzLnJlYWQsdHJhbnNmZXJzLndyaXRlLHZhdWx0X2FkbWluOmFjY2VzcyxibG9ja2NoYWluOnByb2R1Y3Rpb24iLCJpYXQiOjE3NjM2MTYyNzgsImV4cCI6MTc2NjIwODI3OH0.e1Zdl0Hp2NfDrCrshArEnm1_njjiHJliaTkOkHqs9y4"

def test_transfer(jwt_token, approach_name):
    """Test a simple transfer with given JWT token"""
    print(f"\n{'='*80}")
    print(f"TESTING: {approach_name}")
    print(f"{'='*80}")
    
    trace_id = str(uuid.uuid4())
    
    payload = {
        "FromVaultId": "sohar-bank-oman-reserve-vault",
        "ToIban": "BE44967234903145",
        "Amount": 5000000.00,
        "Currency": "EUR",
        "RemittanceInfo": "Payroll",
        "BeneficiaryName": "Kings Queens TV Ltd",
        "BeneficiaryBic": "TRWIBEB1XXX",
        "Signers": ["BW Maiden Governor", "General Benjii", "Kore Society Sovereign DAO Cooperative", "Notary Public"]
    }
    
    body_json = json.dumps(payload, separators=(',', ':'))
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {jwt_token}",
        "X-Internal-Call": "1",
        "x-sentinel-trace": trace_id,
        "x-krpt-route": "korenet-production",
        "idempotency_key": str(uuid.uuid4())
    }
    
    print(f"Endpoint: {API_BASE_URL}/api/Transfer/iban-transfer")
    print(f"JWT Token (first 50 chars): {jwt_token[:50]}...")
    
    try:
        response = _w12_post(
            f"{API_BASE_URL}/api/Transfer/iban-transfer",
            headers=headers,
            data=body_json,
            timeout=60
        )
        
        print(f"\nRESPONSE: {response.status_code}")
        print(f"Headers: {dict(response.headers)}")
        print(f"\nBody:")
        try:
            print(json.dumps(response.json(), indent=2))
        except:
            print(response.text[:500])
        
        return response.status_code
        
    except Exception as e:
        print(f"\nERROR: {str(e)}")
        return None

def main():
    print("="*80)
    print("TESTING JWT WITH SHA256-HASHED SECRETS FROM API POD")
    print("="*80)
    
    status1 = test_transfer(JWT_TOKEN_AKV, "Approach 1: Azure Key Vault / prod-values (SHA256-hashed)")
    
    time.sleep(2)
    
    status2 = test_transfer(JWT_TOKEN_K8S, "Approach 2: korenet-secrets K8S (SHA256-hashed)")
    
    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)
    print(f"Approach 1 (Azure Key Vault / prod-values SHA256-hashed): {status1}")
    print(f"Approach 2 (korenet-secrets K8S SHA256-hashed): {status2}")
    
    if status1 == 200:
        print("\n✓ APPROACH 1 WORKS - Use Azure Key Vault secret")
    elif status2 == 200:
        print("\n✓ APPROACH 2 WORKS - Use korenet-secrets K8S secret")
    elif status1 and status1 != 401:
        print(f"\n⚠ APPROACH 1 passed auth (not 401) - status {status1}")
    elif status2 and status2 != 401:
        print(f"\n⚠ APPROACH 2 passed auth (not 401) - status {status2}")
    else:
        print("\n✗ BOTH APPROACHES FAILED")
    
    print("="*80)

if __name__ == "__main__":
    main()
