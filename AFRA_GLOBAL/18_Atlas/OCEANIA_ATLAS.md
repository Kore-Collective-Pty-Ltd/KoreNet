# Oceania Atlas

| Field | Value |
|---|---|
| **Title** | Oceania Atlas — Country Indicators from Licensed Sources |
| **Document ID** | AFRA-18-OCEANIA-ATLAS |
| **Version** | 1.0.0 |
| **Status** | GENERATED — figures read from the licensed store at build time |
| **Purpose** | Present country-level indicators for Oceania, every figure traceable to a licensed source. |
| **Scope** | 19 countries and territories, national level only. |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.4, 9.1 |
| **Owner** | Data Director |
| **Assurance** | Research Lead |
| **Generated** | 2026-09-08 |
| **Generator** | `_tooling/make_atlas.py` |

> Generated from `34_Data/licensed/`. Hand-edits are overwritten. Indicator values
> are read from stored JSON; provenance is recorded metadata, not independent
> certification of accuracy or permission to publish.

---

## 1. SOURCE AND LICENCE

| Stored series | Stored name | Publisher | Recorded licence | Retrieval vintage |
|---|---|---|---|---|
| [`SP.POP.TOTL`](../34_Data/licensed/SP.POP.TOTL.json) | Population, total | The World Bank | CC BY 4.0 (with World Bank mediation/arbitration terms) | 2026-09-07 |
| [`NY.GDP.PCAP.CD`](../34_Data/licensed/NY.GDP.PCAP.CD.json) | GDP per capita (current US$) | The World Bank | CC BY 4.0 (with World Bank mediation/arbitration terms) | 2026-09-07 |
| [`SP.DYN.LE00.IN`](../34_Data/licensed/SP.DYN.LE00.IN.json) | Life expectancy at birth, total (years) | The World Bank | CC BY 4.0 (with World Bank mediation/arbitration terms) | 2026-09-07 |
| [`SP.POP.0014.TO.ZS`](../34_Data/licensed/SP.POP.0014.TO.ZS.json) | Population ages 0-14 (% of total) | The World Bank | CC BY 4.0 (with World Bank mediation/arbitration terms) | 2026-09-07 |
| [`FP.CPI.TOTL.ZG`](../34_Data/licensed/FP.CPI.TOTL.ZG.json) | Inflation, consumer prices (annual %) | The World Bank | CC BY 4.0 (with World Bank mediation/arbitration terms) | 2026-09-07 |
| [`SI.POV.DDAY`](../34_Data/licensed/SI.POV.DDAY.json) | Poverty headcount ratio at $2.15 a day (% of population) | The World Bank | CC BY 4.0 (with World Bank mediation/arbitration terms) | 2026-09-07 |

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
| Population (persons) | `SP.POP.TOTL` | 19 of 19 | **complete** |
| GDP per capita (current US$) | `NY.GDP.PCAP.CD` | 19 of 19 | **complete** |
| Life expectancy at birth (years) | `SP.DYN.LE00.IN` | 19 of 19 | **complete** |
| Ages 0-14 (% of total population) | `SP.POP.0014.TO.ZS` | 19 of 19 | **complete** |
| Consumer price inflation (annual %) | `FP.CPI.TOTL.ZG` | 14 of 19 | 5 without data |
| Poverty $2.15/day (% of population; stored label) | `SI.POV.DDAY` | 12 of 19 | 7 without data |

Coverage is measured by **country count**, not by null count. The ingest uses the
World Bank `mrnev` parameter, which returns only non-null observations, so a null
count would always read zero and say nothing.

### 2.1 Population coverage is complete

All 19 countries in this volume have a population figure.

---

## 3. COUNTRY TABLE

Ordered by population, descending. Year of observation in parentheses — the latest
available year differs by country and by indicator, and is shown rather than
harmonised.

Population and GDP per capita are displayed to the nearest whole unit; other
indicators to one decimal place. Display rounding does not modify stored JSON.

| Country | ISO | Population (persons) | GDP per capita (current US$) | Life expectancy at birth (years) | Ages 0-14 (% of total population) | Consumer price inflation (annual %) | Poverty $2.15/day (% of population; stored label) |
|---|---|---|---|---|---|---|---|
| **Australia** | `AUS` | 27,614,411 (2025) | $65,130 (2025) | 83.1 (2024) | 17.7% (2025) | 2.9% (2025) | 0.9% (2020) |
| **Papua New Guinea** | `PNG` | 10,762,817 (2025) | $3,020 (2025) | 66.3 (2024) | 33.1% (2025) | 4.4% (2025) | 52.2% (2009) |
| **New Zealand** | `NZL` | 5,324,700 (2025) | $49,591 (2025) | 82.0 (2024) | 17.9% (2025) | 2.8% (2025) | — |
| **Fiji** | `FJI` | 933,154 (2025) | $6,642 (2025) | 67.5 (2024) | 26.8% (2025) | -1.4% (2025) | 4.7% (2019) |
| **Solomon Islands** | `SLB` | 838,645 (2025) | $2,086 (2025) | 70.7 (2024) | 36.6% (2025) | 3.4% (2025) | 40.3% (2012) |
| **Vanuatu** | `VUT` | 335,169 (2025) | $4,039 (2025) | 71.7 (2024) | 38.0% (2025) | 0.7% (2025) | 19.5% (2019) |
| **New Caledonia** | `NCL` | 295,333 (2025) | $29,213 (2024) | 78.9 (2024) | 21.1% (2025) | 0.6% (2016) | — |
| **French Polynesia** | `PYF` | 282,465 (2025) | $22,440 (2024) | 84.2 (2024) | 18.5% (2025) | — | — |
| **Samoa** | `WSM` | 219,306 (2025) | $5,873 (2025) | 71.8 (2024) | 38.1% (2025) | 2.2% (2025) | 4.5% (2013) |
| **Guam** | `GUM` | 168,999 (2025) | $41,833 (2022) | 77.4 (2024) | 25.9% (2025) | — | — |
| **Kiribati** | `KIR` | 136,488 (2025) | $2,559 (2025) | 66.6 (2024) | 34.4% (2025) | 2.5% (2024) | 0.9% (2023) |
| **Micronesia, Fed. Sts.** | `FSM` | 113,683 (2025) | $4,414 (2025) | 67.4 (2024) | 31.5% (2025) | 5.4% (2022) | 26.1% (2013) |
| **Tonga** | `TON` | 103,742 (2025) | $6,547 (2025) | 73.1 (2024) | 34.9% (2025) | 5.6% (2025) | 0.4% (2021) |
| **American Samoa** | `ASM` | 46,029 (2025) | $18,017 (2022) | 73.0 (2024) | 26.3% (2025) | — | — |
| **Northern Mariana Islands** | `MNP` | 43,541 (2025) | $23,786 (2022) | 78.9 (2024) | 21.2% (2025) | — | — |
| **Marshall Islands** | `MHL` | 36,282 (2025) | $8,489 (2025) | 67.1 (2024) | 33.9% (2025) | — | 2.1% (2019) |
| **Palau** | `PLW` | 17,663 (2025) | $19,532 (2025) | 69.4 (2024) | 17.9% (2025) | -0.4% (2025) | — |
| **Naoero** | `NRU` | 12,025 (2025) | $14,640 (2025) | 62.3 (2024) | 37.2% (2025) | -0.1% (2012) | 9.7% (2012) |
| **Tuvalu** | `TUV` | 9,492 (2025) | $6,041 (2025) | 67.3 (2024) | 33.0% (2025) | 0.5% (2011) | 9.0% (2010) |

**Aggregate population across the 19 countries with data: 47,293,944 persons.**

That total is a sum of the figures above and nothing more. It is **not** a
population estimate for Oceania: it omits countries without data and mixes
observation years.

**Population observation years represented:** 2025.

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

None. Every country in this volume sits in the publisher region this continent would imply.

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

---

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
| 1.0.0 | 2026-09-08 | Benjii Prime (generated) | Generated from licensed store |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [GLOBAL_ATLAS.md](GLOBAL_ATLAS.md) | Programme-wide coverage summary |
| [../34_Data/SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md) | Licence position |
| [../27_Provincial_Models/README.md](../27_Provincial_Models/README.md) | Blocked by §6 |

## APPENDIX A — REPRODUCING THIS DOCUMENT

Run `_tooling/ingest_atlas.py --all`, then `_tooling/make_atlas.py`. Both are
idempotent. Figures change only when the publisher's data changes, and the vintage
recorded in the document says which retrieval produced them.
