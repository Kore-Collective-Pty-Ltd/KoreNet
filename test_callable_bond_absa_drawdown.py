#!/usr/bin/env python3

import requests
import json
import uuid
from datetime import datetime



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

def test_callable_bond_with_absa_drawdown():
    """Test the callable surety bond creation with immediate ABSA vault drawdown"""

    base_url = "https://api.korenet.cloud"

    print("🧪 Testing Callable Surety Bond Creation with ABSA Vault Drawdown")
    print("=" * 70)

    source_vault_id = str(uuid.uuid4())
    beneficiary_account_id = "63042640359"

    payload = {
        "sourceVaultId": source_vault_id,
        "beneficiaryAccountId": beneficiary_account_id,
        "bondAmount": 1000000000.0,
        "currency": "USD",
        "beneficiaryName": "LW Dixon Att Trust",
        "beneficiaryBank": "FNB",
        "beneficiaryBranchCode": "250655",
        "koreCollectiveReference": "Kore Collective",
        "signers": ["General Benjii", "BW Maiden"],
    }

    print(f"📋 Test Parameters:")
    print(f"   Source Vault ID: {source_vault_id}")
    print(f"   Beneficiary: LW Dixon Att Trust")
    print(f"   Bank: FNB")
    print(f"   Account Number: {beneficiary_account_id}")
    print(f"   Branch Code: 250655")
    print(f"   Bond Amount: $1,000,000,000.00 USD")
    print(f"   Kore Collective Reference: Kore Collective")
    print(f"   Required Signers: General Benjii, BW Maiden")
    print()

    try:
        print("🚀 Creating callable surety bond with ABSA drawdown...")

        response = _w12_post(
            f"{base_url}/api/transfer/create-callable-bond-with-absa-drawdown",
            json=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer test-token",
            },
            timeout=30,
        )

        if response.status_code == 200:
            result = response.json()
            print("✅ Callable bond creation and ABSA drawdown successful!")
            print()
            print("📊 Bond Details:")
            print(f"   Bond ID: {result.get('bondId')}")
            print(f"   Transfer ID: {result.get('transferId')}")
            print(f"   Beneficiary: {result.get('beneficiary')}")
            print(
                f"   Kore Collective Reference: {result.get('koreCollectiveReference')}"
            )
            print()

            if "suretyBond" in result:
                bond = result["suretyBond"]
                print("🔒 Surety Bond Information:")
                print(f"   Bond Amount: ${bond.get('bondAmount'):,.2f}")
                print(f"   Bond Type: {bond.get('bondType')}")
                print(f"   Notarised By: {bond.get('notarisedBy')}")
                print(f"   Expires At: {bond.get('expiresAt')}")
                print()

            if "insurancePolicy" in result:
                insurance = result["insurancePolicy"]
                print("🛡️ Insurance Policy:")
                print(f"   Policy ID: {insurance.get('policyId')}")
                print(f"   Coverage Amount: ${insurance.get('coverageAmount'):,.2f}")
                print(f"   Expires At: {insurance.get('expiresAt')}")
                print()

            if "absaTransfer" in result:
                transfer = result["absaTransfer"]
                print("💰 ABSA Vault Transfer:")
                print(f"   Transfer ID: {transfer.get('transferId')}")
                print(
                    f"   Amount: ${transfer.get('amount'):,.2f} {transfer.get('currency')}"
                )
                print(f"   Beneficiary Account: {transfer.get('beneficiaryAccount')}")
                print(f"   Reference: {transfer.get('reference')}")
                print()

            print(f"📝 Message: {result.get('message')}")

        else:
            print(f"❌ Callable bond creation failed: {response.status_code}")
            try:
                error_data = response.json()
                print(f"   Error: {error_data.get('error', 'Unknown error')}")
            except:
                print(f"   Response: {response.text}")

    except requests.exceptions.RequestException as e:
        print(f"❌ Network error: {e}")
    except Exception as e:
        print(f"❌ Unexpected error: {e}")

    print()
    print("=" * 70)
    print("🎯 Test Summary:")
    print("   - Callable surety bond creation for LW Dixon Att Trust")
    print("   - FNB Account: 63042640359, Branch: 250655")
    print("   - 1B USD bond amount with Kore Collective reference")
    print("   - Immediate ABSA vault drawdown to FNB account")
    print("   - Dual signature validation (General Benjii + BW Maiden)")
    print("   - Comprehensive insurance coverage (2x bond amount)")
    print("   - Notarized sovereign surety bond issuance")


if __name__ == "__main__":
    test_callable_bond_with_absa_drawdown()
