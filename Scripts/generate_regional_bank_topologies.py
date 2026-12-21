#!/usr/bin/env python3
"""Generate regional bank topology modules from BIC database snapshot."""
from __future__ import annotations

import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BIC_PATH = REPO_ROOT / "CardManagementPortal.Module" / "wwwroot" / "data" / "bic-database.json"

REGION_META = {
    "NA": {
        "module": "namibia_bank_topology",
        "const": "NA_BANKS",
        "currency": "NAD",
        "country": "NA",
        "jurisdiction": "BON",
        "default_city": "Windhoek",
        "central_bic": "CBKNNANX",
        "doc_title": "Namibia Bank Topology",
        "doc_body": "Licensed Namibia banks including Bank of Namibia (central bank).",
        "exclude_bics": set(),
        "exclude_names": ("FUND", "INSURANCE", "BROKER", "SECURITIES", "PENSION"),
    },
    "BW": {
        "module": "botswana_bank_topology",
        "const": "BW_BANKS",
        "currency": "BWP",
        "country": "BW",
        "jurisdiction": "BOB",
        "default_city": "Gaborone",
        "central_bic": "BBOTBWGA",
        "doc_title": "Botswana Bank Topology",
        "doc_body": "Licensed Botswana commercial banks including Bank of Botswana.",
        "exclude_bics": set(),
        "exclude_names": ("FUND", "INSURANCE", "BROKER", "SECURITIES", "PENSION"),
    },
    "KE": {
        "module": "kenya_bank_topology",
        "const": "KE_BANKS",
        "currency": "KES",
        "country": "KE",
        "jurisdiction": "CBK",
        "default_city": "Nairobi",
        "central_bic": "CBKEKENX",
        "doc_title": "Kenya Bank Topology",
        "doc_body": "Licensed Kenya banks including Central Bank of Kenya.",
        "exclude_bics": {"CDSNKENA", "AFDBKEN1", "EADBKEN1", "ESATKENA"},
        "exclude_names": ("FUND", "INSURANCE", "BROKER", "SECURITIES", "PENSION", "DEPOSITORY"),
    },
    "CD": {
        "module": "drc_bank_topology",
        "const": "CD_BANKS",
        "currency": "CDF",
        "country": "CD",
        "jurisdiction": "BCC",
        "default_city": "Kinshasa",
        "central_bic": "BCCGCDK2",
        "doc_title": "DRC Bank Topology",
        "doc_body": "Licensed DRC commercial banks including Banque Centrale du Congo.",
        "exclude_bics": set(),
        "exclude_names": ("FUND", "INSURANCE", "BROKER", "SECURITIES", "PENSION"),
    },
}


def _normalize_city(ct: str, default: str) -> str:
    raw = (ct or "").strip()
    if len(raw) < 5:
        return default
    upper = raw.upper()
    if upper in {"BAG", "WAY", "POB", "REV", "REVENEND", "REVEND", "REVEREND"} or "BAG " in upper:
        return default
    return raw.title()


def _key_from_name(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9 ]+", " ", name.upper())
    words = [w for w in cleaned.split() if w not in {"LTD", "LIMITED", "PLC", "SA", "S", "A", "THE", "OF", "AND"}]
    if not words:
        words = cleaned.split()[:4]
    return "_".join(words[:6])


def _banks_for_country(cc: str) -> list[dict]:
    meta = REGION_META[cc]
    data = json.loads(BIC_PATH.read_text(encoding="utf-8"))
    rows = [b for b in data if b.get("c") == cc]
    out: list[dict] = []
    branch = 1
    for b in sorted(rows, key=lambda x: x["n"]):
        bic = b["b"].upper()
        name = b["n"].strip()
        n_upper = name.upper()
        if bic in meta["exclude_bics"]:
            continue
        if any(x in n_upper for x in meta["exclude_names"]):
            continue
        if not any(x in n_upper for x in ("BANK", "CENTRAL", "BANQUE")):
            continue
        tier = "CENTRAL_BANK" if bic == meta["central_bic"] or "CENTRAL BANK" in n_upper or "BANQUE CENTRALE" in n_upper else "TIER_1"
        out.append(
            {
                "key": _key_from_name(name),
                "name": name.title() if name.isupper() else name,
                "bic": bic,
                "branch": f"{branch:06d}",
                "tier": tier,
                "city": _normalize_city(b.get("ct", ""), meta["default_city"]),
                "status": "LIVE",
            }
        )
        branch += 10
    # Ensure central bank first
    out.sort(key=lambda x: (0 if x["tier"] == "CENTRAL_BANK" else 1, x["name"]))
    for i, row in enumerate(out, start=1):
        row["branch"] = f"{i:06d}" if row["tier"] == "CENTRAL_BANK" else f"{i * 10:06d}"
    return out


def _render_module(cc: str, banks: list[dict]) -> str:
    meta = REGION_META[cc]
    lines = [
        f'"""{meta["doc_title"]} - {meta["doc_body"]}',
        "",
        "BICs verified against CardManagementPortal bic-database.json.",
        '"""',
        "",
        "from __future__ import annotations",
        "",
        "from typing import Any, Dict, List",
        "",
        f'{meta["const"]}: List[Dict[str, Any]] = [',
    ]
    for b in banks:
        lines.append("    {")
        lines.append(f'        "key": "{b["key"]}",')
        lines.append(f'        "name": "{b["name"]}",')
        lines.append(f'        "bic": "{b["bic"]}",')
        lines.append(f'        "branch": "{b["branch"]}",')
        lines.append(f'        "tier": "{b["tier"]}",')
        lines.append(f'        "city": "{b["city"]}",')
        lines.append(f'        "status": "{b["status"]}",')
        lines.append("    },")
    lines.append("]")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    out_dir = REPO_ROOT / "korenet_infrastructure" / "sovereign"
    for cc in REGION_META:
        banks = _banks_for_country(cc)
        path = out_dir / f"{REGION_META[cc]['module']}.py"
        path.write_text(_render_module(cc, banks), encoding="utf-8")
        print(f"Wrote {path.name} ({len(banks)} banks)")


if __name__ == "__main__":
    main()
