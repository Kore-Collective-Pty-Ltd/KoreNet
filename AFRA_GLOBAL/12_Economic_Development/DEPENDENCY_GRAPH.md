# Economic Development — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | Economic Development — DEPENDENCY GRAPH |
| **Document ID** | AFRA-12-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `12_Economic_Development` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 5.1, 6.1, 7, 8.2 |
| **Owner** | Economic Development Director |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N12
    N00["00 Programme Governance"] --> N12["12 Economic Development"]
    N02["02 Strategy"] --> N12["12 Economic Development"]
    N08["08 Financial Models"] --> N12["12 Economic Development"]
    N12["12 Economic Development"] --> N15["15 Agriculture and Food Security"]
    N12["12 Economic Development"] --> N16["16 Digital Transformation"]
    N12["12 Economic Development"] --> N26["26 Country Proposals"]
    N12["12 Economic Development"] --> N27["27 Provincial Models"]
    N12["12 Economic Development"] --> N35["35 Dashboards"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`02_Strategy`](../02_Strategy/README.md) — Strategy
- [`08_Financial_Models`](../08_Financial_Models/README.md) — Financial Models

## Downstream (affected by changes here)

- [`15_Agriculture`](../15_Agriculture/README.md) — Agriculture and Food Security
- [`16_Digital_Transformation`](../16_Digital_Transformation/README.md) — Digital Transformation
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
