#!/usr/bin/env python3
"""Ingest licensed open data for the AFRA Global Atlas.

Every record lands with full provenance - publisher, series identifier, vintage
and licence - because brand.Source refuses anything less and a chart cannot be
rendered without it (Charter ATL-02, Article 3.1).

Sources are licensed and verified; terms are recorded in
34_Data/SOURCE_LICENSING.md. Nothing here invents a figure: if the API returns
null for a country-year, null is stored and later rendered as missing (ATL-08).

Usage:
    python AFRA_GLOBAL/_tooling/ingest_atlas.py --indicator SP.POP.TOTL
    python AFRA_GLOBAL/_tooling/ingest_atlas.py --all
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STORE = ROOT / "34_Data" / "licensed"
API = "https://api.worldbank.org/v2"

# World Bank Open Data, CC BY 4.0. Series identifiers are the publisher's own.
INDICATORS = {
    "SP.POP.TOTL": "Population, total",
    "SP.POP.0014.TO.ZS": "Population ages 0-14 (% of total)",
    "SP.POP.65UP.TO.ZS": "Population ages 65 and above (% of total)",
    "SP.DYN.LE00.IN": "Life expectancy at birth, total (years)",
    "SE.ADT.LITR.ZS": "Literacy rate, adult total (% of people ages 15+)",
    "NY.GDP.MKTP.CD": "GDP (current US$)",
    "NY.GDP.PCAP.CD": "GDP per capita (current US$)",
    "FP.CPI.TOTL.ZG": "Inflation, consumer prices (annual %)",
    "SH.XPD.CHEX.PC.CD": "Current health expenditure per capita (current US$)",
    "SI.POV.DDAY": "Poverty headcount ratio at $2.15 a day (% of population)",
}

LICENCE = {
    "publisher": "The World Bank",
    "licence": "CC BY 4.0 (with World Bank mediation/arbitration terms)",
    "licence_url": "https://datacatalog.worldbank.org/public-licenses",
    "attribution": "Source: World Bank Open Data. Licensed under CC BY 4.0.",
    "verified_on": "2026-09-07",
}


def fetch(url: str, attempts: int = 4) -> list | None:
    """GET with backoff. Returns parsed JSON, or None - never a fabricated value."""
    for i in range(attempts):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "AFRA-Global-Atlas/1.0"})
            with urllib.request.urlopen(req, timeout=45) as r:
                if r.status != 200:
                    return None
                return json.loads(r.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            if i == attempts - 1:
                return None
            time.sleep(2 ** i)
    return None


def _clean(v):
    """The World Bank pads some strings ('Sub-Saharan Africa '). An exact-match
    filter on a padded value silently returns nothing, which reads as missing
    data rather than as a bug - so normalise on the way in."""
    return v.strip() if isinstance(v, str) else v


def countries() -> list[dict]:
    """Real countries only - the API also returns aggregates, which are not countries."""
    out, page = [], 1
    while True:
        data = fetch(f"{API}/country?format=json&per_page=300&page={page}")
        if not data or len(data) < 2:
            break
        for c in data[1]:
            if c.get("region", {}).get("id") == "NA":   # aggregate, not a country
                continue
            out.append({
                "iso3": _clean(c["id"]),
                "iso2": _clean(c["iso2Code"]),
                "name": _clean(c["name"]),
                "region": _clean(c.get("region", {}).get("value")),
                "income_group": _clean(c.get("incomeLevel", {}).get("value")),
                "capital": _clean(c.get("capitalCity")) or None,
                "longitude": c.get("longitude") or None,
                "latitude": c.get("latitude") or None,
            })
        if page >= data[0]["pages"]:
            break
        page += 1
    return out


def indicator(code: str) -> dict | None:
    """Fetch one indicator for all countries, most recent 20 years."""
    rows, page = [], 1
    while True:
        url = (f"{API}/country/all/indicator/{code}"
               f"?format=json&per_page=20000&page={page}&mrnev=20")
        data = fetch(url)
        if not data or len(data) < 2 or data[1] is None:
            break
        for r in data[1]:
            rows.append({
                "iso3": _clean(r["countryiso3code"]) or None,
                "country": _clean(r["country"]["value"]),
                "year": int(r["date"]) if r["date"] else None,
                # null stays null - never coerced to zero (ATL-08)
                "value": r["value"],
            })
        if page >= data[0]["pages"]:
            break
        page += 1

    if not rows:
        return None

    observed = [r["year"] for r in rows if r["year"] is not None]
    non_null = [r for r in rows if r["value"] is not None]
    return {
        "series_id": code,
        "series_name": INDICATORS.get(code, code),
        "publisher": LICENCE["publisher"],
        "licence": LICENCE["licence"],
        "licence_url": LICENCE["licence_url"],
        "attribution": LICENCE["attribution"],
        "vintage": date.today().isoformat(),
        "retrieved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source_url": f"{API}/country/all/indicator/{code}",
        "coverage": {
            "rows": len(rows),
            "non_null": len(non_null),
            "null": len(rows) - len(non_null),
            "countries": len({r["iso3"] for r in rows if r["iso3"]}),
            "year_min": min(observed) if observed else None,
            "year_max": max(observed) if observed else None,
        },
        "data": rows,
    }


def write(name: str, payload: dict | list) -> Path:
    STORE.mkdir(parents=True, exist_ok=True)
    p = STORE / f"{name}.json"
    p.write_text(json.dumps(payload, indent=1, ensure_ascii=False),
                 encoding="utf-8")
    return p


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--indicator", help="single World Bank series code")
    ap.add_argument("--all", action="store_true", help="all registered indicators")
    ap.add_argument("--countries", action="store_true", help="country reference only")
    args = ap.parse_args()

    if args.countries or args.all:
        cs = countries()
        if not cs:
            print("FAIL countries: no data returned")
            return 1
        write("_countries", {
            "series_id": "country-reference",
            "publisher": LICENCE["publisher"],
            "licence": LICENCE["licence"],
            "attribution": LICENCE["attribution"],
            "vintage": date.today().isoformat(),
            "coverage": {"countries": len(cs)},
            "data": cs,
        })
        print(f"OK   countries: {len(cs)}")

    codes = [args.indicator] if args.indicator else (
        list(INDICATORS) if args.all else [])
    failed = 0
    for code in codes:
        payload = indicator(code)
        if payload is None:
            print(f"FAIL {code}: no data returned - not written")
            failed += 1
            continue
        write(code, payload)
        c = payload["coverage"]
        print(f"OK   {code:<20} {c['countries']:>3} countries  "
              f"{c['non_null']:>6,} values  {c['null']:>5,} missing  "
              f"{c['year_min']}-{c['year_max']}")

    if failed:
        print(f"\n{failed} series failed. Nothing was written for them - a missing "
              f"series stays missing (ATL-08).")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
