# Europe Atlas

| Field | Value |
|---|---|
| **Title** | Europe Atlas — Country Indicators from Licensed Sources |
| **Document ID** | AFRA-18-EUROPE-ATLAS |
| **Version** | 1.0.0 |
| **Status** | GENERATED — figures read from the licensed store at build time |
| **Purpose** | Present country-level indicators for Europe, every figure traceable to a licensed source. |
| **Scope** | 49 countries and territories, national level only. |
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
| Population (persons) | `SP.POP.TOTL` | 49 of 49 | **complete** |
| GDP per capita (current US$) | `NY.GDP.PCAP.CD` | 48 of 49 | 1 without data |
| Life expectancy at birth (years) | `SP.DYN.LE00.IN` | 49 of 49 | **complete** |
| Ages 0-14 (% of total population) | `SP.POP.0014.TO.ZS` | 49 of 49 | **complete** |
| Consumer price inflation (annual %) | `FP.CPI.TOTL.ZG` | 41 of 49 | 8 without data |
| Poverty $2.15/day (% of population; stored label) | `SI.POV.DDAY` | 40 of 49 | 9 without data |

Coverage is measured by **country count**, not by null count. The ingest uses the
World Bank `mrnev` parameter, which returns only non-null observations, so a null
count would always read zero and say nothing.

### 2.1 Population coverage is complete

All 49 countries in this volume have a population figure.

---

## 3. COUNTRY TABLE

Ordered by population, descending. Year of observation in parentheses — the latest
available year differs by country and by indicator, and is shown rather than
harmonised.

Population and GDP per capita are displayed to the nearest whole unit; other
indicators to one decimal place. Display rounding does not modify stored JSON.

| Country | ISO | Population (persons) | GDP per capita (current US$) | Life expectancy at birth (years) | Ages 0-14 (% of total population) | Consumer price inflation (annual %) | Poverty $2.15/day (% of population; stored label) |
|---|---|---|---|---|---|---|---|
| **Russian Federation** | `RUS` | 143,513,328 (2025) | $17,547 (2025) | 73.4 (2024) | 17.0% (2025) | 8.7% (2025) | 0.1% (2023) |
| **Germany** | `DEU` | 83,491,249 (2025) | $60,496 (2025) | 80.8 (2024) | 13.9% (2025) | 2.2% (2025) | 0.7% (2022) |
| **United Kingdom** | `GBR` | 69,487,000 (2025) | $57,602 (2025) | 81.4 (2024) | 17.0% (2025) | 3.9% (2025) | 0.4% (2021) |
| **France** | `FRA` | 68,720,337 (2025) | $48,986 (2025) | 83.0 (2024) | 16.2% (2025) | 0.9% (2025) | 0.1% (2023) |
| **Italy** | `ITA` | 58,915,656 (2025) | $43,309 (2025) | 84.0 (2024) | 11.7% (2025) | 1.5% (2025) | 0.9% (2023) |
| **Spain** | `ESP` | 49,355,143 (2025) | $38,627 (2025) | 83.9 (2024) | 12.6% (2025) | 2.7% (2025) | 0.8% (2023) |
| **Ukraine** | `UKR` | 38,980,376 (2025) | $5,866 (2025) | 74.7 (2024) | 13.7% (2025) | 12.7% (2025) | 0.0% (2020) |
| **Poland** | `POL` | 36,435,861 (2025) | $28,420 (2025) | 78.4 (2024) | 14.5% (2025) | 3.8% (2025) | 0.2% (2023) |
| **Romania** | `ROU` | 19,020,271 (2025) | $22,538 (2025) | 76.5 (2024) | 15.6% (2025) | 7.2% (2025) | 0.7% (2023) |
| **Netherlands** | `NLD` | 18,087,633 (2025) | $73,684 (2025) | 82.0 (2024) | 14.9% (2025) | 3.3% (2025) | 0.1% (2021) |
| **Belgium** | `BEL` | 11,941,781 (2025) | $60,750 (2025) | 82.3 (2024) | 15.7% (2025) | 2.5% (2025) | 0.1% (2023) |
| **Czechia** | `CZE` | 10,886,878 (2025) | $35,917 (2025) | 80.0 (2024) | 15.1% (2025) | 2.5% (2025) | 0.0% (2023) |
| **Portugal** | `PRT` | 10,804,871 (2025) | $32,082 (2025) | 82.4 (2024) | 12.7% (2025) | 2.3% (2025) | 0.4% (2023) |
| **Sweden** | `SWE` | 10,596,620 (2025) | $63,133 (2025) | 84.1 (2024) | 16.7% (2025) | 0.7% (2025) | 0.8% (2023) |
| **Greece** | `GRC` | 10,413,962 (2025) | $26,948 (2025) | 81.8 (2024) | 12.9% (2025) | 2.5% (2025) | 0.6% (2023) |
| **Hungary** | `HUN` | 9,514,251 (2025) | $25,907 (2025) | 76.7 (2024) | 14.4% (2025) | 4.4% (2025) | 0.9% (2017) |
| **Austria** | `AUT` | 9,208,163 (2025) | $62,930 (2025) | 82.0 (2024) | 14.1% (2025) | 3.5% (2025) | 0.5% (2023) |
| **Switzerland** | `CHE` | 9,092,436 (2025) | $114,769 (2025) | 84.4 (2024) | 14.9% (2025) | 0.2% (2025) | 0.2% (2022) |
| **Belarus** | `BLR` | 9,085,991 (2025) | $10,279 (2025) | 74.4 (2024) | 15.9% (2025) | 6.6% (2025) | 0.0% (2020) |
| **Serbia** | `SRB` | 6,549,143 (2025) | $15,262 (2025) | 76.0 (2024) | 14.3% (2025) | 3.9% (2025) | 1.1% (2023) |
| **Bulgaria** | `BGR` | 6,433,302 (2025) | $20,328 (2025) | 75.8 (2024) | 14.4% (2025) | 4.6% (2025) | 1.0% (2023) |
| **Denmark** | `DNK` | 6,009,169 (2025) | $76,970 (2025) | 82.3 (2024) | 15.6% (2025) | 1.9% (2025) | 0.4% (2023) |
| **Finland** | `FIN` | 5,646,436 (2025) | $56,149 (2025) | 82.3 (2024) | 14.3% (2025) | 0.3% (2025) | 0.2% (2023) |
| **Norway** | `NOR` | 5,610,870 (2025) | $94,594 (2025) | 83.2 (2024) | 15.9% (2025) | 3.1% (2025) | 0.2% (2023) |
| **Ireland** | `IRL` | 5,484,367 (2025) | $131,592 (2025) | 83.0 (2024) | 18.1% (2025) | 2.2% (2025) | 0.1% (2023) |
| **Slovak Republic** | `SVK` | 5,413,813 (2025) | $28,544 (2025) | 78.4 (2024) | 15.6% (2025) | 4.0% (2025) | 0.5% (2023) |
| **Croatia** | `HRV` | 3,876,200 (2025) | $27,104 (2025) | 78.9 (2024) | 13.7% (2025) | 3.7% (2025) | 0.3% (2023) |
| **Bosnia and Herzegovina** | `BIH` | 3,140,095 (2025) | $10,382 (2025) | 78.0 (2024) | 12.8% (2025) | 6.1% (2023) | 0.3% (2021) |
| **Lithuania** | `LTU` | 2,888,774 (2025) | $32,959 (2025) | 77.2 (2024) | 14.5% (2025) | 3.8% (2025) | 1.1% (2023) |
| **Moldova** | `MDA` | 2,360,527 (2025) | $8,622 (2025) | 71.3 (2024) | 19.5% (2025) | 7.8% (2025) | 0.1% (2023) |
| **Albania** | `ALB` | 2,349,580 (2025) | $12,998 (2025) | 79.8 (2024) | 16.6% (2025) | 2.1% (2025) | 0.3% (2020) |
| **Slovenia** | `SVN` | 2,130,986 (2025) | $37,376 (2025) | 82.3 (2024) | 14.5% (2025) | 2.4% (2025) | 0.0% (2023) |
| **Latvia** | `LVA` | 1,847,785 (2025) | $26,312 (2025) | 76.4 (2024) | 15.2% (2025) | 3.7% (2025) | 0.4% (2023) |
| **North Macedonia** | `MKD` | 1,820,909 (2025) | $10,490 (2025) | 76.6 (2024) | 16.5% (2025) | 4.1% (2025) | 3.9% (2019) |
| **Kosovo** | `XKX` | 1,576,876 (2025) | $7,899 (2025) | 78.2 (2024) | 20.0% (2025) | 3.9% (2025) | 10.0% (2022) |
| **Estonia** | `EST` | 1,366,475 (2025) | $34,418 (2025) | 79.3 (2024) | 15.3% (2025) | 4.8% (2025) | 0.3% (2023) |
| **Luxembourg** | `LUX` | 686,970 (2025) | $147,252 (2025) | 83.2 (2024) | 15.7% (2025) | 2.3% (2025) | 0.1% (2023) |
| **Montenegro** | `MNE` | 623,129 (2025) | $14,817 (2025) | 77.9 (2024) | 17.9% (2025) | 3.9% (2025) | 2.5% (2021) |
| **Malta** | `MLT` | 579,704 (2025) | $47,907 (2025) | 83.0 (2024) | 12.9% (2025) | 2.4% (2025) | 0.4% (2023) |
| **Iceland** | `ISL` | 392,404 (2025) | $98,323 (2025) | 82.8 (2024) | 17.5% (2025) | 4.1% (2025) | 0.1% (2019) |
| **Channel Islands** | `CHI` | 168,466 (2025) | $74,586 (2023) | 81.2 (2024) | 14.0% (2025) | — | — |
| **Isle of Man** | `IMN` | 84,118 (2025) | $90,015 (2023) | 81.1 (2024) | 13.9% (2025) | — | — |
| **Andorra** | `AND` | 82,904 (2025) | $54,292 (2025) | 84.2 (2024) | 11.6% (2025) | — | — |
| **Greenland** | `GRL` | 56,831 (2025) | $58,499 (2023) | 70.3 (2024) | 20.7% (2025) | — | — |
| **Faroe Islands** | `FRO` | 54,900 (2025) | $74,175 (2024) | 83.1 (2024) | 19.9% (2025) | — | — |
| **Liechtenstein** | `LIE` | 41,024 (2025) | $220,167 (2024) | 84.2 (2024) | 14.2% (2025) | — | — |
| **Gibraltar** | `GIB` | 40,126 (2025) | — | 83.6 (2024) | 17.6% (2025) | — | — |
| **Monaco** | `MCO` | 38,341 (2025) | $288,002 (2024) | 86.5 (2024) | 13.8% (2025) | — | — |
| **San Marino** | `SMR` | 34,109 (2025) | $59,871 (2023) | 85.8 (2024) | 11.9% (2025) | 2.3% (2025) | — |

**Aggregate population across the 49 countries with data: 744,940,140 persons.**

That total is a sum of the figures above and nothing more. It is **not** a
population estimate for Europe: it omits countries without data and mixes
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

- `MLT` **Malta** — publisher region: *Middle East, North Africa, Afghanistan & Pakistan*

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
