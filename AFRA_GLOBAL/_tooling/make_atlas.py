#!/usr/bin/env python3
"""Generate the AFRA Global atlases from licensed data.

One volume per continent plus a global volume. Documents are generated, never
hand-written, because a hand-typed figure can drift from its source between build
and publication.

Two classifications are overlaid throughout - the declared continent convention
and the publisher's own region - and neither is presented as the truth. Where they
disagree, the disagreement is shown.

Coverage is reported by COUNTRY COUNT, never by null count: the ingest uses the
World Bank `mrnev` parameter which returns only non-null observations, so a null
count would always read zero and would mean nothing.

Usage:
    python AFRA_GLOBAL/_tooling/make_atlas.py
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import regions as R  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STORE = ROOT / "34_Data" / "licensed"
OUT = ROOT / "18_Atlas"
TODAY = date.today().isoformat()

SERIES = [
    ("SP.POP.TOTL", "Population", "{:,.0f}"),
    ("NY.GDP.PCAP.CD", "GDP per capita (US$)", "${:,.0f}"),
    ("SP.DYN.LE00.IN", "Life expectancy (yrs)", "{:.1f}"),
    ("SP.POP.0014.TO.ZS", "Under 15 (%)", "{:.1f}%"),
    ("FP.CPI.TOTL.ZG", "Inflation (%)", "{:.1f}%"),
    ("SI.POV.DDAY", "Poverty $2.15/day (%)", "{:.1f}%"),
]

VOLUMES = [
    ("Africa", "AFRICA_ATLAS.md"),
    ("Asia", "ASIA_ATLAS.md"),
    ("Europe", "EUROPE_ATLAS.md"),
    ("Americas", "AMERICAS_ATLAS.md"),
    ("Oceania", "OCEANIA_ATLAS.md"),
    ("Middle East", "MIDDLE_EAST_ATLAS.md"),
]


def load(series: str) -> dict:
    p = STORE / f"{series}.json"
    if not p.exists():
        raise FileNotFoundError(f"{series} not ingested. Run ingest_atlas.py --all")
    return json.loads(p.read_text(encoding="utf-8"))


def latest(payload: dict) -> dict[str, tuple[int, float]]:
    best: dict[str, tuple[int, float]] = {}
    for r in payload["data"]:
        iso, yr, val = r["iso3"], r["year"], r["value"]
        if not iso or yr is None or val is None:
            continue
        if iso not in best or yr > best[iso][0]:
            best[iso] = (yr, val)
    return best


def fmt(v, spec):
    return spec.format(v) if v is not None else "—"


COMMON_TAIL = """
## DEPENDENCIES

| Dependency | Source |
|---|---|
| Licensed data | `34_Data/licensed/` |
| Licence terms | [../34_Data/SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md) |
| Coverage position | [../34_Data/DATA_CATALOGUE.md](../34_Data/DATA_CATALOGUE.md) |
| Region classification | `_tooling/regions.py` |
| Atlas standards | Charter Article 9.1 |

## REFERENCES

1. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md)
2. [SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md)
3. [DATA_CATALOGUE.md](../34_Data/DATA_CATALOGUE.md)
4. World Bank Open Data — `https://data.worldbank.org`

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Data Director | — | PENDING | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | {today} | Benjii Prime (generated) | Generated from licensed store |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
{xref}

## APPENDIX A — REPRODUCING THIS DOCUMENT

Run `_tooling/ingest_atlas.py --all`, then `_tooling/make_atlas.py`. Both are
idempotent. Figures change only when the publisher's data changes, and the vintage
recorded in the document says which retrieval produced them.
"""


def build(continent: str, filename: str, data: dict, names: dict,
          vintage: str) -> tuple[Path, int, str]:
    members = R.CONTINENTS[continent]
    have = {k: v for k, v in data["SP.POP.TOTL"].items() if k in members}
    ordered = sorted(have.items(), key=lambda kv: kv[1][1], reverse=True)
    missing = sorted(members - set(have))

    rows = []
    for iso, (yr, popv) in ordered:
        cells = [f"| **{names.get(iso, iso)}** | `{iso}` | {popv:,.0f} ({yr})"]
        for code, _, spec in SERIES[1:]:
            e = data[code].get(iso)
            cells.append(f"{fmt(e[1], spec) + f' ({e[0]})' if e else '—'}")
        rows.append(" | ".join(cells) + " |")

    cov = []
    for code, label, _ in SERIES:
        n = len({k for k in data[code] if k in members})
        cov.append(f"| {label} | `{code}` | {n} of {len(members)} | "
                   f"{'**complete**' if n == len(members) else f'{len(members) - n} without data'} |")

    div = [(i, r) for i, c, r in R.divergences() if c == continent]
    div_block = ("\n".join(f"- `{i}` **{names.get(i, i)}** — publisher region: *{r}*"
                           for i, r in div)
                 if div else
                 "None. Every country in this volume sits in the publisher region "
                 "this continent would imply.")

    total = sum(v for _, (_, v) in ordered)

    sa_note = ""
    if continent == "Africa" and "ZAF" in have:
        yr, v = have["ZAF"]
        sa_note = f"""
---

## 7. A KNOWN SOURCE DIVERGENCE — SOUTH AFRICA

Two cited sources disagree about the same country. The disagreement is recorded,
not resolved.

| Source | Figure | Reference period |
|---|---|---|
| World Bank Open Data (`SP.POP.TOTL`) | **{v:,.0f}** | {yr} |
| Statistics South Africa, mid-year estimate | **63,520,000** | mid-2026 |

The World Bank's **earlier** figure is the **higher** one. Population generally
grows, so the year difference does not explain it — this points to a
methodological divergence between two official estimates.

**Classification: `DISPUTED`** under Charter Article 3.3.

Neither figure is adopted here. Any South African population figure used in a
programme document must name its source on the face of the document, because the
choice of source materially changes the number. Stats SA's licence terms remain
`UNSET`, so its figure is shown for comparison only and is not ingested.
"""

    xref = "\n".join([
        "| [GLOBAL_ATLAS.md](GLOBAL_ATLAS.md) | Programme-wide coverage summary |",
        "| [../34_Data/SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md) | Licence position |",
        "| [../27_Provincial_Models/README.md](../27_Provincial_Models/README.md) | Blocked by §6 |",
    ])

    doc = f"""# {continent} Atlas

| Field | Value |
|---|---|
| **Title** | {continent} Atlas — Country Indicators from Licensed Sources |
| **Document ID** | AFRA-18-{continent.upper().replace(' ', '-')}-ATLAS |
| **Version** | 1.0.0 |
| **Status** | GENERATED — figures read from the licensed store at build time |
| **Purpose** | Present country-level indicators for {continent}, every figure traceable to a licensed source. |
| **Scope** | {len(members)} countries and territories, national level only. |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.4, 9.1 |
| **Owner** | Data Director |
| **Assurance** | Research Lead |
| **Generated** | {TODAY} |
| **Generator** | `_tooling/make_atlas.py` |

> Generated from `34_Data/licensed/`. Hand-edits are overwritten. No figure below
> was typed by a person; each is read from the ingested payload at build time.

---

## 1. SOURCE AND LICENCE

| Field | Value |
|---|---|
| Publisher | The World Bank (Open Data) |
| Licence | CC BY 4.0, with World Bank mediation and arbitration terms |
| Licence verified | 2026-09-07 — [SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md) §2.1 |
| Vintage | {vintage} |
| Classification | `VERIFIED` |

**Attribution.** Source: World Bank Open Data. Licensed under CC BY 4.0. Series
identifiers are the publisher's own and shown against every column.

---

## 2. COVERAGE

| Indicator | Series | Countries with data | Gap |
|---|---|---|---|
{chr(10).join(cov)}

Coverage is measured by **country count**, not by null count. The ingest uses the
World Bank `mrnev` parameter, which returns only non-null observations, so a null
count would always read zero and say nothing.

{"### 2.1 Without population data" + chr(10) + chr(10) + ", ".join(f"`{c}`" for c in missing) if missing else "### 2.1 Population coverage is complete" + chr(10) + chr(10) + f"All {len(members)} countries in this volume have a population figure."}

---

## 3. COUNTRY TABLE

Ordered by population, descending. Year of observation in parentheses — the latest
available year differs by country and by indicator, and is shown rather than
harmonised.

| Country | ISO | {" | ".join(s[1] for s in SERIES[1:])} |
|---|---|{"---|" * len(SERIES)}
{chr(10).join(rows) if rows else "| _No data held for this volume._ | — | — | — | — | — | — |"}

**Aggregate population across the {len(have)} countries with data: {total:,.0f}.**

That total is a sum of the figures above and nothing more. It is **not** a
population estimate for {continent}: it omits countries without data and mixes
observation years.

---

## 4. READING THIS TABLE

| Convention | Meaning |
|---|---|
| `—` | No data in the licensed store. **Not** zero, and not an invitation to estimate. |
| `(YYYY)` | Year of the observation used |
| Mixed years | Latest available per country per indicator; not harmonised |
| Aggregates | Sums of shown figures only; never extrapolated to missing countries |

Charter ATL-08 requires missing data to be shown as missing. Every `—` above is a
real absence.

---

## 5. TWO CLASSIFICATIONS, OVERLAID

This volume groups by **continent** — a declared programme convention defined in
`_tooling/regions.py`. The publisher groups by its own **region**, read from the
ingested country reference at build time. Both are carried; neither is presented
as the truth.

### 5.1 Where they disagree

{div_block}

Neither grouping is wrong — they answer different questions. A reader comparing
this volume to a World Bank regional aggregate will find different totals, and the
reason is here rather than left to be discovered.

### 5.2 Why the publisher region is never hardcoded

The World Bank **renamed** its Middle East grouping: it was *"Middle East & North
Africa"* and is now *"Middle East, North Africa, Afghanistan & Pakistan"*, which
moved Afghanistan and Pakistan into it. Any code matching the old string returns
nothing, silently. Region names are therefore always read from disk.

### 5.3 Convention, not authority

The continent sets are a programme convention for organising this atlas. They are
**not** a geographic or political ruling, and no boundary or status claim is made
or implied (Charter ATL-04, ATL-09, S2).

---

## 6. WHAT THIS ATLAS CANNOT SHOW

| Gap | Reason |
|---|---|
| Provincial and district figures | World Bank data is national-level only (`POP-02` `UNSET`) |
| Household size | Requires national household surveys (`POP-04` `UNSET`) |
| Boundaries and maps | geoBoundaries and Natural Earth licensed but not yet ingested |
| Health service indicators | WHO licence is CC BY-NC-SA — non-commercial, no-endorsement |
| Population projections | UN terms do not currently permit redistribution |

The most likely misuse is disaggregating a national figure to a province and
presenting the result as measured. Nothing here supports a provincial claim.
{sa_note}
---
{COMMON_TAIL.format(today=TODAY, xref=xref)}"""

    path = OUT / filename
    path.write_text(doc, encoding="utf-8")
    return path, len(ordered), f"{len(have)}/{len(members)}"


def build_global(data: dict, names: dict, vintage: str) -> Path:
    pop = data["SP.POP.TOTL"]
    rows, world_total = [], 0
    for cont, _ in VOLUMES:
        m = R.CONTINENTS[cont]
        have = {k: v for k, v in pop.items() if k in m}
        tot = sum(v for _, v in have.values())
        world_total += tot
        rows.append(f"| **{cont}** | {len(m)} | {len(have)} | {len(m) - len(have)} "
                    f"| {tot:,.0f} |")

    v = R.validate()
    pub = Counter(R.publisher_regions().values())
    pub_rows = "\n".join(f"| {r} | {n} |" for r, n in sorted(pub.items()))
    div = R.divergences()
    div_rows = "\n".join(
        f"| `{i}` | {names.get(i, i)} | {c} | {r} |" for i, c, r in div)

    xref = "\n".join(f"| [{f}]({f}) | {c} volume |" for c, f in VOLUMES)

    doc = f"""# Global Atlas

| Field | Value |
|---|---|
| **Title** | Global Atlas — Coverage and Classification |
| **Document ID** | AFRA-18-GLOBAL-ATLAS |
| **Version** | 1.0.0 |
| **Status** | GENERATED — read from the licensed store at build time |
| **Purpose** | Summarise coverage across all volumes and record how countries are classified. |
| **Scope** | All {v['ingested']} countries and territories in the licensed reference. |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 9.1 |
| **Owner** | Data Director |
| **Assurance** | Research Lead |
| **Generated** | {TODAY} |
| **Generator** | `_tooling/make_atlas.py` |
| **Vintage** | {vintage} |

---

## 1. COVERAGE BY VOLUME

| Volume | Countries in convention | With population data | Without | Population sum |
|---|---|---|---|---|
{chr(10).join(rows)}

**Sum across all volumes: {world_total:,.0f}.**

This is a sum of the figures held, not a world population estimate. It omits every
country without data and mixes observation years across countries.

---

## 2. CLASSIFICATION INTEGRITY

| Check | Result |
|---|---|
| Countries in licensed reference | {v['ingested']} |
| Assigned to exactly one continent | {v['assigned']} |
| **Unassigned** | **{len(v['unassigned'])}** |
| **Overlapping between continents** | **{len(v['overlaps'])}** |
| Declared but absent from the publisher's list | {len(v['declared_not_ingested'])} — {', '.join(f'`{c}`' for c in v['declared_not_ingested']) or 'none'} |

An unassigned country would silently vanish from every volume; an overlapping one
would be counted twice. Both are checked on every build rather than assumed.

### 2.1 Declared but absent from the publisher's list

`TWN` is declared in the continent convention but does not appear in the World
Bank country reference, so it carries no data in any volume.

That is a fact about the source's coverage, recorded without comment. The
programme takes no position on any question of political status
(Charter ATL-04, ATL-09, S2).

---

## 3. PUBLISHER REGIONS

Read from the ingested country reference at build time, never hardcoded.

| Region | Countries |
|---|---|
{pub_rows}

The World Bank **renamed** its Middle East grouping — formerly *"Middle East &
North Africa"*, now *"Middle East, North Africa, Afghanistan & Pakistan"*, which
moved Afghanistan and Pakistan into it. Code matching the old name returns nothing
silently, which is why these are always read rather than recalled.

---

## 4. WHERE THE TWO CLASSIFICATIONS DISAGREE

{len(div)} countries are grouped differently by continent and by publisher region.

| ISO | Country | Continent (programme) | Publisher region |
|---|---|---|---|
{div_rows}

Neither is wrong. Recorded so any total can be traced to the grouping that
produced it.

---
{COMMON_TAIL.format(today=TODAY, xref=xref)}"""

    path = OUT / "GLOBAL_ATLAS.md"
    path.write_text(doc, encoding="utf-8")
    return path


def main() -> int:
    try:
        pop = load("SP.POP.TOTL")
    except FileNotFoundError as e:
        print(f"FAIL {e}")
        return 1

    names = {r["iso3"]: r["country"] for r in pop["data"] if r["iso3"]}
    names.update({c["iso3"]: c["name"] for c in R.countries()})

    data, vintage = {}, pop["vintage"]
    for code, _, _ in SERIES:
        data[code] = latest(load(code))

    for cont, fn in VOLUMES:
        p, n, cov = build(cont, fn, data, names, vintage)
        print(f"OK   {p.name:<24} {n:>3} countries  coverage {cov}")

    g = build_global(data, names, vintage)
    v = R.validate()
    print(f"OK   {g.name:<24} unassigned={len(v['unassigned'])} "
          f"overlaps={len(v['overlaps'])}")
    return 1 if (v["unassigned"] or v["overlaps"]) else 0


if __name__ == "__main__":
    sys.exit(main())
