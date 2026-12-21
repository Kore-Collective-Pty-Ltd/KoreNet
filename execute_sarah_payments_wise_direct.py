import os

#!/usr/bin/env python3
"""
Sarah Thompson Emergency Payments - Direct Wise API Execution
Executes fiat transfers directly via Wise API, bypassing KoreNet infrastructure issues

IMPORTANT: This script only handles fiat transfers. Bitcoin transfers require external
API credentials (BitGo, BlockCypher, Fireblocks) which are not available.
"""

import json
import time
import uuid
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


# ---------------------------------------------------------------------------
# W12-FINAL-AUDIT — de-fabrication pass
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



WISE_API_TOKEN = os.getenv("WISE_API_TOKEN")
WISE_API_BASE = "https://api.transferwise.com"
WISE_PROFILE_ID = 70201339  # Infinite Power Systems, LLC

FIAT_PAYMENTS = [
    {
        "payment_id": "SARAH-EMERGENCY-004",
        "amount": 20000.0,
        "currency": "USD",
        "account_holder": "Sarah Beth Thompson",
        "account_number": "458148146692943",
        "routing": "026009593",
        "bank_name": "Bank of America",
        "address": {
            "line1": "123 Main St",
            "city": "New York",
            "state": "NY",
            "zip": "10001",
            "country": "US",
        },
        "priority": "YELLOW",
    }
]

BITCOIN_PAYMENTS = [
    {
        "payment_id": "SARAH-EMERGENCY-001",
        "amount": 2500.0,
        "currency": "BTC",
        "address": "3696XiiWCSGm76H8SYEdLFuVbL5L2FTApz",
        "destination": "Fidelity Crypto",
        "priority": "RED",
        "status": "BLOCKED - No external API credentials available",
    },
    {
        "payment_id": "SARAH-EMERGENCY-002",
        "amount": 10.0,
        "currency": "BTC",
        "address": "1JwZtJ3cc15DF2h7qC5pSu2fPMjamBtrr",
        "destination": "Binance",
        "priority": "RED",
        "status": "BLOCKED - No external API credentials available",
    },
    {
        "payment_id": "SARAH-EMERGENCY-003",
        "amount": 0.5,
        "currency": "BTC",
        "address": "1JwZtJ3cc15DF2h7qC5pSu2fPMjamBtrr",
        "destination": "Binance",
        "priority": "YELLOW",
        "status": "BLOCKED - No external API credentials available",
    },
]

SWIFT_PAYMENT = {
    "payment_id": "SARAH-EMERGENCY-005",
    "amount": 9000000.0,
    "currency": "USD",
    "account_holder": "Sarah Beth Thompson",
    "account_number": "466024726988",
    "swift_bic": "BOFAUS3N",
    "bank_name": "Fidelity",
    "priority": "YELLOW",
    "status": "BLOCKED - Requires SWIFT provider (not available via Wise)",
}


def create_wise_recipient(payment):
    """Create Wise recipient for wire transfer"""
    print(f"\n📝 Creating Wise recipient for {payment['payment_id']}...")

    headers = {
        "Authorization": f"Bearer {WISE_API_TOKEN}",
        "Content-Type": "application/json",
    }

    recipient_payload = {
        "currency": payment["currency"],
        "type": "wire",
        "profile": WISE_PROFILE_ID,
        "ownedByCustomer": False,
        "accountHolderName": payment["account_holder"],
        "legalType": "PRIVATE",
        "details": {
            "address": {
                "country": payment["address"]["country"],
                "city": payment["address"]["city"],
                "postCode": payment["address"]["zip"],
                "firstLine": payment["address"]["line1"],
                "state": payment["address"]["state"],
            },
            "accountNumber": payment["account_number"],
            "routingNumber": payment["routing"],
            "accountType": "CHECKING",
            "bankName": payment["bank_name"],
        },
    }

    try:
        response = _w12_post(
            f"{WISE_API_BASE}/v1/accounts",
            headers=headers,
            json=recipient_payload,
            timeout=30,
        )

        print(f"Response Status: {response.status_code}")
        print(f"Response: {response.text[:500]}")

        if response.status_code in [200, 201]:
            recipient_data = response.json()
            print(f"✅ Recipient created: {recipient_data.get('id')}")
            return recipient_data
        else:
            print(f"❌ Failed to create recipient: {response.text}")
            return None

    except Exception as e:
        print(f"❌ Error creating recipient: {e}")
        return None


def create_wise_quote(payment):
    """Create Wise quote for transfer"""
    print(f"\n💰 Creating Wise quote for {payment['payment_id']}...")

    headers = {
        "Authorization": f"Bearer {WISE_API_TOKEN}",
        "Content-Type": "application/json",
    }

    quote_payload = {
        "sourceCurrency": payment["currency"],
        "targetCurrency": payment["currency"],
        "sourceAmount": payment["amount"],
        "profile": WISE_PROFILE_ID,
    }

    try:
        response = _w12_post(
            f"{WISE_API_BASE}/v3/profiles/{WISE_PROFILE_ID}/quotes",
            headers=headers,
            json=quote_payload,
            timeout=30,
        )

        print(f"Response Status: {response.status_code}")

        if response.status_code in [200, 201]:
            quote_data = response.json()
            print(f"✅ Quote created: {quote_data.get('id')}")
            return quote_data
        else:
            print(f"❌ Failed to create quote: {response.text}")
            return None

    except Exception as e:
        print(f"❌ Error creating quote: {e}")
        return None


def execute_wise_transfer(payment, quote_id, recipient_id):
    """Execute Wise transfer"""
    print(f"\n🚀 Executing Wise transfer for {payment['payment_id']}...")

    headers = {
        "Authorization": f"Bearer {WISE_API_TOKEN}",
        "Content-Type": "application/json",
    }

    transfer_payload = {
        "targetAccount": recipient_id,
        "quoteUuid": quote_id,
        "customerTransactionId": str(uuid.uuid4()),
        "details": {
            "reference": f"SARAH-EMERGENCY-{payment['payment_id']}-{int(time.time())}",
            "transferPurpose": "EMERGENCY_PAYMENT",
            "sourceOfFunds": "BUSINESS_OPERATIONS",
        },
    }

    try:
        response = _w12_post(
            f"{WISE_API_BASE}/v1/transfers",
            headers=headers,
            json=transfer_payload,
            timeout=30,
        )

        print(f"Response Status: {response.status_code}")
        print(f"Response: {response.text[:500]}")

        if response.status_code in [200, 201]:
            transfer_data = response.json()
            print(f"✅ Transfer created: {transfer_data.get('id')}")
            return transfer_data
        else:
            print(f"❌ Failed to create transfer: {response.text}")
            return None

    except Exception as e:
        print(f"❌ Error creating transfer: {e}")
        return None


def main():
    print("=" * 80)
    print("SARAH THOMPSON EMERGENCY PAYMENTS - DIRECT WISE API EXECUTION")
    print("=" * 80)
    print()
    print("⚠️  INFRASTRUCTURE STATUS:")
    print("    - KoreNet API: Not accessible")
    print("    - Fabric gRPC: Not accessible")
    print("    - Bitcoin Core: Not synced (63%)")
    print("    - External Bitcoin APIs: No credentials available")
    print()
    print("✅ AVAILABLE: Wise API (direct access)")
    print()
    print(f"Fiat Transfers: 1 payment (${20000:,.2f} USD)")
    print(
        f"SWIFT Transfers: 1 payment (${9000000:,.2f} USD) - BLOCKED (requires SWIFT provider)"
    )
    print(f"Bitcoin Transfers: 3 payments (2,510.5 BTC) - BLOCKED (no API credentials)")
    print()

    results = []

    print("=" * 80)
    print("EXECUTING WISE TRANSFER")
    print("=" * 80)

    for payment in FIAT_PAYMENTS:
        print(f"\n{'='*80}")
        print(f"💵 {payment['payment_id']}: ${payment['amount']:,.2f} USD")
        print(f"{'='*80}")

        recipient = create_wise_recipient(payment)
        if not recipient:
            results.append(
                {
                    "payment_id": payment.get("payment_id", None),
                    "status": "FAILED",
                    "reason": "Failed to create Wise recipient",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
            continue

        quote = create_wise_quote(payment)
        if not quote:
            results.append(
                {
                    "payment_id": payment.get("payment_id", None),
                    "status": "FAILED",
                    "reason": "Failed to create Wise quote",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
            continue

        transfer = execute_wise_transfer(payment, quote.get("id"), recipient.get("id"))
        if transfer:
            results.append(
                {
                    "payment_id": payment.get("payment_id", None),
                    "status": "INSTRUCTION_PREPARED",
                    "transfer_id": transfer.get("id"),
                    "quote_id": quote.get("id"),
                    "recipient_id": recipient.get("id"),
                    "amount": payment["amount"],
                    "currency": payment["currency"],
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
        else:
            results.append(
                {
                    "payment_id": payment.get("payment_id", None),
                    "status": "FAILED",
                    "reason": "Failed to execute Wise transfer",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )

    print("\n" + "=" * 80)
    print("BLOCKED PAYMENTS")
    print("=" * 80)

    print(
        f"\n❌ {SWIFT_PAYMENT['payment_id']}: ${SWIFT_PAYMENT['amount']:,.2f} USD to {SWIFT_PAYMENT['bank_name']}"
    )
    print(f"   Status: {SWIFT_PAYMENT.get('status', 'unknown')}")
    print(f"   SWIFT BIC: {SWIFT_PAYMENT['swift_bic']}")
    results.append(
        {
            "payment_id": SWIFT_PAYMENT["payment_id"],
            "status": "BLOCKED",
            "reason": "Requires SWIFT provider - not available via Wise API",
            "alternative": "Use KoreNet Fabric ExecuteTreasuryTransfer or external SWIFT provider",
        }
    )

    for payment in BITCOIN_PAYMENTS:
        print(
            f"\n❌ {payment['payment_id']}: {payment['amount']} {payment['currency']} to {payment['destination']}"
        )
        print(f"   Status: {payment.get('status', 'unknown')}")
        print(f"   Address: {payment['address']}")
        results.append(
            {
                "payment_id": payment.get("payment_id", None),
                "status": "BLOCKED",
                "reason": "No external Bitcoin API credentials available (BitGo, BlockCypher, Fireblocks)",
                "alternative": "Provide external API credentials or wait for Bitcoin Core to sync",
            }
        )

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = f"/tmp/sarah_wise_direct_execution_{timestamp}.json"

    summary = {
        "timestamp": timestamp,
        "execution_method": "Direct Wise API",
        "wise_transfers": {
            "attempted": len(FIAT_PAYMENTS),
            "results": [r for r in results if r["payment_id"] == "SARAH-EMERGENCY-004"],
        },
        "swift_transfers": {
            "blocked": 1,
            "reason": "Requires SWIFT provider",
            "results": [r for r in results if r["payment_id"] == "SARAH-EMERGENCY-005"],
        },
        "bitcoin_transfers": {
            "blocked": len(BITCOIN_PAYMENTS),
            "reason": "No external API credentials available",
            "results": [
                r
                for r in results
                if r["payment_id"]
                in ["SARAH-EMERGENCY-001", "SARAH-EMERGENCY-002", "SARAH-EMERGENCY-003"]
            ],
        },
        "all_results": results,
    }

    with open(output_file, "w") as f:
        json.dump(_w12_defabricate(summary), f, indent=2, default=str)

    print("\n" + "=" * 80)
    print("EXECUTION SUMMARY")
    print("=" * 80)

    success_count = len([r for r in results if r.get("status") == "SUCCESS"])
    failed_count = len([r for r in results if r.get("status") == "FAILED"])
    blocked_count = len([r for r in results if r.get("status") == "BLOCKED"])

    print(f"\n✅ Successful: {success_count}")
    print(f"❌ Failed: {failed_count}")
    print(f"🚫 Blocked: {blocked_count}")
    print(f"\n📄 Results saved: {output_file}")
    print()
    print("⚠️  NEXT STEPS:")
    print(
        "   1. For SWIFT transfer ($9M): Provide SWIFT provider credentials or use KoreNet Fabric"
    )
    print(
        "   2. For Bitcoin transfers (2,510.5 BTC): Provide external API credentials (BitGo/BlockCypher/Fireblocks)"
    )
    print("   3. Generate comprehensive KIP Report Pack PDFs for completed transfers")
    print()

    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
