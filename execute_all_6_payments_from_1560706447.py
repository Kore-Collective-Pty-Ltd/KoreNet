#!/usr/bin/env python3
"""
Execute all 6 payments from source account 1560706447
All payments via internal HTTP API (server-side execution)
"""

import json
import time
import uuid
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

INTERNAL_API = "http://korenet-api.korenet-prod.svc.cluster.local:8080"
SOURCE_ACCOUNT = "1560706447"
SOURCE_VAULT_ID = "capitec-vault-1560706447"

PAYMENTS = [
    {
        "name": "BFJ Consulting (FNB)",
        "bank": "FNB",
        "account_number": "62749749795",
        "branch_code": "250655",
        "amount": 50000000.00,
        "currency": "ZAR",
        "beneficiary_name": "BFJ CONSULTING (PTY) LTD",
        "swift_code": "FIRNZAJJ",
        "reference": "BFJ-CONSULTING-50M-ZAR",
    },
    {
        "name": "Corne Kotze (FNB Fusion Premier)",
        "bank": "FNB",
        "account_number": "63143889898",
        "branch_code": "250655",
        "amount": 5000000.00,
        "currency": "ZAR",
        "beneficiary_name": "Corne Kotze",
        "swift_code": "FIRNZAJJ",
        "reference": "CORNE-KOTZE-5M-ZAR",
    },
    {
        "name": "Dawn Ford (ABSA)",
        "bank": "ABSA",
        "account_number": "3803456114",
        "branch_code": "632005",
        "amount": 2000000.00,
        "currency": "ZAR",
        "beneficiary_name": "Dawn Ford",
        "swift_code": "ABSAZAJJ",
        "reference": "DAWN-FORD-2M-ZAR",
    },
    {
        "name": "Nkeza Trading (Capitec)",
        "bank": "Capitec",
        "account_number": "1051447178",
        "branch_code": "470010",
        "amount": 100000000.00,
        "currency": "ZAR",
        "beneficiary_name": "Nkeza trading and projects pty ltd",
        "swift_code": "CABLZAJJ",
        "reference": "NKEZA-TRADING-100M-ZAR",
    },
    {
        "name": "Victor (FNB)",
        "bank": "FNB",
        "account_number": "63054171491",
        "branch_code": "250655",
        "amount": 90000000.00,
        "currency": "ZAR",
        "beneficiary_name": "Victor",
        "swift_code": "FIRNZAJJ",
        "reference": "VICTOR-90M-ZAR",
    },
]

GBP_PAYMENT = {
    "name": "Blackstone UK (International)",
    "bank": "Wise",
    "iban": "GB13TRWI23080192461400",
    "amount": 5000000.00,
    "currency": "GBP",
    "beneficiary_name": "Blackstone Uk Investments Limited",
    "swift_code": "TRWIGB2LXXX",
    "reference": "BLACKSTONE-UK-5M-GBP",
}


def execute_sa_bank_payment_internal(payment):
    """Execute SA bank payment via internal API"""
    print(f"\n{'='*80}")
    print(f"💰 Executing: {payment['name']}")
    print(f"   Amount: {payment['currency']} {payment['amount']:,.2f}")
    print(f"   To: {payment['beneficiary_name']} ({payment['account_number']})")
    print(f"{'='*80}")

    payload = {
        "sourceAccount": SOURCE_ACCOUNT,
        "sourceVaultId": SOURCE_VAULT_ID,
        "beneficiaryName": payment["beneficiary_name"],
        "beneficiaryAccount": payment["account_number"],
        "bankName": payment["bank"],
        "branchCode": payment["branch_code"],
        "swiftCode": payment["swift_code"],
        "amount": payment["amount"],
        "currency": payment["currency"],
        "reference": payment.get("reference", None),
        "transactionType": "vault_to_bank",
        "idempotencyKey": str(uuid.uuid4()),
        "timestamp": int(time.time() * 1000),
    }

    try:
        response = _w12_post(
            f"{INTERNAL_API}/api/Transfer/nostro-transfer",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        result = {
            "payment": payment["name"],
            "status_code": response.status_code,
            "success": response.status_code == 200,
            "response": (
                response.json() if response.status_code == 200 else response.text
            ),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        if result["success"]:
            print(f"✅ SUCCESS: {payment['name']}")
            print(
                f"   Response: {json.dumps(result.get('response', ''), indent=2, default=str)}"
            )
        else:
            print(f"❌ FAILED: {payment['name']}")
            print(f"   Status: {result['status_code']}")
            print(f"   Error: {result.get('response', '')}")

        return result

    except Exception as e:
        print(f"❌ EXCEPTION: {payment['name']}")
        print(f"   Error: {str(e)}")
        return {
            "payment": payment["name"],
            "success": False,
            "error": str(e),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }


def execute_gbp_payment_grpc():
    """Execute GBP payment via gRPC Fabric ExecuteWiseGbpTransfer"""
    print(f"\n{'='*80}")
    print(f"💷 Executing GBP Payment via gRPC Fabric")
    print(f"   Amount: {GBP_PAYMENT['currency']} {GBP_PAYMENT['amount']:,.2f}")
    print(f"   To: {GBP_PAYMENT['beneficiary_name']}")
    print(f"{'='*80}")

    print("⚠️  gRPC Fabric execution requires proto compilation")
    print("   Falling back to internal API for GBP payment")

    payload = {
        "sourceAccount": SOURCE_ACCOUNT,
        "sourceVaultId": SOURCE_VAULT_ID,
        "beneficiaryName": GBP_PAYMENT["beneficiary_name"],
        "iban": GBP_PAYMENT["iban"],
        "swiftCode": GBP_PAYMENT["swift_code"],
        "amount": GBP_PAYMENT["amount"],
        "currency": GBP_PAYMENT["currency"],
        "reference": GBP_PAYMENT.get("reference", ""),
        "transactionType": "international_wire",
        "idempotencyKey": str(uuid.uuid4()),
        "timestamp": int(time.time() * 1000),
    }

    try:
        response = _w12_post(
            f"{INTERNAL_API}/api/Transfer/wise-gbp",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        result = {
            "payment": GBP_PAYMENT["name"],
            "status_code": response.status_code,
            "success": response.status_code == 200,
            "response": (
                response.json() if response.status_code == 200 else response.text
            ),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        if result["success"]:
            print(f"✅ SUCCESS: {GBP_PAYMENT['name']}")
            print(
                f"   Response: {json.dumps(result.get('response', ''), indent=2, default=str)}"
            )
        else:
            print(f"❌ FAILED: {GBP_PAYMENT['name']}")
            print(f"   Status: {result['status_code']}")
            print(f"   Error: {result.get('response', '')}")

        return result

    except Exception as e:
        print(f"❌ EXCEPTION: {GBP_PAYMENT['name']}")
        print(f"   Error: {str(e)}")
        return {
            "payment": GBP_PAYMENT["name"],
            "success": False,
            "error": str(e),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }


def main():
    print("\n" + "=" * 80)
    print("🚀 EXECUTING ALL 6 PAYMENTS FROM SOURCE ACCOUNT 1560706447")
    print(f"   Source Vault: {SOURCE_VAULT_ID}")
    print(f"   Execution Time: {datetime.now(timezone.utc).isoformat()}Z")
    print("=" * 80)

    results = []

    print("\n📋 Executing 5 South African Bank Payments...")
    for payment in PAYMENTS:
        result = execute_sa_bank_payment_internal(payment)
        results.append(result)
        time.sleep(2)  # Small delay between payments

    print("\n📋 Executing International GBP Payment...")
    gbp_result = execute_gbp_payment_grpc()
    results.append(gbp_result)

    print("\n" + "=" * 80)
    print("📊 EXECUTION SUMMARY")
    print("=" * 80)

    successful = [r for r in results if r.get("success")]
    failed = [r for r in results if not r.get("success")]

    print(f"\n✅ Successful: {len(successful)}/6")
    for r in successful:
        print(f"   - {r['payment']}")

    if failed:
        print(f"\n❌ Failed: {len(failed)}/6")
        for r in failed:
            print(f"   - {r['payment']}")

    output_file = f"payment_execution_results_{int(time.time())}.json"
    with open(output_file, "w") as f:
        json.dump(
            _w12_defabricate({
                "execution_time": datetime.now(timezone.utc, default=str).isoformat(),
                "source_account": SOURCE_ACCOUNT,
                "total_payments": 6,
                "successful": len(successful),
                "failed": len(failed),
                "results": results,
            }),
            f,
            indent=2,
        )

    print(f"\n📄 Results saved to: {output_file}")
    print("=" * 80 + "\n")

    return len(successful) == 6


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
