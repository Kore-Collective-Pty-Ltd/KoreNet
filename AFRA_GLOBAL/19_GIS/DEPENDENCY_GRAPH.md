# Geographic Information Systems — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | Geographic Information Systems — DEPENDENCY GRAPH |
| **Document ID** | AFRA-19-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `19_GIS` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 9.1 |
| **Owner** | Data Director |
| **Assurance** | Research Lead |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N19
    N00["00 Programme Governance"] --> N19["19 Geographic Information Systems"]
    N34["34 Data"] --> N19["19 Geographic Information Systems"]
    N19["19 Geographic Information Systems"] --> N18["18 Atlas"]
    N19["19 Geographic Information Systems"] --> N26["26 Country Proposals"]
    N19["19 Geographic Information Systems"] --> N27["27 Provincial Models"]
    N19["19 Geographic Information Systems"] --> N35["35 Dashboards"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`34_Data`](../34_Data/README.md) — Data

## Downstream (affected by changes here)

- [`18_Atlas`](../18_Atlas/README.md) — Atlas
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
