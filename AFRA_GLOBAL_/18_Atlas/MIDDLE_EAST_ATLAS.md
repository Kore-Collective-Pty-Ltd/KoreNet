# Middle East Atlas

| Field | Value |
|---|---|
| **Title** | Middle East Atlas — Country Indicators from Licensed Sources |
| **Document ID** | AFRA-18-MIDDLE-EAST-ATLAS |
| **Version** | 1.0.0 |
| **Status** | GENERATED — figures read from the licensed store at build time |
| **Purpose** | Present country-level indicators for Middle East, every figure traceable to a licensed source. |
| **Scope** | 15 countries and territories, national level only. |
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
| Population (persons) | `SP.POP.TOTL` | 15 of 15 | **complete** |
| GDP per capita (current US$) | `NY.GDP.PCAP.CD` | 15 of 15 | **complete** |
| Life expectancy at birth (years) | `SP.DYN.LE00.IN` | 15 of 15 | **complete** |
| Ages 0-14 (% of total population) | `SP.POP.0014.TO.ZS` | 15 of 15 | **complete** |
| Consumer price inflation (annual %) | `FP.CPI.TOTL.ZG` | 15 of 15 | **complete** |
| Poverty $2.15/day (% of population; stored label) | `SI.POV.DDAY` | 11 of 15 | 4 without data |

Coverage is measured by **country count**, not by null count. The ingest uses the
World Bank `mrnev` parameter, which returns only non-null observations, so a null
count would always read zero and say nothing.

### 2.1 Population coverage is complete

All 15 countries in this volume have a population figure.

---

## 3. COUNTRY TABLE

Ordered by population, descending. Year of observation in parentheses — the latest
available year differs by country and by indicator, and is shown rather than
harmonised.

Population and GDP per capita are displayed to the nearest whole unit; other
indicators to one decimal place. Display rounding does not modify stored JSON.

| Country | ISO | Population (persons) | GDP per capita (current US$) | Life expectancy at birth (years) | Ages 0-14 (% of total population) | Consumer price inflation (annual %) | Poverty $2.15/day (% of population; stored label) |
|---|---|---|---|---|---|---|---|
| **Iran, Islamic Rep.** | `IRN` | 92,417,681 (2025) | $3,924 (2025) | 77.9 (2024) | 22.0% (2025) | 42.2% (2025) | 2.5% (2023) |
| **Turkiye** | `TUR` | 85,878,556 (2025) | $18,599 (2025) | 77.4 (2024) | 21.0% (2025) | 34.9% (2025) | 0.2% (2023) |
| **Iraq** | `IRQ` | 47,020,774 (2025) | $5,410 (2025) | 72.4 (2024) | 36.0% (2025) | 0.3% (2025) | 0.5% (2023) |
| **Yemen, Rep.** | `YEM` | 41,773,878 (2025) | $634 (2018) | 69.4 (2024) | 41.0% (2025) | 8.1% (2014) | 33.3% (2014) |
| **Saudi Arabia** | `SAU` | 36,973,555 (2025) | $34,537 (2025) | 79.0 (2024) | 23.6% (2025) | 2.1% (2025) | — |
| **Syrian Arab Republic** | `SYR` | 25,620,427 (2025) | $1,057 (2022) | 72.6 (2024) | 28.4% (2025) | 13.4% (2019) | 18.0% (2022) |
| **Jordan** | `JOR` | 11,520,684 (2025) | $5,348 (2025) | 78.0 (2024) | 30.2% (2025) | 1.8% (2025) | 0.1% (2010) |
| **United Arab Emirates** | `ARE` | 11,513,149 (2025) | $50,274 (2024) | 83.1 (2024) | 16.0% (2025) | 1.3% (2025) | 0.0% (2018) |
| **Israel** | `ISR` | 10,122,800 (2025) | $60,337 (2025) | 83.2 (2024) | 27.2% (2025) | 3.0% (2025) | 0.4% (2022) |
| **Lebanon** | `LBN` | 5,849,421 (2025) | $4,473 (2024) | 77.9 (2024) | 25.6% (2025) | 14.6% (2025) | 5.8% (2022) |
| **Oman** | `OMN` | 5,494,691 (2025) | $19,947 (2025) | 80.2 (2024) | 24.3% (2025) | 1.0% (2025) | — |
| **West Bank and Gaza** | `PSE` | 5,413,596 (2025) | $3,171 (2025) | 69.2 (2024) | 37.6% (2025) | 9.8% (2025) | 2.1% (2023) |
| **Kuwait** | `KWT` | 4,865,298 (2025) | $32,312 (2025) | 84.6 (2024) | 18.0% (2025) | 2.4% (2025) | — |
| **Qatar** | `QAT` | 2,972,215 (2025) | $72,525 (2025) | 82.5 (2024) | 15.0% (2025) | 1.3% (2024) | 0.0% (2017) |
| **Bahrain** | `BHR` | 1,600,366 (2025) | $30,597 (2025) | 81.4 (2024) | 18.4% (2025) | -0.1% (2025) | — |

**Aggregate population across the 15 countries with data: 389,037,091 persons.**

That total is a sum of the figures above and nothing more. It is **not** a
population estimate for Middle East: it omits countries without data and mixes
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
