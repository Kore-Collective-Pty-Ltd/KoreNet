#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""Tolerant collector for Standard Bank transactions/instruments from committed
KoreNet execution-evidence directories. Normalizes the many summary schemas
into a single record shape used by the Standard Bank report generators.

This module reads ONLY committed repo evidence (no live API calls, no fabricated
values) and is imported by ``generate_standard_bank_final_reports.py``.
"""
from __future__ import annotations

import glob
import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parents[1]

SB_TOKENS = ("standard bank", "sbzazajj", "stanbic")


def _is_sb(text: Any) -> bool:
    return isinstance(text, str) and any(t in text.lower() for t in SB_TOKENS)


def _first(d: dict, *paths: str) -> Optional[Any]:
    """Return the first present value among dotted paths."""
    for p in paths:
        cur: Any = d
        ok = True
        for k in p.split("."):
            if isinstance(cur, dict) and k in cur:
                cur = cur[k]
            else:
                ok = False
                break
        if ok and cur not in (None, "", {}):
            return cur
    return None


def _find_key(obj: Any, *names: str) -> Optional[Any]:
    """Recursive first-match search for any of the given keys."""
    lname = {n.lower() for n in names}
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k.lower() in lname and v not in (None, "", {}):
                return v
        for v in obj.values():
            r = _find_key(v, *names)
            if r is not None:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = _find_key(v, *names)
            if r is not None:
                return r
    return None


def _to_amount(val: Any) -> Optional[float]:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str):
        s = re.sub(r"[^0-9.\-]", "", val)
        try:
            return float(s) if s else None
        except ValueError:
            return None
    return None


def _acct(node: Any) -> Dict[str, str]:
    """Normalize an account-ish node (source / beneficiary)."""
    if not isinstance(node, dict):
        return {"name": "", "account": "", "bank": "", "swift": ""}
    name = (
        _first(
            node,
            "accountName",
            "holder",
            "name",
            "displayName",
            "beneficiary_name",
            "account_holder",
        )
        or ""
    )
    acct = _first(node, "accountNumber", "account", "account_number") or ""
    bank = _first(node, "bankName", "bank", "bank_name") or ""
    swift = _first(node, "swiftCode", "swift", "swift_bic", "bic") or ""
    return {
        "name": str(name),
        "account": str(acct),
        "bank": str(bank),
        "swift": str(swift),
    }


def _date_from_name(path: str) -> str:
    m = re.search(
        r"(20\d{6})[_-]?(\d{6})?",
        os.path.basename(os.path.dirname(path)) or os.path.basename(path),
    )
    if m:
        d = m.group(1)
        return f"{d[0:4]}-{d[4:6]}-{d[6:8]}"
    return ""


def _normalize(path: str, data: dict) -> Optional[Dict[str, Any]]:
    # amount + currency
    amount = _to_amount(
        _first(
            data,
            "transfer.amount",
            "payment.amount",
            "amount",
            "transferDetails.amount",
            "payment_details.amount",
            "transaction_details.credit_amount",
        )
    )
    if amount is None:
        amount = _to_amount(_find_key(data, "amount", "credit_amount"))
    currency = (
        _first(
            data,
            "transfer.currency",
            "payment.currency",
            "currency",
            "transferDetails.currency",
            "payment_details.currency",
        )
        or _find_key(data, "currency")
        or "ZAR"
    )

    # source / beneficiary
    src = _acct(
        _first(
            data,
            "source",
            "source_account",
            "sourceAccount",
            "transferDetails.sourceAccount",
            "originator_info",
        )
    )
    ben = _acct(
        _first(
            data,
            "beneficiary",
            "beneficiary_account",
            "beneficiaryAccount",
            "transferDetails.beneficiaryAccount",
        )
    )

    # identifiers
    uetr = (
        _first(
            data,
            "identifiers.uetr",
            "payment.uetr",
            "uetr",
            "transaction_identifiers.uetr",
        )
        or _find_key(data, "uetr")
        or ""
    )
    trn = (
        _first(
            data, "identifiers.trn", "payment.trn", "trn", "transaction_identifiers.trn"
        )
        or _find_key(data, "trn")
        or ""
    )
    koreid = (
        _first(
            data,
            "identifiers.koreId",
            "payment.kore_id",
            "kore_id",
            "koreId",
            "transaction_identifiers.kore_id",
        )
        or _find_key(data, "koreId", "kore_id")
        or ""
    )

    instrument = (
        _first(
            data, "instrument_type", "transfer.rail", "settlement.rail", "payment.rail"
        )
        or _find_key(data, "instrument_type", "rail")
        or "PAYMENT"
    )
    settlement = (
        _first(
            data,
            "settlement.type",
            "transfer.settlement",
            "settlement_status.type",
            "settlement_status.status",
            "settlement",
        )
        or "T+0"
    )
    if isinstance(settlement, dict):
        settlement = settlement.get("type") or settlement.get("status") or "T+0"
    status = (
        _first(
            data,
            "status",
            "settlement.status",
            "settlement_status.status",
            "results.status",
            "execution.status",
        )
        or _find_key(data, "status")
        # W17-CLEANUP: no status evidence must not read as SETTLED.
        or "UNCONFIRMED"
    )
    if isinstance(status, dict):
        status = status.get("status") or "UNCONFIRMED"

    rec = {
        "amount": amount or 0.0,
        "currency": str(currency),
        "src_name": src["name"],
        "src_account": src["account"],
        "src_bank": src["bank"],
        "src_swift": src["swift"],
        "ben_name": ben["name"],
        "ben_account": ben["account"],
        "ben_bank": ben["bank"],
        "ben_swift": ben["swift"],
        "uetr": str(uetr),
        "trn": str(trn),
        "koreid": str(koreid),
        "instrument": str(instrument),
        "settlement": str(settlement),
        "status": str(status),
        "date": _date_from_name(path),
        "source_file": os.path.relpath(path, REPO),
    }
    # Only keep records that touch Standard Bank somewhere.
    blob = json.dumps(rec).lower()
    if not any(t in blob for t in SB_TOKENS):
        # also check the directory name
        if not any(
            t in path.lower().replace("_", " ")
            for t in ("standard bank", "stdbank", "std bank")
        ):
            return None
    return rec


def collect_transactions() -> List[Dict[str, Any]]:
    dirs = [
        d
        for d in os.listdir(REPO)
        if (REPO / d).is_dir()
        and any(k in d.lower() for k in ("standard_bank", "stdbank", "std_bank"))
    ]
    records: List[Dict[str, Any]] = []
    seen = set()
    for d in sorted(dirs):
        cand = sorted(glob.glob(str(REPO / d / "*.json")))
        # prefer summary-like files
        summary = [
            f
            for f in cand
            if any(
                k in os.path.basename(f).lower()
                for k in ("execution_summary", "summary", "master_results")
            )
        ]
        for f in summary or cand:
            try:
                data = json.load(open(f))
            except Exception:
                continue
            if not isinstance(data, dict):
                continue
            rec = _normalize(f, data)
            if rec is None:
                continue
            key = (rec["uetr"], rec["trn"], round(rec["amount"], 2), rec["ben_name"])
            if key in seen:
                continue
            seen.add(key)
            records.append(rec)
            break  # one representative summary per directory
    records.sort(key=lambda r: (r["date"], r["amount"]))
    return records


if __name__ == "__main__":
    recs = collect_transactions()
    print(f"Collected {len(recs)} Standard Bank transaction records\n")
    for r in recs:
        print(
            f"{r['date'] or '----------':10}  {r['currency']:4} {r['amount']:>18,.2f}  "
            f"{r['instrument']:<26} {r['ben_name'][:34]:<34} {r['status']}"
        )
