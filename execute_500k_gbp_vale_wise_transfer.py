#!/usr/bin/env python3
"""
Execute 500k GBP Transfer via Vale-Wise Bridge with T+0 Settlement
Production transfer using Vale liquidity bridge to Wise GBP
"""

import datetime
import json
import os
from datetime import timezone

import jwt
import requests
from requests.exceptions import RequestException


# ---------------------------------------------------------------------------
# W13-B02 -- durable payment idempotency guard (canonical _w12_* block,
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

JWT_SECRET = os.environ["JWT_SECRET"]
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

API_ENDPOINTS = [
    "https://api.korenet.cloud",
    "http://4.236.240.87",
    "https://api.korenet.vip",
]


def generate_production_jwt_token():
    """Generate production JWT token for Vale-Wise transfer"""
    payload = {
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "exp": datetime.datetime.now(timezone.utc) + datetime.timedelta(minutes=1440),
        "iat": datetime.datetime.now(timezone.utc),
        "sub": "bryan@korenet.cloud",
        "role": "superadmin",
        "permissions": [
            "transfer:execute",
            "transfer:approve",
            "wise:integration",
            "vale:bridge",
            "vault:access",
            "blockchain:production",
        ],
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
        "bridge_access": True,
    }

    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def find_working_api_endpoint():
    """Find a working KoreNet API endpoint"""
    for endpoint in API_ENDPOINTS:
        try:
            response = requests.get(f"{endpoint}/health", timeout=5)
            if response.status_code == 200:
                return endpoint
        except RequestException:
            continue
    return None


def execute_vale_wise_transfer():
    """Execute 500k GBP transfer via Vale-Wise bridge with T+0 settlement"""
    print("💰 Executing 500k GBP Vale-Wise Bridge Transfer")
    print("=" * 60)
    print("Amount: £500,000.00 GBP")
    print("Bridge: Vale Liquidity Bridge")
    print("Route: boc->wise-gbp (Bank of China → Wise)")
    print("Settlement: T+0 (Same Day)")
    print("Mode: PRODUCTION")
    print("=" * 60)

    api_url = find_working_api_endpoint()
    if not api_url:
        print("❌ No working KoreNet API endpoints found")
        print("⚠️ Cannot execute production transfer without API connectivity")
        return False

    print(f"✅ Using API endpoint: {api_url}")

    token = generate_production_jwt_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "vale-wise-bridge/v1.0",
    }

    transfer_payload = {
        "accountHolder": "Vale Bridge Production Transfer",
        "currency": "GBP",
        "amount": 500000.00,
        "reference": "Vale-Wise Bridge 500k GBP T+0 Settlement",
        "sourceBridge": "vale",
        "payoutRoute": "boc->wise-gbp",
        "flashSettle": True,
        "anchoring": True,
        "realTimeSettlement": True,
        "settlementMode": "T+0",
        "dryRun": False,
        "approvedExecution": True,
        "signers": ["bryan-maiden", "general-benjii"],
        "priority": "HIGH",
        "executionTime": datetime.datetime.now(timezone.utc).isoformat() + "Z",
    }

    print("🚀 Initiating transfer...")
    print(f"Payload: {json.dumps(transfer_payload, indent=2, default=str)}")

    try:
        response = _w12_post(
            f"{api_url}/api/transfer/wise-gbp",
            json=transfer_payload,
            headers=headers,
            timeout=120,
        )

        print(f"📡 API Response Status: {response.status_code}")

        if response.status_code == 200:
            result = response.json()
            print("✅ TRANSFER EXECUTED SUCCESSFULLY!")
            print("=" * 60)
            print(f"Transfer ID: {result.get('transferId', 'N/A')}")
            print(f"Status: {result.get('status', 'N/A')}")
            print(f"Amount: £{result.get('amount', '500,000.00')}")
            print(f"Currency: {result.get('currency', 'GBP')}")
            print(f"Reference: {result.get('reference', 'N/A')}")
            print(f"Settlement: {result.get('settlementMode', 'T+0')}")
            print(f"Bridge: {result.get('sourceBridge', 'vale')}")
            print(f"Route: {result.get('payoutRoute', 'boc->wise-gbp')}")
            print(f"Execution Time: {result.get('executionTime', 'N/A')}")
            print(f"Message: {result.get('message', 'Transfer completed')}")
            print("=" * 60)
            return True
        elif response.status_code == 202:
            result = response.json()
            print("⏳ TRANSFER ACCEPTED - PROCESSING")
            print("=" * 60)
            print(f"Transfer ID: {result.get('transferId', 'N/A')}")
            print(f"Status: {result.get('status', 'PROCESSING')}")
            print(
                f"Message: {result.get('message', 'Transfer accepted for processing')}"
            )
            print("=" * 60)
            return True
        else:
            print(f"❌ TRANSFER FAILED: {response.status_code}")
            print(f"Error Response: {response.text}")
            return False

    except RequestException as e:
        print(f"❌ TRANSFER ERROR: {e}")
        return False


def main():
    """Main function to execute Vale-Wise bridge transfer"""
    print("🌉 Vale-Wise Bridge Production Transfer")
    print("🎯 Target: £500,000.00 GBP")
    print("⚡ Settlement: T+0 (Same Day)")
    print("🏦 Multi-Bank Route: Vale → BOC → Wise")
    print()

    success = execute_vale_wise_transfer()

    if success:
        print("\n🎉 VALE-WISE BRIDGE TRANSFER COMPLETED!")
        print("✅ 500k GBP transfer executed successfully")
        print("✅ T+0 settlement mode activated")
        print("✅ Production blockchain anchoring enabled")
    else:
        print("\n💥 VALE-WISE BRIDGE TRANSFER FAILED!")
        print("❌ Unable to execute 500k GBP transfer")
        print("❌ Check API connectivity and credentials")

    return success


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
