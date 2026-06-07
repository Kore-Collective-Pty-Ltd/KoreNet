"""Shared ISIN registry ? NCD portal instrument import helpers."""

from __future__ import annotations

import time
from typing import Any, Dict, Optional, Set, Tuple

from identifier_registry import isin_validation_error, validate_isin_format


def resolve_import_ncd_id(
    isin: str,
    rec: dict,
    known_ncd_ids: Set[str],
) -> Tuple[str, Optional[str]]:
    """Return a unique portal ncd_id and optional canonical ncd_id for linking."""
    isin_clean = (isin or "").upper().strip()
    reg_id = (rec.get("registration_id") or "").strip()
    canonical = (rec.get("ncd_id") or "").strip() or None

    candidates = []
    if reg_id:
        candidates.append(reg_id)
    if canonical and canonical not in candidates:
        candidates.append(canonical)
    if canonical:
        candidates.append(f"{canonical}@{isin_clean}")
    candidates.append(f"HIST-{isin_clean}")

    for cand in candidates:
        if cand and cand not in known_ncd_ids:
            linked = canonical if cand != canonical else None
            return cand, linked
    fallback = f"HIST-{isin_clean}"
    return fallback, canonical


def instrument_manifest_from_isin_record(
    isin: str,
    rec: dict,
    *,
    known_isins: Set[str],
    known_ncd_ids: Set[str],
    portal_base_url: str = "https://ncd.korenet.cloud",
    apply_exchange_flags_fn=None,
) -> Optional[dict]:
    """Build one NCD portal manifest from a global ISIN registry record."""
    isin_clean = (isin or "").upper().strip()
    if not isin_clean or isin_clean in known_isins:
        return None
    if rec.get("status") == "INVALID":
        return None
    if not validate_isin_format(isin_clean):
        return None

    additional = rec.get("additional_data") or {}
    si = rec.get("searchable_identifiers") or {}
    ncd_id, linked_ncd_id = resolve_import_ncd_id(isin_clean, rec, known_ncd_ids)

    maturity_raw = rec.get("maturity_date") or additional.get("maturity_date") or ""
    issue_raw = rec.get("issue_date") or additional.get("issue_date") or ""
    principal = rec.get("principal") or additional.get("face_value") or 0
    try:
        amount_str = str(int(float(principal))) if principal else "0"
    except (TypeError, ValueError):
        amount_str = "0"

    coupon = additional.get("interest_rate") or additional.get("coupon_rate") or ""
    period = additional.get("term_years") or additional.get("period_years") or ""

    manifest: Dict[str, Any] = {
        "ncd_id": ncd_id,
        "instrument_type": (rec.get("instrument_type") or "NCD").upper(),
        "isin": isin_clean,
        "cusip": si.get("cusip") or additional.get("cusip") or rec.get("cusip") or "",
        "cins": si.get("cins") or additional.get("cins") or rec.get("cins") or "",
        "bank_name": rec.get("issuer") or additional.get("issuer") or "",
        "swift_code": additional.get("swift_code") or "",
        "bank_address": additional.get("bank_address") or "",
        "bank_jurisdiction": additional.get("jurisdiction") or isin_clean[:2],
        "currency": rec.get("currency") or "USD",
        "amount": amount_str,
        "coupon_rate": str(coupon) if coupon else "",
        "period_years": str(period) if period else "",
        "issue_date": str(issue_raw)[:10] if issue_raw else "",
        "maturity_date": str(maturity_raw)[:10] if maturity_raw else "",
        "beneficiary_name": rec.get("holder") or additional.get("holder") or "",
        "beneficiary_bank": additional.get("beneficiary_bank") or "",
        "beneficiary_account_number": additional.get("beneficiary_account_number") or "",
        "beneficiary_swift_code": additional.get("beneficiary_swift_code") or "",
        "beneficiary_routing_code": additional.get("beneficiary_routing_code") or "",
        "globally_searchable": True,
        "pack_created_at": time.time(),
        "status": "ACTIVE" if rec.get("status") != "REGISTERED" else "ACTIVE",
        "verification_url": f"{portal_base_url}/registry/{ncd_id}",
        "smart_contract_status": "ACTIVE_ESCROW",
        "documents": [],
        "source": "ISIN_REGISTRY_MERGE",
        "anna_registration": additional.get("anna_dsb") or isin_clean,
        "anna_dsb_registered": True,
        "isin_org_url": additional.get("isin_org_url")
        or f"https://www.isin.org/en/isin/{isin_clean}",
        "instrument_kore_id": additional.get("instrument_kore_id") or "",
        "include_euroclear": bool(additional.get("include_euroclear")),
        "include_clearstream": bool(additional.get("include_clearstream")),
        "include_bloomberg": bool(additional.get("include_bloomberg")),
        "include_binance": bool(additional.get("include_binance")),
        "register_okx": bool(additional.get("register_okx")),
    }
    if linked_ncd_id and linked_ncd_id != ncd_id:
        manifest["linked_ncd_id"] = linked_ncd_id
        manifest["isin_registration_id"] = rec.get("registration_id") or ""

    if apply_exchange_flags_fn:
        manifest = apply_exchange_flags_fn(manifest)

    known_isins.add(isin_clean)
    known_ncd_ids.add(ncd_id)
    return manifest


def repair_duplicate_ncd_ids(instruments: list) -> dict:
    """Re-key portal rows that share the same ncd_id (legacy merge bug)."""
    seen: Dict[str, dict] = {}
    known_ncd_ids: Set[str] = set()
    fixed = 0
    for inst in instruments:
        nid = (inst.get("ncd_id") or "").strip()
        if not nid:
            continue
        if nid not in seen:
            seen[nid] = inst
            known_ncd_ids.add(nid)
            continue
        isin = (inst.get("isin") or "").upper()
        canonical = inst.get("linked_ncd_id") or nid
        new_id, linked = resolve_import_ncd_id(
            isin,
            {
                "ncd_id": canonical,
                "registration_id": inst.get("isin_registration_id")
                or inst.get("registration_id")
                or f"ISIN-REG-{isin}",
            },
            known_ncd_ids,
        )
        inst["linked_ncd_id"] = linked or canonical
        inst["ncd_id"] = new_id
        inst["verification_url"] = inst.get("verification_url", "").replace(
            f"/registry/{nid}", f"/registry/{new_id}"
        )
        seen[new_id] = inst
        known_ncd_ids.add(new_id)
        fixed += 1
    return {"fixed": fixed, "total": len(instruments)}


def merge_isin_registry_into_instruments(
    instruments: list,
    isin_records: dict,
    *,
    portal_base_url: str = "https://ncd.korenet.cloud",
    apply_exchange_flags_fn=None,
) -> Tuple[list, dict]:
    """Append missing valid ISIN registry rows to an instrument list."""
    known_isins = {(i.get("isin") or "").upper() for i in instruments if i.get("isin")}
    known_ncd_ids = {(i.get("ncd_id") or "") for i in instruments if i.get("ncd_id")}
    added = 0
    skipped_invalid = 0
    skipped_present = 0

    for isin, rec in (isin_records or {}).items():
        if (isin or "").upper() in known_isins:
            skipped_present += 1
            continue
        if rec.get("status") == "INVALID":
            skipped_invalid += 1
            continue
        err = isin_validation_error(isin)
        if err:
            skipped_invalid += 1
            continue
        manifest = instrument_manifest_from_isin_record(
            isin,
            rec,
            known_isins=known_isins,
            known_ncd_ids=known_ncd_ids,
            portal_base_url=portal_base_url,
            apply_exchange_flags_fn=apply_exchange_flags_fn,
        )
        if manifest:
            instruments.append(manifest)
            added += 1

    return instruments, {
        "added": added,
        "skipped_present": skipped_present,
        "skipped_invalid": skipped_invalid,
        "total": len(instruments),
    }
