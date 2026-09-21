# Research — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | Research — DEPENDENCY GRAPH |
| **Document ID** | AFRA-33-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `33_Research` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.8 |
| **Owner** | Research Lead |
| **Assurance** | Independent Ethics Committee |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N33
    N00["00 Programme Governance"] --> N33["33 Research"]
    N34["34 Data"] --> N33["33 Research"]
    N33["33 Research"] --> N03["03 White Paper"]
    N33["33 Research"] --> N10["10 Healthcare"]
    N33["33 Research"] --> N11["11 Education"]
    N33["33 Research"] --> N12["12 Economic Development"]
    N33["33 Research"] --> N18["18 Atlas"]
    N33["33 Research"] --> N35["35 Dashboards"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`34_Data`](../34_Data/README.md) — Data

## Downstream (affected by changes here)

- [`03_WhitePaper`](../03_WhitePaper/README.md) — White Paper
- [`10_Healthcare`](../10_Healthcare/README.md) — Healthcare
- [`11_Education`](../11_Education/README.md) — Education
- [`12_Economic_Development`](../12_Economic_Development/README.md) — Economic Development
- [`18_Atlas`](../18_Atlas/README.md) — Atlas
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
