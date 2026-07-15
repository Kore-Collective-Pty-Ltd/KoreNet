"""Shared ISIN registry -> NCD portal instrument import helpers."""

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


def isin_record_importable(isin: str, rec: dict) -> bool:
    """Allow Euroclear-anchored rows even when internal Luhn disagrees."""
    isin_clean = (isin or "").upper().strip()
    if not isin_clean or rec.get("status") == "INVALID":
        return False
    if validate_isin_format(isin_clean):
        return True
    if rec.get("externally_provided"):
        return True
    validation = rec.get("validation") or {}
    if validation.get("externally_validated"):
        return True
    ec = rec.get("euroclear_certification") or {}
    euro_isin = (ec.get("euroclear_isin") or "").upper().strip()
    if ec.get("euroclear_eligible") and euro_isin == isin_clean:
        return True
    return False


def depository_fields_from_isin_record(rec: dict) -> Dict[str, Any]:
    """Extract aligned Euroclear, Clearstream, Bloomberg, and custodian fields."""
    additional = rec.get("additional_data") or {}
    si = rec.get("searchable_identifiers") or {}
    ec = rec.get("euroclear_certification") or {}
    custodian = rec.get("custodian") or {}

    euro_sec = (
        ec.get("euroclear_security_number")
        or ec.get("euroclear_common_code")
        or si.get("euroclear")
        or si.get("common_code")
        or ""
    )
    clr_sec = (
        ec.get("clearstream_security_number")
        or si.get("clearstream")
        or euro_sec
    )
    bloomberg = si.get("bloomberg") or additional.get("bloomberg") or ""
    listing = (
        si.get("listing")
        or additional.get("listing")
        or ec.get("euroclear_csd")
        or "Euroclear Bank SA/NV / Clearstream Banking S.A."
    )
    depository_code = si.get("depository_code") or additional.get("depository_code") or "CEDELULLXXX"

    include_euroclear = bool(
        additional.get("include_euroclear")
        or ec.get("euroclear_eligible")
        or euro_sec
    )
    include_clearstream = bool(
        additional.get("include_clearstream")
        or (ec.get("clearstream_status") or "").upper() == "ELIGIBLE"
        or clr_sec
    )
    include_bloomberg = bool(additional.get("include_bloomberg") or bloomberg)

    pof_euroclear = (
        additional.get("pof_euroclear_ref")
        or additional.get("euroclear_ref")
        or str(euro_sec)
    ).strip()
    pof_clearstream = (
        additional.get("pof_clearstream_ref")
        or additional.get("clearstream_ref")
        or str(clr_sec)
    ).strip()

    fields: Dict[str, Any] = {
        "include_euroclear": include_euroclear,
        "include_clearstream": include_clearstream,
        "include_bloomberg": include_bloomberg,
        "include_binance": bool(additional.get("include_binance")),
        "register_okx": bool(additional.get("register_okx")),
        "pof_euroclear_ref": pof_euroclear,
        "pof_clearstream_ref": pof_clearstream,
        "bloomberg_ticker": bloomberg,
        "depository_code": depository_code,
        "depository_listing": listing,
        "euroclear_depository_bic": "MABORBEAXXX",
        "clearstream_depository_bic": depository_code or "CEDELULLXXX",
    }
    if ec:
        fields["euroclear_certification"] = ec
    if custodian:
        fields["custodian_name"] = (
            custodian.get("custodian_name") or custodian.get("custodian_legal_name") or ""
        )
        fields["custodian_swift"] = (
            custodian.get("custodian_swift") or custodian.get("custodian_bic") or ""
        )
        fields["pof_custody_ref"] = custodian.get("custodian_account_ref") or ""
    if rec.get("externally_provided"):
        fields["externally_provided"] = True
    validation = rec.get("validation") or {}
    if validation.get("externally_validated"):
        fields["validation"] = validation
    return fields


def enrich_instrument_from_isin_record(
    inst: dict,
    rec: dict,
    *,
    isin_key: str = "",
) -> bool:
    """Merge depository/custodian/Bloomberg/Euroclear fields into an existing row."""
    isin_clean = (isin_key or rec.get("isin") or "").upper().strip()
    if not isin_clean:
        return False

    changed = False
    dep = depository_fields_from_isin_record(rec)
    registry_isin = (rec.get("isin") or isin_clean).upper().strip()
    superseded = (inst.get("superseded_invalid_isin") or "").upper().strip()
    current = (inst.get("isin") or "").upper().strip()

    if registry_isin and (
        superseded == registry_isin
        or (
            current != registry_isin
            and dep.get("include_euroclear")
            and dep.get("pof_euroclear_ref")
        )
    ):
        if current != registry_isin:
            inst["isin"] = registry_isin
            inst.pop("isin_invalid_reason", None)
            changed = True

    for key, value in dep.items():
        if key == "validation":
            if isinstance(value, dict) and not inst.get("validation"):
                inst["validation"] = value
                changed = True
            continue
        if key.startswith("include_") or key == "register_okx":
            if value and not inst.get(key):
                inst[key] = value
                changed = True
            continue
        if value and not inst.get(key):
            inst[key] = value
            changed = True
    return changed


def _registry_record_is_anchored(rec: dict) -> bool:
    """A registry record is the signed source of truth when externally anchored."""
    if not isinstance(rec, dict):
        return False
    if rec.get("externally_provided"):
        return True
    validation = rec.get("validation") or {}
    if validation.get("externally_validated"):
        return True
    ec = rec.get("euroclear_certification") or {}
    if ec.get("euroclear_eligible"):
        return True
    return False


def _anchored_isin_by_ncd_id(records: dict) -> Dict[str, str]:
    """Map ncd_id -> signed ISIN for externally-anchored registry records only."""
    index: Dict[str, str] = {}
    for isin_key, rec in (records or {}).items():
        if not _registry_record_is_anchored(rec):
            continue
        ncd_id = (rec.get("ncd_id") or "").strip()
        if not ncd_id:
            continue
        signed = (rec.get("isin") or isin_key or "").strip().upper()
        if signed:
            index[ncd_id] = signed
    return index


def restore_signed_isins(
    instruments: list,
    *,
    isin_records: dict | None = None,
    portal_base_url: str = "https://ncd.korenet.cloud",
) -> dict:
    """Revert auto-generated replacement ISINs to the originally signed identifier."""
    from identifier_registry import populate_anna_fields

    records = isin_records or {}
    # ncd_id -> signed ISIN, derived from externally-anchored registry records.
    # This converges instruments whose ISIN drifted via a sovereign refresh even
    # when no ``superseded_invalid_isin`` breadcrumb was recorded on the row.
    anchored_by_ncd = _anchored_isin_by_ncd_id(records)
    changed = 0
    enriched = 0

    for inst in instruments:
        signed = (inst.get("superseded_invalid_isin") or "").strip().upper()
        current = (inst.get("isin") or "").strip().upper()

        if not signed:
            ncd_id = (inst.get("ncd_id") or "").strip()
            anchored = anchored_by_ncd.get(ncd_id, "")
            # Only converge when the registry's signed value actually differs
            # from what the row currently shows (the drift we are correcting).
            if anchored and anchored != current:
                signed = anchored

        if not signed or signed == current:
            continue

        rec = records.get(signed)
        if rec:
            signed = (rec.get("isin") or signed).upper().strip()
            if enrich_instrument_from_isin_record(inst, rec, isin_key=signed):
                enriched += 1

        inst["isin"] = signed
        inst["anna_registration"] = signed
        inst["anna_fallback"] = ""
        inst["isin_immutable"] = True
        inst["identifiers_locked"] = True
        inst.pop("isin_invalid_reason", None)
        populate_anna_fields(inst, portal_base_url=portal_base_url)
        kid = (inst.get("instrument_kore_id") or inst.get("ncd_id") or "").strip()
        if kid:
            inst["verification_url"] = f"{portal_base_url}/registry/{kid}"
        inst["signed_isin_restored"] = True
        changed += 1

    return {"changed": changed, "enriched": enriched, "total": len(instruments)}


def _index_instruments(
    instruments: list,
) -> Tuple[Dict[str, dict], Dict[str, dict], Dict[str, dict]]:
    by_isin: Dict[str, dict] = {}
    by_ncd: Dict[str, dict] = {}
    by_superseded: Dict[str, dict] = {}
    for inst in instruments:
        isin = (inst.get("isin") or "").upper().strip()
        if isin:
            by_isin[isin] = inst
        ncd_id = (inst.get("ncd_id") or "").strip()
        if ncd_id:
            by_ncd[ncd_id] = inst
        superseded = (inst.get("superseded_invalid_isin") or "").upper().strip()
        if superseded:
            by_superseded[superseded] = inst
    return by_isin, by_ncd, by_superseded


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
    if not isin_record_importable(isin_clean, rec):
        return None

    additional = rec.get("additional_data") or {}
    si = rec.get("searchable_identifiers") or {}
    dep = depository_fields_from_isin_record(rec)
    ncd_id, linked_ncd_id = resolve_import_ncd_id(isin_clean, rec, known_ncd_ids)

    maturity_raw = rec.get("maturity_date") or additional.get("maturity_date") or ""
    issue_raw = rec.get("issue_date") or additional.get("issue_date") or ""
    principal = rec.get("principal") or additional.get("face_value") or 0
    try:
        amount_str = str(int(float(principal))) if principal else "0"
    except (TypeError, ValueError):
        amount_str = "0"

    coupon = additional.get("interest_rate") or additional.get("coupon_rate") or ""
    period = rec.get("term_years") or additional.get("term_years") or additional.get("period_years") or ""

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
        "status": "CERTIFIED" if rec.get("status") == "CERTIFIED" else "ACTIVE",
        "verification_url": f"{portal_base_url}/registry/{ncd_id}",
        "smart_contract_status": "ACTIVE_ESCROW",
        "documents": [],
        "source": "ISIN_REGISTRY_MERGE",
        "anna_registration": additional.get("anna_dsb") or isin_clean,
        "anna_dsb_registered": True,
        "isin_org_url": additional.get("isin_org_url")
        or f"https://www.isin.org/en/isin/{isin_clean}",
        "instrument_kore_id": additional.get("instrument_kore_id") or "",
    }
    manifest.update(dep)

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
    """Append missing ISIN rows and enrich existing rows with depository metadata."""
    by_isin, by_ncd, by_superseded = _index_instruments(instruments)
    known_isins = set(by_isin.keys())
    known_ncd_ids = set(by_ncd.keys())
    added = 0
    enriched = 0
    skipped_invalid = 0
    skipped_present = 0

    for isin, rec in (isin_records or {}).items():
        isin_clean = (isin or "").upper().strip()
        if not isin_clean:
            continue

        target = (
            by_isin.get(isin_clean)
            or by_superseded.get(isin_clean)
            or by_ncd.get((rec.get("ncd_id") or "").strip())
        )
        if target is not None:
            skipped_present += 1
            if enrich_instrument_from_isin_record(target, rec, isin_key=isin_clean):
                enriched += 1
            continue

        if not isin_record_importable(isin_clean, rec):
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
            isin_key = (manifest.get("isin") or "").upper().strip()
            if isin_key:
                by_isin[isin_key] = manifest
            ncd_key = (manifest.get("ncd_id") or "").strip()
            if ncd_key:
                by_ncd[ncd_key] = manifest

    return instruments, {
        "added": added,
        "enriched": enriched,
        "skipped_present": skipped_present,
        "skipped_invalid": skipped_invalid,
        "total": len(instruments),
    }
