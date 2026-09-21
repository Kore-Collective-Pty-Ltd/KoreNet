# Global Atlas

| Field | Value |
|---|---|
| **Title** | Global Atlas — Coverage and Classification |
| **Document ID** | AFRA-18-GLOBAL-ATLAS |
| **Version** | 1.0.0 |
| **Status** | GENERATED — read from the licensed store at build time |
| **Purpose** | Summarise coverage across all volumes and record how countries are classified. |
| **Scope** | All 217 countries and territories in the licensed reference. |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 9.1 |
| **Owner** | Data Director |
| **Assurance** | Research Lead |
| **Generated** | 2026-09-08 |
| **Generator** | `_tooling/make_atlas.py` |
| **Population retrieval vintage** | 2026-09-07 |

---

## 1. COVERAGE BY VOLUME

| Volume | Countries/territories in convention (count) | With population data (count) | Without population data (count) | Population sum (persons) | Observation years represented |
|---|---|---|---|---|---|
| **Africa** | 54 | 54 | 0 | 1,546,877,498 | 2025 |
| **Asia** | 36 | 35 | 1 | 4,413,835,844 | 2025 |
| **Europe** | 49 | 49 | 0 | 744,940,140 | 2025 |
| **Americas** | 45 | 45 | 0 | 1,050,093,635 | 2025 |
| **Oceania** | 19 | 19 | 0 | 47,293,944 | 2025 |
| **Middle East** | 15 | 15 | 0 | 389,037,091 | 2025 |

**Sum across all volumes: 8,192,078,152 persons.**

This is a sum of the figures held, not a world population estimate. It omits every
country without data and mixes observation years across countries.

| Stored series | Stored name | Publisher | Recorded licence | Retrieval vintage |
|---|---|---|---|---|
| [`SP.POP.TOTL`](../34_Data/licensed/SP.POP.TOTL.json) | Population, total | The World Bank | CC BY 4.0 (with World Bank mediation/arbitration terms) | 2026-09-07 |

Provenance is read from the retained JSON. Recorded licence metadata does not
independently establish accuracy or permission to publish; review
[SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md) before publication.

---

## 2. CLASSIFICATION INTEGRITY

| Check | Result |
|---|---|
| Countries in licensed reference | 217 |
| Assigned to exactly one continent | 217 |
| **Unassigned** | **0** |
| **Overlapping between continents** | **0** |
| Declared but absent from the publisher's list | 1 — `TWN` |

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
| East Asia & Pacific | 37 |
| Europe & Central Asia | 58 |
| Latin America & Caribbean | 42 |
| Middle East, North Africa, Afghanistan & Pakistan | 23 |
| North America | 3 |
| South Asia | 6 |
| Sub-Saharan Africa | 48 |

The World Bank **renamed** its Middle East grouping — formerly *"Middle East &
North Africa"*, now *"Middle East, North Africa, Afghanistan & Pakistan"*, which
moved Afghanistan and Pakistan into it. Code matching the old name returns nothing
silently, which is why these are always read rather than recalled.

---

## 4. WHERE THE TWO CLASSIFICATIONS DISAGREE

7 countries are grouped differently by continent and by publisher region.

| ISO | Country | Continent (programme) | Publisher region |
|---|---|---|---|
| `DJI` | Djibouti | Africa | Middle East, North Africa, Afghanistan & Pakistan |
| `DZA` | Algeria | Africa | Middle East, North Africa, Afghanistan & Pakistan |
| `EGY` | Egypt, Arab Rep. | Africa | Middle East, North Africa, Afghanistan & Pakistan |
| `LBY` | Libya | Africa | Middle East, North Africa, Afghanistan & Pakistan |
| `MAR` | Morocco | Africa | Middle East, North Africa, Afghanistan & Pakistan |
| `MLT` | Malta | Europe | Middle East, North Africa, Afghanistan & Pakistan |
| `TUN` | Tunisia | Africa | Middle East, North Africa, Afghanistan & Pakistan |

Neither is wrong. Recorded so any total can be traced to the grouping that
produced it.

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
| [AFRICA_ATLAS.md](AFRICA_ATLAS.md) | Africa volume |
| [ASIA_ATLAS.md](ASIA_ATLAS.md) | Asia volume |
| [EUROPE_ATLAS.md](EUROPE_ATLAS.md) | Europe volume |
| [AMERICAS_ATLAS.md](AMERICAS_ATLAS.md) | Americas volume |
| [OCEANIA_ATLAS.md](OCEANIA_ATLAS.md) | Oceania volume |
| [MIDDLE_EAST_ATLAS.md](MIDDLE_EAST_ATLAS.md) | Middle East volume |

## APPENDIX A — REPRODUCING THIS DOCUMENT

Run `_tooling/ingest_atlas.py --all`, then `_tooling/make_atlas.py`. Both are
idempotent. Figures change only when the publisher's data changes, and the vintage
recorded in the document says which retrieval produced them.
