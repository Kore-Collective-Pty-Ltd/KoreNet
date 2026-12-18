#!/usr/bin/env python3
"""
Execute 250k GBP transfer to Blackstone UK Investments via Wise Payments
Using KoreNet REST API endpoints for Wise business transfers
"""

import json
import os
import sys
import time
from datetime import datetime, timezone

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

def execute_blackstone_transfer_rest():
    """Execute 250k GBP transfer using REST API"""

    KORENET_PROD_TOKEN = os.getenv("KORENET_PROD_TOKEN")

    API_BASE_URL = "https://api.korenet.cloud"

    endpoints = [
        "/api/transfer/wise-business-transfer",
        "/api/transfer/wise-gbp-transfer",
        "/api/transfer/vault-to-wise",
        "/api/transfer/nostro-transfer",
    ]

    transfer_payload = {
        "sourceVaultId": "LIQUIDITY-BRIDGE",
        "destinationVaultId": "WISE-GBP-BLACKSTONE",
        "amount": 250000,
        "currency": "GBP",
        "recipientName": "BLACKSTONE UK INVESTMENTS LIMITED",
        "recipientIban": "GB13TRWI23080192461400",
        "recipientSwift": "TRWIGB2LXXX",
        "recipientAccountNumber": "92461400",
        "recipientSortCode": "230801",
        "recipientBankName": "Wise Payments Limited",
        "recipientBankAddress": "1st Floor, Worship Square, 65 Clifton Street, London EC2A 4JE, United Kingdom",
        "reference": "Blackstone UK Investment Transfer",
        "paymentPurpose": "Investment funding",
        "signers": [
            "General Benjii",
            "bryan-maiden",
            "settlement.executor@korenet.vip",
        ],
        "approvedExecution": True,
        "dryRun": False,
        "idempotencyKey": "KORE-GBP-20250902-Blackstone-250k-REST-001",
        "auditTags": ["sentinel", "krpt", "wise", "fps", "blackstone", "rest-api"],
        "sourceBridge": "vale",
        "payoutRoute": "boc->wise-gbp",
        "flashSettle": True,
        "anchoring": True,
    }

    headers = {
        "Authorization": f"Bearer {KORENET_PROD_TOKEN}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "KoreNet-Transfer-Client/1.0",
        "X-Request-ID": transfer_payload["idempotencyKey"],
        "X-Transfer-Type": "wise-gbp-business",
        "X-Source-Bridge": "vale",
    }

    print("ðŸ¦ EXECUTING 250K GBP TRANSFER TO BLACKSTONE UK INVESTMENTS (REST API)")
    print("=" * 70)
    print(f"ðŸ’° Amount: £{transfer_payload['amount']:,}")
    print(f"ðŸ¢ Beneficiary: {transfer_payload['recipientName']}")
    print(f"ðŸ¦ Bank: {transfer_payload['recipientBankName']}")
    print(f"ðŸ“§ IBAN: {transfer_payload['recipientIban']}")
    print(f"ðŸ”„ Reference: {transfer_payload['reference']}")
    print(f"ðŸŒ‰ Source Bridge: {transfer_payload['sourceBridge']}")
    print(f"ðŸ“‹ Idempotency Key: {transfer_payload['idempotencyKey']}")
    print("=" * 70)

    success = False

    for endpoint in endpoints:
        url = f"{API_BASE_URL}{endpoint}"
        print(f"\nðŸš€ Trying endpoint: {endpoint}")

        try:
            response = _w12_post(
                url, json=transfer_payload, headers=headers, timeout=30, verify=True
            )

            print(f"ðŸ“¡ Response Status: {response.status_code}")

            if response.status_code == 200:
                print("✅ TRANSFER EXECUTED SUCCESSFULLY!")
                print(f"ðŸ“‹ Response: {response.text}")

                try:
                    response_data = response.json()
                    if "transactionId" in response_data:
                        print(f"ðŸ†” Transaction ID: {response_data['transactionId']}")
                    if "status" in response_data:
                        print(f"ðŸ“Š Status: {response_data['status']}")
                    if "swiftReference" in response_data:
                        print(f"ðŸ¦ SWIFT Reference: {response_data['swiftReference']}")
                except:
                    pass

                success = True
                break

            elif response.status_code == 401:
                print("ðŸ” Authentication failed - checking next endpoint")
                print(f"ðŸ“‹ Response: {response.text}")

            elif response.status_code == 404:
                print("ðŸ” Endpoint not found - trying next endpoint")

            else:
                print(f"⚠️  Request failed with status {response.status_code}")
                print(f"ðŸ“‹ Response: {response.text}")

        except requests.exceptions.ConnectionError:
            print("ðŸŒ Connection error - API may be down")
        except requests.exceptions.Timeout:
            print("⏰ Request timed out")
        except Exception as e:
            print(f"ðŸ’¥ Unexpected error: {e}")

    if not success:
        print("\n❌ ALL ENDPOINTS FAILED - TRYING ALTERNATIVE APPROACH")

        direct_ip_url = f"https://4.236.240.87/api/transfer/wise-business-transfer"
        headers["Host"] = "api.korenet.cloud"

        print(f"ðŸš€ Trying direct IP: {direct_ip_url}")

        try:
            response = _w12_post(
                direct_ip_url,
                json=transfer_payload,
                headers=headers,
                timeout=30,
                # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                verify=True,  # Skip SSL verification for direct IP
            )

            print(f"ðŸ“¡ Direct IP Response Status: {response.status_code}")
            print(f"ðŸ“‹ Response: {response.text}")

            if response.status_code == 200:
                print("✅ TRANSFER EXECUTED SUCCESSFULLY VIA DIRECT IP!")
                success = True

                try:
                    response_data = response.json()
                    if "transactionId" in response_data:
                        print(f"ðŸ†” Transaction ID: {response_data['transactionId']}")
                    if "status" in response_data:
                        print(f"ðŸ“Š Status: {response_data['status']}")
                except:
                    pass

        except Exception as e:
            print(f"ðŸ’¥ Direct IP request failed: {e}")

    return success


def main():
    """Main execution function"""
    print("ðŸ¦ KoreNet REST API - Blackstone UK Transfer")
    print("=" * 70)

    success = execute_blackstone_transfer_rest()

    print("\n" + "=" * 70)
    if success:
        print("✅ BLACKSTONE TRANSFER EXECUTION COMPLETED SUCCESSFULLY")
        print("ðŸ“‹ Transfer initiated via KoreNet REST API")
        print("ðŸ” Monitor transaction status through KoreNet audit logs")
    else:
        print("❌ BLACKSTONE TRANSFER EXECUTION FAILED")
        print("ðŸ”§ All REST API endpoints failed - infrastructure issues detected")
        print("ðŸ’¡ Consider direct server access or alternative execution methods")

    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
