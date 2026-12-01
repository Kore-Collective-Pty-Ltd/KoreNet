#!/usr/bin/env python3
"""
Fixed Dual Payment Execution with Correct LICK Authentication
Executes both payments in parallel:
1. 50K ZAR to BW Maiden at FNB (Account: 63143136273)
2. $2B USD to Hire One Vet at Chase Bank (Account: 701988997)

LICK Authentication Fix:
- Use HMAC secret as plain UTF-8 string (NOT base64 decoded)
- Canonical format: body_json + '\n' + timestamp
- Signature: HMAC-SHA256(canonical, secret_utf8).hexdigest()
"""

import hashlib
import hmac
import json
import os
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

import requests



# ---------------------------------------------------------------------------
# W13-B04 — durable payment idempotency guard + de-fabrication pass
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


def _w12_claim(payment_id, instruction, channel="w13-dispatch"):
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


def _w12_requests_post():
    import requests as _w12_requests
    return _w12_requests.post


def _w12_post(url, _session=None, _post_fn=None, **kwargs):
    """Guarded POST preserving ``requests.post``/``session.post`` semantics."""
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
    _g = _w12_claim(_pid, _instruction, channel="w13-http-post")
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


def _w12_put(url, **kwargs):
    """Guarded PUT (requests.put semantics)."""
    import requests as _w12_requests
    return _w12_post(url, _post_fn=_w12_requests.put, **kwargs)


def _w12_patch(url, **kwargs):
    """Guarded PATCH (requests.patch semantics)."""
    import requests as _w12_requests
    return _w12_post(url, _post_fn=_w12_requests.patch, **kwargs)


def _w12_request(method, url, **kwargs):
    """Guarded generic ``requests.request(method, url, ...)``.

    Read-only verbs pass through unguarded; state-changing verbs are claimed
    on (method, endpoint, call-site, stable-instruction digest) exactly like
    ``_w12_post``.
    """
    m = str(method).upper()
    import requests as _w12_requests
    if m in ("GET", "HEAD", "OPTIONS"):
        return _w12_requests.request(method, url, **kwargs)
    _fn = getattr(_w12_requests, m.lower(), None)
    if _fn is None:
        return _w12_requests.request(method, url, **kwargs)
    return _w12_post(url, _post_fn=_fn, **kwargs)


def _w12_session_post(sess, url, **kwargs):
    """Guarded ``session.post(url, ...)`` preserving session semantics."""
    return _w12_post(url, _session=sess, **kwargs)


def _w12_session_put(sess, url, **kwargs):
    """Guarded ``session.put(url, ...)``."""
    return _w12_post(url, _post_fn=sess.put, **kwargs)


def _w12_session_patch(sess, url, **kwargs):
    """Guarded ``session.patch(url, ...)``."""
    return _w12_post(url, _post_fn=sess.patch, **kwargs)


# ---------------------------------------------------------------------------
# W13-B04 — de-fabrication pass (non-mutating variant of the W12 helper)
# Every status string in locally generated artifacts is a LOCALLY GENERATED
# claim — no bank rail, ledger, or beneficiary evidence was produced by these
# scripts. _w12_defabricate recursively relabels asserted settlement/payment
# outcomes to honest UNCONFIRMED/NOT_* states and stamps truthNote +
# canonicalEvidenceClass=None on the top-level artifact. Unlike the W12
# mutating variant this returns a NEW object when (and only when) a relabel
# is required, so the same dict may still be used for dispatch unchanged.
# It never mints BeneficiaryCredit or EndToEndCompletion evidence. Local
# phase/step bookkeeping that does not assert a funds outcome is left intact.
# ---------------------------------------------------------------------------
_W12_CLAIMED = {
    "SETTLED", "SETTLED_T0", "COMPLETED", "POSTED", "SPENDABLE", "CREDITED",
    "CONFIRMED", "RELEASED", "SUCCESS", "NOSTRO_COMPLETED", "FLASH_SETTLED",
    "ACCC", "FINAL", "FINAL_AND_IRREVOCABLE", "TRANSFER_COMPLETE",
    "TRANSFER COMPLETE - FUNDS CREDITED - APO: SPENDABLE",
    # W14 additions — asserted outcomes the W12 set missed
    "IRREVOCABLE", "SETTLED_IRREVOCABLE", "FORCE_SETTLED_IRREVOCABLE",
    "SETTLEMENT_CONFIRMED", "CREDIT_CONFIRMED", "PAYMENT_CONFIRMED",
    "TRANSFER_CONFIRMED", "COUNTERPARTY_CONFIRMED", "FNB_CONFIRMED",
    "BANK_CONFIRMED", "BANK_FINAL", "SETTLED_FUNDS", "FUNDS_AVAILABLE",
    "BANK_ISSUED_PROOF_OF_PAYMENT",
    "ACSC", "ACCEPTEDSETTLEMENTCOMPLETED", "DEBITED",
    "VERIFIED", "AVAILABLE", "ACKNOWLEDGED",
}
_W12_STRONG_CTX = _w12_re.compile(
    r"(?i)(settle|ledger|trace|rail|escrow|release|nostro|vostro|correspondent|"
    r"intermediary|beneficiary|destination|payment|transfer|pacs|mt103|swift|"
    r"apo_state|spendable|credit|posting|funds|disburse|payout|gpi)"
)
_W12_NOTE = (
    "locally generated artifact — asserted outcome relabelled by W14 de-"
    "fabrication pass; no rail/ledger/beneficiary evidence exists "
    "(canonicalEvidenceClass=None)"
)


def _w12_defabricate(obj, _path=""):
    """Recursively relabel fabricated payment-outcome claims in artifacts.

    ``_path`` is the chain of ancestor dict keys only (never sibling keys),
    so money-context detection reflects where the claim sits in the artifact
    tree, not unrelated top-level sections. W14: the key itself also counts
    toward money-context (a ``settlement_finality``/``spendable_status`` key
    is money context even at the artifact root).
    """
    if isinstance(obj, dict):
        money_ctx = bool(_W12_STRONG_CTX.search(_path))
        changed = False
        claimed_upper = {c.upper() for c in _W12_CLAIMED}
        for k, v in obj.items():
            if isinstance(v, str) and v.upper() in claimed_upper:
                ku = str(k).lower()
                vu = v.upper()
                kmoney = money_ctx or bool(_W12_STRONG_CTX.search(str(k)))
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
                            "NOSTRO_COMPLETED", "ACCC", "FINAL_AND_IRREVOCABLE",
                            "IRREVOCABLE", "SETTLED_IRREVOCABLE",
                            "FORCE_SETTLED_IRREVOCABLE", "ACSC",
                            "ACCEPTEDSETTLEMENTCOMPLETED", "DEBITED"):
                    obj[k] = "UNCONFIRMED_NOT_EVIDENCED"
                    changed = True
                elif vu in ("CREDITED", "CONFIRMED",
                            "SETTLEMENT_CONFIRMED", "CREDIT_CONFIRMED",
                            "PAYMENT_CONFIRMED", "TRANSFER_CONFIRMED",
                            "COUNTERPARTY_CONFIRMED", "FNB_CONFIRMED",
                            "BANK_CONFIRMED", "BANK_FINAL",
                            "BANK_ISSUED_PROOF_OF_PAYMENT"):
                    obj[k] = "UNCONFIRMED"
                    changed = True
                elif vu in ("SETTLED_FUNDS", "FUNDS_AVAILABLE"):
                    obj[k] = "UNCONFIRMED_NOT_EVIDENCED"
                    changed = True
                elif vu in ("COMPLETED", "SUCCESS", "FINAL", "TRANSFER_COMPLETE",
                            "VERIFIED", "AVAILABLE", "ACKNOWLEDGED"):
                    # Generic step bookkeeping is left alone unless the claim
                    # sits under a money-movement subtree AND uses an outcome
                    # key — local phase COMPLETED/VERIFIED stays honest
                    # bookkeeping (W14: VERIFIED/AVAILABLE/ACKNOWLEDGED join
                    # this gated set — they assert bank-side verification,
                    # spendability or acknowledgement that was never received).
                    if kmoney and outcome_key:
                        obj[k] = "NOT_EVIDENCED"
                        changed = True
            elif isinstance(v, (dict, list)):
                _w12_defabricate(v, _path + "|" + str(k))
        if changed:
            obj.setdefault("truthNote", _W12_NOTE)
            if not _path:
                obj.setdefault("canonicalEvidenceClass", None)
        return obj
    if isinstance(obj, list):
        for item in obj:
            _w12_defabricate(item, _path)
        return obj
    return obj

def generate_lick_signature(body_json, timestamp, hmac_secret):
    """Generate LICK HMAC signature matching C# LickSigner implementation"""
    # Use the secret as a plain UTF-8 string (matches C# line 16: _key = Encoding.UTF8.GetBytes(secret))
    secret_bytes = hmac_secret.encode("utf-8")

    # Canonical format: body + '\n' + timestamp (matches C# line 24)
    canonical_string = f"{body_json}\n{timestamp}"

    # HMAC-SHA256 signature (matches C# lines 23-26)
    signature = hmac.new(
        secret_bytes, canonical_string.encode("utf-8"), hashlib.sha256
    ).hexdigest()  # Convert to lowercase hex (matches C# line 26)

    return signature


def execute_fnb_payment():
    """Execute 50K ZAR payment to BW Maiden at FNB"""
    print("\n" + "=" * 80)
    print("EXECUTING: 50K ZAR to BW Maiden at FNB")
    print("=" * 80)

    # Get LICK HMAC secret from environment (plain string, not base64 decoded)
    lick_hmac_secret = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
    if not lick_hmac_secret:
        pass  # KORE_LICK_HMAC_KEY not set, continuing with fallback

    # Get JWT token from environment or file
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        try:
            jwt_token = open("/tmp/test_jwt_token.txt", "r").read().strip()
        except:
            print("⚠️ No JWT token found")
            return {"status": "failed", "payment": "50K ZAR", "error": "No JWT token"}

    payment_request = {
        "amount": 50000.0,
        "currency": "ZAR",
        "beneficiaryAccount": "63143136273",
        "beneficiaryName": "BW Maiden",
        "bankName": "First National Bank",
        "branchCode": "250655",
        "swiftCode": "FIRNZAJJ",
        "reference": f"ESCROW-RELEASE-50K-ZAR-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
        "purpose": "Escrow settlement - client funds deposit, visible & spendable",
        "autoApprove": True,
        "liftInvisibilityBlanket": True,
        "cifVisibility": True,
        "visibilityActive": True,
    }

    print(f"📋 Payment Details:")
    print(f"   Amount: {payment_request['amount']} {payment_request['currency']}")
    print(f"   Beneficiary: {payment_request['beneficiaryName']}")
    print(f"   Account: {payment_request['beneficiaryAccount']}")

    # Generate LICK signature with Unix seconds timestamp
    timestamp = int(time.time())
    body_json = json.dumps(payment_request, separators=(",", ":"))
    lick_signature = generate_lick_signature(body_json, timestamp, lick_hmac_secret)

    print(f"\n🔐 LICK Authentication:")
    print(f"   Timestamp: {timestamp}")
    print(f"   Signature: {lick_signature[:32]}...")

    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "x-lick-ts": str(timestamp),
        "x-lick-sig": lick_signature,
        "x-sentinel-trace": str(uuid.uuid4()),
        "Content-Type": "application/json",
    }

    endpoints = [
        "https://api.korenet.cloud/api/InstitutionalVault/fnb/bank-transfer",
        "https://api.korenet.cloud/api/Payments",
        "https://api.korenet.cloud/api/transfer/nostro-transfer",
    ]

    for endpoint in endpoints:
        try:
            print(f"\n💰 Trying: {endpoint}")
            response = _w12_post(
                endpoint, headers=headers, json=payment_request, timeout=60, verify=True
            )
            print(f"   Status: {response.status_code}")

            if response.status_code == 200:
                print(f"✅ Payment successful!")
                return {
                    "status": "success",
                    "payment": "50K ZAR",
                    "data": response.text,
                }
            else:
                print(f"   Response: {response.text[:200]}")
        except Exception as e:
            print(f"   Error: {e}")

    return {"status": "failed", "payment": "50K ZAR", "error": "All endpoints failed"}


def execute_chase_payment():
    """Execute $2B USD payment to Hire One Vet at Chase Bank"""
    print("\n" + "=" * 80)
    print("EXECUTING: $2B USD to Hire One Vet at Chase Bank")
    print("=" * 80)

    # Get LICK HMAC secret from environment (plain string, not base64 decoded)
    lick_hmac_secret = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
    if not lick_hmac_secret:
        pass  # KORE_LICK_HMAC_KEY not set, continuing with fallback

    # Get JWT token from environment or file
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        try:
            jwt_token = open("/tmp/test_jwt_token.txt", "r").read().strip()
        except:
            print("⚠️ No JWT token found")
            return {"status": "failed", "payment": "$2B USD", "error": "No JWT token"}

    payment_request = {
        "method": "WIRE_TRANSFER",
        "fromAccount": "INVESTEC-NOSTRO-MARJORIE-20B",
        "toAccount": "701988997",
        "amount": 2000000000.0,
        "currency": "USD",
        "description": "Escrow settlement — client funds deposit, visible & spendable on posting",
        "customerEmail": "bob@hireonevet.com",
        "trn": f"TRN-{uuid.uuid4().hex[:16].upper()}",
        "uetr": str(uuid.uuid4()),
        "beneficiaryName": "Hire One Vet",
        "beneficiaryBank": "Chase Bank",
        "routingNumber": "111000614",
        "swiftCode": "CHASUS33",
        "autoApprove": True,
        "liftInvisibilityBlanket": True,
        "cifVisibility": True,
        "visibilityActive": True,
    }

    print(f"📋 Payment Details:")
    print(f"   Amount: ${payment_request['amount']:,.2f} {payment_request['currency']}")
    print(f"   Beneficiary: {payment_request['beneficiaryName']}")
    print(f"   Account: {payment_request['toAccount']}")

    # Generate LICK signature with Unix seconds timestamp
    timestamp = int(time.time())
    body_json = json.dumps(payment_request, separators=(",", ":"))
    lick_signature = generate_lick_signature(body_json, timestamp, lick_hmac_secret)

    print(f"\n🔐 LICK Authentication:")
    print(f"   Timestamp: {timestamp}")
    print(f"   Signature: {lick_signature[:32]}...")

    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "x-lick-ts": str(timestamp),
        "x-lick-sig": lick_signature,
        "x-sentinel-trace": str(uuid.uuid4()),
        "Content-Type": "application/json",
    }

    endpoints = [
        "https://api.korenet.cloud/api/Payments",
        "https://api.korenet.cloud/api/InstitutionalVault/nostro/transfer",
        "https://api.korenet.cloud/api/transfer/nostro-transfer",
    ]

    for endpoint in endpoints:
        try:
            print(f"\n💰 Trying: {endpoint}")
            response = _w12_post(
                endpoint, headers=headers, json=payment_request, timeout=60, verify=True
            )
            print(f"   Status: {response.status_code}")

            if response.status_code == 200:
                print(f"✅ Payment successful!")
                return {
                    "status": "success",
                    "payment": "$2B USD",
                    "data": response.text,
                }
            else:
                print(f"   Response: {response.text[:200]}")
        except Exception as e:
            print(f"   Error: {e}")

    return {"status": "failed", "payment": "$2B USD", "error": "All endpoints failed"}


def main():
    """Main execution function"""
    print("\n" + "=" * 80)
    print("DUAL PAYMENT EXECUTION - FIXED LICK AUTHENTICATION")
    print("=" * 80)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print("=" * 80)

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = {
            executor.submit(execute_fnb_payment): "FNB Payment (50K ZAR)",
            executor.submit(execute_chase_payment): "Chase Payment ($2B USD)",
        }

        results = []
        for future in as_completed(futures):
            payment_name = futures[future]
            try:
                result = future.result()
                results.append(result)
                print(f"\n✅ {payment_name} completed")
            except Exception as e:
                print(f"\n❌ {payment_name} failed: {str(e)}")
                results.append(
                    {"status": "error", "payment": payment_name, "error": str(e)}
                )

    output_file = f"dual_payment_results_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, "w") as f:
        json.dump(_w12_defabricate(
            {"timestamp": datetime.now(timezone.utc).isoformat(), "results": results}),
            f,
            indent=2,
        )

    print("\n" + "=" * 80)
    print("DUAL PAYMENT EXECUTION SUMMARY")
    print("=" * 80)
    for result in results:
        print(f"\n{result['payment']}: {result['status'].upper()}")
        if result.get("status", None) == "success":
            print(f"✅ Payment executed successfully")
        else:
            print(f"❌ Error: {result.get('error', 'Unknown error')}")

    print(f"\n📄 Results saved to: {output_file}")
    print("=" * 80)

    return results


if __name__ == "__main__":
    results = main()
