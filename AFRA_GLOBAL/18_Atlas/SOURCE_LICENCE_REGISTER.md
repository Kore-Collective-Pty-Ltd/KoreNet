# Atlas Source Licence Register

| Field | Value |
|---|---|
| **Title** | Atlas Source Licence Register |
| **Document ID** | AFRA-18-SOURCE-LICENCE-REGISTER |
| **Version** | 1.0.0 |
| **Status** | GENERATED — do not edit by hand |
| **Purpose** | Record the licence under which each atlas series is held and the obligations that attach to publishing it. |
| **Series held** | 10 |
| **Publishers** | 1 |
| **Unset licences** | 0 |
| **Governed by** | [ATLAS_DATA_STANDARD.md](ATLAS_DATA_STANDARD.md) §2 |
| **Master terms** | [../34_Data/SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md) |
| **Generated** | 2026-09-08 |
| **Generator** | `_tooling/make_atlas.py` |

---

## 1. WHAT THIS REGISTER IS

This lists the licence attached to **every series actually held** in the licensed store, read from the provenance recorded at ingest. It is not a list of sources consulted, and not a list of sources wanted. A series absent here is a series the atlas cannot draw on.

The distinction matters because a source can be reachable, well known and entirely unusable. Reachability is not permission.

---

## 2. SERIES HELD

| Series | Name | Publisher | Licence | Vintage | Countries |
|---|---|---|---|---|---|
| `FP.CPI.TOTL.ZG` | Inflation, consumer prices (annual %) | The World Bank | CC BY 4.0 (with World Bank mediation/arbitration terms) | 2026-09-07 | 236 |
| `NY.GDP.MKTP.CD` | GDP (current US$) | The World Bank | CC BY 4.0 (with World Bank mediation/arbitration terms) | 2026-09-07 | 257 |
| `NY.GDP.PCAP.CD` | GDP per capita (current US$) | The World Bank | CC BY 4.0 (with World Bank mediation/arbitration terms) | 2026-09-07 | 257 |
| `SE.ADT.LITR.ZS` | Literacy rate, adult total (% of people ages 15+) | The World Bank | CC BY 4.0 (with World Bank mediation/arbitration terms) | 2026-09-07 | 207 |
| `SH.XPD.CHEX.PC.CD` | Current health expenditure per capita (current US$) | The World Bank | CC BY 4.0 (with World Bank mediation/arbitration terms) | 2026-09-07 | 236 |
| `SI.POV.DDAY` | Poverty headcount ratio at $2.15 a day (% of population) | The World Bank | CC BY 4.0 (with World Bank mediation/arbitration terms) | 2026-09-07 | 181 |
| `SP.DYN.LE00.IN` | Life expectancy at birth, total (years) | The World Bank | CC BY 4.0 (with World Bank mediation/arbitration terms) | 2026-09-07 | 260 |
| `SP.POP.0014.TO.ZS` | Population ages 0-14 (% of total) | The World Bank | CC BY 4.0 (with World Bank mediation/arbitration terms) | 2026-09-07 | 260 |
| `SP.POP.65UP.TO.ZS` | Population ages 65 and above (% of total) | The World Bank | CC BY 4.0 (with World Bank mediation/arbitration terms) | 2026-09-07 | 260 |
| `SP.POP.TOTL` | Population, total | The World Bank | CC BY 4.0 (with World Bank mediation/arbitration terms) | 2026-09-07 | 260 |

---

## 3. OBLIGATIONS THAT ATTACH

### 3.1 Attribution

Required on every volume, plate and derived figure:

> Source: World Bank Open Data. Licensed under CC BY 4.0.

### 3.2 Licence texts

| Publisher | Licence | Terms |
|---|---|---|
| The World Bank | CC BY 4.0 (with World Bank mediation/arbitration terms) | [https://datacatalog.worldbank.org/public-licenses](https://datacatalog.worldbank.org/public-licenses) |

### 3.3 The arbitration term

The World Bank's CC BY 4.0 grant is **not** unmodified CC BY 4.0. It carries mandatory UNCITRAL arbitration seated at World Bank headquarters, and it does not waive the institution's privileges and immunities.

Accepting the data accepts that forum. This is recorded as **O-6** and requires the Owner's ratification — it is a legal exposure, not a data question, and it is not one the programme can accept by simply using the files.

See [../34_Data/SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md) §5.

---

## 4. WHAT IS NOT HELD

The atlas draws on a deliberately narrow set. Sources examined and **not** ingested — because their terms prohibit the use, or because their terms could not be established — are recorded in [../34_Data/EXTENDED_SOURCE_REGISTER.md](../34_Data/EXTENDED_SOURCE_REGISTER.md).

Two consequences follow, and both are visible in the volumes:

| Consequence | Effect on the atlas |
|---|---|
| No sub-national series is licensed | No volume shows provincial data |
| No mapping service permits printed derivative use | No volume renders a base map |

Neither gap is concealed. A volume that cannot show something says so.

---

## 5. ENFORCEMENT

`brand.Source` refuses construction without publisher, series, vintage and licence, and `brand.chart()` refuses to render without a `Source`. An unlicensed series therefore cannot reach a plate — not by policy, but because the code will not produce one.

At generation time **0** of 10 held series carried an unset licence.

---

## DEPENDENCIES

| Dependency | Source | Status |
|---|---|---|
| Licensed store | `34_Data/licensed/` | 10 series |
| Sourcing rules | [ATLAS_DATA_STANDARD.md](ATLAS_DATA_STANDARD.md) §2 | Draft |
| Master licence terms | [../34_Data/SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md) | Draft |
| O-6 ratification | Programme Owner | **Outstanding** |
| Enforcement | `_tooling/brand.py` | Implemented |

## REFERENCES

1. [ATLAS_DATA_STANDARD.md](ATLAS_DATA_STANDARD.md)
2. [../34_Data/SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md)
3. [../34_Data/EXTENDED_SOURCE_REGISTER.md](../34_Data/EXTENDED_SOURCE_REGISTER.md)
4. [../34_Data/DATA_CATALOGUE.md](../34_Data/DATA_CATALOGUE.md)

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Data Director | — | PENDING | — |
| Legal Counsel (O-6) | — | PENDING | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Benjii Prime (generated) | Generated from licensed store |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [GLOBAL_ATLAS.md](GLOBAL_ATLAS.md) | Consumes these series |
| [ATLAS_DATA_STANDARD.md](ATLAS_DATA_STANDARD.md) | Requires this register |
| [../31_Legal/README.md](../31_Legal/README.md) | Owns O-6 |

*Generated 2026-09-08 by `_tooling/make_atlas.py` from `34_Data/licensed/`. Hand edits are overwritten.*
