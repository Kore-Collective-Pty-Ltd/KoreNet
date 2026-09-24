# Operations — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | Operations — DEPENDENCY GRAPH |
| **Document ID** | AFRA-29-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `29_Operations` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.5, 3, 4.8, 6 |
| **Owner** | Chief Operating Officer |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N29
    N00["00 Programme Governance"] --> N29["29 Operations"]
    N02["02 Strategy"] --> N29["29 Operations"]
    N09["09 Operational Governance"] --> N29["29 Operations"]
    N29["29 Operations"] --> N10["10 Healthcare"]
    N29["29 Operations"] --> N11["11 Education"]
    N29["29 Operations"] --> N12["12 Economic Development"]
    N29["29 Operations"] --> N13["13 Infrastructure"]
    N29["29 Operations"] --> N14["14 Housing"]
    N29["29 Operations"] --> N15["15 Agriculture and Food Security"]
    N29["29 Operations"] --> N35["35 Dashboards"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`02_Strategy`](../02_Strategy/README.md) — Strategy
- [`09_Governance`](../09_Governance/README.md) — Operational Governance

## Downstream (affected by changes here)

- [`10_Healthcare`](../10_Healthcare/README.md) — Healthcare
- [`11_Education`](../11_Education/README.md) — Education
- [`12_Economic_Development`](../12_Economic_Development/README.md) — Economic Development
- [`13_Infrastructure`](../13_Infrastructure/README.md) — Infrastructure
- [`14_Housing`](../14_Housing/README.md) — Housing
- [`15_Agriculture`](../15_Agriculture/README.md) — Agriculture and Food Security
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
