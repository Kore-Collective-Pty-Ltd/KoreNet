# Digital Transformation — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | Digital Transformation — DEPENDENCY GRAPH |
| **Document ID** | AFRA-16-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `16_Digital_Transformation` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 5.1, 5.2, 6.1 |
| **Owner** | Chief Technology Officer |
| **Assurance** | Security and Audit |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N16
    N00["00 Programme Governance"] --> N16["16 Digital Transformation"]
    N02["02 Strategy"] --> N16["16 Digital Transformation"]
    N28["28 AI Operating System"] --> N16["16 Digital Transformation"]
    N34["34 Data"] --> N16["16 Digital Transformation"]
    N16["16 Digital Transformation"] --> N12["12 Economic Development"]
    N16["16 Digital Transformation"] --> N29["29 Operations"]
    N16["16 Digital Transformation"] --> N32["32 Compliance"]
    N16["16 Digital Transformation"] --> N35["35 Dashboards"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`02_Strategy`](../02_Strategy/README.md) — Strategy
- [`28_AI`](../28_AI/README.md) — AI Operating System
- [`34_Data`](../34_Data/README.md) — Data

## Downstream (affected by changes here)

- [`12_Economic_Development`](../12_Economic_Development/README.md) — Economic Development
- [`29_Operations`](../29_Operations/README.md) — Operations
- [`32_Compliance`](../32_Compliance/README.md) — Compliance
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
