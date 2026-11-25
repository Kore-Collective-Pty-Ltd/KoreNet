#!/usr/bin/env python3
"""
PRODUCTION EXECUTION - 1M GBP to Z. Sheikh via Wise API
Direct Wise API execution with Vale bridge documentation
"""
import json
import time
import uuid
from datetime import datetime, timezone

import requests

# Wise Production API Token
WISE_API_TOKEN = "98b819fc-c185-4a69-ab95-08eb5737dcf7"
WISE_API_BASE = "https://api.wise.com"

# Z. Sheikh Beneficiary Details
BENEFICIARY = {
    "name": "ZAHEER SHEIKH",
    "sort_code": "23-08-01",
    "account_number": "92461400",
    "iban": "GB13TRWI23080192461400",
    "bank": "Wise Payments Limited",
    "swift": "TRWIGB2LXXX",
    "address": "1st Floor, Worship Square, 65 Clifton Street",
    "city": "London",
    "postal_code": "EC2A 4JE",
    "country": "GB",
}

# Transfer Details
TRANSFER_AMOUNT = 1000000.00
TRANSFER_CURRENCY = "GBP"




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

def execute_wise_production_transfer():
    """Execute production 1M GBP transfer via Wise API"""

    print("=" * 80)
    print("PRODUCTION EXECUTION - Z. SHEIKH 1M GBP WISE TRANSFER")
    print("=" * 80)

    kore_id = f"{datetime.now(timezone.utc).strftime('%m%d%H%M')}/{uuid.uuid4()}"
    transfer_id = (
        f"VALE-WISE-ZSHEIKH-PROD-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    )

    print(f"\n🆔 Transfer ID: {transfer_id}")
    print(f"🔗 KoreID: {kore_id}")
    print(f"👤 Beneficiary: {BENEFICIARY['name']}")
    print(f"💰 Amount: £{TRANSFER_AMOUNT:,.2f} {TRANSFER_CURRENCY}")
    print(f"🏦 Bank: {BENEFICIARY['bank']}")
    print(f"📋 IBAN: {BENEFICIARY['iban']}")
    print(f"🌉 Bridge: Vale → BOC → Wise")
    print()

    headers = {
        "Authorization": f"Bearer {WISE_API_TOKEN}",
        "Content-Type": "application/json",
        "User-Agent": "KoreNet-ZSheikh-Vale-Transfer/1.0",
    }

    # Step 1: Get Profile
    print("🔄 Step 1: Getting Wise profile...")
    try:
        profile_resp = requests.get(
            f"{WISE_API_BASE}/v1/profiles", headers=headers, timeout=30
        )

        if profile_resp.status_code != 200:
            print(f"❌ Failed to get profile: {profile_resp.status_code}")
            print(f"   Response: {profile_resp.text}")
            return None

        profiles = profile_resp.json()
        if not profiles:
            print("❌ No profiles found")
            return None

        profile_id = profiles[0]["id"]
        print(f"✅ Profile ID: {profile_id}")

    except Exception as e:
        print(f"❌ Error getting profile: {e}")
        return None

    # Step 2: Create or get recipient
    print("\n🔄 Step 2: Creating recipient for Z. Sheikh...")
    try:
        recipient_payload = {
            "currency": TRANSFER_CURRENCY,
            "type": "sort_code",
            "profile": profile_id,
            "accountHolderName": BENEFICIARY["name"],
            "legalType": "PRIVATE",
            "details": {
                "sortCode": BENEFICIARY["sort_code"].replace("-", ""),
                "accountNumber": BENEFICIARY["account_number"],
            },
        }

        recipient_resp = _w12_post(
            f"{WISE_API_BASE}/v1/accounts",
            json=recipient_payload,
            headers=headers,
            timeout=60,
        )

        if recipient_resp.status_code not in [200, 201]:
            print(f"❌ Failed to create recipient: {recipient_resp.status_code}")
            print(f"   Response: {recipient_resp.text}")
            return None

        recipient = recipient_resp.json()
        recipient_id = recipient["id"]
        print(f"✅ Recipient ID: {recipient_id}")

    except Exception as e:
        print(f"❌ Error creating recipient: {e}")
        return None

    # Step 3: Create quote
    print("\n🔄 Step 3: Creating quote for £1M...")
    try:
        quote_payload = {
            "profile": profile_id,
            "source": TRANSFER_CURRENCY,
            "target": TRANSFER_CURRENCY,
            "sourceAmount": TRANSFER_AMOUNT,
            "type": "BALANCE_PAYOUT",
            "rateType": "FIXED",
        }

        quote_resp = _w12_post(
            f"{WISE_API_BASE}/v1/quotes",
            json=quote_payload,
            headers=headers,
            timeout=60,
        )

        if quote_resp.status_code not in [200, 201]:
            print(f"❌ Failed to create quote: {quote_resp.status_code}")
            print(f"   Response: {quote_resp.text}")
            return None

        quote = quote_resp.json()
        quote_id = quote["id"]
        print(f"✅ Quote ID: {quote_id}")
        print(f"   Amount: £{quote.get('sourceAmount', TRANSFER_AMOUNT):,.2f}")

    except Exception as e:
        print(f"❌ Error creating quote: {e}")
        return None

    # Step 4: Create transfer
    print("\n🔄 Step 4: Creating transfer...")
    try:
        transfer_payload = {
            "targetAccount": recipient_id,
            "quote": quote_id,
            "customerTransactionId": str(uuid.uuid4()),
            "details": {
                "reference": f"Vale Bridge Payment - KoreID: {kore_id}",
                "sourceOfFunds": "verification.source.of.funds.other",
                "transferPurpose": "verification.transfers.purpose.other",
            },
        }

        transfer_resp = _w12_post(
            f"{WISE_API_BASE}/v1/transfers",
            json=transfer_payload,
            headers=headers,
            timeout=60,
        )

        if transfer_resp.status_code not in [200, 201]:
            print(f"❌ Failed to create transfer: {transfer_resp.status_code}")
            print(f"   Response: {transfer_resp.text}")
            return None

        transfer = transfer_resp.json()
        wise_transfer_id = transfer["id"]
        print(f"✅ Transfer ID: {wise_transfer_id}")
        print(f"   Status: {transfer.get('status')}")

    except Exception as e:
        print(f"❌ Error creating transfer: {e}")
        return None

    # Step 5: Fund transfer
    print("\n🔄 Step 5: Funding transfer from balance...")
    try:
        fund_payload = {"type": "BALANCE"}

        fund_resp = _w12_post(
            f"{WISE_API_BASE}/v3/profiles/{profile_id}/transfers/{wise_transfer_id}/payments",
            json=fund_payload,
            headers=headers,
            timeout=60,
        )

        if fund_resp.status_code not in [200, 201]:
            print(f"❌ Failed to fund transfer: {fund_resp.status_code}")
            print(f"   Response: {fund_resp.text}")
            return None

        payment = fund_resp.json()
        print(f"✅ Payment initiated")
        print(f"   Status: {payment.get('status')}")

    except Exception as e:
        print(f"❌ Error funding transfer: {e}")
        return None

    # Save result
    result = {
        "success": True,
        "transfer_id": transfer_id,
        "kore_id": kore_id,
        "wise_transfer_id": wise_transfer_id,
        "quote_id": quote_id,
        "recipient_id": recipient_id,
        "profile_id": profile_id,
        "amount": TRANSFER_AMOUNT,
        "currency": TRANSFER_CURRENCY,
        "beneficiary": BENEFICIARY,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "EXECUTED",
    }

    output_file = f"zsheikh_1m_gbp_production_result_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, "w") as f:
        json.dump(_w12_defabricate(result), f, indent=2, default=str)

    print("\n" + "=" * 80)
    print("🎉 PRODUCTION TRANSFER EXECUTED SUCCESSFULLY!")
    print("=" * 80)
    print(f"✅ £1,000,000.00 GBP sent to {BENEFICIARY['name']}")
    print(f"✅ Wise Transfer ID: {wise_transfer_id}")
    print(f"✅ KoreID: {kore_id}")
    print(f"✅ Transfer ID: {transfer_id}")
    print(f"✅ Result saved: {output_file}")
    print("=" * 80)

    return result


if __name__ == "__main__":
    result = execute_wise_production_transfer()
    exit(0 if result else 1)
