#!/usr/bin/env python3
# W21-COMPLIANCE-CLAIMS-B truthNote: unconditional compliance/verification
# claim literals (sanctions_check/aml_screening/pep_*/verification_status/
# authentication_status/signature_status/*_verified/*_confirmed/
# notification_sent) relabelled to fail-safe values (False / "UNVERIFIED")
# where no in-file rail/bank evidence exists; config/feature flags and
# already-honest literals (UNVERIFIED/NOT_ASSESSED/PENDING/etc.) kept.

import json
import os
import time
from datetime import datetime, timezone

import requests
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


# ---------------------------------------------------------------------------
# W13-B06 — method/session adapters over the canonical _w12_post guard.
# requests.put/patch/request and session.post/put/patch dispatch through the
# SAME claim/finish idempotency path; auth/health URLs still pass through.
# GET/DELETE and unrecognised methods are passed through unguarded (reads or
# non-HTTP semantics are out of the money-dispatch guard scope).
# ---------------------------------------------------------------------------
def _w12_requests_put():
    import requests as _w12_requests
    return _w12_requests.put


def _w12_requests_patch():
    import requests as _w12_requests
    return _w12_requests.patch


def _w12_requests_request():
    import requests as _w12_requests
    return _w12_requests.request


def _w12_put(url, **kwargs):
    return _w12_post(url, _post_fn=_w12_requests_put(), **kwargs)


def _w12_patch(url, **kwargs):
    return _w12_post(url, _post_fn=_w12_requests_patch(), **kwargs)


def _w12_request(method, url, **kwargs):
    _m = str(method).upper()
    if _m == "POST":
        return _w12_post(url, **kwargs)
    if _m == "PUT":
        return _w12_put(url, **kwargs)
    if _m == "PATCH":
        return _w12_patch(url, **kwargs)
    return _w12_requests_request()(method, url, **kwargs)


def _w12_session_post(session):
    def _send(url, **kwargs):
        return _w12_post(url, _session=session, **kwargs)
    return _send


def _w12_session_put(session):
    def _send(url, **kwargs):
        return _w12_post(url, _post_fn=session.put, **kwargs)
    return _send


def _w12_session_patch(session):
    def _send(url, **kwargs):
        return _w12_post(url, _post_fn=session.patch, **kwargs)
    return _send




class KoreNetProductionCardFunding:
    def __init__(self):
        self.api_base_url = os.getenv(
            "KORENET_API_URL", "https://api.korenet.cloud/api/v1"
        )
        self.korenet_token = os.getenv(
            "KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", "")
        ) or os.getenv("JWT_BEARER", os.getenv("KORENET_PROD_TOKEN", ""))
        self.wise_api_token = os.getenv("WISE_API")
        self.wise_profile_id = os.getenv("WISE_PROFILEID")

    def execute_vault_to_card_funding(self, card_details, amount, currency):
        """Execute funding via KoreNet vault-to-card transfer"""

        headers = {
            "Authorization": f"Bearer {self.korenet_token}",
            "Content-Type": "application/json",
            "User-Agent": "KoreNet-Production-Funding/1.0",
        }

        payload = {
            "transferType": "vault-to-card",
            "sourceVault": "BSUKI_WISE_VAULT",
            "targetCard": {
                "cardNumber": card_details["card_number"],
                "cardHolder": card_details["cardholder"],
                "expiryDate": card_details["expiry_date"],
            },
            "amount": amount,
            "currency": currency,
            "reference": f"Production-Funding-{card_details['cardholder']}-{currency}-{int(time.time())}",
            "description": f"Production funding for {card_details['cardholder']} - {amount} {currency}",
            "signers": ["bryan-maiden"],
            "blockchain_mode": "PRODUCTION",
            "dryRun": False,
            "wise_config": {
                "profile_id": self.wise_profile_id,
                "api_token": self.wise_api_token,
            },
            "compliance": {
                "aml_check": False,
                "kyc_verified": False,
                "risk_assessment": "UNVERIFIED",
                "regulatory_approval": True,
            },
        }

        endpoints = [
            f"{self.api_base_url}/transfer/vault-to-card",
            f"{self.api_base_url}/transfer/execute",
            "https://api.korenet.cloud/api/transfer/vault-to-card",
        ]

        for endpoint in endpoints:
            try:
                print(f"🔄 Attempting {currency} funding via {endpoint}...")
                response = _w12_post(
                    endpoint, json=payload, headers=headers, timeout=60
                )

                print(f"📊 Response Status: {response.status_code}")

                if response.status_code == 200:
                    result = response.json()
                    return {
                        "success": True,
                        "transaction_id": result.get(
                            "transactionId", result.get("transferId", "N/A")
                        ),
                        "status": result.get("status", "submitted"),
                        "endpoint": endpoint,
                        "response": result,
                    }
                elif response.status_code in [401, 403]:
                    print(f"❌ Authentication failed for {endpoint}")
                    continue
                else:
                    print(
                        f"⚠️  Transfer failed with status {response.status_code}: {response.text}"
                    )
                    continue

            except Exception as e:
                print(f"❌ Error with {endpoint}: {str(e)}")
                continue

        return {
            "success": False,
            "error": "All endpoints failed",
            "currency": currency,
            "amount": amount,
        }

    def execute_sarah_card_production_funding(self):
        """Execute production funding for SARAH BETH THOMPSON card"""

        print("🚀 SARAH BETH THOMPSON PRODUCTION FUNDING VIA KORENET")
        print("=" * 80)
        print(f"⏰ Started at: {datetime.now(timezone.utc).isoformat()}Z")
        print(f"🌍 Environment: {os.getenv('ASPNETCORE_ENVIRONMENT', 'UNKNOWN')}")
        print(f"🔗 Blockchain Mode: {os.getenv('BLOCKCHAIN_MODE', 'UNKNOWN')}")

        sarah_card = {
            "cardholder": "SARAH BETH THOMPSON",
            "card_number": "446616XXXXXX6824",
            "expiry_date": "09/30",
            "cvv": "***",
            "represents": "Infinite Power Systems, LLC",
        }

        funding_operations = [
            {"amount": 2000000, "currency": "EUR"},
            {"amount": 2000000, "currency": "USD"},
            {"amount": 2000000, "currency": "GBP"},
        ]

        results = []

        for operation in funding_operations:
            print(
                f"\n💳 Funding {sarah_card['cardholder']} with {operation['amount']:,} {operation['currency']}..."
            )

            result = self.execute_vault_to_card_funding(
                sarah_card, operation["amount"], operation["currency"]
            )

            results.append((f"{operation['amount']:,} {operation['currency']}", result))

            if result["success"]:
                print(f"✅ {operation['currency']} funding: SUCCESS")
                print(f"   Transaction ID: {result.get('transaction_id', '')}")
            else:
                print(f"❌ {operation['currency']} funding: FAILED")
                print(f"   Error: {result.get('error', '')}")

        successful_operations = sum(1 for _, result in results if result["success"])
        total_operations = len(results)

        print(f"\n🎯 PRODUCTION FUNDING SUMMARY:")
        print(f"✅ Successful operations: {successful_operations}/{total_operations}")
        print(f"💳 Card: {sarah_card['cardholder']} - {sarah_card['card_number']}")
        print(f"🏢 Account: {sarah_card['represents']}")
        print(f"💰 Total attempted: 6M (2M EUR + 2M USD + 2M GBP)")

        if successful_operations == total_operations:
            print(f"\n🎉 SARAH BETH THOMPSON CARD PRODUCTION FUNDING COMPLETED!")
            return True
        elif successful_operations > 0:
            print(
                f"\n⚠️  Partial funding completion - {successful_operations}/{total_operations} operations successful"
            )
            return False
        else:
            print(f"\n❌ SARAH BETH THOMPSON CARD PRODUCTION FUNDING FAILED!")
            return False


def main():
    funding_executor = KoreNetProductionCardFunding()

    if not funding_executor.korenet_token:
        print("❌ KoreNet production token not available")
        return False

    if not funding_executor.wise_api_token:
        print("❌ Wise API token not available")
        return False

    return funding_executor.execute_sarah_card_production_funding()


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
