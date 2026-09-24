# Africa Atlas

| Field | Value |
|---|---|
| **Title** | Africa Atlas — Country Indicators from Licensed Sources |
| **Document ID** | AFRA-18-AFRICA-ATLAS |
| **Version** | 1.0.0 |
| **Status** | GENERATED — figures read from the licensed store at build time |
| **Purpose** | Present country-level indicators for Africa, every figure traceable to a licensed source. |
| **Scope** | 54 countries and territories, national level only. |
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
| Population (persons) | `SP.POP.TOTL` | 54 of 54 | **complete** |
| GDP per capita (current US$) | `NY.GDP.PCAP.CD` | 54 of 54 | **complete** |
| Life expectancy at birth (years) | `SP.DYN.LE00.IN` | 54 of 54 | **complete** |
| Ages 0-14 (% of total population) | `SP.POP.0014.TO.ZS` | 54 of 54 | **complete** |
| Consumer price inflation (annual %) | `FP.CPI.TOTL.ZG` | 52 of 54 | 2 without data |
| Poverty $2.15/day (% of population; stored label) | `SI.POV.DDAY` | 51 of 54 | 3 without data |

Coverage is measured by **country count**, not by null count. The ingest uses the
World Bank `mrnev` parameter, which returns only non-null observations, so a null
count would always read zero and say nothing.

### 2.1 Population coverage is complete

All 54 countries in this volume have a population figure.

---

## 3. COUNTRY TABLE

Ordered by population, descending. Year of observation in parentheses — the latest
available year differs by country and by indicator, and is shown rather than
harmonised.

Population and GDP per capita are displayed to the nearest whole unit; other
indicators to one decimal place. Display rounding does not modify stored JSON.

| Country | ISO | Population (persons) | GDP per capita (current US$) | Life expectancy at birth (years) | Ages 0-14 (% of total population) | Consumer price inflation (annual %) | Poverty $2.15/day (% of population; stored label) |
|---|---|---|---|---|---|---|---|
| **Nigeria** | `NGA` | 237,527,782 (2025) | $1,224 (2025) | 54.6 (2024) | 40.5% (2025) | 23.0% (2025) | 41.8% (2022) |
| **Ethiopia** | `ETH` | 135,472,051 (2025) | $933 (2025) | 67.6 (2024) | 38.8% (2025) | 13.2% (2025) | 38.6% (2021) |
| **Egypt, Arab Rep.** | `EGY` | 118,365,995 (2025) | $3,086 (2025) | 71.8 (2024) | 31.6% (2025) | 14.1% (2025) | 1.4% (2021) |
| **Congo, Dem. Rep.** | `COD` | 112,832,473 (2025) | $807 (2025) | 62.1 (2024) | 45.9% (2025) | 2.9% (2016) | 85.3% (2020) |
| **Tanzania** | `TZA` | 70,545,865 (2025) | $1,319 (2025) | 67.2 (2024) | 42.3% (2025) | 3.3% (2025) | 51.3% (2018) |
| **South Africa** | `ZAF` | 64,747,319 (2025) | $6,598 (2025) | 66.3 (2024) | 25.7% (2025) | 3.2% (2025) | 17.4% (2022) |
| **Kenya** | `KEN` | 57,532,493 (2025) | $2,363 (2025) | 63.8 (2024) | 36.3% (2025) | 4.1% (2025) | 45.5% (2022) |
| **Sudan** | `SDN` | 51,662,147 (2025) | $1,165 (2025) | 66.5 (2024) | 40.2% (2025) | 138.8% (2022) | 10.1% (2014) |
| **Uganda** | `UGA` | 51,384,894 (2025) | $1,206 (2025) | 68.5 (2024) | 43.1% (2025) | 3.6% (2025) | 59.8% (2019) |
| **Algeria** | `DZA` | 47,435,312 (2025) | $6,051 (2025) | 76.5 (2024) | 29.9% (2025) | 1.4% (2025) | 0.0% (2011) |
| **Angola** | `AGO` | 39,040,039 (2025) | $3,129 (2025) | 64.8 (2024) | 44.1% (2025) | 20.2% (2025) | 39.3% (2018) |
| **Morocco** | `MAR` | 38,430,770 (2025) | $4,672 (2025) | 75.5 (2024) | 25.2% (2025) | 0.7% (2025) | 3.7% (2013) |
| **Mozambique** | `MOZ` | 35,631,653 (2025) | $627 (2025) | 63.8 (2024) | 44.2% (2025) | 4.4% (2025) | 81.4% (2022) |
| **Ghana** | `GHA` | 35,064,272 (2025) | $3,257 (2025) | 65.7 (2024) | 35.4% (2025) | 14.2% (2025) | 39.0% (2016) |
| **Madagascar** | `MDG` | 32,740,678 (2025) | $599 (2025) | 63.8 (2024) | 38.9% (2025) | 8.1% (2025) | 69.2% (2021) |
| **Cote d'Ivoire** | `CIV` | 32,711,547 (2025) | $3,050 (2025) | 62.1 (2024) | 40.5% (2025) | 0.1% (2025) | 20.8% (2021) |
| **Cameroon** | `CMR` | 29,879,337 (2025) | $1,972 (2025) | 64.0 (2024) | 41.1% (2025) | 3.4% (2025) | 26.7% (2021) |
| **Niger** | `NER` | 27,917,831 (2025) | $775 (2025) | 61.4 (2024) | 46.2% (2025) | -4.5% (2025) | 60.5% (2021) |
| **Mali** | `MLI` | 25,198,821 (2025) | $1,193 (2025) | 60.7 (2024) | 45.8% (2025) | 3.3% (2025) | 36.1% (2021) |
| **Burkina Faso** | `BFA` | 24,074,580 (2025) | $1,148 (2025) | 61.3 (2024) | 41.2% (2025) | -0.6% (2025) | 42.1% (2021) |
| **Malawi** | `MWI` | 22,216,120 (2025) | $672 (2025) | 67.6 (2024) | 40.1% (2025) | 28.4% (2025) | 75.4% (2019) |
| **Zambia** | `ZMB` | 21,913,874 (2025) | $1,318 (2025) | 66.5 (2024) | 41.0% (2025) | 13.9% (2025) | 71.7% (2022) |
| **Chad** | `TCD` | 21,003,705 (2025) | $1,022 (2025) | 55.2 (2024) | 46.0% (2025) | -3.9% (2025) | 39.5% (2022) |
| **Somalia, Fed. Rep.** | `SOM` | 19,654,739 (2025) | $661 (2025) | 59.0 (2024) | 46.6% (2025) | — | — |
| **Senegal** | `SEN` | 18,931,966 (2025) | $1,955 (2025) | 68.9 (2024) | 37.7% (2025) | 1.5% (2025) | 17.9% (2021) |
| **Zimbabwe** | `ZWE` | 16,950,795 (2025) | $3,021 (2025) | 63.1 (2024) | 40.3% (2025) | 104.7% (2022) | 49.2% (2019) |
| **Guinea** | `GIN` | 15,099,727 (2025) | $1,877 (2025) | 60.9 (2024) | 40.5% (2025) | 3.5% (2025) | 11.7% (2018) |
| **Benin** | `BEN` | 14,814,460 (2025) | $1,658 (2025) | 61.0 (2024) | 41.3% (2025) | 1.1% (2025) | 27.2% (2021) |
| **Rwanda** | `RWA` | 14,569,341 (2025) | $1,124 (2025) | 68.0 (2024) | 37.0% (2025) | 5.9% (2025) | 38.6% (2023) |
| **Burundi** | `BDI` | 14,390,003 (2025) | $234 (2025) | 63.8 (2024) | 44.0% (2025) | 34.1% (2025) | 74.2% (2020) |
| **Tunisia** | `TUN` | 12,348,573 (2025) | $4,657 (2025) | 76.7 (2024) | 23.6% (2025) | 5.2% (2025) | 0.7% (2021) |
| **South Sudan** | `SSD` | 12,188,788 (2025) | $1,080 (2015) | 57.7 (2024) | 38.0% (2025) | 91.4% (2024) | 76.5% (2016) |
| **Sierra Leone** | `SLE` | 8,819,794 (2025) | $846 (2025) | 62.0 (2024) | 37.7% (2025) | 7.5% (2025) | 41.5% (2018) |
| **Togo** | `TGO` | 8,591,626 (2025) | $1,384 (2025) | 62.9 (2024) | 40.4% (2025) | 0.4% (2025) | 34.7% (2021) |
| **Libya** | `LBY` | 7,458,555 (2025) | $6,449 (2025) | 71.1 (2024) | 26.8% (2025) | 1.8% (2025) | — |
| **Congo, Rep.** | `COG` | 6,484,437 (2025) | $2,515 (2025) | 66.0 (2024) | 39.9% (2025) | 2.4% (2025) | 39.2% (2011) |
| **Liberia** | `LBR` | 5,731,206 (2025) | $915 (2025) | 62.3 (2024) | 39.1% (2025) | 8.3% (2025) | 33.6% (2016) |
| **Central African Republic** | `CAF` | 5,513,282 (2025) | $556 (2025) | 57.7 (2024) | 48.7% (2025) | 1.0% (2025) | 71.6% (2021) |
| **Mauritania** | `MRT` | 5,315,065 (2025) | $2,198 (2025) | 68.7 (2024) | 42.4% (2025) | 1.5% (2025) | 10.2% (2019) |
| **Eritrea** | `ERI` | 3,607,003 (2025) | $689 (2011) | 68.9 (2024) | 37.6% (2025) | — | — |
| **Namibia** | `NAM` | 3,092,816 (2025) | $4,876 (2025) | 67.5 (2024) | 36.7% (2025) | 3.5% (2025) | 22.9% (2015) |
| **Gambia, The** | `GMB` | 2,822,093 (2025) | $919 (2025) | 66.1 (2024) | 39.7% (2025) | 11.6% (2024) | 22.0% (2020) |
| **Gabon** | `GAB` | 2,593,130 (2025) | $8,263 (2025) | 68.5 (2024) | 36.2% (2025) | 1.8% (2025) | 3.8% (2017) |
| **Botswana** | `BWA` | 2,562,122 (2025) | $7,778 (2025) | 69.3 (2024) | 32.0% (2025) | 2.7% (2025) | 21.4% (2015) |
| **Lesotho** | `LSO` | 2,363,325 (2025) | $1,089 (2025) | 57.8 (2024) | 34.1% (2025) | 4.3% (2025) | 41.9% (2017) |
| **Guinea-Bissau** | `GNB` | 2,249,515 (2025) | $1,124 (2025) | 64.3 (2024) | 38.3% (2025) | 0.9% (2025) | 39.9% (2021) |
| **Equatorial Guinea** | `GNQ` | 1,938,431 (2025) | $6,615 (2025) | 63.9 (2024) | 37.1% (2025) | 2.9% (2024) | 8.8% (2022) |
| **Eswatini** | `SWZ` | 1,256,174 (2025) | $4,108 (2025) | 64.3 (2024) | 33.0% (2025) | 2.6% (2019) | 44.5% (2016) |
| **Mauritius** | `MUS` | 1,243,741 (2025) | $12,991 (2025) | 73.8 (2024) | 14.5% (2025) | 3.7% (2025) | 0.5% (2017) |
| **Djibouti** | `DJI` | 1,184,076 (2025) | $3,906 (2025) | 66.2 (2024) | 28.8% (2025) | -0.3% (2025) | 25.4% (2017) |
| **Comoros** | `COM` | 882,847 (2025) | $2,056 (2025) | 67.0 (2024) | 36.9% (2025) | 3.2% (2025) | 5.1% (2024) |
| **Cabo Verde** | `CPV` | 527,326 (2025) | $5,796 (2025) | 76.2 (2024) | 24.7% (2025) | 2.3% (2025) | 14.6% (2015) |
| **Sao Tome and Principe** | `STP` | 240,254 (2025) | $4,084 (2025) | 69.9 (2024) | 37.5% (2025) | 11.0% (2025) | 13.0% (2017) |
| **Seychelles** | `SYC` | 122,730 (2025) | $19,449 (2025) | 76.3 (2024) | 19.8% (2025) | 0.3% (2025) | 0.7% (2018) |

**Aggregate population across the 54 countries with data: 1,546,877,498 persons.**

That total is a sum of the figures above and nothing more. It is **not** a
population estimate for Africa: it omits countries without data and mixes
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

- `DJI` **Djibouti** — publisher region: *Middle East, North Africa, Afghanistan & Pakistan*
- `DZA` **Algeria** — publisher region: *Middle East, North Africa, Afghanistan & Pakistan*
- `EGY` **Egypt, Arab Rep.** — publisher region: *Middle East, North Africa, Afghanistan & Pakistan*
- `LBY` **Libya** — publisher region: *Middle East, North Africa, Afghanistan & Pakistan*
- `MAR` **Morocco** — publisher region: *Middle East, North Africa, Afghanistan & Pakistan*
- `TUN` **Tunisia** — publisher region: *Middle East, North Africa, Afghanistan & Pakistan*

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

## 7. SOUTH AFRICA — COMPARISON NOT VERIFIED

| Retained source | Population (persons) | Observation year |
|---|---|---|
| [World Bank stored payload, `SP.POP.TOTL`, `iso3=ZAF`](../34_Data/licensed/SP.POP.TOTL.json) | **64,747,319** | 2025 |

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
