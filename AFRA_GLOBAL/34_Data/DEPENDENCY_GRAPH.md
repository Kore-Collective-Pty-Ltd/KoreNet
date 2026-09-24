# Data — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | Data — DEPENDENCY GRAPH |
| **Document ID** | AFRA-34-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `34_Data` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.3, 4.4, 4.5, 5.1, 9.1 |
| **Owner** | Data Director |
| **Assurance** | Chief Compliance Officer |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N34
    N00["00 Programme Governance"] --> N34["34 Data"]
    N34["34 Data"] --> N08["08 Financial Models"]
    N34["34 Data"] --> N16["16 Digital Transformation"]
    N34["34 Data"] --> N18["18 Atlas"]
    N34["34 Data"] --> N19["19 Geographic Information Systems"]
    N34["34 Data"] --> N28["28 AI Operating System"]
    N34["34 Data"] --> N33["33 Research"]
    N34["34 Data"] --> N35["35 Dashboards"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance

## Downstream (affected by changes here)

- [`08_Financial_Models`](../08_Financial_Models/README.md) — Financial Models
- [`16_Digital_Transformation`](../16_Digital_Transformation/README.md) — Digital Transformation
- [`18_Atlas`](../18_Atlas/README.md) — Atlas
- [`19_GIS`](../19_GIS/README.md) — Geographic Information Systems
- [`28_AI`](../28_AI/README.md) — AI Operating System
- [`33_Research`](../33_Research/README.md) — Research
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
