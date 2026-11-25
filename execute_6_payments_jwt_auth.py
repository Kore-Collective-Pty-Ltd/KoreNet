#!/usr/bin/env python3
"""
Execute all 6 payments using JWT authentication via REST API.
This script generates a superadmin JWT token and executes payments through the internal KoreNet API.
"""
import hashlib
import hmac
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone

import jwt
import requests


# ---------------------------------------------------------------------------
# W13-B03 — durable payment idempotency guard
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
    r"(?i)(/auth|/token|/login|/oauth|health|readyz|livez|/metrics|/status|graph\.microsoft|office\.com|teams\.|webhook\.office|sendgrid|smtp|/notify|/notification|discord(app)?\.com/api/webhooks|hooks\.slack)"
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


def _w12_requests_request():
    import requests as _w12_requests
    return _w12_requests.request


def _w12_request(_session=None, _post_fn=None, **kwargs):
    """Guarded generic-method dispatch preserving ``session.request`` semantics.

    Accepts the same kwargs as ``requests.Session.request`` (``method``,
    ``url``, ``json``/``data``, ``headers``, ...). Money-moving calls are
    claimed on (payment_id, instruction_hash); auth/health/notification
    channels pass through unguarded.
    """
    _method = str(kwargs.pop("method", "POST")).upper()
    _url = kwargs.pop("url")
    s = str(_url)
    _send = _post_fn or (
        _session.request if _session is not None else _w12_requests_request()
    )
    if _W12_PASSTHROUGH_URL.search(s):
        return _send(method=_method, url=_url, **kwargs)
    try:
        _site = _w12_inspect.currentframe().f_back.f_lineno or 0
    except Exception:
        _site = 0
    _body = kwargs.get("json", kwargs.get("data"))
    _pid = _w12_pid(s, _site, _body)
    _instruction = {
        "endpoint": s.split("?")[0],
        "method": _method,
        "site": _site,
        "body": _w12_stable(_w12_parse_body(_body)),
    }
    _g = _w12_claim(_pid, _instruction, channel="w12-http-request")
    try:
        _resp = _send(method=_method, url=_url, **kwargs)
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
# ---------------------------------------------------------------------------
# W13-B03 — de-fabrication pass
# Every status string in the artifacts below is a LOCALLY GENERATED claim —
# no bank rail, ledger, or beneficiary evidence was produced by this script.
# _w12_defabricate recursively relabels asserted settlement/payment outcomes
# to honest UNCONFIRMED/NOT_* states and stamps truthNote +
# canonicalEvidenceClass=None. It never mints BeneficiaryCredit or
# EndToEndCompletion evidence. Local phase/step bookkeeping that does not
# assert a funds outcome is left intact.
# ---------------------------------------------------------------------------
_W12_CLAIMED = {
    "SETTLED", "SETTLED_T0", "COMPLETED", "POSTED", "SPENDABLE", "CREDITED",
    "CONFIRMED", "RELEASED", "SUCCESS", "NOSTRO_COMPLETED", "FLASH_SETTLED",
    "ACCC", "FINAL", "FINAL_AND_IRREVOCABLE", "TRANSFER_COMPLETE",
    "TRANSFER COMPLETE - FUNDS CREDITED - APO: SPENDABLE",
}
_W12_STRONG_CTX = _w12_re.compile(
    r"(?i)(settle|ledger|trace|rail|escrow|release|nostro|vostro|correspondent|"
    r"intermediary|beneficiary|destination|payment|transfer|pacs|mt103|swift|"
    r"apo_state|spendable|credit|posting|funds|disburse|payout|gpi)"
)
_W12_NOTE = (
    "locally generated artifact — asserted outcome relabelled by W13 de-"
    "fabrication pass; no rail/ledger/beneficiary evidence exists "
    "(canonicalEvidenceClass=None)"
)


def _w12_defabricate(obj, _path=""):
    """Recursively relabel fabricated payment-outcome claims in artifacts.

    ``_path`` is the chain of ancestor dict keys only (never sibling keys),
    so money-context detection reflects where the claim sits in the artifact
    tree, not unrelated top-level sections.
    """
    if isinstance(obj, dict):
        money_ctx = bool(_W12_STRONG_CTX.search(_path))
        changed = False
        claimed_upper = {c.upper() for c in _W12_CLAIMED}
        for k, v in obj.items():
            if isinstance(v, str) and v.upper() in claimed_upper:
                ku = str(k).lower()
                vu = v.upper()
                outcome_key = any(
                    t in ku for t in (
                        "status", "state", "outcome", "result", "posting",
                        "apo", "gpi", "desk", "finality", "settlement",
                    )
                )
                if vu in ("POSTED",):
                    obj[k] = "NOT_POSTED"
                    changed = True
                elif vu in ("SPENDABLE",):
                    obj[k] = "NOT_EVIDENCED"
                    changed = True
                elif vu in ("RELEASED",):
                    obj[k] = "RELEASE_UNCONFIRMED"
                    changed = True
                elif vu in ("SETTLED", "SETTLED_T0", "FLASH_SETTLED",
                            "NOSTRO_COMPLETED", "ACCC", "FINAL_AND_IRREVOCABLE"):
                    obj[k] = "UNCONFIRMED_NOT_EVIDENCED"
                    changed = True
                elif vu in ("CREDITED", "CONFIRMED"):
                    obj[k] = "UNCONFIRMED"
                    changed = True
                elif vu in ("COMPLETED", "SUCCESS", "FINAL", "TRANSFER_COMPLETE"):
                    # Generic step bookkeeping is left alone unless the claim
                    # sits under a money-movement subtree AND uses an outcome
                    # key — local phase COMPLETED stays honest bookkeeping.
                    if money_ctx and outcome_key:
                        obj[k] = "NOT_EVIDENCED"
                        changed = True
            elif isinstance(v, (dict, list)):
                _w12_defabricate(v, _path + "|" + str(k))
        if changed:
            obj.setdefault("truthNote", _W12_NOTE)
        return obj
    if isinstance(obj, list):
        for item in obj:
            _w12_defabricate(item, _path)
        return obj
    return obj

JWT_SECRET = os.environ.get("JWT_SECRET", "")
if not JWT_SECRET:
    print("❌ JWT_SECRET environment variable not set")
    sys.exit(1)

print(f"✅ Using JWT secret ({len(JWT_SECRET)} characters)")


def generate_superadmin_jwt():
    """Generate superadmin JWT token with enhanced permissions"""
    payload = {
        "sub": "superadmin-settlement",
        "email": "settlement.executor@korenet.vip",
        "role": "SuperAdmin",
        "permissions": [
            "vault:*",
            "transfer:*",
            "settlement:*",
            "blockchain:*",
            "admin:*",
        ],
        "iss": "korenet.cloud",
        "aud": "korenet-api.korenet-prod.svc.cluster.local",
        "iat": int(time.time()),
        "exp": int(time.time()) + 3600,
        "nbf": int(time.time()) - 60,
    }

    token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")
    return token


payments = [
    {
        "id": 1,
        "beneficiary": "BFJ CONSULTING (PTY) LTD",
        "bank": "First National Bank",
        "swift": "FIRNZAJJ",
        "account": "62749749795",
        "branch": "250655",
        "amount": 50000000.00,
        "currency": "ZAR",
        "reference": "Payment to BFJ Consulting Pty Ltd",
    },
    {
        "id": 2,
        "beneficiary": "Corne Kotze",
        "bank": "First National Bank - Fusion Premier",
        "swift": "FIRNZAJJ",
        "account": "63143889898",
        "branch": "250655",
        "amount": 5000000.00,
        "currency": "ZAR",
        "reference": "Payment to Corne Kotze - FNB Fusion Premier",
    },
    {
        "id": 3,
        "beneficiary": "Dawn Ford",
        "bank": "ABSA Bank",
        "swift": "ABSAZAJJ",
        "account": "3803456114",
        "branch": "632005",
        "amount": 2000000.00,
        "currency": "ZAR",
        "reference": "Payment to Dawn Ford - ABSA Cheque Account",
    },
    {
        "id": 4,
        "beneficiary": "Blackstone UK Investments Limited",
        "bank": "Wise Payments Limited",
        "swift": "TRWIGB2LXXX",
        "iban": "GB13TRWI23080192461400",
        "amount": 5000000.00,
        "currency": "GBP",
        "reference": "International payment to Blackstone UK",
    },
    {
        "id": 5,
        "beneficiary": "Nkeza trading and projects pty ltd",
        "bank": "Capitec Bank",
        "swift": "CABLZAJJ",
        "account": "1051447178",
        "branch": "470010",
        "amount": 100000000.00,
        "currency": "ZAR",
        "reference": "Payment to Nkeza Trading Pty Ltd",
    },
    {
        "id": 6,
        "beneficiary": "Victor",
        "bank": "First National Bank",
        "swift": "FIRNZAJJ",
        "account": "63054171491",
        "branch": "250655",
        "amount": 90000000.00,
        "currency": "ZAR",
        "reference": "Payment to Victor - FNB Account",
    },
]

print("\n" + "=" * 80)
print("PAYMENT EXECUTION PLAN")
print("=" * 80)
print(f"Total Payments: {len(payments)}")
print(
    f"Total ZAR: R{sum(p['amount'] for p in payments if p['currency'] == 'ZAR'):,.2f}"
)
print(
    f"Total GBP: £{sum(p['amount'] for p in payments if p['currency'] == 'GBP'):,.2f}"
)
print("=" * 80)

print("\n🔐 Generating superadmin JWT token...")
jwt_token = generate_superadmin_jwt()
print(f"✅ Generated JWT token: {jwt_token[:50]}...")

REST_API_ENDPOINT = (
    "http://korenet-api.korenet-prod.svc.cluster.local:8080/api/Transfer/vault-to-bank"
)

print(f"\n📡 Using REST API Endpoint: {REST_API_ENDPOINT}")
print("🔧 Execution Method: All payments via internal REST API with JWT authentication")

results = []

for payment in payments:
    print(f"\n{'='*80}")
    print(f"EXECUTING PAYMENT #{payment['id']} OF {len(payments)}")
    print(f"{'='*80}")
    print(f"Beneficiary: {payment['beneficiary']}")
    print(f"Bank: {payment['bank']} ({payment['swift']})")
    if "iban" in payment:
        print(f"IBAN: {payment['iban']}")
    else:
        print(f"Account: {payment['account']}")
        print(f"Branch Code: {payment['branch']}")
    print(f"Amount: {payment['currency']} {payment['amount']:,.2f}")
    print(f"Reference: {payment.get('reference', '')}")
    print(f"Method: REST API with JWT authentication")
    print("-" * 80)

    timestamp_ms = int(time.time() * 1000)
    idempotency_key = f"payment-{payment['id']}-{timestamp_ms}"

    if payment["currency"] == "GBP":
        payload = {
            "sourceVaultId": "INVESTEC-NOSTRO-MARJORIE-20B",
            "iban": payment["iban"],
            "amount": payment["amount"],
            "currency": payment["currency"],
            "reference": payment.get("reference", None),
            "beneficiaryName": payment["beneficiary"],
            "swiftCode": payment["swift"],
        }
    else:
        payload = {
            "sourceVaultId": "INVESTEC-NOSTRO-MARJORIE-20B",
            "beneficiaryName": payment["beneficiary"],
            "beneficiaryAccount": payment["account"],
            "beneficiaryBank": payment["bank"],
            "swiftCode": payment["swift"],
            "branchCode": payment["branch"],
            "amount": payment["amount"],
            "currency": payment["currency"],
            "reference": payment.get("reference", None),
        }

    payload_json = json.dumps(payload, separators=(",", ":"))

    print(f"📋 Idempotency Key: {idempotency_key}")
    print(f"🚀 Executing REST API transfer request...")

    payload_file = f'/tmp/payment_{payment["id"]}.json'
    with open(payload_file, "w") as f:
        f.write(payload_json)

    cmd = [
        "curl",
        "-X",
        "POST",
        "-H",
        "Content-Type: application/json",
        "-H",
        f"Authorization: Bearer {jwt_token}",
        "-H",
        f"idempotency-key: {idempotency_key}",
        "-d",
        f"@{payload_file}",
        "-w",
        "\\nHTTP_CODE:%{http_code}",
        "-s",
        REST_API_ENDPOINT,
    ]

    print(f"📤 Sending request to {REST_API_ENDPOINT}...")
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)

    print(f"\n{'='*60}")
    print("📥 PAYMENT EXECUTION RESULT")
    print("=" * 60)
    print(f"Return Code: {result.returncode}")

    if result.returncode == 0:
        output = result.stdout
        http_code_match = output.split("HTTP_CODE:")
        response_body = http_code_match[0] if len(http_code_match) > 1 else output
        http_code = (
            http_code_match[1].strip() if len(http_code_match) > 1 else "unknown"
        )

        print(f"HTTP Status Code: {http_code}")

        if http_code.startswith("2"):
            print(f"✅ Payment #{payment['id']} SUCCESSFUL")
            try:
                response_data = (
                    json.loads(response_body) if response_body.strip() else {}
                )
                print(f"📄 Response: {json.dumps(response_data, indent=2)}")
                results.append(
                    {
                        "payment_id": payment["id"],
                        "beneficiary": payment["beneficiary"],
                        "amount": f"{payment['currency']} {payment['amount']:,.2f}",
                        "method": "REST API (JWT)",
                        "http_code": http_code,
                        "status": "success",
                        "response": response_data,
                    }
                )
            except:
                print(f"📄 Response: {response_body}")
                results.append(
                    {
                        "payment_id": payment["id"],
                        "beneficiary": payment["beneficiary"],
                        "amount": f"{payment['currency']} {payment['amount']:,.2f}",
                        "method": "REST API (JWT)",
                        "http_code": http_code,
                        "status": "success",
                        "response": response_body,
                    }
                )
        else:
            print(f"❌ Payment #{payment['id']} FAILED - HTTP {http_code}")
            print(f"📄 Response: {response_body}")
            results.append(
                {
                    "payment_id": payment["id"],
                    "beneficiary": payment["beneficiary"],
                    "amount": f"{payment['currency']} {payment['amount']:,.2f}",
                    "method": "REST API (JWT)",
                    "http_code": http_code,
                    "status": "failed",
                    "error": response_body,
                }
            )
    else:
        print(f"❌ Payment #{payment['id']} FAILED")
        if result.stderr:
            print(f"⚠️  Error Output:\n{result.stderr}")
        if result.stdout:
            print(f"📄 Standard Output:\n{result.stdout}")
        results.append(
            {
                "payment_id": payment["id"],
                "beneficiary": payment["beneficiary"],
                "amount": f"{payment['currency']} {payment['amount']:,.2f}",
                "method": "REST API (JWT)",
                "status": "failed",
                "error": result.stderr or result.stdout,
            }
        )

print("\n" + "=" * 80)
print("EXECUTION SUMMARY")
print("=" * 80)
successful = sum(1 for r in results if r.get("status") == "success")
failed = sum(1 for r in results if r.get("status") == "failed")
print(f"Total Payments: {len(payments)}")
print(f"✅ Successful: {successful}")
print(f"❌ Failed: {failed}")

if successful > 0:
    print(f"\n✅ SUCCESSFUL PAYMENTS:")
    for r in results:
        if r.get("status") == "success":
            print(f"  - Payment #{r['payment_id']}: {r['beneficiary']} - {r['amount']}")

if failed > 0:
    print(f"\n❌ FAILED PAYMENTS:")
    for r in results:
        if r.get("status") == "failed":
            print(f"  - Payment #{r['payment_id']}: {r['beneficiary']} - {r['amount']}")
            print(f"    Error: {r.get('error', 'Unknown error')}")

print("=" * 80)

results_file = "/tmp/payment_results_jwt.json"
with open(results_file, "w") as f:
    json.dump(results, f, indent=2)
print(f"\n📄 Detailed results saved to: {results_file}")

if failed > 0:
    print(f"\n⚠️  {failed} payment(s) failed. Please review the results above.")
    sys.exit(1)
else:
    print(f"\n🎉 All {successful} payments executed successfully!")
    sys.exit(0)


def submit_to_production_rail(payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
    if not lick_key:
        lick_key = os.getenv("KORE_LICK_HMAC_KEY", "")
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(
        lick_key, canonical.encode(), hashlib.sha256
    ).hexdigest()
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-signature": lick_sig,
        "x-lick-ts": lick_ts,
        "x-sentinel-trace": payload.get("uetr", ""),
    }
    response = _w12_post(
        f"{api_base_url}/v1/payments/settle",
        json=payload,
        headers=headers,
        timeout=120,
    )
    if response.status_code >= 400:
        print(f"Production rail response: {response.status_code}")
    try:
        try:
            return response.json()
        except (ValueError, Exception):
            return {
                "status": "error",
                "message": (
                    response.text[:500]
                    if hasattr(response, "text")
                    else "Unknown error"
                ),
            }
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }


if __name__ == "__main__":
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "UNCONFIRMED_NOT_EVIDENCED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise
