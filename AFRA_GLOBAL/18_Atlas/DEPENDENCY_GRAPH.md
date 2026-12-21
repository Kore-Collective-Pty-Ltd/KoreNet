# Atlas — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | Atlas — DEPENDENCY GRAPH |
| **Document ID** | AFRA-18-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `18_Atlas` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.3, 4.4, 9.1 |
| **Owner** | Data Director |
| **Assurance** | Research Lead |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N18
    N00["00 Programme Governance"] --> N18["18 Atlas"]
    N19["19 Geographic Information Systems"] --> N18["18 Atlas"]
    N34["34 Data"] --> N18["18 Atlas"]
    N18["18 Atlas"] --> N08["08 Financial Models"]
    N18["18 Atlas"] --> N24["24 Presentations"]
    N18["18 Atlas"] --> N26["26 Country Proposals"]
    N18["18 Atlas"] --> N27["27 Provincial Models"]
    N18["18 Atlas"] --> N35["35 Dashboards"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`19_GIS`](../19_GIS/README.md) — Geographic Information Systems
- [`34_Data`](../34_Data/README.md) — Data

## Downstream (affected by changes here)

- [`08_Financial_Models`](../08_Financial_Models/README.md) — Financial Models
- [`24_Presentations`](../24_Presentations/README.md) — Presentations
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
