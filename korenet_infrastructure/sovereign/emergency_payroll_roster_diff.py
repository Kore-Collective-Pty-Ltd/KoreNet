# -*- coding: utf-8 -*-
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Detect new/changed CRM payroll roster lines vs prior PayPack evidence."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def crm_snapshot(emp: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "beneficiaryId": str(emp.get("beneficiaryId", "")),
        "amount": float(emp.get("amount") or 0),
        "currency": str(emp.get("currency", "ZAR")).upper(),
        "holder": str(emp.get("destinationAccountHolder") or ""),
        "account": str(emp.get("destinationAccountNumber") or "").strip(),
        "bic": str(emp.get("bic") or "").strip().upper(),
        "payable": bool(emp.get("payable")),
        "email": str(emp.get("email") or "").strip().lower(),
    }


def account_from_record(rec: Dict[str, Any]) -> str:
    rp = rec.get("railPayload") or {}
    return str(
        rp.get("beneficiaryAccount")
        or rp.get("destinationAccountNumber")
        or rec.get("destinationAccountNumber")
        or ""
    ).strip()


def bic_from_record(rec: Dict[str, Any]) -> str:
    rp = rec.get("railPayload") or {}
    return str(
        rp.get("beneficiaryBic")
        or rp.get("destinationSwiftCode")
        or rec.get("bic")
        or ""
    ).strip().upper()


def material_change_reason(emp: Dict[str, Any], rec: Dict[str, Any]) -> Optional[str]:
    """Return change tag when CRM row differs materially from stored payment_record."""
    crm_acct = str(emp.get("destinationAccountNumber") or "").strip()
    old_acct = account_from_record(rec)
    crm_bic = str(emp.get("bic") or "").strip().upper()
    old_bic = bic_from_record(rec)

    if crm_acct and old_acct and crm_acct != old_acct:
        return "account"
    if crm_bic and old_bic and crm_bic != old_bic:
        return "bic"
    if crm_acct and not old_acct:
        return "account_added"
    if not crm_acct and old_acct:
        return "account_removed"
    if float(emp.get("amount") or 0) != float(rec.get("amount") or 0):
        return "amount"
    if str(emp.get("currency", "ZAR")).upper() != str(rec.get("currency", "ZAR")).upper():
        return "currency"
    if str(emp.get("destinationAccountHolder") or "") != str(rec.get("beneficiaryName") or ""):
        return "name"
    status = str(rec.get("status", "")).upper()
    if status == "SETTLED" and not emp.get("payable"):
        return "payable_lost"
    if status in ("NOT_DISBURSED", "EXCLUDED") and emp.get("payable"):
        return "now_payable"
    return None


def load_payments_index(payments_root: Path) -> Dict[str, Dict[str, str]]:
    index_path = payments_root / "PAYMENTS_INDEX.json"
    if not index_path.is_file():
        return {}
    index = json.loads(index_path.read_text(encoding="utf-8"))
    return {
        str(f.get("beneficiaryId", "")): f
        for f in index.get("folders", [])
        if f.get("beneficiaryId")
    }


def load_payment_record(payments_root: Path, index_row: Dict[str, str]) -> Optional[Dict[str, Any]]:
    folder = payments_root / str(index_row.get("folder", ""))
    rec_path = folder / "payment_record.json"
    if not rec_path.is_file():
        return None
    return json.loads(rec_path.read_text(encoding="utf-8"))


def find_refresh_targets(
    *,
    payments_root: Path,
    all_employees: List[Dict[str, Any]],
    force_ids: Optional[set[str]] = None,
    force_name: str = "",
) -> Tuple[List[Dict[str, Any]], List[Tuple[str, str]]]:
    """
    Returns (employees_to_refresh, audit_tags) where audit_tags are (bid, reason).
    """
    force_ids = force_ids or set()
    name_hint = force_name.strip().lower()
    index = load_payments_index(payments_root)
    targets: List[Dict[str, Any]] = []
    tags: List[Tuple[str, str]] = []
    seen: set[str] = set()

    def _force(emp: Dict[str, Any]) -> bool:
        bid = str(emp.get("beneficiaryId", ""))
        if bid in force_ids:
            return True
        if name_hint:
            holder = str(emp.get("destinationAccountHolder", "")).lower()
            if name_hint in holder:
                return True
        return False

    for emp in all_employees:
        bid = str(emp.get("beneficiaryId", ""))
        if not bid or bid in seen:
            continue

        if _force(emp):
            targets.append(emp)
            tags.append((bid, "forced"))
            seen.add(bid)
            continue

        if bid not in index:
            targets.append(emp)
            tags.append((bid, "new"))
            seen.add(bid)
            continue

        rec = load_payment_record(payments_root, index[bid])
        if rec is None:
            targets.append(emp)
            tags.append((bid, "missing_record"))
            seen.add(bid)
            continue

        reason = material_change_reason(emp, rec)
        if reason:
            targets.append(emp)
            tags.append((bid, reason))
            seen.add(bid)

    return targets, tags
