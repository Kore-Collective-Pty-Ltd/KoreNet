#!/usr/bin/env python3
"""
Trace 90M ZAR FNB Transfer from Common Account to Another FNB Account
Search audit logs and transaction history for the R90M FNB transfer
"""

import os
import requests
import json
from datetime import datetime, timedelta
from typing import List, Dict, Any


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

BASE_URL = "http://4.236.240.87"


def get_auth_headers():
    """Get authentication headers for API requests"""
    _token = os.getenv("KORENET_PROD_TOKEN")
    if not _token:
        raise RuntimeError("KORENET_PROD_TOKEN environment variable is not set. Cannot proceed without a valid production token.")
    return {
        "Authorization": f"Bearer {_token}",
        "Content-Type": "application/json",
    }


def search_90m_fnb_transfers():
    """Search for 90M ZAR FNB transfers in audit logs"""
    print("🔍 Searching for 90M ZAR FNB transfers...")

    end_date = datetime.now()
    start_date = end_date - timedelta(days=30)

    try:
        payload = {
            "startDate": start_date.isoformat(),
            "endDate": end_date.isoformat(),
            "amount": 90000000.00,
            "currency": "ZAR",
            "bankName": "FNB",
            "includeTransferOperations": True,
            "includeAuditTrail": True,
        }

        response = _w12_post(
            f"{BASE_URL}/api/audit/search-transfers",
            json=payload,
            headers=get_auth_headers(),
            timeout=30,
        )

        if response.status_code == 200:
            results = response.json()
            transfers = results.get("transfers", [])
            print(f"✅ Found {len(transfers)} matching transfers")
            return transfers
        else:
            print(f"❌ Search failed: {response.status_code}")
            print(f"Response: {response.text}")
            return []

    except Exception as e:
        print(f"❌ Search exception: {str(e)}")
        return []


def search_fnb_alpha_robotic_transfers():
    """Search for transfers to FNB Alpha Robotic account 63132824037"""
    print("🔍 Searching for transfers to FNB Alpha Robotic account...")

    try:
        payload = {
            "accountNumber": "63132824037",
            "beneficiaryName": "ALPHA ROBOTIC",
            "bankName": "FNB",
            "includeAllAmounts": True,
        }

        response = _w12_post(
            f"{BASE_URL}/api/transfer/search-by-account",
            json=payload,
            headers=get_auth_headers(),
            timeout=30,
        )

        if response.status_code == 200:
            results = response.json()
            transfers = results.get("transfers", [])
            print(f"✅ Found {len(transfers)} transfers to Alpha Robotic account")
            return transfers
        else:
            print(f"❌ Account search failed: {response.status_code}")
            return []

    except Exception as e:
        print(f"❌ Account search exception: {str(e)}")
        return []


def get_transfer_details(transfer_id):
    """Get detailed information about a specific transfer"""
    print(f"📋 Getting details for transfer: {transfer_id}")

    try:
        response = requests.get(
            f"{BASE_URL}/api/transfer/status/{transfer_id}",
            headers=get_auth_headers(),
            timeout=30,
        )

        if response.status_code == 200:
            details = response.json()
            print("✅ Transfer details retrieved")
            return details
        else:
            print(f"❌ Details retrieval failed: {response.status_code}")
            return None

    except Exception as e:
        print(f"❌ Details exception: {str(e)}")
        return None


def search_audit_trail_for_90m():
    """Search audit trail specifically for 90M transfers"""
    print("🔍 Searching audit trail for 90M transfers...")

    try:
        payload = {
            "searchTerm": "90000000",
            "includeAmountSearch": True,
            "currency": "ZAR",
            "operationType": "FNB_TRANSFER",
        }

        response = _w12_post(
            f"{BASE_URL}/api/audit/search",
            json=payload,
            headers=get_auth_headers(),
            timeout=30,
        )

        if response.status_code == 200:
            results = response.json()
            entries = results.get("auditEntries", [])
            print(f"✅ Found {len(entries)} audit entries")
            return entries
        else:
            print(f"❌ Audit search failed: {response.status_code}")
            return []

    except Exception as e:
        print(f"❌ Audit search exception: {str(e)}")
        return []


def display_transfer_trace(transfers, audit_entries):
    """Display comprehensive transfer trace information"""
    print("\n" + "=" * 80)
    print("📊 90M ZAR FNB TRANSFER TRACE RESULTS")
    print("=" * 80)

    if transfers:
        print(f"\n💸 TRANSFER RECORDS ({len(transfers)} found):")
        for i, transfer in enumerate(transfers, 1):
            print(f"\n{i}. Transfer Details:")
            print(f"   Transfer ID: {transfer.get('transferId', 'N/A')}")
            print(
                f"   Amount: {transfer.get('amount', 'N/A')} {transfer.get('currency', '')}"
            )
            print(
                f"   From Account: {transfer.get('fromAccount', transfer.get('sourceVault', 'N/A'))}"
            )
            print(
                f"   To Account: {transfer.get('toAccount', transfer.get('destinationAccount', 'N/A'))}"
            )
            print(f"   Beneficiary: {transfer.get('beneficiaryName', 'N/A')}")
            print(f"   Bank: {transfer.get('bankName', 'N/A')}")
            print(f"   Reference: {transfer.get('reference', 'N/A')}")
            print(f"   Status: {transfer.get('status', 'N/A')}")
            print(
                f"   Created: {transfer.get('createdAt', transfer.get('timestamp', 'N/A'))}"
            )
            print(f"   Completed: {transfer.get('completedAt', 'N/A')}")

            transfer_id = transfer.get("transferId")
            if transfer_id:
                details = get_transfer_details(transfer_id)
                if details:
                    print(f"   SWIFT Reference: {details.get('swiftReference', 'N/A')}")
                    print(f"   Signers: {', '.join(details.get('signers', []))}")

    if audit_entries:
        print(f"\n📋 AUDIT TRAIL ENTRIES ({len(audit_entries)} found):")
        for i, entry in enumerate(audit_entries, 1):
            print(f"\n{i}. Audit Entry:")
            print(f"   Audit ID: {entry.get('auditId', 'N/A')}")
            print(f"   Operation: {entry.get('operation', 'N/A')}")
            print(f"   Amount: {entry.get('amount', 'N/A')}")
            print(f"   User: {entry.get('user', 'N/A')}")
            print(f"   Timestamp: {entry.get('timestamp', 'N/A')}")
            print(f"   Details: {entry.get('details', 'N/A')}")

    if not transfers and not audit_entries:
        print("\n❌ No 90M ZAR FNB transfers found in the system")
        print("   This could mean:")
        print("   • Transfer hasn't been executed yet")
        print("   • Transfer was executed outside the search timeframe")
        print("   • Transfer used different parameters")
        print("   • Search endpoints are not available")


def main():
    """Main function to trace 90M FNB transfer"""
    print("🚀 90M ZAR FNB Transfer Trace")
    print("=" * 50)
    print("Searching for transfers from common account to FNB account")
    print("Target: R90,000,000.00 ZAR transfer")
    print("=" * 50)

    transfers_by_amount = search_90m_fnb_transfers()
    transfers_by_account = search_fnb_alpha_robotic_transfers()
    audit_entries = search_audit_trail_for_90m()

    all_transfers = []
    all_transfers.extend(transfers_by_amount)
    all_transfers.extend(transfers_by_account)

    seen_ids = set()
    unique_transfers = []
    for transfer in all_transfers:
        transfer_id = transfer.get("transferId")
        if transfer_id and transfer_id not in seen_ids:
            seen_ids.add(transfer_id)
            unique_transfers.append(transfer)
        elif not transfer_id:
            unique_transfers.append(transfer)

    display_transfer_trace(unique_transfers, audit_entries)

    print(f"\n🏁 Transfer Trace Complete!")
    print(f"   Timestamp: {datetime.now().isoformat()}")
    print(f"   Total Transfers Found: {len(unique_transfers)}")
    print(f"   Total Audit Entries: {len(audit_entries)}")


if __name__ == "__main__":
    main()
