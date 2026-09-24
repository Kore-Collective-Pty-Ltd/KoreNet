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
    python AFRA_GLOBAL/_tooling/make_atlas.py --volumes-only
"""

from __future__ import annotations

import argparse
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
    ("SP.POP.TOTL", "Population (persons)", "{:,.0f}"),
    ("NY.GDP.PCAP.CD", "GDP per capita (current US$)", "${:,.0f}"),
    ("SP.DYN.LE00.IN", "Life expectancy at birth (years)", "{:.1f}"),
    ("SP.POP.0014.TO.ZS", "Ages 0-14 (% of total population)", "{:.1f}%"),
    ("FP.CPI.TOTL.ZG", "Consumer price inflation (annual %)", "{:.1f}%"),
    ("SI.POV.DDAY", "Poverty $2.15/day (% of population; stored label)", "{:.1f}%"),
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


def source_table(codes) -> str:
    rows = [
        "| Stored series | Stored name | Publisher | Recorded licence | Retrieval vintage |",
        "|---|---|---|---|---|",
    ]
    for code in codes:
        payload = load(code)
        cells = [
            f"[`{code}`](../34_Data/licensed/{code}.json)",
            *[str(payload.get(field) or "UNSET").replace("|", "&#124;").replace("\n", " ")
              for field in ("series_name", "publisher", "licence", "vintage")],
        ]
        rows.append("| " + " | ".join(cells) + " |")
    return "\n".join(rows)


def observation_years(observations) -> str:
    return ", ".join(str(year) for year in sorted({year for year, _ in observations})) or "UNSET"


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

## 7. SOUTH AFRICA — COMPARISON NOT VERIFIED

| Retained source | Population (persons) | Observation year |
|---|---|---|
| [World Bank stored payload, `SP.POP.TOTL`, `iso3=ZAF`](../34_Data/licensed/SP.POP.TOTL.json) | **{v:,.0f}** | {yr} |

This is the stored observation used in the country table, not an independently
verified population estimate. The earlier manuscript compared unequal reference
periods and reported a numerical mismatch. Such a mismatch does not establish
methodological divergence, a population trend, or an error in either source.

**Explanation: `UNVERIFIED`.** The cause cannot be determined from the available
data. No retained Statistics South Africa observation is supplied to this
generator to validate that comparison, so its previously hardcoded figure is
not reproduced. Equal-period observations and source methodology documentation
are needed before interpreting a difference.

[EXTENDED_SOURCE_REGISTER.md](../34_Data/EXTENDED_SOURCE_REGISTER.md) records
Stats SA licence terms as `UNSET`. Comparison-only use is not evidence of
permission to reproduce data. Source verification and licensing review remain
required; this note does not confer either accuracy or reuse permission.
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

> Generated from `34_Data/licensed/`. Hand-edits are overwritten. Indicator values
> are read from stored JSON; provenance is recorded metadata, not independent
> certification of accuracy or permission to publish.

---

## 1. SOURCE AND LICENCE

{source_table(code for code, _, _ in SERIES)}

The linked JSON records supply the series names, publishers, recorded licences and
retrieval vintages above. Observation years are attached to individual values;
they are not retrieval dates. Recorded licence metadata is not a new licence
verification or programme approval. Review
[SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md) for terms and outstanding
approvals before publication.

**Attribution.** Source: World Bank Open Data. Series identifiers in the coverage
table map to the country columns in the same order. The poverty threshold is the
stored series label, not an independently verified current definition; the
retained payload does not specify a PPP base year.

---

## 2. COVERAGE

| Indicator | Series | Countries/territories with data (count of convention total) | Gap (count) |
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

Population and GDP per capita are displayed to the nearest whole unit; other
indicators to one decimal place. Display rounding does not modify stored JSON.

| Country | ISO | {" | ".join(s[1] for s in SERIES)} |
|---|---|{"---|" * len(SERIES)}
{chr(10).join(rows) if rows else "| _No data held for this volume._ | " + " | ".join("—" for _ in range(len(SERIES) + 1)) + " |"}

**Aggregate population across the {len(have)} countries with data: {total:,.0f} persons.**

That total is a sum of the figures above and nothing more. It is **not** a
population estimate for {continent}: it omits countries without data and mixes
observation years.

**Population observation years represented:** {observation_years(have.values())}.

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
                f"| {tot:,.0f} | {observation_years(have.values())} |")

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
| **Population retrieval vintage** | {vintage} |

---

## 1. COVERAGE BY VOLUME

| Volume | Countries/territories in convention (count) | With population data (count) | Without population data (count) | Population sum (persons) | Observation years represented |
|---|---|---|---|---|---|
{chr(10).join(rows)}

**Sum across all volumes: {world_total:,.0f} persons.**

This is a sum of the figures held, not a world population estimate. It omits every
country without data and mixes observation years across countries.

{source_table(["SP.POP.TOTL"])}

Provenance is read from the retained JSON. Recorded licence metadata does not
independently establish accuracy or permission to publish; review
[SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md) before publication.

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


def build_licence_register() -> tuple[Path, int, int]:
    """Emit the per-series licence position from the store's own provenance.

    Rule G-1: transcribing these terms by hand is how a register drifts from
    the data it describes.
    """
    rows = []
    for f in sorted(STORE.glob("*.json")):
        if f.stem.startswith("_"):
            continue
        rows.append(json.loads(f.read_text(encoding="utf-8")))

    unset = [r for r in rows if not r.get("licence")]
    pubs = sorted({r["publisher"] for r in rows})

    L = [
        "# Atlas Source Licence Register",
        "",
        "| Field | Value |",
        "|---|---|",
        "| **Title** | Atlas Source Licence Register |",
        "| **Document ID** | AFRA-18-SOURCE-LICENCE-REGISTER |",
        "| **Version** | 1.0.0 |",
        "| **Status** | GENERATED — do not edit by hand |",
        "| **Purpose** | Record the licence under which each atlas series is held "
        "and the obligations that attach to publishing it. |",
        f"| **Series held** | {len(rows)} |",
        f"| **Publishers** | {len(pubs)} |",
        f"| **Unset licences** | {len(unset)} |",
        "| **Governed by** | [ATLAS_DATA_STANDARD.md](ATLAS_DATA_STANDARD.md) §2 |",
        "| **Master terms** | [../34_Data/SOURCE_LICENSING.md]"
        "(../34_Data/SOURCE_LICENSING.md) |",
        f"| **Generated** | {TODAY} |",
        "| **Generator** | `_tooling/make_atlas.py` |",
        "",
        "---",
        "",
        "## 1. WHAT THIS REGISTER IS",
        "",
        "This lists the licence attached to **every series actually held** in the "
        "licensed store, read from the provenance recorded at ingest. It is not a "
        "list of sources consulted, and not a list of sources wanted. A series "
        "absent here is a series the atlas cannot draw on.",
        "",
        "The distinction matters because a source can be reachable, well known and "
        "entirely unusable. Reachability is not permission.",
        "",
        "---",
        "",
        "## 2. SERIES HELD",
        "",
        "| Series | Name | Publisher | Licence | Vintage | Countries |",
        "|---|---|---|---|---|---|",
    ]
    for r in rows:
        cov = r.get("coverage", {})
        lic = r.get("licence") or "**UNSET**"
        L.append(
            f"| `{r['series_id']}` | {r['series_name']} | {r['publisher']} | "
            f"{lic} | {r['vintage']} | {cov.get('countries', '—')} |"
        )

    L += [
        "",
        "---",
        "",
        "## 3. OBLIGATIONS THAT ATTACH",
        "",
        "### 3.1 Attribution",
        "",
        "Required on every volume, plate and derived figure:",
        "",
    ]
    for a in sorted({r["attribution"] for r in rows if r.get("attribution")}):
        L += ["> " + a, ""]

    L += [
        "### 3.2 Licence texts",
        "",
        "| Publisher | Licence | Terms |",
        "|---|---|---|",
    ]
    seen = set()
    for r in rows:
        k = (r["publisher"], r.get("licence"))
        if k in seen:
            continue
        seen.add(k)
        L.append(
            f"| {r['publisher']} | {r.get('licence') or '**UNSET**'} | "
            f"[{r.get('licence_url', '—')}]({r.get('licence_url', '')}) |"
        )

    L += [
        "",
        "### 3.3 The arbitration term",
        "",
        "The World Bank's CC BY 4.0 grant is **not** unmodified CC BY 4.0. It "
        "carries mandatory UNCITRAL arbitration seated at World Bank "
        "headquarters, and it does not waive the institution's privileges and "
        "immunities.",
        "",
        "Accepting the data accepts that forum. This is recorded as **O-6** and "
        "requires the Owner's ratification — it is a legal exposure, not a data "
        "question, and it is not one the programme can accept by simply using "
        "the files.",
        "",
        "See [../34_Data/SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md) §5.",
        "",
        "---",
        "",
        "## 4. WHAT IS NOT HELD",
        "",
        "The atlas draws on a deliberately narrow set. Sources examined and **not** "
        "ingested — because their terms prohibit the use, or because their terms "
        "could not be established — are recorded in "
        "[../34_Data/EXTENDED_SOURCE_REGISTER.md]"
        "(../34_Data/EXTENDED_SOURCE_REGISTER.md).",
        "",
        "Two consequences follow, and both are visible in the volumes:",
        "",
        "| Consequence | Effect on the atlas |",
        "|---|---|",
        "| No sub-national series is licensed | No volume shows provincial data |",
        "| No mapping service permits printed derivative use | No volume renders a "
        "base map |",
        "",
        "Neither gap is concealed. A volume that cannot show something says so.",
        "",
        "---",
        "",
        "## 5. ENFORCEMENT",
        "",
        "`brand.Source` refuses construction without publisher, series, vintage and "
        "licence, and `brand.chart()` refuses to render without a `Source`. An "
        "unlicensed series therefore cannot reach a plate — not by policy, but "
        "because the code will not produce one.",
        "",
        f"At generation time **{len(unset)}** of {len(rows)} held series carried an "
        "unset licence.",
        "",
        "---",
        "",
        "## DEPENDENCIES",
        "",
        "| Dependency | Source | Status |",
        "|---|---|---|",
        f"| Licensed store | `34_Data/licensed/` | {len(rows)} series |",
        "| Sourcing rules | [ATLAS_DATA_STANDARD.md](ATLAS_DATA_STANDARD.md) §2 "
        "| Draft |",
        "| Master licence terms | [../34_Data/SOURCE_LICENSING.md]"
        "(../34_Data/SOURCE_LICENSING.md) | Draft |",
        "| O-6 ratification | Programme Owner | **Outstanding** |",
        "| Enforcement | `_tooling/brand.py` | Implemented |",
        "",
        "## REFERENCES",
        "",
        "1. [ATLAS_DATA_STANDARD.md](ATLAS_DATA_STANDARD.md)",
        "2. [../34_Data/SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md)",
        "3. [../34_Data/EXTENDED_SOURCE_REGISTER.md]"
        "(../34_Data/EXTENDED_SOURCE_REGISTER.md)",
        "4. [../34_Data/DATA_CATALOGUE.md](../34_Data/DATA_CATALOGUE.md)",
        "",
        "## APPROVALS",
        "",
        "| Role | Name | Status | Date |",
        "|---|---|---|---|",
        "| Programme Owner | Bryan Wayne Maiden | PENDING | — |",
        "| Data Director | — | PENDING | — |",
        "| Legal Counsel (O-6) | — | PENDING | — |",
        "",
        "## REVISION HISTORY",
        "",
        "| Version | Date | Author | Change |",
        "|---|---|---|---|",
        f"| 1.0.0 | {TODAY} | Benjii Prime (generated) | Generated from "
        "licensed store |",
        "",
        "## CROSS REFERENCES",
        "",
        "| Target | Relationship |",
        "|---|---|",
        "| [GLOBAL_ATLAS.md](GLOBAL_ATLAS.md) | Consumes these series |",
        "| [ATLAS_DATA_STANDARD.md](ATLAS_DATA_STANDARD.md) | Requires this "
        "register |",
        "| [../31_Legal/README.md](../31_Legal/README.md) | Owns O-6 |",
        "",
        f"*Generated {TODAY} by `_tooling/make_atlas.py` from "
        f"`34_Data/licensed/`. Hand edits are overwritten.*",
        "",
    ]

    p = OUT / "SOURCE_LICENCE_REGISTER.md"
    p.write_text("\n".join(L), encoding="utf-8")
    return p, len(rows), len(unset)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--volumes-only", action="store_true",
                        help="Write only continent and global volumes; leave the licence register unchanged.")
    args = parser.parse_args(argv)
    try:
        pop = load("SP.POP.TOTL")
    except FileNotFoundError as e:
        print(json.dumps({"status": "FAIL", "error": str(e)}))
        return 1

    names = {r["iso3"]: r["country"] for r in pop["data"] if r["iso3"]}
    names.update({c["iso3"]: c["name"] for c in R.countries()})

    data, vintage = {}, pop["vintage"]
    for code, _, _ in SERIES:
        data[code] = latest(load(code))

    outputs = []
    for cont, fn in VOLUMES:
        p, n, cov = build(cont, fn, data, names, vintage)
        outputs.append({"file": p.name, "countries_with_population": n, "coverage": cov})

    g = build_global(data, names, vintage)
    v = R.validate()
    outputs.append({"file": g.name})
    unset = [code for code, _, _ in SERIES if not load(code).get("licence")]
    if not args.volumes_only:
        lp, n, unset_count = build_licence_register()
        outputs.append({"file": lp.name, "series_held": n, "unset_licences": unset_count})
    else:
        unset_count = len(unset)

    failed = bool(v["unassigned"] or v["overlaps"] or unset_count)
    print(json.dumps({"status": "FAIL" if failed else "OK", "outputs": outputs,
                      "classification": v, "unset_licences": unset_count,
                      "volumes_only": args.volumes_only}, ensure_ascii=True))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
