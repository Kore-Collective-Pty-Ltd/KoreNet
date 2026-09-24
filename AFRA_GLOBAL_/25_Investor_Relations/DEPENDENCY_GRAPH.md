# Investor Relations — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | Investor Relations — DEPENDENCY GRAPH |
| **Document ID** | AFRA-25-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `25_Investor_Relations` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.1, 4.6, 4.8, 8, App B |
| **Owner** | Finance Director |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N25
    N00["00 Programme Governance"] --> N25["25 Investor Relations"]
    N07["07 Prospectus"] --> N25["25 Investor Relations"]
    N08["08 Financial Models"] --> N25["25 Investor Relations"]
    N09["09 Operational Governance"] --> N25["25 Investor Relations"]
    N25["25 Investor Relations"] --> N29["29 Operations"]
    N25["25 Investor Relations"] --> N32["32 Compliance"]
    N25["25 Investor Relations"] --> N35["35 Dashboards"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`07_Prospectus`](../07_Prospectus/README.md) — Prospectus
- [`08_Financial_Models`](../08_Financial_Models/README.md) — Financial Models
- [`09_Governance`](../09_Governance/README.md) — Operational Governance

## Downstream (affected by changes here)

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
