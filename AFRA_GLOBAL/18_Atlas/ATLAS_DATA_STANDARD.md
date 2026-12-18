# Atlas Data Standard

| Field | Value |
|---|---|
| **Title** | Atlas Data Standard — Rules Governing Every Volume |
| **Document ID** | AFRA-18-ATLAS-DATA-STANDARD |
| **Version** | 1.0.0 |
| **Status** | DRAFT — pending Owner approval |
| **Purpose** | Set the binding rules for how atlas data is sourced, classified, rendered and described. |
| **Scope** | All seven atlas volumes and every plate. Excludes licence terms ([../34_Data/SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md)). |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.3, 4.4, 9.1 |
| **Owner** | Data Director |
| **Assurance** | Research Lead |
| **Generated** | 2026-09-08 |

---

## 1. THE STANDARD IN ONE RULE

**An atlas figure is a claim about the world.** It carries the same evidence
burden as any other claim in this programme, and the fact that it appears in a
table or on a map does not reduce that burden.

Maps and tables are unusually persuasive. A number in a chart reads as measured
even when it was estimated, and a country shaded on a map reads as known even when
its data is absent. Everything below exists because of that asymmetry.

---

## 2. SOURCING

| ID | Rule |
|---|---|
| S-1 | Every dataset is licensed **for the use made of it** before ingest (ATL-01) |
| S-2 | Every figure cites publisher, series identifier and vintage (ATL-02) |
| S-3 | Licence terms are read from the publisher's own page, never from recall |
| S-4 | A licence unverified within 12 months is treated as unverified |
| S-5 | Reachability is **not** permission — HTTP 200 establishes nothing about rights |

### 2.1 Enforced in tooling

`brand.Source` requires publisher, series, vintage **and** licence. `brand.chart()`
raises `UnsourcedChartError` without one. A plate cannot be produced from an
unlicensed or unsourced dataset even by mistake.

---

## 3. GENERATION, NOT TRANSCRIPTION

| ID | Rule |
|---|---|
| G-1 | Atlas documents are **generated from the licensed store**, never hand-typed |
| G-2 | A figure typed by a person is a figure that can drift from its source |
| G-3 | Generators are idempotent; re-running reproduces the document exactly |
| G-4 | The vintage recorded in each volume identifies the retrieval that produced it |

---

## 4. MISSING DATA

| ID | Rule |
|---|---|
| M-1 | Missing data is shown as missing. **Never** rendered as zero (ATL-08) |
| M-2 | Null and zero are distinct at ingest, in storage, in aggregation and in render |
| M-3 | Charts render absence as a hatched panel, not an empty bar |
| M-4 | Aggregates sum only the figures held, and say so |
| M-5 | No interpolation across countries without a labelled method (ATL-07) |

### 4.1 Coverage is counted by country, not by null

The ingest uses the World Bank `mrnev` parameter, which returns **only non-null
observations**. A null count would therefore always read zero and would say
nothing about coverage.

Coverage is reported as *countries with data / countries in the volume*. A country
absent from a series has no data for it.

---

## 5. CLASSIFICATION

| ID | Rule |
|---|---|
| C-1 | Two classifications are carried: the programme's **continent** convention and the publisher's **region** |
| C-2 | Neither is presented as the truth; where they disagree, the disagreement is shown |
| C-3 | Publisher regions are read from the ingested reference at build time, **never hardcoded** |
| C-4 | Continent sets are a convention for organising the atlas — **not** a geographic or political ruling |
| C-5 | Every build proves the convention is total (no unassigned country) and disjoint (no overlap) |

### 5.1 Why C-3 is a rule and not a preference

The World Bank renamed *"Middle East & North Africa"* to *"Middle East, North
Africa, Afghanistan & Pakistan"*, moving two South Asian countries into it. Code
matching the old string returns nothing — **silently**. It does not raise; it
reads as no data.

### 5.2 Why C-5 is checked on every build

An unassigned country vanishes from every volume without error. An overlapping one
is counted twice in every aggregate. Both are cheap to check and expensive to
discover late.

---

## 6. BOUNDARIES AND MAPS

| ID | Rule |
|---|---|
| B-1 | One declared authoritative boundary source, named on every map (ATL-03) |
| B-2 | Disputed boundaries shown **as disputed**; the programme takes no position (ATL-04) |
| B-3 | WGS 84 (EPSG:4326) unless a national grid is required and declared (ATL-06) |
| B-4 | Boundary versions are pinned and reproducible |
| B-5 | No map implies programme jurisdiction over any territory (ATL-09) |
| B-6 | A source absent from the publisher's list is recorded as absent, without comment |

### 6.1 On B-2 and B-6

Silently resolving a disputed boundary makes a political claim the programme has
no standing to make. Equally, a country absent from a source's list is a fact about
that source's coverage — recorded plainly, with no inference drawn about status.

---

## 7. DESCRIPTION

| ID | Rule |
|---|---|
| D-1 | Every volume states what it **cannot** show, and why |
| D-2 | Conflicting sources are reported as `DISPUTED`, not resolved (Article 3.3) |
| D-3 | The most likely misuse of each volume is named explicitly |
| D-4 | Observation years are shown, not harmonised |
| D-5 | Aggregates state that they are sums of held figures, not estimates |

### 7.1 The named misuse

Every volume names disaggregating a national figure to a province and presenting
it as measured. That is the most probable misuse of national-level data in a
programme that operates provincially, and naming it is cheaper than correcting it
afterwards.

---

## 8. WHAT WOULD BREACH THIS STANDARD

1. A figure with no cited publisher, series and vintage.
2. A zero standing in for an absence.
3. A hardcoded publisher region name.
4. A hand-typed figure in a generated volume.
5. A map with an unnamed boundary source.
6. A disputed boundary drawn as settled.
7. A provincial claim derived from a national figure.
8. A licence assumed from reachability.

---

## DEPENDENCIES

| Dependency | Source |
|---|---|
| Charter Articles 3, 4.3, 4.4, 9.1 | `00_Programme_Governance` |
| Licence terms | [../34_Data/SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md) |
| Source availability | [../34_Data/EXTENDED_SOURCE_REGISTER.md](../34_Data/EXTENDED_SOURCE_REGISTER.md) |
| Classification | `_tooling/regions.py` |
| Enforcement | `_tooling/brand.py`, `_tooling/make_atlas.py` |

## REFERENCES

1. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md)
2. [SOURCE_LICENCE_REGISTER.md](SOURCE_LICENCE_REGISTER.md)
3. [GLOBAL_ATLAS.md](GLOBAL_ATLAS.md)
4. [../34_Data/DATA_CATALOGUE.md](../34_Data/DATA_CATALOGUE.md)

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Data Director | — | PENDING | — |
| Research Lead | — | PENDING | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Benjii Prime | Initial standard |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [GLOBAL_ATLAS.md](GLOBAL_ATLAS.md) | Governed by this standard |
| [SOURCE_LICENCE_REGISTER.md](SOURCE_LICENCE_REGISTER.md) | Per-volume licence position |
| [../19_GIS/README.md](../19_GIS/README.md) | Implements §6 |
| [../34_Data/DATA_CATALOGUE.md](../34_Data/DATA_CATALOGUE.md) | Source coverage |

## APPENDIX A — THE THREE FAILURES THIS STANDARD WAS WRITTEN AGAINST

All three were encountered in building these volumes, and none raised an error.

| # | Failure | Rule |
|---|---|---|
| 1 | A publisher's region string carried trailing whitespace, so an exact-match filter returned **zero** while 48 countries sat in the data | C-3, and normalise at ingest |
| 2 | A publisher **renamed** a region, silently breaking any hardcoded match | C-3, §5.1 |
| 3 | A parser fault made a healthy API look dead, twice | Inspect the raw payload before recording a source as failing |

Each looked like *missing data* rather than *broken code*. That is the failure
mode this standard is built to catch.
