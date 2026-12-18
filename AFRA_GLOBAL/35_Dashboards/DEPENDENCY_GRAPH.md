# Dashboards — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | Dashboards — DEPENDENCY GRAPH |
| **Document ID** | AFRA-35-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `35_Dashboards` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.8, 9.2 |
| **Owner** | Data Director |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N35
    N00["00 Programme Governance"] --> N35["35 Dashboards"]
    N34["34 Data"] --> N35["35 Dashboards"]
    N35["35 Dashboards"] --> N35["35 Dashboards"]
    N35["35 Dashboards"] --> N09["09 Operational Governance"]
    N35["35 Dashboards"] --> N25["25 Investor Relations"]
    N35["35 Dashboards"] --> N29["29 Operations"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`34_Data`](../34_Data/README.md) — Data
- [`35_Dashboards`](../35_Dashboards/README.md) — Dashboards

## Downstream (affected by changes here)

- [`09_Governance`](../09_Governance/README.md) — Operational Governance
- [`25_Investor_Relations`](../25_Investor_Relations/README.md) — Investor Relations
- [`29_Operations`](../29_Operations/README.md) — Operations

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
