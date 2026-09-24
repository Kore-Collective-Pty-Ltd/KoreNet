#!/usr/bin/env python3
"""Refresh all NCD instruments: exchange flags, global ISIN sync, sovereign certification."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "services" / "ncd-portal"))
sys.path.insert(0, str(REPO / "tools"))

from identifier_registry import IdentifierRegistry, validate_isin_format  # noqa: E402
from sovereign_refresh import (  # noqa: E402
    apply_exchange_flags,
    normalize_global_isin_registry,
    refresh_all_instruments,
    refresh_instrument_sovereign_stack,
    save_json_list,
    load_json_list,
)

# Minimal ISIN/CUSIP generators (same algorithm as ncd-portal app.py)
import uuid  # noqa: E402


def _isin_check(country_and_nsin: str) -> str:
    digits = ""
    for ch in country_and_nsin.upper():
        digits += ch if ch.isdigit() else str(ord(ch) - 55)
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return str((10 - (total % 10)) % 10)


def generate_isin(country_code: str = "FR") -> str:
    cc = (country_code or "FR")[:2].upper()
    if not cc.isalpha() or cc in {"SP", "XX", "ZZ"}:
        cc = "FR"
    for _ in range(50):
        nsin = uuid.uuid4().hex[:9].upper()
        body = cc + nsin
        candidate = body + _isin_check(body)
        if validate_isin_format(candidate):
            return candidate
    body = cc + uuid.uuid4().hex[:9].upper()
    return body + _isin_check(body)


def generate_cusip(issuer_prefix: str = "XXXXXX") -> str:
    issuer = (issuer_prefix or "XXXXXX")[:6].upper().ljust(6, "0")
    issue = "N1"
    c8 = issuer + issue
    vals = {str(i): i for i in range(10)}
    vals.update({chr(ord("A") + i): 10 + i for i in range(26)})
    total = 0
    for i, ch in enumerate(c8):
        v = vals.get(ch, 0)
        if i % 2 == 1:
            v *= 2
        total += v // 10 + v % 10
    check = str((10 - total % 10) % 10)
    return c8 + check


def _merge_isin_only_records(
    instruments: list[dict], isin_registry_path: Path
) -> list[dict]:
    """Add ISIN registry entries not already present in the NCD portal registry."""
    if not isin_registry_path.is_file():
        return instruments
    sys.path.insert(0, str(REPO / "services" / "ncd-portal"))
    from instrument_import import (
        merge_isin_registry_into_instruments,
        repair_duplicate_ncd_ids,
    )

    with open(isin_registry_path, "r", encoding="utf-8") as f:
        isin_data = json.load(f)
    merged, stats = merge_isin_registry_into_instruments(
        instruments,
        isin_data.get("isins") or {},
        portal_base_url=os.environ.get(
            "NCD_PORTAL_PUBLIC_URL", "https://ncd.korenet.cloud"
        ),
        apply_exchange_flags_fn=apply_exchange_flags,
    )
    repair_duplicate_ncd_ids(merged)
    print(f"  ISIN merge: added {stats.get('added', 0)}, total {stats.get('total', len(merged))}")
    return merged


def main() -> int:
    ncd_path = Path(
        os.environ.get(
            "NCD_REGISTRY_PATH",
            REPO / "_full_ncd_registry.json",
        )
    )
    global_path = Path(
        os.environ.get(
            "NCD_GLOBAL_REGISTRY_PATH",
            REPO / "registries" / "isin_registry.json",
        )
    )
    portal_base = os.environ.get("NCD_PORTAL_PUBLIC_URL", "https://ncd.korenet.cloud")

    print(f"Loading NCD registry: {ncd_path}")
    instruments = load_json_list(str(ncd_path))
    print(f"  {len(instruments)} portal instruments")

    instruments = _merge_isin_only_records(instruments, global_path)
    print(f"  {len(instruments)} after ISIN registry merge")

    idreg = IdentifierRegistry(
        ncd_registry_path=str(ncd_path),
        global_registry_path=str(global_path),
        portal_base_url=portal_base,
        repo_root=str(REPO),
    )

    result = refresh_all_instruments(
        instruments,
        idreg,
        generate_isin=generate_isin,
        generate_cusip=generate_cusip,
        portal_base_url=portal_base,
    )

    save_json_list(str(ncd_path), result["instruments"])
    print(f"Saved {ncd_path} - sovereign certified: {result['refreshed_count']}")

    if global_path.is_file():
        stats = normalize_global_isin_registry(str(global_path))
        print(f"Normalized global ISIN registry: {stats}")

    # Also refresh standalone ISINs in global registry not tied to portal list
    if global_path.is_file():
        with open(global_path, "r", encoding="utf-8") as f:
            isin_data = json.load(f)
        portal_isins = {(i.get("isin") or "").upper() for i in result["instruments"]}
        orphan_synced = 0
        for isin, rec in (isin_data.get("isins") or {}).items():
            if isin.upper() in portal_isins:
                continue
            if not validate_isin_format(isin):
                continue
            stub = apply_exchange_flags(
                {
                    "ncd_id": rec.get("ncd_id") or rec.get("registration_id") or isin,
                    "isin": isin,
                    "cusip": (rec.get("searchable_identifiers") or {}).get("cusip", ""),
                    "instrument_type": rec.get("instrument_type") or "NCD",
                    "bank_name": rec.get("issuer") or "",
                    "currency": rec.get("currency") or "USD",
                    "amount": str(int(float(rec.get("principal") or 0))),
                    "issue_date": str(rec.get("issue_date") or "")[:10],
                    "maturity_date": str(rec.get("maturity_date") or "")[:10],
                    "period_years": (rec.get("additional_data") or {}).get("term_years") or 5,
                }
            )
            pub = idreg.publish_public("isin", isin, stub)
            if pub.get("ok"):
                orphan_synced += 1
        print(f"Synced {orphan_synced} orphan ISIN-only records in global registry")

    if result["errors"]:
        print(f"\n{len(result['errors'])} errors:")
        for err in result["errors"][:20]:
            print(f"  - {err}")
        if len(result["errors"]) > 20:
            print(f"  ... and {len(result['errors']) - 20} more")

    summary = {
        "total": len(result["instruments"]),
        "sovereign_certified": result["refreshed_count"],
        "errors": len(result["errors"]),
        "ncd_registry": str(ncd_path),
        "global_registry": str(global_path),
    }
    summary_path = REPO / "artifacts" / "sovereign_refresh_summary.json"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\nSummary written to {summary_path}")
    return 0 if not result["errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
