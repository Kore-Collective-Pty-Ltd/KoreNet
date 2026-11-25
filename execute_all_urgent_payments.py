#!/usr/bin/env python3
"""
Execute all urgent payments: Williams Hunt 8.5M ZAR, ABSA 2M ZAR, and generate BPER 250K EUR trace
Comprehensive execution script for urgent financial operations
"""

import json
import os
import subprocess
import sys
from datetime import datetime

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

def execute_williams_hunt_payment():
    """Execute urgent Williams Hunt 8.5M ZAR payment"""
    print("🚨 EXECUTING WILLIAMS HUNT 8.5M ZAR URGENT PAYMENT")
    print("=" * 60)

    api_url = "https://api.korenet.cloud/api/transfer/pay-williams-hunt-8500000-zar"
    token = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")

    if not token:
        print("❌ KORENET_PROD_TOKEN not found in environment variables")
        return False

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-KoreNet-Client": "urgent-payment/v1.0",
    }

    try:
        response = _w12_post(api_url, headers=headers, timeout=30)

        if response.status_code == 200:
            result = response.json()
            print("✅ WILLIAMS HUNT PAYMENT EXECUTED SUCCESSFULLY!")
            print(f"   Transfer ID: {result.get('TransferId', 'N/A')}")
            print(f"   Status: {result.get('Status', 'N/A')}")
            print(
                f"   Amount: {result.get('Currency', 'ZAR')} {result.get('Amount', 0):,.2f}"
            )
            print(f"   MT103 Reference: {result.get('MT103Reference', 'N/A')}")
            return True
        else:
            print(f"❌ WILLIAMS HUNT PAYMENT FAILED: HTTP {response.status_code}")
            print(f"   Error: {response.text}")
            return False

    except Exception as e:
        print(f"❌ WILLIAMS HUNT PAYMENT ERROR: {str(e)}")
        return False


def execute_absa_payment():
    """Execute ABSA 2M ZAR payment"""
    print("\n🏦 EXECUTING ABSA 2M ZAR URGENT PAYMENT")
    print("=" * 60)

    try:
        result = subprocess.run(
            [sys.executable, "execute_urgent_2m_zar_absa_payment.py"],
            capture_output=True,
            text=True,
            timeout=60,
        )

        if result.returncode == 0:
            print("✅ ABSA 2M ZAR PAYMENT EXECUTED SUCCESSFULLY!")
            print(result.stdout)
            return True
        else:
            print("❌ ABSA PAYMENT FAILED!")
            print(f"Error: {result.stderr}")
            return False

    except Exception as e:
        print(f"❌ ABSA PAYMENT ERROR: {str(e)}")
        return False


def generate_bper_trace():
    """Generate BPER 250K EUR deep trace"""
    print("\n🇮🇹 GENERATING BPER 250K EUR DEEP TRACE")
    print("=" * 60)

    try:
        result = subprocess.run(
            [sys.executable, "generate_bper_payment_ledger_trace.py"],
            capture_output=True,
            text=True,
            timeout=60,
        )

        if result.returncode == 0:
            print("✅ BPER 250K EUR TRACE GENERATED SUCCESSFULLY!")
            print(result.stdout)
            return True
        else:
            print("❌ BPER TRACE GENERATION FAILED!")
            print(f"Error: {result.stderr}")
            return False

    except Exception as e:
        print(f"❌ BPER TRACE ERROR: {str(e)}")
        return False


def generate_absa_deep_trace():
    """Generate ABSA 2M ZAR deep trace"""
    print("\n🇿🇦 GENERATING ABSA 2M ZAR DEEP TRACE")
    print("=" * 60)

    try:
        result = subprocess.run(
            [sys.executable, "generate_absa_2m_zar_deep_trace.py"],
            capture_output=True,
            text=True,
            timeout=60,
        )

        if result.returncode == 0:
            print("✅ ABSA 2M ZAR DEEP TRACE GENERATED SUCCESSFULLY!")
            print(result.stdout)
            return True
        else:
            print("❌ ABSA DEEP TRACE GENERATION FAILED!")
            print(f"Error: {result.stderr}")
            return False

    except Exception as e:
        print(f"❌ ABSA DEEP TRACE ERROR: {str(e)}")
        return False


def generate_williams_hunt_trace():
    """Generate Williams Hunt 8.5M ZAR trace"""
    print("\n🚗 GENERATING WILLIAMS HUNT 8.5M ZAR TRACE")
    print("=" * 60)

    try:
        result = subprocess.run(
            [sys.executable, "williams_hunt_8_5m_zar_trace.py"],
            capture_output=True,
            text=True,
            timeout=60,
        )

        if result.returncode == 0:
            print("✅ WILLIAMS HUNT TRACE GENERATED SUCCESSFULLY!")
            print(result.stdout)
            return True
        else:
            print("❌ WILLIAMS HUNT TRACE GENERATION FAILED!")
            print(f"Error: {result.stderr}")
            return False

    except Exception as e:
        print(f"❌ WILLIAMS HUNT TRACE ERROR: {str(e)}")
        return False


def main():
    print("🚨 URGENT PAYMENT EXECUTION SUITE")
    print(f"⏰ Execution Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print("=" * 80)

    results = {
        "williams_hunt_payment": False,
        "absa_payment": False,
        "bper_trace": False,
        "absa_trace": False,
        "williams_hunt_trace": False,
    }

    results["williams_hunt_payment"] = execute_williams_hunt_payment()
    results["absa_payment"] = execute_absa_payment()
    results["bper_trace"] = generate_bper_trace()
    results["absa_trace"] = generate_absa_deep_trace()
    results["williams_hunt_trace"] = generate_williams_hunt_trace()

    print("\n" + "=" * 80)
    print("📊 EXECUTION SUMMARY")
    print("=" * 80)

    success_count = sum(results.values())
    total_count = len(results)

    for operation, success in results.items():
        status = "✅ SUCCESS" if success else "❌ FAILED"
        print(f"   {operation.replace('_', ' ').title()}: {status}")

    print(
        f"\n🎯 Overall Success Rate: {success_count}/{total_count} ({success_count/total_count*100:.1f}%)"
    )

    if success_count == total_count:
        print("\n🎉 ALL URGENT OPERATIONS COMPLETED SUCCESSFULLY!")
        print("   ✅ Williams Hunt 8.5M ZAR payment executed")
        print("   ✅ ABSA 2M ZAR payment executed")
        print("   ✅ BPER 250K EUR trace generated")
        print("   ✅ ABSA 2M ZAR deep trace generated")
        print("   ✅ Williams Hunt 8.5M ZAR trace generated")
        print("\n📋 All audit documentation ready for bank submission")
    else:
        print(f"\n⚠️  {total_count - success_count} OPERATIONS FAILED")
        print("   Please review error messages above")

    print("=" * 80)


if __name__ == "__main__":
    main()
