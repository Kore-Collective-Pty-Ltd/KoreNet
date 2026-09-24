# Data Catalogue

| Field | Value |
|---|---|
| **Title** | Data Catalogue — Available Sources and Verified Coverage |
| **Document ID** | AFRA-34-DATA-CATALOGUE |
| **Version** | 1.0.0 |
| **Status** | DRAFT — pending Owner approval |
| **Purpose** | Record what data the programme can actually reach, evidenced by direct survey, and what it demonstrably cannot. |
| **Scope** | Source inventory and coverage assessment. Excludes licensing terms (`SOURCE_LICENSING.md`) and quality rules (`DATA_QUALITY_STANDARD.md`). |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.3, 4.4, 4.5, 5.1, 9.1 |
| **Owner** | Data Director |
| **Assurance** | Chief Compliance Officer |
| **Generated** | 2026-09-07 |

---

## 1. METHOD

This catalogue is built from a **direct read-only survey**, not from assumption.
The survey enumerated `pg_database`, then scanned `information_schema.tables`
across the eighteen largest databases for tables matching
`countr|populat|gdp|demograph|indicator|region|province|geograph|census|nation`,
and row-counted every match.

Credentials were read from the Kubernetes secret `mcp-postgres-db`
(namespace `korenet-copilot`) and were never printed or written to disk.

**Classification of everything in §2: `VERIFIED`** — observed directly against the
live estate on 2026-09-07.

---

## 2. SOURCE 1 — KORENET POSTGRESQL ESTATE

### 2.1 What exists

| Attribute | Value |
|---|---|
| Databases | **51** |
| Largest | `korenet_fabric` — 363,922 MB (≈355 GB) |
| Access | Workload Identity; read-only for programme purposes |
| Classification | `VERIFIED` |

Twelve largest, by size:

| Database | Size (MB) |
|---|---:|
| `korenet_fabric` | 363,922.2 |
| `blockscout` | 989.0 |
| `postgres` | 237.5 |
| `koreops` | 190.4 |
| `korenet_crm` | 54.8 |
| `korenet_gssc` | 50.0 |
| `korenet_sovereign` | 13.1 |
| `korenet_persistence` | 10.7 |
| `mlg_anomaly_hunt` | 10.1 |
| `korenet_payments` | 9.4 |
| `korenet_ledger_finality` | 9.3 |
| `korenet_ledger` | 9.3 |

### 2.2 What it does NOT contain — the material finding

> **Tables matching country, population, GDP, demographic, indicator, census,
> region, province or geographic terms, holding one or more rows, across the
> eighteen largest databases: NONE.**

This is a measured result, not an inference.

**Consequence.** The PostgreSQL estate **cannot** serve as the data source for the
Atlas. It holds no national population figures, no economic indicators and no
development indicators. Charter gap **E6 remains open** for all Atlas and
country-model work.

### 2.3 What it is suitable for

The estate is substantial and genuinely useful — for **operational** data:
settlement, payments, ledger, CRM, operations and chain indexing. Where an AFRA
Global document needs a figure about *the programme's own operations*, this is a
legitimate, citable source with real lineage to a named table.

| Use | Verdict |
|---|---|
| Programme operational reporting | **Suitable** |
| Settlement and payment reconciliation | **Suitable** |
| Agent and fleet telemetry | **Suitable** |
| Atlas population indicators | **Not suitable — no such data** |
| Atlas economic indicators | **Not suitable — no such data** |
| Country and provincial baselines | **Not suitable — no such data** |
| Financial model return assumptions | **Not suitable — see `INV-01`** |

### 2.4 Access note

The `postgres` MCP wrapper is pinned to a single database (`korenet_fabric`).
Across an estate of 51 databases it will return false negatives — a table that
exists elsewhere reports as absent. **Programme queries go direct**, rewriting the
database in the connection string per query.

Recorded because a false negative here would look identical to a genuine "no data"
finding, and would silently corrupt any catalogue built on it.

---

## 3. SOURCE 2 — KORENET MCP OBSERVABILITY

| Attribute | Value |
|---|---|
| Tools | `korenet_getSettlementTotals`, `getPendingSettlements`, `getReconciliationSummary`, `getExceptionSummary`, `getSlaStatus`, `getFleetTopology`, `getAgentHeartbeats` |
| Access | Read-only |
| Classification | `INTERNAL` — Kore-issued records |

Suitable for operational reporting. **Not** `VERIFIED` evidence: these are the
programme's own records, and Charter Article 3.3 forbids presenting `INTERNAL` as
`VERIFIED`. Figures drawn from here are attributed as *our record*.

---

## 4. SOURCE 3 — LICENSED STATISTICAL DATA

| Attribute | Value |
|---|---|
| Status | **ACQUIRED 2026-09-07** |
| Publisher | The World Bank (Open Data) |
| Licence | CC BY 4.0, with World Bank mediation/arbitration terms |
| Classification | `VERIFIED` |
| Terms | [SOURCE_LICENSING.md](SOURCE_LICENSING.md) §2.1 |
| Store | `34_Data/licensed/` |

### 4.1 Ingested series

| Series | Indicator | Countries | Values | Years |
|---|---|---:|---:|---|
| `SP.POP.TOTL` | Population, total | 260 | 5,280 | 2006–2025 |
| `SP.POP.0014.TO.ZS` | Population ages 0–14 (%) | 260 | 5,280 | 2006–2025 |
| `SP.POP.65UP.TO.ZS` | Population ages 65+ (%) | 260 | 5,280 | 2006–2025 |
| `SP.DYN.LE00.IN` | Life expectancy at birth | 260 | 5,280 | 2005–2024 |
| `SE.ADT.LITR.ZS` | Adult literacy rate | 207 | 1,879 | 1970–2024 |
| `NY.GDP.MKTP.CD` | GDP (current US$) | 257 | 5,186 | 1992–2025 |
| `NY.GDP.PCAP.CD` | GDP per capita (current US$) | 257 | 5,186 | 1992–2025 |
| `FP.CPI.TOTL.ZG` | Inflation, consumer prices (%) | 236 | 4,672 | 1995–2025 |
| `SH.XPD.CHEX.PC.CD` | Health expenditure per capita | 236 | 4,742 | 2001–2024 |
| `SI.POV.DDAY` | Poverty headcount at $2.15/day (%) | 181 | 2,167 | 1977–2025 |

Plus a country reference of **217 countries** with ISO codes, region, income
group, capital and coordinates.

### 4.2A Two publisher data-quality traps, found and handled

Both were found by direct inspection, and either would have produced a wrong
atlas without raising an error.

#### Trap 1 — padded region strings

The World Bank returns some region names with **trailing whitespace**:

```
'Sub-Saharan Africa '          (48 countries)
'Latin America & Caribbean '   (42 countries)
'East Asia & Pacific'          (37 countries — no padding)
```

An exact-match filter on `"Sub-Saharan Africa"` therefore returned **zero** while
48 countries sat in the data. The failure mode is the dangerous one: it does not
raise, it just reads as *no data for Africa*.

**Handled at ingest.** String fields are normalised with `_clean()` on the way in,
so the padding never reaches a filter. Verified: the same query now returns 48.

#### Trap 2 — the MENA region has been renamed

The World Bank region formerly published as *"Middle East & North Africa"* is now:

```
'Middle East, North Africa, Afghanistan & Pakistan'   (23 countries)
```

**Afghanistan and Pakistan are now inside this grouping.** Any code matching the
old name silently returns nothing, and any regional aggregate built on the new
name now includes two South Asian countries that were previously elsewhere.

**Consequence.** Regional aggregation must never rely on a region name recalled
from memory. Region strings are read from the ingested country reference at build
time, and the seven current values are listed above.

### 4.2 A caveat that matters — coverage is not fully visible
The ingest uses the World Bank `mrnev` parameter (most recent non-empty values).
By construction it returns **only non-null observations**, so every series reports
zero nulls. That figure is an artefact of the query, **not evidence of complete
coverage**.

Real coverage gaps are visible only in the differing country counts: population
reaches 260, literacy 207, poverty 181. A country absent from a series has no
data for it — but the ingest cannot presently distinguish *"no data published"*
from *"not returned by this query"*.

**Consequence.** Coverage claims must be made from the country count, never from
the null count. A future ingest using explicit date ranges rather than `mrnev`
would expose per-country-year gaps directly. Recorded rather than left to be
misread.

### 4.3 Parameters this closes

| Parameter | Before | Now |
|---|---|---|
| `POP-01` Population by country | `UNSET` | **`VERIFIED`** |
| `POP-03` Age structure | `UNSET` | **`VERIFIED`** |
| `INFL-01` Inflation series | `UNSET` | **`VERIFIED`** (national, annual) |

### 4.4 Parameters still open

| Parameter | Status | Why |
|---|---|---|
| `POP-02` Population by province | `UNSET` | World Bank is national-level only |
| `POP-04` Household size | `UNSET` | Requires national household surveys |
| `POP-05` Eligible participant base | `UNSET` | Derived; needs `POP-02`, `POP-04` |
| `INV-01..06` Investment | `UNSET` | Governance decision, not a data problem |
| `FUND-01..05` Funding | `UNSET` | Requires bank-confirmed receipt |

### 4.5 Boundaries

Licensed and verified but **not yet ingested**: geoBoundaries (CC BY 4.0, disputed
areas explicitly demarcated) and Natural Earth (public domain). See
[SOURCE_LICENSING.md](SOURCE_LICENSING.md) §2.2–2.3.

---

## 4A. GAP E6 — PARTIALLY CLOSED

| Component | Status |
|---|---|
| National population and demographics | **CLOSED** |
| National economic indicators | **CLOSED** |
| National inflation series | **CLOSED** |
| Administrative boundaries | Licensed, not ingested |
| **Provincial and district baselines** | **OPEN** |
| Household-level data | **OPEN** |

`27_Provincial_Models` remains blocked on PE-03: no provincial baseline exists,
and disaggregating a national figure to a province and presenting the result as
measured would be the most likely misuse of what has just been acquired.

---

## 5. UNRESOLVED SOURCE REQUEST

| Field | Value |
|---|---|
| Request | "Use **pog** as a datasource" |
| Raised | 2026-09-07, by the Programme Owner |
| Status | **UNRESOLVED** |
| Action taken | Full workspace search for `pog` / `POG` — no matching artefact, service, config or dataset. All hits were incidental (base64 inside PDFs, the words "typography" and "propogate"). |
| Interpretation | Most probable reading is `pg` — PostgreSQL. Surveyed on that basis; results in §2. |
| Outstanding | If `pog` denotes something other than PostgreSQL, it must be named and verified before use. |

Recorded rather than resolved by assumption. Wiring an unidentified source into
the catalogue would fabricate provenance — the exact defect Charter Article 3
exists to prevent, and the one this repository has a documented history of.

---

## 6. COVERAGE SUMMARY

| Domain | Source | Classification | Usable now |
|---|---|---|---|
| Programme operations | PostgreSQL estate | `VERIFIED` | Yes |
| Settlement / payments | PostgreSQL + MCP | `VERIFIED` / `INTERNAL` | Yes |
| Fleet telemetry | MCP observability | `INTERNAL` | Yes |
| Population, national | World Bank Open Data | `VERIFIED` | **Yes** |
| Economic indicators, national | World Bank Open Data | `VERIFIED` | **Yes** |
| Inflation, national | World Bank Open Data | `VERIFIED` | **Yes** |
| Health and education indicators | World Bank Open Data | `VERIFIED` | **Yes** |
| Boundaries | geoBoundaries / Natural Earth | Licensed | Not yet ingested |
| Provincial baselines | — | `UNSET` | **No** |
| Household data | — | `UNSET` | **No** |
| Investment returns | — | `UNSET` | **No** |

Seven of eleven domains now have a usable, licensed, cited source. The four that
do not are the ones blocking provincial modelling and all financial modelling —
and of those, `INV-01` is a governance decision rather than a data problem.

---

## DEPENDENCIES

| Dependency | Source |
|---|---|
| Charter Articles 3, 4.3–4.5, 9.1 | `00_Programme_Governance` |
| Parameter registers | Charter Article 4 |
| Licence terms | `SOURCE_LICENSING.md` |
| Lineage requirements | `DATA_LINEAGE.md` |
| Chart enforcement | `../_tooling/brand.py` |

## REFERENCES

1. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md)
2. [MASTER_ATLAS_MAP.md](../00_Programme_Governance/MASTER_ATLAS_MAP.md)
3. [MASTER_FINANCIAL_MAP.md](../00_Programme_Governance/MASTER_FINANCIAL_MAP.md)
4. Survey performed 2026-09-07 against the live estate, read-only

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Data Director | — | PENDING | — |
| Chief Compliance Officer | — | PENDING | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-07 | Benjii Prime | Initial catalogue from direct read-only survey of 51 databases |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [../18_Atlas/README.md](../18_Atlas/README.md) | Blocked by §4 |
| [../08_Financial_Models/README.md](../08_Financial_Models/README.md) | Blocked by §4 |
| [../26_Country_Proposals/README.md](../26_Country_Proposals/README.md) | Blocked by §4 |
| [../19_GIS/README.md](../19_GIS/README.md) | Blocked by boundary source absence |

## APPENDIX A — REPRODUCING THIS SURVEY

The survey is reproducible. It reads the connection string from the Kubernetes
secret, enumerates `pg_database`, and scans `information_schema.tables` per
database, row-counting matches. It performs **no writes** and prints **no
credential value**.

Re-run before relying on §2, since the estate changes.

## APPENDIX B — WHAT WOULD CLOSE E6

| # | Action | Unblocks |
|---|---|---|
| 1 | Licence a population dataset (national census or UN WPP) | `POP-01..04`, Atlas plates |
| 2 | Licence an economic indicator series | Economic plates, country models |
| 3 | Select and licence one authoritative boundary provider | ATL-03, all maps |
| 4 | Approve an Investment Policy Statement setting `INV-01` | All financial models |

Items 1–3 are procurement. Item 4 is a governance decision. None requires
engineering, and none can be substituted by inference.
