#!/usr/bin/env python3
"""Import all valid ISIN registry instruments into NCD portal and refresh sovereign stack."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "services" / "ncd-portal"))
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "Scripts"))

from identifier_registry import IdentifierRegistry, validate_isin_format  # noqa: E402
from instrument_import import (  # noqa: E402
    merge_isin_registry_into_instruments,
    repair_duplicate_ncd_ids,
)
from sovereign_refresh import (  # noqa: E402
    apply_exchange_flags,
    normalize_global_isin_registry,
    refresh_all_instruments,
    save_json_list,
    load_json_list,
)
from refresh_all_instruments_sovereign import (  # noqa: E402
    generate_isin,
    generate_cusip,
)

NCD_PATH = Path(os.environ.get("NCD_REGISTRY_PATH", REPO / "_full_ncd_registry.json"))
GLOBAL_PATH = Path(
    os.environ.get("NCD_GLOBAL_REGISTRY_PATH", REPO / "registries" / "isin_registry.json")
)
PORTAL_BASE = os.environ.get("NCD_PORTAL_PUBLIC_URL", "https://ncd.korenet.cloud")


def main() -> int:
    print(f"Loading portal registry: {NCD_PATH}")
    instruments = load_json_list(str(NCD_PATH))
    print(f"  before merge: {len(instruments)}")

    with open(GLOBAL_PATH, encoding="utf-8") as handle:
        isin_data = json.load(handle)
    instruments, merge_stats = merge_isin_registry_into_instruments(
        instruments,
        isin_data.get("isins") or {},
        portal_base_url=PORTAL_BASE,
        apply_exchange_flags_fn=apply_exchange_flags,
    )
    repair_stats = repair_duplicate_ncd_ids(instruments)
    print(
        f"  after merge: {merge_stats['total']} "
        f"(+{merge_stats['added']} added, {merge_stats['skipped_invalid']} invalid skipped)"
    )
    print(f"  duplicate ncd_id repairs: {repair_stats['fixed']}")

    idreg = IdentifierRegistry(
        ncd_registry_path=str(NCD_PATH),
        global_registry_path=str(GLOBAL_PATH),
        portal_base_url=PORTAL_BASE,
        repo_root=str(REPO),
    )
    result = refresh_all_instruments(
        instruments,
        idreg,
        generate_isin=generate_isin,
        generate_cusip=generate_cusip,
        portal_base_url=PORTAL_BASE,
    )
    save_json_list(str(NCD_PATH), result["instruments"])
    print(f"Saved {NCD_PATH} - total {len(result['instruments'])}, certified {result['refreshed_count']}")

    if GLOBAL_PATH.is_file():
        stats = normalize_global_isin_registry(str(GLOBAL_PATH))
        print(f"Normalized global ISIN registry: {stats}")

    portal_isins = {(i.get("isin") or "").upper() for i in result["instruments"] if i.get("isin")}
    global_valid = sum(
        1
        for k, v in (isin_data.get("isins") or {}).items()
        if v.get("status") != "INVALID" and validate_isin_format(k)
    )
    summary = {
        "portal_total": len(result["instruments"]),
        "portal_unique_isins": len(portal_isins),
        "global_valid_isins": global_valid,
        "merge_added": merge_stats.get("added"),
        "sovereign_certified": result["refreshed_count"],
        "errors": len(result["errors"]),
        "ncd_registry": str(NCD_PATH),
    }
    out = REPO / "artifacts" / "instrument_import_summary.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Summary: {summary}")
    print(f"\nCRM sync: python Scripts/sync_crm_ncd_instruments.py")
    print("  or POST /api/sync/ncd-instruments on crm-portal (KoreNet Sync page)")
    return 0 if not result["errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
