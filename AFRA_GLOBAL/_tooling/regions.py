#!/usr/bin/env python3
"""Region and continent classification for the AFRA Global Atlas.

Two classifications are carried side by side and neither is presented as the
truth:

  * PUBLISHER REGION - the World Bank's own grouping, read from the ingested
    country reference at build time. Never recalled from memory: the World Bank
    renamed 'Middle East & North Africa' to 'Middle East, North Africa,
    Afghanistan & Pakistan', which silently breaks any hardcoded match.

  * CONTINENT - a declared programme convention, defined here explicitly.

They disagree, and the disagreement is a fact about the world rather than an
error. Sudan sits in Sub-Saharan Africa for the World Bank and in Africa by
continent; Afghanistan and Pakistan now sit in the World Bank's MENA grouping and
in Asia by continent. Overlaying both makes those choices visible to a reader
instead of burying them in a filter.

`validate()` proves every country receives exactly one continent - an unassigned
country would silently vanish from every atlas.
"""

from __future__ import annotations

import json
from pathlib import Path

STORE = Path(__file__).resolve().parent.parent / "34_Data" / "licensed"

# --------------------------------------------------------------------------
# Declared continent convention. Sovereign states and territories as returned by
# the World Bank country reference. This is a programme convention, not a
# geographic or political authority (Charter ATL-04, ATL-09).
# --------------------------------------------------------------------------

AFRICA = {
    "DZA", "AGO", "BEN", "BWA", "BFA", "BDI", "CPV", "CMR", "CAF", "TCD", "COM",
    "COD", "COG", "CIV", "DJI", "EGY", "GNQ", "ERI", "SWZ", "ETH", "GAB", "GMB",
    "GHA", "GIN", "GNB", "KEN", "LSO", "LBR", "LBY", "MDG", "MWI", "MLI", "MRT",
    "MUS", "MAR", "MOZ", "NAM", "NER", "NGA", "RWA", "STP", "SEN", "SYC", "SLE",
    "SOM", "ZAF", "SSD", "SDN", "TZA", "TGO", "TUN", "UGA", "ZMB", "ZWE",
}

MIDDLE_EAST = {
    "BHR", "IRN", "IRQ", "ISR", "JOR", "KWT", "LBN", "OMN", "PSE", "QAT",
    "SAU", "SYR", "ARE", "YEM", "TUR",
}

ASIA = {
    "AFG", "ARM", "AZE", "BGD", "BTN", "BRN", "KHM", "CHN", "CYP", "GEO",
    "HKG", "IND", "IDN", "JPN", "KAZ", "PRK", "KOR", "KGZ", "LAO", "MAC",
    "MYS", "MDV", "MNG", "MMR", "NPL", "PAK", "PHL", "SGP", "LKA", "TWN",
    "TJK", "THA", "TLS", "TKM", "UZB", "VNM",
}

EUROPE = {
    "ALB", "AND", "AUT", "BLR", "BEL", "BIH", "BGR", "HRV", "CZE", "DNK",
    "EST", "FRO", "FIN", "FRA", "DEU", "GIB", "GRC", "GRL", "HUN", "ISL",
    "IRL", "IMN", "ITA", "XKX", "LVA", "LIE", "LTU", "LUX", "MLT", "MDA",
    "MCO", "MNE", "NLD", "MKD", "NOR", "POL", "PRT", "ROU", "RUS", "SMR",
    "SRB", "SVK", "SVN", "ESP", "SWE", "CHE", "UKR", "GBR", "CHI",
}

AMERICAS = {
    "ATG", "ARG", "ABW", "BHS", "BRB", "BLZ", "BMU", "BOL", "BRA", "VGB",
    "CAN", "CYM", "CHL", "COL", "CRI", "CUB", "CUW", "DMA", "DOM", "ECU",
    "SLV", "GRD", "GTM", "GUY", "HTI", "HND", "JAM", "MEX", "NIC", "PAN",
    "PRY", "PER", "PRI", "KNA", "LCA", "MAF", "VCT", "SXM", "SUR", "TTO",
    "TCA", "USA", "URY", "VEN", "VIR",
}

OCEANIA = {
    "ASM", "AUS", "FJI", "PYF", "GUM", "KIR", "MHL", "FSM", "NRU", "NCL",
    "NZL", "MNP", "PLW", "PNG", "WSM", "SLB", "TON", "TUV", "VUT",
}

CONTINENTS: dict[str, set[str]] = {
    "Africa": AFRICA,
    "Asia": ASIA,
    "Europe": EUROPE,
    "Americas": AMERICAS,
    "Oceania": OCEANIA,
    "Middle East": MIDDLE_EAST,
}


def countries() -> list[dict]:
    p = STORE / "_countries.json"
    if not p.exists():
        raise FileNotFoundError(
            "_countries.json not ingested. Run ingest_atlas.py --countries first."
        )
    return json.loads(p.read_text(encoding="utf-8"))["data"]


def publisher_regions() -> dict[str, str]:
    """ISO3 -> World Bank region, read from disk. Never hardcoded."""
    return {c["iso3"]: c["region"] for c in countries() if c.get("region")}


def continent_of(iso3: str) -> str | None:
    for name, members in CONTINENTS.items():
        if iso3 in members:
            return name
    return None


def validate() -> dict:
    """Prove the convention is total and unambiguous over the ingested set."""
    iso = {c["iso3"] for c in countries()}
    assigned = set().union(*CONTINENTS.values())

    overlaps = []
    names = list(CONTINENTS)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            both = CONTINENTS[a] & CONTINENTS[b]
            if both:
                overlaps.append((a, b, sorted(both)))

    return {
        "ingested": len(iso),
        "assigned": len(assigned & iso),
        "unassigned": sorted(iso - assigned),
        "declared_not_ingested": sorted(assigned - iso),
        "overlaps": overlaps,
    }


def divergences() -> list[tuple[str, str, str]]:
    """Where the continent convention and the publisher region disagree.

    Not errors - the two schemes answer different questions. Recorded so a reader
    can see which one a given figure was grouped by.
    """
    pub = publisher_regions()
    out = []
    for c in countries():
        cont = continent_of(c["iso3"])
        reg = pub.get(c["iso3"])
        if not cont or not reg:
            continue
        expected = {
            "Africa": "Sub-Saharan Africa",
            "Europe": "Europe & Central Asia",
            "Americas": ("Latin America & Caribbean", "North America"),
            "Oceania": "East Asia & Pacific",
        }.get(cont)
        if expected and reg not in (expected if isinstance(expected, tuple) else (expected,)):
            out.append((c["iso3"], cont, reg))
    return sorted(out)


if __name__ == "__main__":
    v = validate()
    print(f"  ingested countries : {v['ingested']}")
    print(f"  assigned to a continent : {v['assigned']}")
    print(f"  UNASSIGNED : {len(v['unassigned'])}"
          + (f"  {v['unassigned']}" if v["unassigned"] else ""))
    print(f"  declared but not ingested : {len(v['declared_not_ingested'])}"
          + (f"  {v['declared_not_ingested']}" if v["declared_not_ingested"] else ""))
    print(f"  overlaps between continents : {len(v['overlaps'])}")
    for a, b, both in v["overlaps"]:
        print(f"    {a} / {b}: {both}")
    print()
    print("  === publisher regions (read from disk) ===")
    from collections import Counter
    for r, n in sorted(Counter(publisher_regions().values()).items()):
        print(f"    {n:>3}  {r}")
    print()
    d = divergences()
    print(f"  === continent vs publisher-region divergences: {len(d)} ===")
    for iso, cont, reg in d[:12]:
        print(f"    {iso}  continent={cont:<12} publisher={reg}")
