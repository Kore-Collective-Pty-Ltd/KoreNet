# Financial Models — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | Financial Models — DEPENDENCY GRAPH |
| **Document ID** | AFRA-08-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `08_Financial_Models` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 8 |
| **Owner** | Finance Director |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N08
    N00["00 Programme Governance"] --> N08["08 Financial Models"]
    N02["02 Strategy"] --> N08["08 Financial Models"]
    N34["34 Data"] --> N08["08 Financial Models"]
    N08["08 Financial Models"] --> N07["07 Prospectus"]
    N08["08 Financial Models"] --> N12["12 Economic Development"]
    N08["08 Financial Models"] --> N25["25 Investor Relations"]
    N08["08 Financial Models"] --> N26["26 Country Proposals"]
    N08["08 Financial Models"] --> N27["27 Provincial Models"]
    N08["08 Financial Models"] --> N35["35 Dashboards"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`02_Strategy`](../02_Strategy/README.md) — Strategy
- [`34_Data`](../34_Data/README.md) — Data

## Downstream (affected by changes here)

- [`07_Prospectus`](../07_Prospectus/README.md) — Prospectus
- [`12_Economic_Development`](../12_Economic_Development/README.md) — Economic Development
- [`25_Investor_Relations`](../25_Investor_Relations/README.md) — Investor Relations
- [`26_Country_Proposals`](../26_Country_Proposals/README.md) — Country Proposals
- [`27_Provincial_Models`](../27_Provincial_Models/README.md) — Provincial Models
- [`35_Dashboards`](../35_Dashboards/README.md) — Dashboards

## Change propagation

A material change here requires:

1. Reviewing every downstream directory listed above.
2. Notifying each downstream owner.
3. Logging the change and its propagation in `GENERATION_LOG.md`.
4. Re-review of downstream documents that relied on the changed content.

## Cycle check

The programme dependency graph is **acyclic** by construction. The Charter has no
upstream dependency; every other directory reaches it. If a change would create a
cycle, the dependency is wrong — resolve it by extracting the shared definition
upstream rather than creating a mutual dependency.

## Fail-closed rule

Where an upstream dependency's state is unknown, it is treated as **unsatisfied**
(Charter RISK-07). Downstream work does not proceed on an assumed dependency.
