# Americas Atlas

| Field | Value |
|---|---|
| **Title** | Americas Atlas — Country Indicators from Licensed Sources |
| **Document ID** | AFRA-18-AMERICAS-ATLAS |
| **Version** | 1.0.0 |
| **Status** | GENERATED — figures read from the licensed store at build time |
| **Purpose** | Present country-level indicators for Americas, every figure traceable to a licensed source. |
| **Scope** | 45 countries and territories, national level only. |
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
| Population (persons) | `SP.POP.TOTL` | 45 of 45 | **complete** |
| GDP per capita (current US$) | `NY.GDP.PCAP.CD` | 44 of 45 | 1 without data |
| Life expectancy at birth (years) | `SP.DYN.LE00.IN` | 45 of 45 | **complete** |
| Ages 0-14 (% of total population) | `SP.POP.0014.TO.ZS` | 45 of 45 | **complete** |
| Consumer price inflation (annual %) | `FP.CPI.TOTL.ZG` | 38 of 45 | 7 without data |
| Poverty $2.15/day (% of population; stored label) | `SI.POV.DDAY` | 29 of 45 | 16 without data |

Coverage is measured by **country count**, not by null count. The ingest uses the
World Bank `mrnev` parameter, which returns only non-null observations, so a null
count would always read zero and say nothing.

### 2.1 Population coverage is complete

All 45 countries in this volume have a population figure.

---

## 3. COUNTRY TABLE

Ordered by population, descending. Year of observation in parentheses — the latest
available year differs by country and by indicator, and is shown rather than
harmonised.

Population and GDP per capita are displayed to the nearest whole unit; other
indicators to one decimal place. Display rounding does not modify stored JSON.

| Country | ISO | Population (persons) | GDP per capita (current US$) | Life expectancy at birth (years) | Ages 0-14 (% of total population) | Consumer price inflation (annual %) | Poverty $2.15/day (% of population; stored label) |
|---|---|---|---|---|---|---|---|
| **United States** | `USA` | 341,784,857 (2025) | $90,027 (2025) | 78.9 (2024) | 17.1% (2025) | 2.9% (2024) | 1.1% (2024) |
| **Brazil** | `BRA` | 212,812,405 (2025) | $10,713 (2025) | 76.0 (2024) | 19.4% (2025) | 5.0% (2025) | 3.0% (2024) |
| **Mexico** | `MEX` | 131,946,900 (2025) | $13,889 (2025) | 75.3 (2024) | 24.1% (2025) | 3.8% (2025) | 1.6% (2024) |
| **Colombia** | `COL` | 53,425,635 (2025) | $8,562 (2025) | 77.9 (2024) | 20.0% (2025) | 5.1% (2025) | 8.5% (2024) |
| **Argentina** | `ARG` | 45,851,378 (2025) | $14,898 (2025) | 77.5 (2024) | 21.0% (2025) | 219.9% (2024) | 1.0% (2024) |
| **Canada** | `CAN` | 41,651,653 (2025) | $55,698 (2025) | 82.1 (2024) | 15.0% (2025) | 2.1% (2025) | 0.3% (2022) |
| **Peru** | `PER` | 34,576,665 (2025) | $9,684 (2025) | 77.9 (2024) | 23.6% (2025) | 1.5% (2025) | 5.1% (2024) |
| **Venezuela, RB** | `VEN` | 28,516,896 (2025) | $3,495 (2025) | 72.7 (2024) | 24.9% (2025) | 254.9% (2016) | 9.7% (2006) |
| **Chile** | `CHL` | 19,859,921 (2025) | $17,995 (2025) | 81.4 (2024) | 16.5% (2025) | 4.2% (2025) | 0.4% (2024) |
| **Guatemala** | `GTM` | 18,687,881 (2025) | $6,598 (2025) | 72.7 (2024) | 31.0% (2025) | 1.5% (2025) | 9.7% (2023) |
| **Ecuador** | `ECU` | 18,289,896 (2025) | $7,125 (2025) | 77.6 (2024) | 23.9% (2025) | 0.7% (2025) | 3.4% (2025) |
| **Bolivia** | `BOL` | 12,581,843 (2025) | $5,148 (2025) | 68.7 (2024) | 29.4% (2025) | 19.5% (2025) | 2.1% (2024) |
| **Haiti** | `HTI` | 11,906,095 (2025) | $2,694 (2025) | 65.1 (2024) | 30.8% (2025) | 28.6% (2025) | 40.4% (2012) |
| **Dominican Republic** | `DOM` | 11,520,487 (2025) | $11,059 (2025) | 73.9 (2024) | 26.2% (2025) | 3.9% (2025) | 0.8% (2024) |
| **Honduras** | `HND` | 11,005,850 (2025) | $3,598 (2025) | 73.0 (2024) | 30.3% (2025) | 4.6% (2025) | 15.7% (2024) |
| **Cuba** | `CUB` | 10,937,203 (2025) | $9,605 (2020) | 78.3 (2024) | 15.0% (2025) | — | — |
| **Paraguay** | `PRY` | 7,013,078 (2025) | $7,027 (2025) | 74.0 (2024) | 28.4% (2025) | 4.0% (2025) | 2.1% (2024) |
| **Nicaragua** | `NIC` | 7,007,502 (2025) | $3,173 (2025) | 75.1 (2024) | 28.3% (2025) | 2.1% (2025) | 6.6% (2014) |
| **El Salvador** | `SLV` | 6,365,503 (2025) | $5,767 (2025) | 72.3 (2024) | 24.4% (2025) | 0.3% (2025) | 4.6% (2023) |
| **Costa Rica** | `CRI` | 5,152,950 (2025) | $19,970 (2025) | 81.0 (2024) | 18.3% (2025) | -0.1% (2025) | 0.8% (2025) |
| **Panama** | `PAN` | 4,571,189 (2025) | $19,790 (2025) | 79.8 (2024) | 24.5% (2025) | -0.2% (2025) | 3.1% (2024) |
| **Uruguay** | `URY` | 3,384,688 (2025) | $25,216 (2025) | 78.3 (2024) | 17.9% (2025) | 4.7% (2025) | 0.2% (2024) |
| **Puerto Rico (US)** | `PRI` | 3,184,835 (2025) | $40,620 (2025) | 81.9 (2024) | 11.2% (2025) | — | — |
| **Jamaica** | `JAM` | 2,837,077 (2025) | $8,003 (2025) | 71.6 (2024) | 18.3% (2025) | 4.0% (2025) | 1.4% (2021) |
| **Trinidad and Tobago** | `TTO` | 1,367,764 (2025) | $18,967 (2025) | 73.6 (2024) | 17.5% (2025) | 1.0% (2025) | 3.2% (1992) |
| **Guyana** | `GUY` | 835,986 (2025) | $32,414 (2025) | 70.3 (2024) | 28.9% (2025) | 3.3% (2025) | 13.0% (1998) |
| **Suriname** | `SUR` | 639,850 (2025) | $7,070 (2025) | 73.8 (2024) | 25.3% (2025) | 9.2% (2025) | 2.2% (2022) |
| **Belize** | `BLZ` | 422,924 (2025) | $7,865 (2025) | 73.7 (2024) | 26.3% (2025) | 1.1% (2025) | 1.0% (2018) |
| **Bahamas, The** | `BHS` | 403,033 (2025) | $39,455 (2024) | 74.7 (2024) | 17.5% (2025) | 0.4% (2024) | — |
| **Barbados** | `BRB` | 282,623 (2025) | $28,365 (2025) | 76.3 (2024) | 17.1% (2025) | 0.8% (2025) | 1.7% (2016) |
| **St. Lucia** | `LCA` | 180,149 (2025) | $14,746 (2025) | 72.8 (2024) | 17.2% (2025) | 2.0% (2025) | 0.1% (2015) |
| **Curacao** | `CUW` | 156,263 (2025) | $22,833 (2024) | 77.0 (2024) | 14.6% (2025) | 2.6% (2019) | — |
| **Grenada** | `GRD` | 117,303 (2025) | $12,107 (2025) | 75.4 (2024) | 19.0% (2025) | 0.6% (2025) | 0.8% (2018) |
| **Aruba** | `ABW` | 108,785 (2025) | $38,591 (2024) | 76.5 (2024) | 16.5% (2025) | 4.3% (2019) | — |
| **Virgin Islands (U.S.)** | `VIR` | 103,792 (2025) | $44,321 (2022) | 80.8 (2024) | 16.5% (2025) | — | — |
| **St. Vincent and the Grenadines** | `VCT` | 99,924 (2025) | $12,562 (2025) | 71.4 (2024) | 20.9% (2025) | 0.8% (2025) | — |
| **Antigua and Barbuda** | `ATG` | 94,209 (2025) | $24,819 (2025) | 77.8 (2024) | 17.5% (2025) | 1.4% (2025) | — |
| **Cayman Islands** | `CYM` | 75,844 (2025) | $104,293 (2024) | 80.5 (2024) | 16.1% (2025) | -0.6% (2016) | — |
| **Dominica** | `DMA` | 65,871 (2025) | $10,989 (2025) | 71.3 (2024) | 17.6% (2025) | 2.5% (2025) | — |
| **Bermuda** | `BMU` | 64,555 (2025) | $142,250 (2024) | 82.5 (2024) | 13.4% (2025) | — | — |
| **St. Kitts and Nevis** | `KNA` | 46,922 (2025) | $25,223 (2025) | 72.3 (2024) | 18.3% (2025) | 3.6% (2023) | — |
| **Turks and Caicos Islands** | `TCA` | 46,855 (2025) | $37,507 (2024) | 78.2 (2024) | 16.0% (2025) | — | — |
| **Sint Maarten (Dutch part)** | `SXM` | 43,923 (2025) | $42,978 (2025) | 76.5 (2024) | 14.8% (2025) | 2.2% (2017) | — |
| **British Virgin Islands** | `VGB` | 39,732 (2025) | — | 77.4 (2024) | 14.1% (2025) | — | — |
| **St. Martin (French part)** | `MAF` | 24,941 (2025) | $21,668 (2021) | 80.4 (2024) | 21.1% (2025) | — | — |

**Aggregate population across the 45 countries with data: 1,050,093,635 persons.**

That total is a sum of the figures above and nothing more. It is **not** a
population estimate for Americas: it omits countries without data and mixes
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
