# Operational Governance — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | Operational Governance — DEPENDENCY GRAPH |
| **Document ID** | AFRA-09-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `09_Governance` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.5, 5, 8, 10 |
| **Owner** | Company Secretary |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N09
    N00["00 Programme Governance"] --> N09["09 Operational Governance"]
    N05["05 Global Constitution"] --> N09["09 Operational Governance"]
    N09["09 Operational Governance"] --> N25["25 Investor Relations"]
    N09["09 Operational Governance"] --> N29["29 Operations"]
    N09["09 Operational Governance"] --> N30["30 Policies"]
    N09["09 Operational Governance"] --> N32["32 Compliance"]
    N09["09 Operational Governance"] --> N35["35 Dashboards"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`05_Constitution`](../05_Constitution/README.md) — Global Constitution

## Downstream (affected by changes here)

- [`25_Investor_Relations`](../25_Investor_Relations/README.md) — Investor Relations
- [`29_Operations`](../29_Operations/README.md) — Operations
- [`30_Policies`](../30_Policies/README.md) — Policies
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
