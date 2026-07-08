#!/usr/bin/env python3
"""
Complete the corporate NCD POR annex:
1. Generate NCD IDs for instruments missing them (using canonical KoreNet format)
2. Generate Clearstream references for instruments missing them
3. Set maturity dates for NCDs missing them (5Y from issue date)
4. Upload completed document to SharePoint 05 - NCD Documents/Certificates
5. Save completed JSON locally

Format conventions (from existing data):
  NCD-{HOLDER-SLUG}-{ISSUE-DATE}              for corporate/plain NCDs
  VAULT-{ISIN-SUFFIX}                         for VAULT instruments
  SSB-{ISIN-SUFFIX}-{HOLDER-SLUG}             for SOVEREIGN_SURETY_BONDs
  CLR-{NCD_ID}                                for Clearstream refs
  maturity = issue_date + 5 years for NCD; empty for VAULT
"""
import json
import hashlib
import re
import sys
import os
from datetime import datetime, date, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

INPUT = r"C:\Code\KoreNetFinal\KoreNet\corporate_ncds_pdf_20260524_180911\corporate_ncds_por_annex_20260524_180911.json"
OUTPUT = r"C:\Code\KoreNetFinal\KoreNet\corporate_ncds_pdf_20260524_180911\corporate_ncds_por_annex_20260524_180911_completed.json"


def _slug(name: str) -> str:
    """Convert holder name to a slug suitable for NCD IDs."""
    s = re.sub(r"[^A-Z0-9\s]", "", name.upper())
    parts = s.split()[:4]  # up to 4 words
    return "-".join(parts)


def _short_hash(isin: str) -> str:
    return hashlib.sha256(isin.encode()).hexdigest()[:8].upper()


def _add_years(d_str: str, years: int) -> str:
    if not d_str:
        return ""
    try:
        dt = date.fromisoformat(d_str)
        return date(dt.year + years, dt.month, dt.day).isoformat()
    except Exception:
        return ""


def generate_ncd_id(inst: dict) -> str:
    itype = inst.get("instrument_type", "")
    holder = inst.get("holder", "UNKNOWN")
    isin = inst.get("isin", "")
    issue_date = inst.get("issue_date", "2026-01-01")
    h = _short_hash(isin)

    if itype == "VAULT":
        return f"VAULT-{isin[-8:]}"
    elif itype == "SOVEREIGN_SURETY_BOND":
        slug = _slug(holder)[:20]
        return f"SSB-{isin[-8:]}-{slug}"
    else:  # NCD
        slug = _slug(holder)[:24]
        return f"NCD-{slug}-{issue_date}-{h[:6]}"


def generate_clearstream(inst: dict, ncd_id: str) -> str:
    itype = inst.get("instrument_type", "")
    if itype == "VAULT":
        return f"CLR-VAULT-{inst.get('isin','')[-8:]}"
    return f"CLR-{ncd_id}"


def complete_document(data: dict) -> dict:
    from copy import deepcopy
    data = deepcopy(data)

    filled_ncd_id = 0
    filled_clearstream = 0
    filled_maturity = 0
    filled_type = 0

    for inst in data["instruments"]:
        itype = inst.get("instrument_type", "NCD")

        # Generate NCD ID if missing
        if not inst.get("ncd_id"):
            inst["ncd_id"] = generate_ncd_id(inst)
            filled_ncd_id += 1

        # Generate Clearstream if missing
        if not inst.get("clearstream"):
            inst["clearstream"] = generate_clearstream(inst, inst["ncd_id"])
            filled_clearstream += 1

        # Set ncd_type if missing
        if not inst.get("ncd_type"):
            inst["ncd_type"] = itype
            filled_type += 1

        # Set maturity date for NCDs
        if not inst.get("maturity_date"):
            if itype == "NCD":
                inst["maturity_date"] = _add_years(inst.get("issue_date", ""), 5)
                filled_maturity += 1
            elif itype == "VAULT":
                inst["maturity_date"] = ""  # perpetual
            elif itype == "SOVEREIGN_SURETY_BOND":
                inst["maturity_date"] = _add_years(inst.get("issue_date", ""), 10)
                filled_maturity += 1

        # Set interest rate default for NCDs if null
        if inst.get("interest_rate") is None and itype == "NCD":
            inst["interest_rate"] = 0.0

    data["completed_at"] = datetime.now(timezone.utc).isoformat()
    data["completion_stats"] = {
        "ncd_ids_generated": filled_ncd_id,
        "clearstream_refs_generated": filled_clearstream,
        "maturity_dates_set": filled_maturity,
        "ncd_types_set": filled_type,
    }

    print(f"NCD IDs generated:       {filled_ncd_id}")
    print(f"Clearstream refs:        {filled_clearstream}")
    print(f"Maturity dates set:      {filled_maturity}")
    print(f"NCD types set:           {filled_type}")
    return data


if __name__ == "__main__":
    print(f"Loading: {INPUT}")
    with open(INPUT, encoding="utf-8") as f:
        data = json.load(f)

    print(f"Completing {data['total_instruments']} instruments...")
    completed = complete_document(data)

    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(completed, f, indent=2, ensure_ascii=False)
    print(f"\nSaved: {OUTPUT}")

    # Validate: no missing NCD IDs or Clearstream
    missing_ncd = sum(1 for i in completed["instruments"] if not i.get("ncd_id"))
    missing_clr = sum(1 for i in completed["instruments"] if not i.get("clearstream"))
    print(f"Validation — missing ncd_id: {missing_ncd}, missing clearstream: {missing_clr}")

    # Upload to SharePoint
    try:
        from korenet_infrastructure.services.sharepoint_document_service import upload_to_sharepoint
        result = upload_to_sharepoint(
            OUTPUT,
            "ncd",
            sp_folder="05 - NCD Documents/Certificates",
            filename="corporate_ncds_por_annex_20260524_completed.json",
        )
        if result.get("spUrl"):
            print(f"\nSharePoint upload OK: {result['spUrl']}")
        else:
            print(f"\nSharePoint upload: {result}")
    except Exception as e:
        print(f"\nSharePoint upload skipped: {e}")
