# Asia Atlas

| Field | Value |
|---|---|
| **Title** | Asia Atlas — Country Indicators from Licensed Sources |
| **Document ID** | AFRA-18-ASIA-ATLAS |
| **Version** | 1.0.0 |
| **Status** | GENERATED — figures read from the licensed store at build time |
| **Purpose** | Present country-level indicators for Asia, every figure traceable to a licensed source. |
| **Scope** | 36 countries and territories, national level only. |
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
| Population (persons) | `SP.POP.TOTL` | 35 of 36 | 1 without data |
| GDP per capita (current US$) | `NY.GDP.PCAP.CD` | 34 of 36 | 2 without data |
| Life expectancy at birth (years) | `SP.DYN.LE00.IN` | 35 of 36 | 1 without data |
| Ages 0-14 (% of total population) | `SP.POP.0014.TO.ZS` | 35 of 36 | 1 without data |
| Consumer price inflation (annual %) | `FP.CPI.TOTL.ZG` | 33 of 36 | 3 without data |
| Poverty $2.15/day (% of population; stored label) | `SI.POV.DDAY` | 28 of 36 | 8 without data |

Coverage is measured by **country count**, not by null count. The ingest uses the
World Bank `mrnev` parameter, which returns only non-null observations, so a null
count would always read zero and say nothing.

### 2.1 Without population data

`TWN`

---

## 3. COUNTRY TABLE

Ordered by population, descending. Year of observation in parentheses — the latest
available year differs by country and by indicator, and is shown rather than
harmonised.

Population and GDP per capita are displayed to the nearest whole unit; other
indicators to one decimal place. Display rounding does not modify stored JSON.

| Country | ISO | Population (persons) | GDP per capita (current US$) | Life expectancy at birth (years) | Ages 0-14 (% of total population) | Consumer price inflation (annual %) | Poverty $2.15/day (% of population; stored label) |
|---|---|---|---|---|---|---|---|
| **India** | `IND` | 1,463,865,525 (2025) | $2,702 (2025) | 72.2 (2024) | 24.2% (2025) | 2.4% (2025) | 5.3% (2022) |
| **China** | `CHN` | 1,406,585,000 (2025) | $13,862 (2025) | 78.0 (2024) | 15.4% (2025) | 0.1% (2025) | 0.0% (2022) |
| **Indonesia** | `IDN` | 285,721,236 (2025) | $5,060 (2025) | 71.3 (2024) | 24.2% (2025) | 1.9% (2025) | 4.0% (2025) |
| **Pakistan** | `PAK` | 255,219,554 (2025) | $1,596 (2025) | 67.8 (2024) | 36.2% (2025) | 3.5% (2025) | 23.0% (2024) |
| **Bangladesh** | `BGD` | 175,686,899 (2025) | $2,597 (2025) | 74.9 (2024) | 27.6% (2025) | 8.8% (2025) | 5.9% (2022) |
| **Japan** | `JPN` | 123,366,734 (2025) | $35,951 (2025) | 84.0 (2024) | 11.2% (2025) | 3.2% (2025) | 1.2% (2020) |
| **Philippines** | `PHL` | 116,786,962 (2025) | $4,171 (2025) | 69.9 (2024) | 27.1% (2025) | 1.7% (2025) | 5.3% (2023) |
| **Viet Nam** | `VNM` | 101,598,527 (2025) | $5,066 (2025) | 74.7 (2024) | 22.9% (2025) | 3.3% (2025) | 1.6% (2022) |
| **Thailand** | `THA` | 71,619,863 (2025) | $8,057 (2025) | 76.6 (2024) | 14.4% (2025) | -0.1% (2025) | 0.0% (2024) |
| **Myanmar** | `MMR` | 54,850,648 (2025) | $1,489 (2025) | 67.1 (2024) | 24.1% (2025) | 8.8% (2019) | 10.3% (2017) |
| **Korea, Rep.** | `KOR` | 51,684,564 (2025) | $36,227 (2025) | 83.6 (2024) | 10.2% (2025) | 2.1% (2025) | 0.1% (2021) |
| **Afghanistan** | `AFG` | 43,844,111 (2025) | $417 (2024) | 66.3 (2024) | 42.6% (2025) | -6.6% (2024) | — |
| **Uzbekistan** | `UZB` | 37,053,428 (2025) | $3,968 (2025) | 72.5 (2024) | 31.3% (2025) | 8.8% (2025) | 2.3% (2025) |
| **Malaysia** | `MYS` | 35,977,838 (2025) | $13,125 (2025) | 76.8 (2024) | 21.3% (2025) | 1.4% (2025) | 0.0% (2021) |
| **Nepal** | `NPL` | 29,618,118 (2025) | $1,536 (2025) | 70.6 (2024) | 28.1% (2025) | 2.7% (2025) | 2.4% (2022) |
| **Korea, Dem. People's Rep.** | `PRK` | 26,571,036 (2025) | — | 73.7 (2024) | 18.9% (2025) | — | — |
| **Sri Lanka** | `LKA` | 21,756,000 (2025) | $5,002 (2025) | 77.7 (2024) | 21.7% (2025) | -4.8% (2025) | 2.7% (2019) |
| **Kazakhstan** | `KAZ` | 20,843,754 (2025) | $14,692 (2025) | 74.5 (2024) | 29.1% (2025) | 11.4% (2025) | 0.0% (2021) |
| **Cambodia** | `KHM` | 17,847,982 (2025) | $2,872 (2025) | 70.8 (2024) | 29.5% (2025) | 2.4% (2025) | — |
| **Tajikistan** | `TJK` | 10,786,734 (2025) | $1,637 (2025) | 71.9 (2024) | 35.9% (2025) | 6.0% (2016) | 6.1% (2024) |
| **Azerbaijan** | `AZE` | 10,246,996 (2025) | $7,411 (2025) | 74.6 (2024) | 21.2% (2025) | 5.6% (2025) | 0.0% (2005) |
| **Lao PDR** | `LAO` | 7,873,046 (2025) | $2,325 (2025) | 69.2 (2024) | 29.8% (2025) | 7.7% (2025) | 7.1% (2024) |
| **Turkmenistan** | `TKM` | 7,618,847 (2025) | $6,540 (2025) | 70.2 (2024) | 31.2% (2025) | — | 35.1% (1998) |
| **Hong Kong SAR, China** | `HKG` | 7,498,900 (2025) | $56,983 (2025) | 85.4 (2024) | 10.3% (2025) | 1.4% (2025) | — |
| **Kyrgyz Republic** | `KGZ` | 7,343,064 (2025) | $3,081 (2025) | 72.4 (2024) | 31.9% (2025) | 8.2% (2025) | 2.2% (2024) |
| **Singapore** | `SGP` | 6,111,175 (2025) | $98,814 (2025) | 83.3 (2024) | 11.7% (2025) | 0.9% (2025) | — |
| **Georgia** | `GEO` | 3,935,766 (2025) | $9,692 (2025) | 74.7 (2024) | 20.5% (2025) | 3.9% (2025) | 4.2% (2024) |
| **Mongolia** | `MNG` | 3,568,978 (2025) | $7,108 (2025) | 72.4 (2024) | 31.6% (2025) | 8.6% (2025) | 0.4% (2022) |
| **Armenia** | `ARM` | 3,086,700 (2025) | $9,474 (2025) | 78.3 (2024) | 19.0% (2025) | 3.3% (2025) | 0.8% (2024) |
| **Timor-Leste** | `TLS` | 1,418,517 (2025) | $1,341 (2025) | 67.9 (2024) | 33.1% (2025) | 0.4% (2025) | 44.0% (2014) |
| **Cyprus** | `CYP` | 1,370,754 (2025) | $41,783 (2025) | 81.8 (2024) | 16.1% (2025) | 0.1% (2025) | 0.0% (2023) |
| **Bhutan** | `BTN` | 796,682 (2025) | $4,493 (2025) | 73.3 (2024) | 20.4% (2025) | 3.6% (2025) | 0.0% (2022) |
| **Macao SAR, China** | `MAC` | 685,900 (2025) | $75,902 (2025) | 83.3 (2024) | 13.7% (2025) | 0.3% (2025) | — |
| **Maldives** | `MDV` | 529,676 (2025) | $14,615 (2025) | 81.3 (2024) | 19.0% (2025) | 4.0% (2025) | 0.0% (2019) |
| **Brunei Darussalam** | `BRN` | 466,330 (2025) | $32,235 (2025) | 75.5 (2024) | 20.6% (2025) | -0.3% (2025) | — |

**Aggregate population across the 35 countries with data: 4,413,835,844 persons.**

That total is a sum of the figures above and nothing more. It is **not** a
population estimate for Asia: it omits countries without data and mixes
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
