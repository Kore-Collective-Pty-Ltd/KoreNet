# Agriculture and Food Security — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | Agriculture and Food Security — DEPENDENCY GRAPH |
| **Document ID** | AFRA-15-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `15_Agriculture` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 5.2, 7, 8.2 |
| **Owner** | Agriculture Director |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N15
    N00["00 Programme Governance"] --> N15["15 Agriculture and Food Security"]
    N02["02 Strategy"] --> N15["15 Agriculture and Food Security"]
    N13["13 Infrastructure"] --> N15["15 Agriculture and Food Security"]
    N17["17 Climate and Environment"] --> N15["15 Agriculture and Food Security"]
    N15["15 Agriculture and Food Security"] --> N12["12 Economic Development"]
    N15["15 Agriculture and Food Security"] --> N26["26 Country Proposals"]
    N15["15 Agriculture and Food Security"] --> N27["27 Provincial Models"]
    N15["15 Agriculture and Food Security"] --> N35["35 Dashboards"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`02_Strategy`](../02_Strategy/README.md) — Strategy
- [`13_Infrastructure`](../13_Infrastructure/README.md) — Infrastructure
- [`17_Climate`](../17_Climate/README.md) — Climate and Environment

## Downstream (affected by changes here)

- [`12_Economic_Development`](../12_Economic_Development/README.md) — Economic Development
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
